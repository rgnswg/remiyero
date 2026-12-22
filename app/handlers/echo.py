import fnmatch
import html
import logging
from aiogram import Bot, Router, types
from aiogram.filters import Command, CommandObject
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.helpers import sync_telegram_user
from app.i18n import t
from app.models import EchoPhrase
from app.oauth import get_valid_access_token, post_global_chat_message

logger = logging.getLogger("remibot.handlers.echo")

router = Router(name="echo")

# Fast in-memory cache: chat_id -> list of active phrases
_CHAT_ECHO_CACHE: dict[int, list[str]] = {}


def matches_echo_phrase(message_text: str, phrase_pattern: str) -> bool:
    """
    Checks if a message matches a phrase or pattern for silent echo.
    - If it does not have '*', the message must match exactly (case-insensitive, trimmed).
    - If it contains '*', it is evaluated as a wildcard pattern (e.g. 'Buen * para tod#s *').
    """
    text = message_text.strip().lower()
    pattern = phrase_pattern.strip().lower()
    if not pattern:
        return False
    if "*" in pattern:
        return fnmatch.fnmatchcase(text, pattern)
    return text == pattern


async def _is_chat_admin(message: types.Message, bot: Bot) -> bool:
    """Checks whether the caller is an administrator in a group/supergroup (or always True in DMs)."""
    if message.chat.type not in ("group", "supergroup"):
        return True
    # Anonymous group admin sends messages on behalf of the group chat itself
    if message.sender_chat and message.sender_chat.id == message.chat.id:
        return True
    if not message.from_user:
        return False
    try:
        member = await bot.get_chat_member(message.chat.id, message.from_user.id)
        return member.status in ("creator", "administrator")
    except Exception as e:
        logger.warning(f"Error checking admin status in chat {message.chat.id} for user {message.from_user.id}: {e}")
        return False


async def get_chat_echo_phrases(chat_id: int, session: AsyncSession) -> list[str]:
    """
    Retrieves echo phrases configured for a specific chat:
    1. Checks in-memory cache.
    2. Queries EchoPhrase table in database.
    """
    if chat_id in _CHAT_ECHO_CACHE:
        return list(_CHAT_ECHO_CACHE[chat_id])

    stmt = select(EchoPhrase.phrase).where(EchoPhrase.chat_id == chat_id)
    res = await session.execute(stmt)
    rows = [r for r in res.scalars().all() if r]
    _CHAT_ECHO_CACHE[chat_id] = rows
    return list(rows)


async def add_chat_echo_phrase(chat_id: int, phrase: str, session: AsyncSession) -> bool:
    """Adds a new echo phrase for the specified chat if not already present."""
    clean = phrase.strip()
    if not clean:
        return False

    stmt = select(EchoPhrase).where(
        EchoPhrase.chat_id == chat_id,
        func.lower(EchoPhrase.phrase) == clean.lower()
    )
    res = await session.execute(stmt)
    existing = res.scalar_one_or_none()

    if existing:
        return False

    new_item = EchoPhrase(chat_id=chat_id, phrase=clean)
    session.add(new_item)
    await session.commit()

    # Refresh cache
    stmt_all = select(EchoPhrase.phrase).where(EchoPhrase.chat_id == chat_id)
    res_all = await session.execute(stmt_all)
    _CHAT_ECHO_CACHE[chat_id] = [r for r in res_all.scalars().all() if r]
    return True


async def remove_chat_echo_phrase(chat_id: int, phrase: str, session: AsyncSession) -> bool:
    """Removes an echo phrase from the specified chat."""
    clean = phrase.strip()
    if not clean:
        return False

    stmt = select(EchoPhrase).where(
        EchoPhrase.chat_id == chat_id,
        func.lower(EchoPhrase.phrase) == clean.lower()
    )
    res = await session.execute(stmt)
    existing = res.scalar_one_or_none()

    if not existing:
        return False

    await session.delete(existing)
    await session.commit()

    # Refresh cache
    stmt_all = select(EchoPhrase.phrase).where(EchoPhrase.chat_id == chat_id)
    res_all = await session.execute(stmt_all)
    _CHAT_ECHO_CACHE[chat_id] = [r for r in res_all.scalars().all() if r]
    return True


