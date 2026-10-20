from datetime import datetime, timedelta, timezone
import html
import logging
from aiogram import Bot, Router, types
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select

from app.database import get_db_session
from app.helpers import sync_telegram_user
from app.i18n import t
from app.models import OAuthSession, UserCorrelation
from app.oauth import (
    build_authorization_url,
    generate_pkce_pair,
    generate_state,
)

logger = logging.getLogger("remibot.handlers.auth")

router = Router(name="auth")


async def start_oauth_flow_in_dm(message: types.Message, user: types.User, lang: str = "es") -> None:
    """Starts OAuth flow by generating PKCE pair and sending the authorization button to user in DM."""
    verifier, challenge = generate_pkce_pair()
    state = generate_state()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)

    async with get_db_session() as session:
        oauth_session = OAuthSession(
            state=state,
            telegram_id=user.id,
            code_verifier=verifier,
            expires_at=expires_at
        )
        session.add(oauth_session)
        await sync_telegram_user(user, session)

    auth_url = build_authorization_url(state, challenge)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t("auth.login_button_dm", lang), url=auth_url)]
    ])

    await message.answer(
        t("auth.login_dm_prompt", lang),
        parse_mode="HTML",
        reply_markup=keyboard
    )


@router.message(Command("help", "ayuda"))
async def handle_help(message: types.Message, lang: str) -> None:
    await message.reply(t("auth.help", lang), parse_mode="HTML")


@router.message(CommandStart())
async def handle_start(message: types.Message, command: CommandObject, lang: str) -> None:
    user = message.from_user
    if not user:
        return

    if command.args and command.args.strip() == "login":
        await start_oauth_flow_in_dm(message, user, lang=lang)
        return

    if message.chat.type == "private":
        await message.answer(t("auth.help", lang), parse_mode="HTML")


@router.message(Command("login"))
async def handle_login(message: types.Message, bot: Bot, lang: str) -> None:
    user = message.from_user
    if not user:
        return

    # If command is executed in a group or supergroup
    if message.chat.type in ("group", "supergroup"):
        bot_info = await bot.get_me()
        bot_username = bot_info.username

        deep_link = f"https://t.me/{bot_username}?start=login"

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t("auth.login_button_group", lang), url=deep_link)]
        ])

        await message.reply(
            t("auth.login_group_prompt", lang),
            parse_mode="HTML",
            reply_markup=keyboard
        )
        return

    # If command is executed in private chat
    await start_oauth_flow_in_dm(message, user, lang=lang)


@router.message(Command("status"))
async def handle_status(message: types.Message, lang: str) -> None:
    user = message.from_user
    if not user:
        return

    async with get_db_session() as session:
        correlation = await sync_telegram_user(user, session)

    if correlation and correlation.remilia_handle:
        created_str = correlation.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")
        has_session = (
            t("auth.status_session_active", lang)
            if correlation.refresh_token
            else t("auth.status_session_readonly", lang)
        )
        handle_esc = html.escape(correlation.remilia_handle)
        name_esc = html.escape(correlation.remilia_display_name or "N/A")
        await message.reply(
            t(
                "auth.status_linked",
                lang,
                handle=handle_esc,
                name=name_esc,
                session=has_session,
                created_at=created_str,
            ),
            parse_mode="HTML",
        )
    else:
        await message.reply(t("auth.status_unlinked", lang), parse_mode="HTML")


@router.message(Command("logout"))
async def handle_logout(message: types.Message, lang: str) -> None:
    user = message.from_user
    if not user:
        return

    async with get_db_session() as session:
        stmt = select(UserCorrelation).where(UserCorrelation.telegram_id == user.id)
        result = await session.execute(stmt)
        correlation = result.scalar_one_or_none()

        if not correlation or not correlation.remilia_handle:
            await message.reply(t("auth.logout_no_session", lang), parse_mode="HTML")
            return

        correlation.remilia_handle = None
        correlation.remilia_display_name = None
        correlation.access_token = None
        correlation.refresh_token = None
        correlation.token_expires_at = None
        correlation.extra_data = {}

        session.add(correlation)

    await message.reply(t("auth.logout_success", lang))
