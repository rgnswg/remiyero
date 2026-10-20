import logging
from typing import Any, Callable
from aiogram import BaseMiddleware, types
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.i18n.locales import DEFAULT_LOCALE, LOCALES, SUPPORTED_LOCALES
from app.models import ChatSettings

logger = logging.getLogger("remibot.i18n")

# In-memory fast cache to avoid DB lookups on every single message: chat_id -> lang_code
_CHAT_LANG_CACHE: dict[int, str] = {}


def normalize_locale(lang: str | None) -> str:
    """Normalizes language code (e.g. 'en_US' -> 'en', 'es-AR' -> 'es')."""
    if not lang:
        return DEFAULT_LOCALE
    clean = lang.strip().lower().replace("_", "-").split("-")[0]
    if clean in SUPPORTED_LOCALES:
        return clean
    return DEFAULT_LOCALE


def t(key: str, lang: str | None = None, **kwargs: Any) -> str:
    """
    Translates a key into the requested language with fallback to DEFAULT_LOCALE.
    Supports variable interpolation via format strings.
    """
    locale_code = normalize_locale(lang)
    catalog = LOCALES.get(locale_code, {})
    template = catalog.get(key)

    # Fallback to default locale if missing in current locale
    if template is None:
        fallback_catalog = LOCALES.get(DEFAULT_LOCALE, {})
        template = fallback_catalog.get(key, key)

    if not kwargs:
        return template

    try:
        return template.format(**kwargs)
    except Exception as e:
        logger.warning(f"Error formatting i18n key '{key}' for locale '{locale_code}': {e}")
        return template


async def get_chat_language(
    chat_id: int | None,
    user: types.User | None = None,
    session: AsyncSession | None = None
) -> str:
    """
    Resolves the active language for a chat or user:
    1. Checks in-memory cache.
    2. Queries ChatSettings from database.
    3. Falls back to user's Telegram client language if available (in DMs).
    4. Defaults to DEFAULT_LOCALE ('es').
    """
    if chat_id is not None and chat_id in _CHAT_LANG_CACHE:
        return _CHAT_LANG_CACHE[chat_id]

    if chat_id is not None:
        if session:
            stmt = select(ChatSettings).where(ChatSettings.chat_id == chat_id)
            res = await session.execute(stmt)
            chat_setting = res.scalar_one_or_none()
            if chat_setting and chat_setting.language in SUPPORTED_LOCALES:
                _CHAT_LANG_CACHE[chat_id] = chat_setting.language
                return chat_setting.language
        else:
            try:
                async with get_db_session() as db_session:
                    stmt = select(ChatSettings).where(ChatSettings.chat_id == chat_id)
                    res = await db_session.execute(stmt)
                    chat_setting = res.scalar_one_or_none()
                    if chat_setting and chat_setting.language in SUPPORTED_LOCALES:
                        _CHAT_LANG_CACHE[chat_id] = chat_setting.language
                        return chat_setting.language
            except Exception as e:
                logger.warning(f"Error querying ChatSettings for chat {chat_id}: {e}")

    # For private chats without explicit setting, check user's Telegram language
    if user and user.language_code:
        user_lang = normalize_locale(user.language_code)
        if user_lang in SUPPORTED_LOCALES:
            if chat_id is not None:
                _CHAT_LANG_CACHE[chat_id] = user_lang
            return user_lang

    if chat_id is not None:
        _CHAT_LANG_CACHE[chat_id] = DEFAULT_LOCALE
    return DEFAULT_LOCALE


async def set_chat_language(chat_id: int, lang: str, session: AsyncSession) -> None:
    """Persists a new language preference for a chat/group and updates cache."""
    normalized = normalize_locale(lang)
    stmt = select(ChatSettings).where(ChatSettings.chat_id == chat_id)
    res = await session.execute(stmt)
    chat_setting = res.scalar_one_or_none()

    if chat_setting:
        chat_setting.language = normalized
    else:
        chat_setting = ChatSettings(chat_id=chat_id, language=normalized)
        session.add(chat_setting)

    _CHAT_LANG_CACHE[chat_id] = normalized


class I18nMiddleware(BaseMiddleware):
    """
    Aiogram middleware that automatically detects and injects 'lang' and 't'
    into handler data for every incoming event.
    """
    async def __call__(
        self,
        handler: Callable[[types.TelegramObject, dict[str, Any]], Any],
        event: types.TelegramObject,
        data: dict[str, Any]
    ) -> Any:
        chat_id = None
        user = None

        if isinstance(event, types.Message):
            chat_id = event.chat.id
            user = event.from_user
        elif isinstance(event, types.CallbackQuery):
            chat_id = event.message.chat.id if event.message else None
            user = event.from_user

        lang = await get_chat_language(chat_id, user)
        data["lang"] = lang
        data["t"] = lambda key, **kwargs: t(key, lang=lang, **kwargs)

        return await handler(event, data)


__all__ = [
    "DEFAULT_LOCALE",
    "SUPPORTED_LOCALES",
    "LOCALES",
    "normalize_locale",
    "t",
    "get_chat_language",
    "set_chat_language",
    "I18nMiddleware",
]