async def clear_chat_echo_phrases(chat_id: int, session: AsyncSession) -> None:
    """Clears all echo phrases for a chat."""
    stmt = select(EchoPhrase).where(EchoPhrase.chat_id == chat_id)
    res = await session.execute(stmt)
    for row in res.scalars().all():
        await session.delete(row)
    await session.commit()
    _CHAT_ECHO_CACHE[chat_id] = []


async def _send_echo_list(message: types.Message, lang: str) -> None:
    """Helper to render and reply with the current chat's echo list."""
    async with get_db_session() as session:
        phrases = await get_chat_echo_phrases(message.chat.id, session)

    if not phrases:
        await message.reply(t("echo.empty", lang), parse_mode="HTML")
        return

    lines = [
        t("echo.list_title", lang),
        "──────────────────────────",
    ]
    for p in phrases:
        lines.append(f"• <code>{html.escape(p)}</code>")

    await message.reply("\n".join(lines), parse_mode="HTML")


@router.message(Command("echolist", "echos"))
async def handle_echolist_command(message: types.Message, lang: str) -> None:
    """Lists all active echo phrases configured in the current chat."""
    await _send_echo_list(message, lang)


@router.message(Command("echoremove", "echorm", "echodel"))
async def handle_echoremove_command(message: types.Message, command: CommandObject, bot: Bot, lang: str) -> None:
    """Removes an echo phrase from the chat (via argument or by replying to a message)."""
    if not await _is_chat_admin(message, bot):
        await message.reply(t("echo.admin_only", lang), parse_mode="HTML")
        return

    raw_args = command.args.strip() if command.args else ""
    if raw_args:
        target_phrase = raw_args.strip('"').strip("'").strip()
    elif message.reply_to_message:
        replied_text = message.reply_to_message.text or message.reply_to_message.caption or ""
        target_phrase = replied_text.strip()
    else:
        target_phrase = ""

    if not target_phrase:
        await message.reply(t("echo.remove_usage", lang), parse_mode="HTML")
        return

    async with get_db_session() as session:
        removed = await remove_chat_echo_phrase(message.chat.id, target_phrase, session)

    if removed:
        await message.reply(
            t("echo.removed", lang, phrase=html.escape(target_phrase)),
            parse_mode="HTML"
        )
    else:
        await message.reply(t("echo.not_found", lang), parse_mode="HTML")


@router.message(Command("echoclear"))
async def handle_echoclear_command(message: types.Message, bot: Bot, lang: str) -> None:
    """Clears all echo phrases configured in the current chat."""
    if not await _is_chat_admin(message, bot):
        await message.reply(t("echo.admin_only", lang), parse_mode="HTML")
        return

    async with get_db_session() as session:
        await clear_chat_echo_phrases(message.chat.id, session)
    await message.reply(t("echo.cleared", lang), parse_mode="HTML")


