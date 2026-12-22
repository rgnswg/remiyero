from collections.abc import Awaitable, Callable
import html
import logging
from aiogram import Bot, F, Router, types
from aiogram.filters import Command, CommandObject
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.helpers import get_handle_display, resolve_target_handle, sync_telegram_user
from app.i18n import get_chat_language, t
from app.models import UserCorrelation
from app.oauth import (
    FriendshipError,
    InsufficientScopeError,
    TokenRevokedError,
    UserNotFoundError,
    accept_friend_request,
    get_valid_access_token,
    reject_friend_request,
    send_friend_request,
    sync_user_profile_handle,
)

logger = logging.getLogger("remibot.handlers.friends")

router = Router(name="friends")


async def _resolve_friend_target(
    message: types.Message,
    command: CommandObject,
    session: AsyncSession,
    lang: str,
) -> tuple[str, str] | None:
    """Resolves the target Remilia handle and display label from command args or replied message."""
    if command.args and command.args.strip():
        raw_arg = command.args.strip()
        target_handle, err = await resolve_target_handle(raw_arg, session, lang=lang)
        if err:
            await message.reply(
                f"{html.escape(err)}\n{t('friend.usage', lang)}",
                parse_mode="HTML",
            )
            return None
        target_display = await get_handle_display(target_handle, session)
        return target_handle, target_display

    if message.reply_to_message and message.reply_to_message.from_user:
        replied_user = message.reply_to_message.from_user
        if replied_user.is_bot:
            await message.reply(t("friend.error_bot", lang), parse_mode="HTML")
            return None

        replied_corr = await sync_telegram_user(replied_user, session)
        if replied_corr and replied_corr.remilia_handle:
            target_display = f"@{replied_user.username}" if replied_user.username else replied_user.first_name
            return replied_corr.remilia_handle, target_display

        await message.reply(
            t("friend.replied_unlinked", lang, name=html.escape(replied_user.first_name)),
            parse_mode="HTML",
        )
        return None

    await message.reply(t("friend.usage", lang), parse_mode="HTML")
    return None


async def _notify_recipient_dm(
    bot: Bot,
    session: AsyncSession,
    clean_from: str,
    caller_display: str,
    clean_target: str,
) -> None:
    """Sends an interactive DM with Accept/Reject buttons if the target user is linked on Telegram."""
    stmt = select(UserCorrelation).where(
        func.lower(UserCorrelation.remilia_handle) == clean_target.lower()
    )
    target_corr = (await session.execute(stmt)).scalar_one_or_none()
    if not target_corr or not target_corr.telegram_id:
        return

    target_lang = await get_chat_language(target_corr.telegram_id, session=session)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=t("friend.btn_accept", target_lang),
            callback_data=f"friend_accept:{clean_from}",
        ),
        InlineKeyboardButton(
            text=t("friend.btn_reject", target_lang),
            callback_data=f"friend_reject:{clean_from}",
        ),
    ]])

    try:
        await bot.send_message(
            chat_id=target_corr.telegram_id,
            text=t(
                "friend.dm_incoming",
                target_lang,
                sender_tg=html.escape(caller_display),
                sender_handle=html.escape(clean_from),
            ),
            parse_mode="HTML",
            reply_markup=keyboard,
        )
    except Exception as e:
        logger.warning(f"Could not send friend request DM to user {target_corr.telegram_id}: {e}")


async def _notify_sender_accepted_dm(
    bot: Bot,
    session: AsyncSession,
    sender_handle: str,
    recipient_handle: str,
) -> None:
    """Notifies the original sender via DM when their friend request is accepted."""
    stmt = select(UserCorrelation).where(
        func.lower(UserCorrelation.remilia_handle) == sender_handle.lower()
    )
    sender_corr = (await session.execute(stmt)).scalar_one_or_none()
    if not sender_corr or not sender_corr.telegram_id:
        return

    sender_lang = await get_chat_language(sender_corr.telegram_id, session=session)
    try:
        await bot.send_message(
            chat_id=sender_corr.telegram_id,
            text=t("friend.dm_sender_accepted", sender_lang, target_handle=html.escape(recipient_handle)),
            parse_mode="HTML",
        )
    except Exception as e:
        logger.warning(f"Could not notify sender {sender_corr.telegram_id} of accepted friend request: {e}")


async def _resync_stale_handle(session: AsyncSession, stale_handle: str) -> str | None:
    """Checks if a linked user changed their RemiliaNET username and updates SQLite."""
    stmt = select(UserCorrelation).where(
        func.lower(UserCorrelation.remilia_handle) == stale_handle.lower(),
        UserCorrelation.refresh_token.isnot(None),
    )
    corr = (await session.execute(stmt)).scalar_one_or_none()
    if not corr:
        return None

    try:
        token = await get_valid_access_token(corr, session)
        await sync_user_profile_handle(corr, token, session)
        if corr.remilia_handle:
            clean_new = corr.remilia_handle.strip().lstrip("@").lstrip("~")
            if clean_new.lower() != stale_handle.lower():
                await session.commit()
                return clean_new
    except Exception as e:
        logger.debug(f"Could not resync stale handle ~{stale_handle}: {e}")
    return None


async def _call_friendship_with_resync(
    action_fn: Callable[[str, str], Awaitable[dict]],
    access_token: str,
    target_handle: str,
    session: AsyncSession,
) -> str:
    """Calls a friendship API action and retries once if the target's Remilia handle changed."""
    try:
        await action_fn(access_token, target_handle)
        return target_handle
    except (FriendshipError, UserNotFoundError) as exc:
        is_not_found = isinstance(exc, UserNotFoundError) or "user not found" in str(exc).lower()
        if not is_not_found:
            raise
        updated_handle = await _resync_stale_handle(session, target_handle)
        if not updated_handle:
            raise
        await action_fn(access_token, updated_handle)
        return updated_handle


