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
        "scope": "openid remilia:pokes.write remilia:chat.write remilia:beetle.read",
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

    async with httpx.AsyncClient(timeout=15.0) as client:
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

    async with httpx.AsyncClient(timeout=15.0) as client:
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
    and updates the database (with token rotation).
    """
    if not correlation.refresh_token:
        raise TokenRevokedError("No session saved for this user.")

    now = datetime.now(timezone.utc)
    margin = timedelta(seconds=60)

    token_expires_at = correlation.token_expires_at
    if token_expires_at and token_expires_at.tzinfo is None:
        token_expires_at = token_expires_at.replace(tzinfo=timezone.utc)

    # If still valid, use it directly
    if correlation.access_token and token_expires_at and token_expires_at > (now + margin):
        return correlation.access_token

    # Otherwise, refresh it in the background
    logger.info(f"Refreshing token for Telegram user {correlation.telegram_id}...")
    tokens = await refresh_access_token(correlation.refresh_token)

    new_access_token = tokens["access_token"]
    expires_in = tokens.get("expires_in", 300)

    correlation.access_token = new_access_token
    correlation.token_expires_at = now + timedelta(seconds=expires_in)

    # If refresh_token rotated, update it
    if "refresh_token" in tokens:
        correlation.refresh_token = tokens["refresh_token"]

    session.add(correlation)
    await session.commit()

    return new_access_token


async def fetch_user_profile(access_token: str) -> dict:
    """Fetches authenticated user profile from GET /api/v1/me."""
    headers = {"Authorization": f"Bearer {access_token}"}
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(settings.remilia_api_me_url, headers=headers)
        if response.is_error:
            logger.error(f"Error fetching profile: HTTP {response.status_code} - {response.text}")
        response.raise_for_status()
        return response.json()


async def poke_user(access_token: str, target_handle: str) -> dict:
    """
    Sends a poke to {target_handle} on RemiliaNET on behalf of the authenticated user.
    Endpoint: POST /api/v1/users/{handle}/poke
    """
    clean_handle = target_handle.strip().lstrip("@").lstrip("~")
    url = f"https://www.remilia.net/api/v1/users/{clean_handle}/poke"
    headers = {"Authorization": f"Bearer {access_token}"}

    async with httpx.AsyncClient(timeout=15.0) as client:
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

    async with httpx.AsyncClient(timeout=15.0) as client:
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
    async with httpx.AsyncClient(timeout=15.0) as client:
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
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(url, headers=headers)
        if response.status_code == 403:
            raise InsufficientScopeError("Missing 'remilia:beetle.read' scope.")
        if response.is_error:
            logger.error(f"Error fetching beetle cards: HTTP {response.status_code} - {response.text}")
        response.raise_for_status()
        data = response.json()
        return data.get("data", data)