@router.message(Command("echo"))
async def handle_echo_command(message: types.Message, command: CommandObject, bot: Bot, lang: str) -> None:
    """
    Configures an echo phrase for the chat (restricted to admins):
    - Replying `/echo` to a message adds that message's text as an echo phrase.
    - `/echo "phrase"` or `/echo phrase` adds the specified phrase directly.
    - Also supports `/echo list` (public), `/echo rm "phrase"` (admin), and `/echo clear` (admin).
    """
    raw_args = command.args.strip() if command.args else ""

    # Subcommand compatibility: /echo list (allowed for everyone, same as /echolist)
    if raw_args.lower() == "list":
        await _send_echo_list(message, lang)
        return

    # Strict admin check for adding, removing, or clearing echo phrases
    if not await _is_chat_admin(message, bot):
        await message.reply(t("echo.admin_only", lang), parse_mode="HTML")
        return

    # Subcommand compatibility: /echo clear
    if raw_args.lower() == "clear":
        async with get_db_session() as session:
            await clear_chat_echo_phrases(message.chat.id, session)
        await message.reply(t("echo.cleared", lang), parse_mode="HTML")
        return

    # Subcommand compatibility: /echo rm "phrase" | /echo del "phrase" | /echo remove "phrase"
    lower_args = raw_args.lower()
    for prefix in ("rm ", "del ", "remove "):
        if lower_args.startswith(prefix):
            target_phrase = raw_args[len(prefix):].strip().strip('"').strip("'").strip()
            if not target_phrase:
                await message.reply(t("echo.remove_usage", lang), parse_mode="HTML")
                return

            async with get_db_session() as session:
                removed = await remove_chat_echo_phrase(message.chat.id, target_phrase, session)

            if removed:
                await message.reply(
                    t("echo.removed", lang, phrase=html.escape(target_phrase)),
                    parse_mode="HTML"
                )
            else:
                await message.reply(t("echo.not_found", lang), parse_mode="HTML")
            return

    # Determine phrase to add: either from command arguments or from replied message
    if raw_args:
        if lower_args.startswith("add "):
            phrase_to_add = raw_args[4:].strip().strip('"').strip("'").strip()
        else:
            phrase_to_add = raw_args.strip('"').strip("'").strip()
    elif message.reply_to_message:
        replied_text = message.reply_to_message.text or message.reply_to_message.caption or ""
        phrase_to_add = replied_text.strip()
    else:
        phrase_to_add = ""

    if not phrase_to_add:
        await message.reply(t("echo.usage", lang), parse_mode="HTML")
        return

    async with get_db_session() as session:
        added = await add_chat_echo_phrase(message.chat.id, phrase_to_add, session)

    if added:
        await message.reply(
            t("echo.added", lang, phrase=html.escape(phrase_to_add)),
            parse_mode="HTML"
        )
    else:
        await message.reply(t("echo.already_exists", lang), parse_mode="HTML")


@router.message()
async def handle_silent_echo(message: types.Message) -> None:
    """
    Silent detector: if a message matches any phrase configured for this chat
    and was sent by a linked user, it replicates it 100% invisibly to RemiliaNET Global Chat.
    """
    if not message.text or message.text.startswith("/"):
        return

    caller = message.from_user
    if not caller or caller.is_bot:
        return

    msg_text = message.text.strip()

    # Fast-path: check in-memory cache before opening any DB session
    cached_phrases = _CHAT_ECHO_CACHE.get(message.chat.id)
    if cached_phrases is not None:
        if not cached_phrases:
            return
        if not any(matches_echo_phrase(msg_text, p) for p in cached_phrases if p.strip()):
            return

    try:
        async with get_db_session() as session:
            # 1. Fetch chat-specific phrases (populates cache on first message in chat)
            phrases = await get_chat_echo_phrases(message.chat.id, session)
            if not phrases:
                return

            # 2. Check if message matches any configured phrase
            matched = any(matches_echo_phrase(msg_text, p) for p in phrases if p.strip())
            if not matched:
                return

            # 3. Check caller session
            caller_corr = await sync_telegram_user(caller, session)
            if not caller_corr or not caller_corr.remilia_handle or not caller_corr.refresh_token:
                return

            access_token = await get_valid_access_token(caller_corr, session)
            await post_global_chat_message(access_token, msg_text)
            logger.info(
                f"✨ [SILENT ECHO] Chat {message.chat.id} | @{caller_corr.remilia_handle}: '{msg_text[:40]}'"
            )
    except Exception as e:
        # 100% silent failure to avoid giving away presence on Telegram
        logger.warning(f"Error in silent echo to RemiliaNET: {e}")
