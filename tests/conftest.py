from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.database as db_module
import app.handlers.echo as echo_module
import app.i18n as i18n_module
import app.oauth as oauth_module
from app.database import Base


@pytest_asyncio.fixture
async def db_session_factory(monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """Provides an isolated in-memory SQLite database per test and resets runtime caches."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr(db_module, "async_session_maker", factory)

    # Reset in-memory caches and locks between tests
    i18n_module._CHAT_LANG_CACHE.clear()
    echo_module._CHAT_ECHO_CACHE.clear()
    oauth_module._USER_TOKEN_LOCKS.clear()

    yield factory

    await engine.dispose()


def make_tg_user(
    user_id: int = 1001,
    username: str | None = "alice",
    first_name: str = "Alice",
    is_bot: bool = False,
    language_code: str | None = "es",
) -> MagicMock:
    user = MagicMock()
    user.id = user_id
    user.username = username
    user.first_name = first_name
    user.is_bot = is_bot
    user.language_code = language_code
    return user


def make_tg_message(
    text: str = "",
    chat_id: int = -100123456,
    chat_type: str = "supergroup",
    from_user: MagicMock | None = None,
    reply_to_message: MagicMock | None = None,
    message_id: int = 1,
    sender_chat: MagicMock | None = None,
) -> MagicMock:
    msg = MagicMock()
    msg.text = text
    msg.caption = None
    msg.message_id = message_id
    msg.chat = MagicMock()
    msg.chat.id = chat_id
    msg.chat.type = chat_type
    msg.from_user = from_user or make_tg_user()
    msg.reply_to_message = reply_to_message
    msg.sender_chat = sender_chat
    msg.reply = AsyncMock()
    msg.answer = AsyncMock()
    msg.edit_text = AsyncMock()
    return msg


def make_tg_bot(admin_ids: set[int] | None = None, bot_username: str = "remiyerobot") -> MagicMock:
    admins = admin_ids or set()
    bot = MagicMock()

    async def _get_chat_member(chat_id: int, user_id: int):
        member = MagicMock()
        member.status = "administrator" if user_id in admins else "member"
        return member

    bot.get_chat_member = AsyncMock(side_effect=_get_chat_member)
    bot.send_message = AsyncMock()

    bot_info = MagicMock()
    bot_info.username = bot_username
    bot.get_me = AsyncMock(return_value=bot_info)

    chat_info = MagicMock()
    chat_info.username = "linkeduser"
    chat_info.first_name = "Linked"
    bot.get_chat = AsyncMock(return_value=chat_info)
    return bot
