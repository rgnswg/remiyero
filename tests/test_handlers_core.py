from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from sqlalchemy import select

import app.handlers.beetle as beetle_module
import app.handlers.echo as echo_module
import app.handlers.friends as friends_module
import app.oauth as oauth_module
import app.server as server_module
from app.database import get_db_session
from app.handlers.beetle import handle_beetleranking, parse_beetle_metrics
from app.handlers.echo import (
    handle_echo_command,
    handle_echolist_command,
    handle_echoremove_command,
    handle_silent_echo,
    matches_echo_phrase,
)
from app.handlers.friends import handle_friend_callback, handle_friend_command
from app.models import OAuthSession, UserCorrelation
from app.oauth import FriendshipError
from tests.conftest import make_tg_bot, make_tg_message, make_tg_user


def test_matches_echo_phrase_exact_and_wildcards():
    assert matches_echo_phrase("  GM  ", "gm") is True
    assert matches_echo_phrase("gm everyone", "gm") is False
    assert matches_echo_phrase("Buen lunes para tod#s amigos", "Buen * para tod#s *") is True
    assert matches_echo_phrase("hello", "") is False


@pytest.mark.asyncio
async def test_echo_admin_enforcement_and_fast_path_cache(db_session_factory, monkeypatch: pytest.MonkeyPatch):
    admin = make_tg_user(user_id=10, username="admin")
    member = make_tg_user(user_id=20, username="member")
    bot = make_tg_bot(admin_ids={10})

    # Non-admin cannot add echo phrase
    msg_denied = make_tg_message(text='/echo "gm"', from_user=member)
    await handle_echo_command(msg_denied, SimpleNamespace(args='"gm"'), bot, lang="en")
    assert "only administrators" in msg_denied.reply.call_args.args[0].lower()

    # Admin adds echo phrase via reply
    replied = make_tg_message(text="milady", from_user=member)
    msg_add = make_tg_message(text="/echo", from_user=admin, reply_to_message=replied)
    await handle_echo_command(msg_add, SimpleNamespace(args=None), bot, lang="en")
    assert "milady" in msg_add.reply.call_args.args[0]

    # Public /echolist works for regular members
    msg_list = make_tg_message(text="/echolist", from_user=member)
    await handle_echolist_command(msg_list, lang="en")
    assert "milady" in msg_list.reply.call_args.args[0]

    # Non-matching text message in cached chat should NOT touch DB at all
    db_opened = False

    def fail_if_db_opened():
        nonlocal db_opened
        db_opened = True
        raise AssertionError("DB should not be opened on non-matching cached silent echo")

    monkeypatch.setattr(echo_module, "get_db_session", fail_if_db_opened)
    random_msg = make_tg_message(text="totally unrelated message", from_user=member)
    await handle_silent_echo(random_msg)
    assert db_opened is False

    # Restore get_db_session and verify admin can remove echo phrase
    monkeypatch.setattr(echo_module, "get_db_session", get_db_session)
    msg_rm = make_tg_message(text='/echoremove "milady"', from_user=admin)
    await handle_echoremove_command(msg_rm, SimpleNamespace(args='"milady"'), bot, lang="en")
    assert "removed" in msg_rm.reply.call_args.args[0].lower()


@pytest.mark.asyncio
async def test_friend_request_and_stale_handle_resync_on_accept(db_session_factory, monkeypatch: pytest.MonkeyPatch):
    now = datetime.now(timezone.utc)
    async with get_db_session() as session:
        session.add_all([
            UserCorrelation(
                telegram_id=101,
                telegram_username="sender_tg",
                remilia_handle="old_sender_handle",
                remilia_display_name="Sender",
                access_token="sender_tok",
                refresh_token="sender_ref",
                token_expires_at=now + timedelta(minutes=10),
                extra_data={},
            ),
            UserCorrelation(
                telegram_id=202,
                telegram_username="recv_tg",
                remilia_handle="receiver_handle",
                remilia_display_name="Receiver",
                access_token="recv_tok",
                refresh_token="recv_ref",
                token_expires_at=now + timedelta(minutes=10),
                extra_data={},
            ),
        ])

    bot = make_tg_bot()
    send_mock = AsyncMock(return_value={"success": True})
    monkeypatch.setattr(friends_module, "send_friend_request", send_mock)

    # 1. Sender replies /friend to receiver's message
    sender_user = make_tg_user(user_id=101, username="sender_tg", first_name="Sender")
    recv_user = make_tg_user(user_id=202, username="recv_tg", first_name="Receiver")
    replied = make_tg_message(text="hi", from_user=recv_user)
    cmd_msg = make_tg_message(text="/friend", from_user=sender_user, reply_to_message=replied)

    await handle_friend_command(cmd_msg, SimpleNamespace(args=None), bot, lang="en")

    send_mock.assert_awaited_once_with("sender_tok", "receiver_handle")
    assert bot.send_message.await_count == 1
    dm_kwargs = bot.send_message.call_args.kwargs
    assert dm_kwargs["chat_id"] == 202
    buttons = dm_kwargs["reply_markup"].inline_keyboard[0]
    assert buttons[0].callback_data == "friend_accept:old_sender_handle"

    # 2. Sender renames their Remilia handle to "new_sender_handle" before receiver clicks Accept
    accept_calls: list[str] = []

    async def fake_accept(token: str, handle: str) -> dict:
        accept_calls.append(handle)
        if handle == "old_sender_handle":
            raise FriendshipError('user not found: "old_sender_handle"')
        return {"success": True}

    async def fake_profile(token: str) -> dict:
        return {"user": {"username": "new_sender_handle", "displayName": "Sender New"}}

    monkeypatch.setattr(friends_module, "accept_friend_request", fake_accept)
    monkeypatch.setattr(oauth_module, "fetch_user_profile", fake_profile)

    callback = MagicMock()
    callback.data = "friend_accept:old_sender_handle"
    callback.from_user = recv_user
    callback.answer = AsyncMock()
    callback.message = make_tg_message(chat_id=202, chat_type="private", from_user=recv_user)
    # Mark callback.message as an actual types.Message check bypass: use isinstance-compatible spec?
    # Better: verify callback logic with real-like edit_text check or test _call_friendship_with_resync
    await handle_friend_callback(callback, bot, lang="en")

    assert accept_calls == ["old_sender_handle", "new_sender_handle"]
    callback.answer.assert_awaited_once_with("Request accepted!")

    async with get_db_session() as session:
        updated_sender = (
            await session.execute(select(UserCorrelation).where(UserCorrelation.telegram_id == 101))
        ).scalar_one()
        assert updated_sender.remilia_handle == "new_sender_handle"


