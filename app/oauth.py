import asyncio
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import logging
import secrets
from urllib.parse import urlencode

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import UserCorrelation

logger = logging.getLogger("remibot.oauth")

# Shared HTTP client for connection pooling across all RemiliaNET API requests
_http_client: httpx.AsyncClient | None = None

# Per-user asyncio locks to prevent concurrent OAuth refresh_token rotation races
_USER_TOKEN_LOCKS: dict[int, asyncio.Lock] = {}


def get_http_client() -> httpx.AsyncClient:
    """Returns a shared AsyncClient with connection pooling, creating it lazily if needed."""
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=5.0),
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
        )
    return _http_client


async def close_http_client() -> None:
    """Closes the shared AsyncClient cleanly on application shutdown."""
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None


def _get_user_token_lock(telegram_id: int) -> asyncio.Lock:
    """Returns a dedicated asyncio.Lock for the given Telegram user ID."""
    lock = _USER_TOKEN_LOCKS.get(telegram_id)
    if lock is None:
        lock = asyncio.Lock()
        _USER_TOKEN_LOCKS[telegram_id] = lock
    return lock


class PokeError(Exception):
    pass


class PokeCooldownError(PokeError):
    def __init__(self, message: str, next_allowed_at: int | None = None):
        super().__init__(message)
        self.next_allowed_at = next_allowed_at


class UserNotFoundError(PokeError):
    pass


class InsufficientScopeError(PokeError):
    pass


class TokenRevokedError(PokeError):
    pass


class FriendshipError(PokeError):
    pass


def base64url_encode(data: bytes) -> str:
    """Encodes bytes in URL-safe Base64 without '=' padding (RFC 7636)."""
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def generate_pkce_pair() -> tuple[str, str]:
    """Generates an S256 PKCE verifier and code_challenge pair for RemiliaNET."""
    verifier_bytes = secrets.token_bytes(32)
    verifier = base64url_encode(verifier_bytes)

    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64url_encode(digest)

    return verifier, challenge


def generate_state() -> str:
    """Generates a random state to prevent CSRF attacks."""
    return base64url_encode(secrets.token_bytes(16))


