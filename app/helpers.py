import asyncio
import logging
from aiogram import Bot, types
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.i18n import t
from app.models import UserCorrelation

logger = logging.getLogger("remibot.helpers")


async def sync_telegram_user(user: types.User, session: AsyncSession) -> UserCorrelation:
    """Keeps the Telegram username and first name of the user synced in SQLite."""
    stmt = select(UserCorrelation).where(UserCorrelation.telegram_id == user.id)
    res = await session.execute(stmt)
    corr = res.scalar_one_or_none()
    tg_user = user.username.lower() if user.username else None
    if not corr:
        corr = UserCorrelation(
            telegram_id=user.id,
            telegram_username=tg_user,
            telegram_first_name=user.first_name
        )
        session.add(corr)
    else:
        if tg_user:
            corr.telegram_username = tg_user
        if user.first_name:
            corr.telegram_first_name = user.first_name
        session.add(corr)
    return corr


async def resolve_target_handle(raw_arg: str, session: AsyncSession, lang: str = "es") -> tuple[str, str | None]:
    """
    Attempts to resolve whether the provided argument corresponds to a telegram_username
    registered in the bot. If found, returns their linked remilia_handle.
    Otherwise, assumes it is directly a RemiliaNET handle.
    Returns (target_handle, error_message).
    """
    clean_arg = raw_arg.strip().lstrip("@").lstrip("~")

    # 1. Check if it matches the Telegram username of a registered user
    stmt = select(UserCorrelation).where(
        func.lower(UserCorrelation.telegram_username) == clean_arg.lower()
    )
    res = await session.execute(stmt)
    corr = res.scalar_one_or_none()

    if corr:
        if corr.remilia_handle:
            return corr.remilia_handle, None
        else:
            return clean_arg, t("helpers.not_linked", lang, username=clean_arg)

    # 2. If explicitly prefixed with '@', it's a Telegram user who hasn't linked their account yet
    if raw_arg.strip().startswith("@"):
        return clean_arg, t("helpers.not_linked", lang, username=clean_arg)

    # 3. If not a known Telegram username in DB, assume it is directly a RemiliaNET handle
    return clean_arg, None


async def get_handle_display(remilia_handle: str, session: AsyncSession) -> str:
    """
    Returns '@telegram_username' if the remilia_handle belongs to a linked Telegram user with username.
    If not linked to Telegram (or without a Telegram username), returns '~remilia_handle'.
    """
    clean = remilia_handle.strip().lstrip("@").lstrip("~")
    stmt = select(UserCorrelation).where(
        func.lower(UserCorrelation.remilia_handle) == clean.lower()
    )
    res = await session.execute(stmt)
    corr = res.scalar_one_or_none()
    if corr and corr.telegram_username:
        return f"@{corr.telegram_username}"
    return f"~{clean}"


async def get_group_linked_users(bot: Bot, chat_id: int, session: AsyncSession) -> list[UserCorrelation]:
    """
    Retrieves all users with linked RemiliaNET accounts who are currently
    participants of the specified Telegram group/supergroup.
    """
    stmt = (
        select(UserCorrelation)
        .where(UserCorrelation.remilia_handle.isnot(None))
        .order_by(UserCorrelation.id)
    )
    res = await session.execute(stmt)
    all_linked = res.scalars().all()

    if not all_linked:
        return []

    async def check_member(u: UserCorrelation) -> UserCorrelation | None:
        try:
            member = await bot.get_chat_member(chat_id=chat_id, user_id=u.telegram_id)
            if member.status in ("creator", "administrator", "member", "restricted"):
                return u
        except Exception:
            return None
        return None

    results = await asyncio.gather(*[check_member(u) for u in all_linked])
    return [u for u in results if u is not None]
