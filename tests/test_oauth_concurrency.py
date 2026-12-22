import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import func, select

import app.oauth as oauth_module
from app.database import get_db_session
from app.helpers import GROUP_MEMBER_CHECK_CONCURRENCY, get_group_linked_users, sync_telegram_user
from app.models import UserCorrelation
from app.oauth import (
    FriendshipError,
    InsufficientScopeError,
    UserNotFoundError,
    _handle_friendship_response,
    build_authorization_url,
    generate_pkce_pair,
    get_valid_access_token,
)
from tests.conftest import make_tg_user


def test_pkce_and_authorization_url_scopes():
    verifier, challenge = generate_pkce_pair()
    assert len(verifier) >= 43
    assert verifier != challenge
    assert "=" not in verifier
    assert "=" not in challenge

    url = build_authorization_url(state="test_state", challenge=challenge)
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    scopes = set(qs["scope"][0].split())

    assert qs["code_challenge_method"] == ["S256"]
    assert qs["state"] == ["test_state"]
    assert {
        "openid",
        "remilia:pokes.write",
        "remilia:chat.write",
        "remilia:beetle.read",
        "remilia:social.write",
    }.issubset(scopes)


def test_friendship_response_error_mapping():
    req = httpx.Request("POST", "https://www.remilia.net/api/v1/friendship/accept")

    # 200 OK
    ok_resp = httpx.Response(200, json={"success": True}, request=req)
    assert _handle_friendship_response(ok_resp, "alice") == {"success": True}

    # 400 plain-text error (as documented by RemiliaNET API)
    plain_400 = httpx.Response(400, text='user not found: "ionicvampire66"', request=req)
    with pytest.raises(FriendshipError, match='user not found: "ionicvampire66"'):
        _handle_friendship_response(plain_400, "ionicvampire66")

    # 400 JSON error envelope
    json_400 = httpx.Response(400, json={"error": {"message": "Already friends"}}, request=req)
    with pytest.raises(FriendshipError, match="Already friends"):
        _handle_friendship_response(json_400, "alice")

    # 403 insufficient scope
    resp_403 = httpx.Response(403, text="forbidden", request=req)
    with pytest.raises(InsufficientScopeError):
        _handle_friendship_response(resp_403, "alice")

    # 404 not found
    resp_404 = httpx.Response(404, text="not found", request=req)
    with pytest.raises(UserNotFoundError):
        _handle_friendship_response(resp_404, "ghost")


@pytest.mark.asyncio
async def test_concurrent_token_refresh_serializes_per_user(db_session_factory, monkeypatch: pytest.MonkeyPatch):
    """
    10 concurrent coroutines requesting a token for the same user with an expired
    access_token must trigger refresh_access_token() EXACTLY ONCE, avoiding
    refresh_token rotation invalidation races.
    """
    async with get_db_session() as session:
        session.add(
            UserCorrelation(
                telegram_id=777,
                telegram_username="bujarin",
                remilia_handle="ionicvampire66",
                remilia_display_name="milady",
                access_token="expired_tok",
                refresh_token="refresh_v1",
                token_expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
                extra_data={},
            )
        )

    refresh_calls = 0

    async def fake_refresh(refresh_token: str) -> dict:
        nonlocal refresh_calls
        refresh_calls += 1
        assert refresh_token == "refresh_v1"
        await asyncio.sleep(0.05)  # simulate network latency
        return {
            "access_token": "fresh_tok_v2",
            "refresh_token": "refresh_v2",
            "expires_in": 600,
        }

    async def fake_profile(access_token: str) -> dict:
        assert access_token == "fresh_tok_v2"
        return {"user": {"username": "xenocommunism", "displayName": "Bujarin"}}

    monkeypatch.setattr(oauth_module, "refresh_access_token", fake_refresh)
    monkeypatch.setattr(oauth_module, "fetch_user_profile", fake_profile)

    async def worker() -> str:
        async with get_db_session() as session:
            corr = (
                await session.execute(select(UserCorrelation).where(UserCorrelation.telegram_id == 777))
            ).scalar_one()
            return await get_valid_access_token(corr, session)

    results = await asyncio.gather(*[worker() for _ in range(10)])

    assert refresh_calls == 1
    assert all(tok == "fresh_tok_v2" for tok in results)

    # Verify rotated refresh_token and synced handle were persisted
    async with get_db_session() as session:
        corr = (
            await session.execute(select(UserCorrelation).where(UserCorrelation.telegram_id == 777))
        ).scalar_one()
        assert corr.refresh_token == "refresh_v2"
        assert corr.remilia_handle == "xenocommunism"
        assert corr.remilia_display_name == "Bujarin"


@pytest.mark.asyncio
async def test_concurrent_sync_telegram_user_no_integrity_error(db_session_factory):
    """Concurrent first-time user syncs must not raise IntegrityError or duplicate rows."""
    tg_user = make_tg_user(user_id=9999, username="newcomer", first_name="New")

    async def sync_once():
        async with get_db_session() as session:
            return await sync_telegram_user(tg_user, session)

    await asyncio.gather(*[sync_once() for _ in range(6)])

    async with get_db_session() as session:
        count = (
            await session.execute(
                select(func.count()).select_from(UserCorrelation).where(UserCorrelation.telegram_id == 9999)
            )
        ).scalar_one()
        assert count == 1


@pytest.mark.asyncio
async def test_get_group_linked_users_bounds_concurrency(db_session_factory):
    """Verifies get_group_linked_users never exceeds GROUP_MEMBER_CHECK_CONCURRENCY in-flight calls."""
    async with get_db_session() as session:
        for i in range(25):
            session.add(
                UserCorrelation(
                    telegram_id=5000 + i,
                    telegram_username=f"user{i}",
                    remilia_handle=f"handle{i}",
                    extra_data={},
                )
            )

    in_flight = 0
    max_in_flight = 0

    async def slow_get_member(chat_id: int, user_id: int):
        nonlocal in_flight, max_in_flight
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        await asyncio.sleep(0.02)
        in_flight -= 1
        member = MagicMock()
        member.status = "member"
        return member

    bot = MagicMock()
    bot.get_chat_member = AsyncMock(side_effect=slow_get_member)

    async with get_db_session() as session:
        members = await get_group_linked_users(bot, -100555, session)

    assert len(members) == 25
    assert max_in_flight <= GROUP_MEMBER_CHECK_CONCURRENCY