def build_authorization_url(state: str, challenge: str) -> str:
    """Builds the authorization URL to redirect the user to RemiliaNET."""
    params = {
        "client_id": settings.remilia_client_id,
        "response_type": "code",
        "redirect_uri": settings.remilia_redirect_uri,
        "scope": "openid remilia:pokes.write remilia:chat.write remilia:beetle.read remilia:social.write",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return f"{settings.remilia_auth_url}?{urlencode(params)}"


async def exchange_code_for_tokens(code: str, code_verifier: str) -> dict:
    """Exchanges authorization code and PKCE code_verifier for OAuth tokens."""
    data = {
        "grant_type": "authorization_code",
        "client_id": settings.remilia_client_id,
        "code": code,
        "redirect_uri": settings.remilia_redirect_uri,
        "code_verifier": code_verifier,
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    client = get_http_client()
    response = await client.post(settings.remilia_token_url, data=data, headers=headers)
    if response.is_error:
        logger.error(f"Error exchanging code: HTTP {response.status_code} - {response.text}")
    response.raise_for_status()
    return response.json()


async def refresh_access_token(refresh_token: str) -> dict:
    """Refreshes an expired access_token using the refresh_token."""
    data = {
        "grant_type": "refresh_token",
        "client_id": settings.remilia_client_id,
        "refresh_token": refresh_token,
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    client = get_http_client()
    response = await client.post(settings.remilia_token_url, data=data, headers=headers)
    if response.status_code == 400:
        err = response.json().get("error", "")
        if "invalid_grant" in err:
            raise TokenRevokedError("The refresh token has expired or was revoked.")
    if response.is_error:
        logger.error(f"Error refreshing token: HTTP {response.status_code} - {response.text}")
    response.raise_for_status()
    return response.json()


async def get_valid_access_token(correlation: UserCorrelation, session: AsyncSession) -> str:
    """
    Returns a valid access_token for the user.
    If expired or close to expiring, automatically refreshes it using refresh_token
    and updates the database (with token rotation), serialized per user with an
    asyncio.Lock to prevent concurrent rotation races.
    """
    if not correlation.refresh_token:
        raise TokenRevokedError("No session saved for this user.")

    now = datetime.now(timezone.utc)
    margin = timedelta(seconds=60)

    def _is_still_valid(corr: UserCorrelation, ref_now: datetime) -> bool:
        exp = corr.token_expires_at
        if exp and exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return bool(corr.access_token and exp and exp > (ref_now + margin))

    # Fast path: token is clearly valid without acquiring lock
    if _is_still_valid(correlation, now):
        return correlation.access_token

    lock = _get_user_token_lock(correlation.telegram_id)
    async with lock:
        # Re-read latest state from DB in case another coroutine just refreshed it
        try:
            await session.refresh(correlation)
        except Exception:
            pass

        if not correlation.refresh_token:
            raise TokenRevokedError("No session saved for this user.")

        now = datetime.now(timezone.utc)
        if _is_still_valid(correlation, now):
            return correlation.access_token

        logger.info(f"Refreshing token for Telegram user {correlation.telegram_id}...")
        tokens = await refresh_access_token(correlation.refresh_token)

        new_access_token = tokens["access_token"]
        expires_in = tokens.get("expires_in", 300)

        correlation.access_token = new_access_token
        correlation.token_expires_at = now + timedelta(seconds=expires_in)

        # If refresh_token rotated, update it
        if "refresh_token" in tokens:
            correlation.refresh_token = tokens["refresh_token"]

        try:
            await sync_user_profile_handle(correlation, new_access_token, session)
        except Exception as e:
            logger.debug(f"Could not sync profile handle during token refresh for user {correlation.telegram_id}: {e}")

        session.add(correlation)
        await session.commit()

        return new_access_token


async def fetch_user_profile(access_token: str) -> dict:
    """Fetches authenticated user profile from GET /api/v1/me."""
    headers = {"Authorization": f"Bearer {access_token}"}
    client = get_http_client()
    response = await client.get(settings.remilia_api_me_url, headers=headers)
    if response.is_error:
        logger.error(f"Error fetching profile: HTTP {response.status_code} - {response.text}")
    response.raise_for_status()
    return response.json()


async def sync_user_profile_handle(
    correlation: UserCorrelation,
    access_token: str,
    session: AsyncSession,
) -> None:
    """
    Fetches the user's current RemiliaNET profile and updates remilia_handle
    and remilia_display_name in SQLite if they changed.
    """
    profile_data = await fetch_user_profile(access_token)
    user_info = profile_data.get("user", profile_data)
    latest_handle = user_info.get("username") or user_info.get("handle")
    latest_display = user_info.get("displayName") or user_info.get("display_name")

    changed = False
    if latest_handle and latest_handle != correlation.remilia_handle:
        logger.info(
            f"Synced Remilia handle for Telegram user {correlation.telegram_id}: "
            f"~{correlation.remilia_handle} -> ~{latest_handle}"
        )
        correlation.remilia_handle = latest_handle
        changed = True
    if latest_display is not None and latest_display != correlation.remilia_display_name:
        correlation.remilia_display_name = latest_display
        changed = True

    if changed:
        extra = dict(correlation.extra_data) if correlation.extra_data else {}
        extra["raw_profile"] = profile_data
        correlation.extra_data = extra
        session.add(correlation)


async def poke_user(access_token: str, target_handle: str) -> dict:
    """
    Sends a poke to {target_handle} on RemiliaNET on behalf of the authenticated user.
    Endpoint: POST /api/v1/users/{handle}/poke
    """
    clean_handle = target_handle.strip().lstrip("@").lstrip("~")
    url = f"https://www.remilia.net/api/v1/users/{clean_handle}/poke"
    headers = {"Authorization": f"Bearer {access_token}"}

    client = get_http_client()
    response = await client.post(url, headers=headers)

    if response.status_code == 200:
        return response.json().get("data", response.json())

    data = response.json()
    err = data.get("error", {})
    code = err.get("code")
    message = err.get("message", "Unknown error")

    if response.status_code == 429 or code == "poke_cooldown":
        next_allowed = err.get("next_allowed_at")
        raise PokeCooldownError(message, next_allowed_at=next_allowed)

    if response.status_code == 404 or code == "not_found":
        raise UserNotFoundError(f"User @{clean_handle} does not exist on RemiliaNET.")

    if response.status_code == 403 or code == "insufficient_scope":
        raise InsufficientScopeError("The application requires the 'remilia:pokes.write' scope.")

    response.raise_for_status()
    return data


async def post_global_chat_message(access_token: str, text: str, reply_to_id: str | None = None) -> dict:
    """
    Publishes a message to RemiliaNET Global Chat as the authenticated user.
    Endpoint: POST /api/v1/global-chat/messages
    """
    url = "https://www.remilia.net/api/v1/global-chat/messages"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    payload: dict = {"text": text}
    if reply_to_id:
        payload["reply_to_id"] = str(reply_to_id)

    client = get_http_client()
    response = await client.post(url, json=payload, headers=headers)
    if response.is_error:
        logger.warning(f"Error posting to global chat: {response.status_code} - {response.text}")
    response.raise_for_status()
    return response.json()


async def fetch_beetle_state(access_token: str) -> dict:
    """
    Fetches Beetlegame state for the authenticated user from GET /api/v1/me/beetle.
    Requires scope: remilia:beetle.read
    """
    url = "https://www.remilia.net/api/v1/me/beetle"
    headers = {"Authorization": f"Bearer {access_token}"}
    client = get_http_client()
    response = await client.get(url, headers=headers)
    if response.status_code == 403:
        raise InsufficientScopeError("Missing 'remilia:beetle.read' scope.")
    if response.is_error:
        logger.error(f"Error fetching beetle state: HTTP {response.status_code} - {response.text}")
    response.raise_for_status()
    data = response.json()
    return data.get("data", data)


async def fetch_beetle_cards(access_token: str) -> dict:
    """
    Fetches collected beetle cards from GET /api/v1/me/beetle/cards.
    Requires scope: remilia:beetle.read
    """
    url = "https://www.remilia.net/api/v1/me/beetle/cards"
    headers = {"Authorization": f"Bearer {access_token}"}
    client = get_http_client()
    response = await client.get(url, headers=headers)
    if response.status_code == 403:
        raise InsufficientScopeError("Missing 'remilia:beetle.read' scope.")
    if response.is_error:
        logger.error(f"Error fetching beetle cards: HTTP {response.status_code} - {response.text}")
    response.raise_for_status()
    data = response.json()
    return data.get("data", data)


def _handle_friendship_response(response: httpx.Response, target_handle: str) -> dict:
    """Validates HTTP response from RemiliaNET friendship endpoints and maps errors."""
    if response.status_code == 200:
        try:
            return response.json()
        except Exception:
            return {"success": True}

    if response.status_code == 403:
        raise InsufficientScopeError("The application requires the 'remilia:social.write' scope.")

    if response.status_code == 404:
        raise UserNotFoundError(f"User ~{target_handle} does not exist on RemiliaNET.")

    if response.status_code == 400:
        msg = response.text.strip() or "Invalid friendship request state"
        try:
            data = response.json()
            if isinstance(data, dict):
                err = data.get("error", {})
                if isinstance(err, dict) and err.get("message"):
                    msg = str(err["message"])
                elif isinstance(err, str) and err:
                    msg = err
        except Exception:
            pass
        raise FriendshipError(msg)

    if response.is_error:
        logger.warning(f"Friendship endpoint error: HTTP {response.status_code} - {response.text}")
    response.raise_for_status()
    return {"success": True}


async def _post_friendship_action(endpoint: str, access_token: str, handle: str) -> dict:
    """Executes a POST action against a RemiliaNET friendship endpoint."""
    clean_handle = handle.strip().lstrip("@").lstrip("~")
    url = f"https://www.remilia.net/api/v1/friendship/{endpoint}"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    client = get_http_client()
    response = await client.post(url, json={"username": clean_handle}, headers=headers)
    return _handle_friendship_response(response, clean_handle)


async def send_friend_request(access_token: str, target_handle: str) -> dict:
    """
    Sends a friend request to {target_handle} on RemiliaNET.
    Endpoint: POST /api/v1/friendship/request (scope: remilia:social.write)
    """
    return await _post_friendship_action("request", access_token, target_handle)


async def accept_friend_request(access_token: str, sender_handle: str) -> dict:
    """
    Accepts a pending friend request from {sender_handle} on RemiliaNET.
    Endpoint: POST /api/v1/friendship/accept (scope: remilia:social.write)
    """
    return await _post_friendship_action("accept", access_token, sender_handle)


async def reject_friend_request(access_token: str, sender_handle: str) -> dict:
    """
    Rejects a pending friend request from {sender_handle} on RemiliaNET.
    Endpoint: POST /api/v1/friendship/reject (scope: remilia:social.write)
    """
    return await _post_friendship_action("reject", access_token, sender_handle)


