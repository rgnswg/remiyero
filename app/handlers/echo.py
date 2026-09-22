import fnmatch
import logging
from aiogram import Router, types

from app.database import get_db_session
from app.helpers import sync_telegram_user
from app.oauth import get_valid_access_token, post_global_chat_message

logger = logging.getLogger("remibot.handlers.echo")

router = Router(name="echo")

# =====================================================================
# 🪲 PHRASES FOR SILENT ECHO TO REMILIANET
# Add phrases, copypastas, or keywords here that the bot should
# forward to RemiliaNET Global Chat using the user's account.
# The bot behaves 100% silently (no reply or reaction in Telegram).
# =====================================================================
SILENT_ECHO_PHRASES: list[str] = [
    "gm",
    "milady",
    "emilio",
    "❤️amo a fabian de moron, lo amo de verdad❤️❤️",
    "Buen * para tod#s *",  # Wildcard '*' to capture any day of the week
]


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


@router.message()
async def handle_silent_echo(message: types.Message) -> None:
    """
    Silent detector: if a message matches any phrase configured in
    SILENT_ECHO_PHRASES and was sent by a linked user, it replicates
    it 100% invisibly to RemiliaNET Global Chat.
    """
    if not message.text or message.text.startswith("/"):
        return

    caller = message.from_user
    if not caller or caller.is_bot:
        return

    msg_text = message.text.strip()

    # Check if it matches any configured phrase (supports wildcard '*')
    matched = any(matches_echo_phrase(msg_text, phrase) for phrase in SILENT_ECHO_PHRASES if phrase.strip())
    if not matched:
        return

    # If matched, attempt to silently forward to RemiliaNET
    try:
        async with get_db_session() as session:
            # Sync user info
            caller_corr = await sync_telegram_user(caller, session)

            if not caller_corr or not caller_corr.remilia_handle or not caller_corr.refresh_token:
                return

            access_token = await get_valid_access_token(caller_corr, session)
            await post_global_chat_message(access_token, msg_text)
            logger.info(f"✨ [SILENT ECHO] Message from @{caller_corr.remilia_handle} echoed to RemiliaNET: '{msg_text[:40]}'")
    except Exception as e:
        # 100% silent failure to avoid giving away presence on Telegram
        logger.warning(f"Error in silent echo to RemiliaNET: {e}")
