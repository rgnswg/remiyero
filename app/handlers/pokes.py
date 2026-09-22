import html
import logging
from aiogram import Bot, Router, types
from aiogram.filters import Command, CommandObject
from sqlalchemy import desc, func, select

from app.database import get_db_session
from app.helpers import (
    get_group_linked_users,
    get_handle_display,
    resolve_target_handle,
    sync_telegram_user,
)
from app.models import PokeRecord, UserCorrelation
from app.oauth import (
    get_valid_access_token,
    poke_user,
    InsufficientScopeError,
    PokeCooldownError,
    TokenRevokedError,
    UserNotFoundError,
)

logger = logging.getLogger("remibot.handlers.pokes")

router = Router(name="pokes")


@router.message(Command("poke"))
async def handle_poke(message: types.Message, command: CommandObject) -> None:
    caller = message.from_user
    if not caller:
        return

    target_handle = None
    target_display = None

    async with get_db_session() as session:
        # 1. Sync caller's Telegram data
        caller_corr = await sync_telegram_user(caller, session)

        # 2. Determine poke target
        # Option A: Explicit argument (/poke handle, /poke @handle, or /poke ~handle)
        if command.args and command.args.strip():
            raw_arg = command.args.strip()
            target_handle, err = await resolve_target_handle(raw_arg, session)
            if err:
                await message.reply(
                    f"☝️ {html.escape(err)}\n"
                    "si querés pokearlo usando directamente su handle de RemiliaNET, escribí <code>/poke ~&lt;remilia_handle&gt;</code> ( ˙꒳​˙ )",
                    parse_mode="HTML"
                )
                return
            target_display = await get_handle_display(target_handle, session)

        # Option B: Reply to another group member's message
        elif message.reply_to_message and message.reply_to_message.from_user:
            replied_user = message.reply_to_message.from_user
            if replied_user.is_bot:
                await message.reply("☝️ no podés pokear a un bot ( ˙꒳​˙ )")
                return

            replied_corr = await sync_telegram_user(replied_user, session)
            if replied_corr and replied_corr.remilia_handle:
                target_handle = replied_corr.remilia_handle
                target_display = f"@{replied_user.username}" if replied_user.username else replied_user.first_name
            else:
                await message.reply(
                    f"☝️ el usuario {html.escape(replied_user.first_name)} no tiene su cuenta vinculada todavía ( ˙꒳​˙ )\n"
                    "podés pokearlo con: <code>/poke ~&lt;handle&gt;</code>",
                    parse_mode="HTML"
                )
                return
        else:
            await message.reply(
                "👉 <b>cómo pokear</b> ( ˙꒳​˙ )\n"
                "──────────────────────────\n"
                "• <code>/poke &lt;handle&gt;</code> (usá <code>@usuario</code> de Telegram o <code>~handle</code> de RemiliaNET)\n"
                "• o respondé con <code>/poke</code> al mensaje de un participante del grupo.",
                parse_mode="HTML"
            )
            return

        # 3. Verify command caller has an active session
        if not caller_corr or not caller_corr.remilia_handle:
            await message.reply(
                "☝️ para pokear a otros usuarios tenés que vincular tu cuenta primero ( ˙꒳​˙ )\n"
                "escribí <code>/login</code> para conectar tu cuenta de RemiliaNET.",
                parse_mode="HTML"
            )
            return

        # 4. Get valid access token (auto-refreshes if expired)
        try:
            access_token = await get_valid_access_token(caller_corr, session)
        except TokenRevokedError:
            await message.reply(
                "⚠️ Tu sesión con RemiliaNET expiró o fue revocada. Por favor volvé a iniciar sesión con <code>/login</code>.",
                parse_mode="HTML"
            )
            return
        except Exception as e:
            logger.error(f"Error renovando token: {e}", exc_info=True)
            await message.reply("❌ Ocurrió un error al verificar tu sesión con RemiliaNET.")
            return

        # 5. Send poke
        clean_from = caller_corr.remilia_handle.strip().lstrip("@").lstrip("~")
        clean_target = target_handle.strip().lstrip("@").lstrip("~")
        caller_display = f"@{caller.username}" if caller.username else caller.first_name

        try:
            await poke_user(access_token, clean_target)

            # Record poke in database
            poke_record = PokeRecord(
                from_telegram_id=caller.id,
                from_handle=clean_from,
                target_handle=clean_target
            )
            session.add(poke_record)
            await session.commit()

            # Query how many times this user has poked target
            stmt_pair = select(func.count()).select_from(PokeRecord).where(
                func.lower(PokeRecord.from_handle) == clean_from.lower(),
                func.lower(PokeRecord.target_handle) == clean_target.lower()
            )
            pair_count = (await session.execute(stmt_pair)).scalar() or 1

            caller_disp_esc = html.escape(caller_display)
            target_disp_esc = html.escape(target_display)

            if pair_count == 1:
                poke_count_str = "<i>primer poke entre ambos (˶ᵔ ᵕ ᵔ˶)</i>"
            else:
                poke_count_str = f"<i>poke #{pair_count} entre ambos (๑•̀ㅂ•́)و</i>"

            await message.reply(
                f"👉 <b>{caller_disp_esc}</b> pokeó a <b>{target_disp_esc}</b>\n{poke_count_str}",
                parse_mode="HTML"
            )
            print(f"[POKE] {caller_display} pokeó a {target_display} (Total par: {pair_count})")
        except PokeCooldownError as e:
            target_disp_esc = html.escape(target_display)
            await message.reply(
                f"⏳ <b>cooldown:</b> ya pokeaste a <b>{target_disp_esc}</b> hace poco ( ｡ •̀ ᴖ •́ ｡)\n"
                f"<i>{html.escape(str(e))}</i>",
                parse_mode="HTML"
            )
        except UserNotFoundError:
            await message.reply(
                f"❌ el usuario <b>~{html.escape(clean_target)}</b> no existe en RemiliaNET (｡•́︿•̀｡)",
                parse_mode="HTML"
            )
        except InsufficientScopeError:
            await message.reply(
                "⚠️ tu app no tiene permisos para pokear ( ˙꒳​˙ )\n"
                "activá el scope <code>remilia:pokes.write</code> en el Developer Portal de Remilia.",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Error enviando poke: {e}", exc_info=True)
            await message.reply(f"❌ error al enviar el poke a {html.escape(target_display)}.")


@router.message(Command("pokestats"))
async def handle_pokestats(message: types.Message, command: CommandObject, bot: Bot) -> None:
    if message.chat.type not in ("group", "supergroup"):
        await message.reply(
            "ℹ️ las estadísticas de pokes solo están disponibles dentro de un grupo ( ˙꒳​˙ )",
            parse_mode="HTML"
        )
        return

    caller = message.from_user
    if not caller:
        return

    subject_handle = None

    async with get_db_session() as session:
        # Always sync caller data
        await sync_telegram_user(caller, session)

        # Retrieve linked users who are active group members
        group_users = await get_group_linked_users(bot, message.chat.id, session)
        if not group_users:
            await message.reply(
                "ℹ️ ningún miembro de este grupo ha vinculado su cuenta de RemiliaNET todavía ( ˙꒳​˙ )",
                parse_mode="HTML"
            )
            return

        group_handles = [u.remilia_handle.lower() for u in group_users if u.remilia_handle]

        # Option A: Explicit argument (/pokestats <handle>)
        if command.args and command.args.strip():
            raw_arg = command.args.strip()
            subject_handle, err = await resolve_target_handle(raw_arg, session)
            if err:
                await message.reply(
                    f"☝️ {html.escape(err)}\n"
                    "si querés consultar estadísticas por su handle de RemiliaNET, usá <code>/pokestats ~&lt;remilia_handle&gt;</code> ( ˙꒳​˙ )",
                    parse_mode="HTML"
                )
                return
        # Option B: Reply to another user in group
        elif message.reply_to_message and message.reply_to_message.from_user:
            replied_user = message.reply_to_message.from_user
            replied_corr = await sync_telegram_user(replied_user, session)
            if replied_corr and replied_corr.remilia_handle:
                subject_handle = replied_corr.remilia_handle
            else:
                await message.reply(
                    f"☝️ el usuario {html.escape(replied_user.first_name)} no tiene su cuenta vinculada aún ( ˙꒳​˙ )\n"
                    "podés consultar estadísticas de un handle con: <code>/pokestats &lt;handle&gt;</code>",
                    parse_mode="HTML"
                )
                return
        # Option C: Self user
        else:
            stmt = select(UserCorrelation).where(UserCorrelation.telegram_id == caller.id)
            res = await session.execute(stmt)
            corr = res.scalar_one_or_none()
            if corr and corr.remilia_handle:
                subject_handle = corr.remilia_handle
            else:
                await message.reply(
                    "☝️ para ver tus estadísticas primero tenés que vincular tu cuenta con <code>/login</code> ( ˙꒳​˙ )\n"
                    "o podés consultar a otro usuario con <code>/pokestats &lt;handle&gt;</code>.",
                    parse_mode="HTML"
                )
                return

        clean_subject = subject_handle.strip().lstrip("@").lstrip("~")

        # Validate that target belongs to current group
        if clean_subject.lower() not in group_handles:
            await message.reply(
                f"☝️ el usuario <b>~{html.escape(clean_subject)}</b> no es miembro de este grupo ( ˙꒳​˙ )",
                parse_mode="HTML"
            )
            return

        subject_display = await get_handle_display(clean_subject, session)

        # Total pokes sent to group members
        stmt_sent = select(func.count()).select_from(PokeRecord).where(
            func.lower(PokeRecord.from_handle) == clean_subject.lower(),
            func.lower(PokeRecord.target_handle).in_(group_handles)
        )
        total_sent = (await session.execute(stmt_sent)).scalar() or 0

        # Total pokes received from group members
        stmt_received = select(func.count()).select_from(PokeRecord).where(
            func.lower(PokeRecord.target_handle) == clean_subject.lower(),
            func.lower(PokeRecord.from_handle).in_(group_handles)
        )
        total_received = (await session.execute(stmt_received)).scalar() or 0

        # Top targets (most poked group members)
        stmt_top_targets = (
            select(PokeRecord.target_handle, func.count().label("cnt"))
            .where(
                func.lower(PokeRecord.from_handle) == clean_subject.lower(),
                func.lower(PokeRecord.target_handle).in_(group_handles)
            )
            .group_by(PokeRecord.target_handle)
            .order_by(desc("cnt"))
            .limit(3)
        )
        top_targets = (await session.execute(stmt_top_targets)).all()

        # Top stalkers (group members who poked target most)
        stmt_top_stalkers = (
            select(PokeRecord.from_handle, func.count().label("cnt"))
            .where(
                func.lower(PokeRecord.target_handle) == clean_subject.lower(),
                func.lower(PokeRecord.from_handle).in_(group_handles)
            )
            .group_by(PokeRecord.from_handle)
            .order_by(desc("cnt"))
            .limit(3)
        )
        top_stalkers = (await session.execute(stmt_top_stalkers)).all()

        top_targets_disp = [(await get_handle_display(t, session), cnt) for t, cnt in top_targets]
        top_stalkers_disp = [(await get_handle_display(s, session), cnt) for s, cnt in top_stalkers]

    subject_disp_esc = html.escape(subject_display)

    if total_sent == 0 and total_received == 0:
        await message.reply(
            f"ℹ️ sin pokes registrados en este grupo para <b>{subject_disp_esc}</b> todavía ( ˙꒳​˙ )",
            parse_mode="HTML"
        )
        return

    lines = [
        f"📊 <b>poke stats</b> ⸝⸝ {subject_disp_esc} (˶ᵔ ᵕ ᵔ˶)",
        "──────────────────────────",
        f"• enviados en el grupo: <b>{total_sent}</b>",
        f"• recibidos en el grupo: <b>{total_received}</b>",
    ]

    if top_targets_disp:
        lines.append("\n🎯 <b>blancos favoritos:</b>")
        for idx, (t_disp, count) in enumerate(top_targets_disp, start=1):
            lines.append(f"{idx}. <code>{html.escape(t_disp)}</code> — {count} pokes")

    if top_stalkers_disp:
        lines.append("\n🐢 <b>quiénes más lo/la pokearon:</b>")
        for idx, (s_disp, count) in enumerate(top_stalkers_disp, start=1):
            lines.append(f"{idx}. <code>{html.escape(s_disp)}</code> — {count} pokes")

    await message.reply("\n".join(lines), parse_mode="HTML")


@router.message(Command("pokeranking"))
async def handle_pokeranking(message: types.Message, bot: Bot) -> None:
    if message.chat.type not in ("group", "supergroup"):
        await message.reply(
            "ℹ️ el ranking de pokes solo está disponible dentro de un grupo ( ˙꒳​˙ )",
            parse_mode="HTML"
        )
        return

    async with get_db_session() as session:
        # Retrieve linked users who are active group members
        group_users = await get_group_linked_users(bot, message.chat.id, session)

        if not group_users:
            await message.reply(
                "ℹ️ ningún miembro de este grupo ha vinculado su cuenta de RemiliaNET todavía ( ˙꒳​˙ )",
                parse_mode="HTML"
            )
            return

        group_handles = [u.remilia_handle.lower() for u in group_users if u.remilia_handle]

        # Total pokes recorded between group members
        stmt_total = (
            select(func.count())
            .select_from(PokeRecord)
            .where(
                func.lower(PokeRecord.from_handle).in_(group_handles),
                func.lower(PokeRecord.target_handle).in_(group_handles),
            )
        )
        total_pokes = (await session.execute(stmt_total)).scalar() or 0

        if total_pokes == 0:
            await message.reply(
                "ℹ️ todavía no se registraron pokes entre miembros de este grupo ( ˙꒳​˙ )\n"
                "usá <code>/poke &lt;handle&gt;</code> para empezar.",
                parse_mode="HTML"
            )
            return

        # Top senders (only group members poking group members)
        stmt_senders = (
            select(PokeRecord.from_handle, func.count().label("cnt"))
            .where(
                func.lower(PokeRecord.from_handle).in_(group_handles),
                func.lower(PokeRecord.target_handle).in_(group_handles),
            )
            .group_by(PokeRecord.from_handle)
            .order_by(desc("cnt"))
            .limit(5)
        )
        top_senders = (await session.execute(stmt_senders)).all()

        # Top targets (most poked group members)
        stmt_victims = (
            select(PokeRecord.target_handle, func.count().label("cnt"))
            .where(
                func.lower(PokeRecord.from_handle).in_(group_handles),
                func.lower(PokeRecord.target_handle).in_(group_handles),
            )
            .group_by(PokeRecord.target_handle)
            .order_by(desc("cnt"))
            .limit(5)
        )
        top_victims = (await session.execute(stmt_victims)).all()

        # Top rivalries (pairs within group with most pokes)
        stmt_rivals = (
            select(PokeRecord.from_handle, PokeRecord.target_handle, func.count().label("cnt"))
            .where(
                func.lower(PokeRecord.from_handle).in_(group_handles),
                func.lower(PokeRecord.target_handle).in_(group_handles)
            )
            .group_by(PokeRecord.from_handle, PokeRecord.target_handle)
            .order_by(desc("cnt"))
            .limit(3)
        )
        top_rivals = (await session.execute(stmt_rivals)).all()

        top_senders_disp = [(await get_handle_display(h, session), cnt) for h, cnt in top_senders]
        top_victims_disp = [(await get_handle_display(h, session), cnt) for h, cnt in top_victims]
        top_rivals_disp = [
            (await get_handle_display(f_h, session), await get_handle_display(t_h, session), cnt)
            for f_h, t_h, cnt in top_rivals
        ]

    lines = [
        f"🏆 <b>pokeranking</b> ⸝⸝ {total_pokes} pokes en el grupo (•̀ᴗ•́)و",
        "──────────────────────────",
        "🔥 <b>top pokeadores:</b>"
    ]
    for idx, (disp, count) in enumerate(top_senders_disp):
        lines.append(f"{idx+1}. <code>{html.escape(disp)}</code> — {count} pokes")

    if top_victims_disp:
        lines.append("\n🎯 <b>más pokeados:</b>")
        for idx, (disp, count) in enumerate(top_victims_disp):
            lines.append(f"{idx+1}. <code>{html.escape(disp)}</code> — {count} recibidos")

    if top_rivals_disp:
        lines.append("\n⚔️ <b>mayor rivalidad:</b>")
        for disp_from, disp_to, count in top_rivals_disp:
            lines.append(f"• <code>{html.escape(disp_from)}</code> ⇄ <code>{html.escape(disp_to)}</code> ({count} pokes)")

    await message.reply("\n".join(lines), parse_mode="HTML")
