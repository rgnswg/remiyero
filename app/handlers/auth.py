from datetime import datetime, timedelta, timezone
import html
import logging
from aiogram import Bot, Router, types
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select

from app.database import get_db_session
from app.helpers import sync_telegram_user
from app.models import OAuthSession, UserCorrelation
from app.oauth import (
    build_authorization_url,
    generate_pkce_pair,
    generate_state,
)

logger = logging.getLogger("remibot.handlers.auth")

router = Router(name="auth")

HELP_MESSAGE = (
    "📖 <b>remibot</b> ⸝⸝ comandos (˶ᵔ ᵕ ᵔ˶)\n"
    "──────────────────────────\n"
    "<b>cuenta</b>\n"
    "• <code>/login</code> — conectar cuenta de RemiliaNET\n"
    "• <code>/status</code> — estado de sesión y vinculación\n"
    "• <code>/logout</code> — desvincular cuenta\n\n"
    "<b>pokes</b>\n"
    "• <code>/poke &lt;handle&gt;</code> — enviar poke (~remilia o @telegram)\n"
    "• <code>/pokestats [handle]</code> — estadísticas de pokes\n"
    "• <code>/pokeranking</code> — leaderboard de pokes\n\n"
    "<b>beetlegame</b>\n"
    "• <code>/beetle [handle]</code> — perfil, vitrina y flores\n"
    "• <code>/beetleranking</code> — leaderboard de coleccionistas\n\n"
    "• <code>/help</code> — ver esta guía"
)


async def start_oauth_flow_in_dm(message: types.Message, user: types.User) -> None:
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
        [InlineKeyboardButton(text="🪲 Iniciar sesión con RemiliaNET", url=auth_url)]
    ])

    await message.answer(
        "Para vincular tu cuenta de <b>RemiliaNET</b>, hacé clic en el botón de abajo (˶ᵔ ᵕ ᵔ˶)\n\n"
        "<i>(el enlace expira en 15 minutos)</i>",
        parse_mode="HTML",
        reply_markup=keyboard
    )


@router.message(Command("help", "ayuda"))
async def handle_help(message: types.Message) -> None:
    await message.reply(HELP_MESSAGE, parse_mode="HTML")


@router.message(CommandStart())
async def handle_start(message: types.Message, command: CommandObject) -> None:
    user = message.from_user
    if not user:
        return

    if command.args and command.args.strip() == "login":
        await start_oauth_flow_in_dm(message, user)
        return

    if message.chat.type == "private":
        first_name_esc = html.escape(user.first_name)
        await message.answer(
            f"hola {first_name_esc} (˶ᵔ ᵕ ᵔ˶)✧\n\n" + HELP_MESSAGE,
            parse_mode="HTML"
        )


@router.message(Command("login"))
async def handle_login(message: types.Message, bot: Bot) -> None:
    user = message.from_user
    if not user:
        return

    # If command is executed in a group or supergroup
    if message.chat.type in ("group", "supergroup"):
        bot_info = await bot.get_me()
        bot_username = bot_info.username

        deep_link = f"https://t.me/{bot_username}?start=login"

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔗 Conectar con RemiliaNET (DM)", url=deep_link)]
        ])

        await message.reply(
            "Para vincular tu cuenta de <b>RemiliaNET</b> de forma privada, hacé clic en el enlace ( ˙꒳​˙ ):",
            parse_mode="HTML",
            reply_markup=keyboard
        )
        return

    # If command is executed in private chat
    await start_oauth_flow_in_dm(message, user)


@router.message(Command("status"))
async def handle_status(message: types.Message) -> None:
    user = message.from_user
    if not user:
        return

    async with get_db_session() as session:
        correlation = await sync_telegram_user(user, session)

    if correlation and correlation.remilia_handle:
        created_str = correlation.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")
        has_session = "Sí (activa)" if correlation.refresh_token else "No (solo lectura)"
        handle_esc = html.escape(correlation.remilia_handle)
        name_esc = html.escape(correlation.remilia_display_name or "N/A")
        await message.reply(
            "🦋 <b>cuenta vinculada</b> ( ˘͈ ᵕ ˘͈ )\n"
            "──────────────────────────\n"
            f"• <b>remilia:</b> <code>~{handle_esc}</code> ({name_esc})\n"
            f"• <b>sesión:</b> {has_session}\n"
            f"• <b>fecha:</b> <code>{created_str}</code>",
            parse_mode="HTML"
        )
    else:
        await message.reply(
            "😿 todavía no vinculaste tu cuenta de <b>RemiliaNET</b> ( ˙꒳​˙ )\n"
            "escribí <code>/login</code> para iniciar.",
            parse_mode="HTML"
        )


@router.message(Command("logout"))
async def handle_logout(message: types.Message) -> None:
    user = message.from_user
    if not user:
        return

    async with get_db_session() as session:
        stmt = select(UserCorrelation).where(UserCorrelation.telegram_id == user.id)
        result = await session.execute(stmt)
        correlation = result.scalar_one_or_none()

        if not correlation or not correlation.remilia_handle:
            await message.reply("no tenés ninguna cuenta vinculada actualmente ( ˙꒳​˙ )")
            return

        correlation.remilia_handle = None
        correlation.remilia_display_name = None
        correlation.access_token = None
        correlation.refresh_token = None
        correlation.token_expires_at = None
        correlation.extra_data = {}

        session.add(correlation)

    await message.reply("👋 tu cuenta de <b>RemiliaNET</b> fue desvinculada exitosamente ( ˙꒳​˙ )", parse_mode="HTML")