@router.message(Command("friend", "addfriend"))
async def handle_friend_command(message: types.Message, command: CommandObject, bot: Bot, lang: str) -> None:
    """Sends a RemiliaNET friend request to a target user via handle or replied message."""
    caller = message.from_user
    if not caller:
        return

    async with get_db_session() as session:
        caller_corr = await sync_telegram_user(caller, session)

        resolved = await _resolve_friend_target(message, command, session, lang)
        if not resolved:
            return
        target_handle, target_display = resolved

        if not caller_corr or not caller_corr.remilia_handle:
            await message.reply(t("friend.caller_unlinked", lang), parse_mode="HTML")
            return

        try:
            access_token = await get_valid_access_token(caller_corr, session)
        except TokenRevokedError:
            await message.reply(t("poke.session_expired", lang), parse_mode="HTML")
            return
        except Exception as e:
            logger.error(f"Error refreshing token: {e}", exc_info=True)
            await message.reply(t("poke.error_verify_session", lang), parse_mode="HTML")
            return

        clean_from = caller_corr.remilia_handle.strip().lstrip("@").lstrip("~")
        clean_target = target_handle.strip().lstrip("@").lstrip("~")

        if clean_from.lower() == clean_target.lower():
            await message.reply(t("friend.error_self", lang), parse_mode="HTML")
            return

        caller_display = f"@{caller.username}" if caller.username else caller.first_name

        try:
            clean_target = await _call_friendship_with_resync(
                send_friend_request, access_token, clean_target, session
            )
            if clean_target.lower() != target_handle.strip().lstrip("@").lstrip("~").lower():
                target_display = await get_handle_display(clean_target, session)
        except InsufficientScopeError:
            await message.reply(t("friend.insufficient_scope", lang), parse_mode="HTML")
            return
        except UserNotFoundError:
            await message.reply(
                t("friend.not_found", lang, target=html.escape(clean_target)),
                parse_mode="HTML",
            )
            return
        except FriendshipError as e:
            await message.reply(
                t("friend.error_api", lang, reason=html.escape(str(e))),
                parse_mode="HTML",
            )
            return
        except Exception as e:
            logger.error(f"Error sending friend request: {e}", exc_info=True)
            await message.reply(
                t("friend.error_generic", lang, target=html.escape(target_display)),
                parse_mode="HTML",
            )
            return

        await message.reply(
            t(
                "friend.request_sent",
                lang,
                caller=html.escape(caller_display),
                target=html.escape(target_display),
            ),
            parse_mode="HTML",
        )
        await _notify_recipient_dm(bot, session, clean_from, caller_display, clean_target)


@router.callback_query(F.data.startswith("friend_accept:") | F.data.startswith("friend_reject:"))
async def handle_friend_callback(callback: types.CallbackQuery, bot: Bot, lang: str) -> None:
    """Processes interactive Accept / Reject buttons from incoming friend request DMs."""
    if not callback.data or not callback.from_user:
        return

    action, sender_handle = callback.data.split(":", 1)
    is_accept = action == "friend_accept"

    async with get_db_session() as session:
        stmt = select(UserCorrelation).where(UserCorrelation.telegram_id == callback.from_user.id)
        recipient_corr = (await session.execute(stmt)).scalar_one_or_none()

        if not recipient_corr or not recipient_corr.remilia_handle or not recipient_corr.refresh_token:
            await callback.answer(t("friend.caller_unlinked", lang), show_alert=True)
            return

        try:
            access_token = await get_valid_access_token(recipient_corr, session)
        except TokenRevokedError:
            await callback.answer(t("poke.session_expired", lang), show_alert=True)
            return
        except Exception as e:
            logger.error(f"Error refreshing token in friend callback: {e}", exc_info=True)
            await callback.answer(t("poke.error_verify_session", lang), show_alert=True)
            return

        try:
            action_fn = accept_friend_request if is_accept else reject_friend_request
            sender_handle = await _call_friendship_with_resync(
                action_fn, access_token, sender_handle, session
            )
        except InsufficientScopeError:
            await callback.answer()
            if isinstance(callback.message, types.Message):
                await callback.message.reply(t("friend.insufficient_scope", lang), parse_mode="HTML")
            return
        except (FriendshipError, UserNotFoundError) as e:
            await callback.answer()
            if isinstance(callback.message, types.Message):
                await callback.message.edit_text(
                    t("friend.error_api", lang, reason=html.escape(str(e))),
                    parse_mode="HTML",
                    reply_markup=None,
                )
            return
        except Exception as e:
            logger.error(f"Error handling friend callback '{action}': {e}", exc_info=True)
            await callback.answer(
                t("friend.error_generic", lang, target=html.escape(sender_handle)),
                show_alert=True,
            )
            return

        if is_accept:
            await callback.answer(t("friend.accepted_toast", lang))
            if isinstance(callback.message, types.Message):
                await callback.message.edit_text(
                    t("friend.dm_accepted", lang, sender_handle=html.escape(sender_handle)),
                    parse_mode="HTML",
                    reply_markup=None,
                )
            await _notify_sender_accepted_dm(bot, session, sender_handle, recipient_corr.remilia_handle)
        else:
            await callback.answer(t("friend.rejected_toast", lang))
            if isinstance(callback.message, types.Message):
                await callback.message.edit_text(
                    t("friend.dm_rejected", lang, sender_handle=html.escape(sender_handle)),
                    parse_mode="HTML",
                    reply_markup=None,
                )
