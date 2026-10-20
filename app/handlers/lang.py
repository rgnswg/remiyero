import logging
from aiogram import Bot, Router, types
from aiogram.filters import Command, CommandObject

from app.database import get_db_session
from app.i18n import SUPPORTED_LOCALES, normalize_locale, set_chat_language, t

logger = logging.getLogger("remibot.handlers.lang")

router = Router(name="lang")


@router.message(Command("lang", "language", "idioma"))
async def handle_lang(message: types.Message, command: CommandObject, bot: Bot, lang: str) -> None:
    caller = message.from_user
    if not caller:
        return

    available_str = " | ".join(SUPPORTED_LOCALES.keys())

    # Case 1: No arguments passed -> Show current language and usage
    if not command.args or not command.args.strip():
        current_name = SUPPORTED_LOCALES.get(lang, lang)
        await message.reply(
            t("lang.current", lang, current_lang=lang, current_name=current_name, available=available_str),
            parse_mode="HTML"
        )
        return

    target_lang = command.args.strip().lower()

    # Case 2: Validate requested language
    if target_lang not in SUPPORTED_LOCALES:
        await message.reply(
            t("lang.invalid", lang, available=", ".join(SUPPORTED_LOCALES.keys())),
            parse_mode="HTML"
        )
        return

    # Case 3: Admin check in groups/supergroups
    if message.chat.type in ("group", "supergroup"):
        is_anon_admin = bool(message.sender_chat and message.sender_chat.id == message.chat.id)
        if not is_anon_admin:
            member = await bot.get_chat_member(message.chat.id, caller.id)
            if member.status not in ("creator", "administrator"):
                await message.reply(
                    t("lang.admin_only", lang),
                    parse_mode="HTML"
                )
                return

    # Case 4: Persist new language
    async with get_db_session() as session:
        await set_chat_language(message.chat.id, target_lang, session)

    target_name = SUPPORTED_LOCALES[target_lang]
    await message.reply(
        t("lang.changed", target_lang, name=target_name),
        parse_mode="HTML"
    )