def test_parse_beetle_metrics_filters_categories_and_counts():
    state = {
        "data": {
            "level": 12,
            "xp": 4500,
            "beetle_count": 42,
            "inventory": {"emerald_scarab": 3, "red_rose": 2, "rusty_can": 99},
            "hammers": [{"hammer": "iron_hammer", "craft_count": 5}],
            "cooldowns": {"catchBeetle": 120000},
        }
    }
    cards = {
        "data": {
            "emerald_scarab": {"category": 2, "beetle_name": "Emerald Scarab", "rarity": 3},
            "red_rose": {"category": 5, "beetle_name": "Red Rose", "rarity": 2},
            "rusty_can": {"category": 3, "beetle_name": "Rusty Can", "rarity": 1},
            "iron_hammer": {"category": 4, "beetle_name": "Iron Hammer", "rarity": 2},
        }
    }
    metrics = parse_beetle_metrics(state, cards)
    assert metrics["level"] == 12
    assert metrics["xp"] == 4500
    assert metrics["total_beetles"] == 42
    assert metrics["unique_beetles"] == 1
    assert metrics["unique_flowers"] == 1
    assert metrics["hammers"] == [{"slug": "iron_hammer", "name": "Iron Hammer", "craft_count": 5}]
    assert metrics["hunt_cd_ms"] == 120000


@pytest.mark.asyncio
async def test_beetleranking_preserves_cache_when_api_fails(db_session_factory, monkeypatch: pytest.MonkeyPatch):
    """If both beetle API endpoints fail, cached metrics must NOT be overwritten with zeros."""
    cached = {
        "level": 30,
        "xp": 50000,
        "total_beetles": 250,
        "unique_beetles": 8,
        "unique_flowers": 4,
    }
    async with get_db_session() as session:
        session.add(
            UserCorrelation(
                telegram_id=303,
                telegram_username="collector",
                remilia_handle="collector_r",
                remilia_display_name="Collector",
                access_token="tok",
                refresh_token="ref",
                token_expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
                extra_data={"beetle_metrics": cached},
            )
        )

    bot = make_tg_bot()
    monkeypatch.setattr(beetle_module, "fetch_beetle_state", AsyncMock(side_effect=RuntimeError("502")))
    monkeypatch.setattr(beetle_module, "fetch_beetle_cards", AsyncMock(side_effect=RuntimeError("502")))

    msg = make_tg_message(text="/beetleranking")
    await handle_beetleranking(msg, bot, lang="en")

    reply_text = msg.reply.call_args.args[0]
    assert "250" in reply_text
    assert "collector" in reply_text

    async with get_db_session() as session:
        u = (await session.execute(select(UserCorrelation).where(UserCorrelation.telegram_id == 303))).scalar_one()
        assert u.extra_data["beetle_metrics"]["total_beetles"] == 250


@pytest.mark.asyncio
async def test_oauth_server_endpoints_and_callback_flow(db_session_factory, monkeypatch: pytest.MonkeyPatch):
    bot = make_tg_bot(bot_username="remiyerobot")
    monkeypatch.setattr(server_module, "bot", bot)
    monkeypatch.setattr(server_module, "_cached_bot_username", None)
    monkeypatch.setattr(
        server_module,
        "exchange_code_for_tokens",
        AsyncMock(return_value={"access_token": "tok_ok", "refresh_token": "ref_ok", "expires_in": 300}),
    )
    monkeypatch.setattr(
        server_module,
        "fetch_user_profile",
        AsyncMock(return_value={"user": {"username": "miladyfan", "displayName": "Milady Fan"}}),
    )

    async with get_db_session() as session:
        session.add(
            OAuthSession(
                state="valid_state_123",
                telegram_id=888,
                code_verifier="verifier_abc",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            )
        )

    transport = httpx.ASGITransport(app=server_module.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Health check
        health = await client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        # Official login kit CSS is served locally
        css = await client.get("/static/login/remilianet-login.css")
        assert css.status_code == 200
        assert ".remilia-login" in css.text

        # Missing params -> 400 English branded error page
        bad = await client.get("/callback")
        assert bad.status_code == 400
        assert "AUTHENTICATION ERROR" in bad.text
        assert "Invalid callback parameters received." in bad.text

        # Valid callback -> 200 English branded success page + DB upsert
        ok = await client.get("/callback?code=auth_code&state=valid_state_123")
        assert ok.status_code == 200
        assert "SESSION LINKED" in ok.text
        assert "~miladyfan" in ok.text
        assert "Continue with RemiliaNET" in ok.text
        assert "Return to @remiyerobot on Telegram" in ok.text

    async with get_db_session() as session:
        corr = (await session.execute(select(UserCorrelation).where(UserCorrelation.telegram_id == 888))).scalar_one()
        assert corr.remilia_handle == "miladyfan"
        assert corr.refresh_token == "ref_ok"
