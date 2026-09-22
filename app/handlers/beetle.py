import asyncio
from datetime import datetime, timezone
import html
import logging
from aiogram import Bot, Router, types
from aiogram.filters import Command, CommandObject
from sqlalchemy import func, select

from app.database import get_db_session
from app.helpers import get_group_linked_users, resolve_target_handle, sync_telegram_user
from app.models import UserCorrelation
from app.oauth import (
    fetch_beetle_cards,
    fetch_beetle_state,
    get_valid_access_token,
    InsufficientScopeError,
    TokenRevokedError,
)

logger = logging.getLogger("remibot.handlers.beetle")

router = Router(name="beetle")


def parse_beetle_metrics(beetle_state: dict | None, beetle_cards: dict | None) -> dict:
    """
    Parses and categorizes responses from /me/beetle and /me/beetle/cards.
    Filters out junk (category 3) and miscellaneous artifacts, extracting only:
    - Beetles/Bugs (category 2)
    - Flowers (category 5)
    - Equipped hammers
    - Hunting cooldowns
    """
    b = beetle_state.get("data", beetle_state) if isinstance(beetle_state, dict) else {}
    c = beetle_cards.get("data", beetle_cards) if isinstance(beetle_cards, dict) else (beetle_cards or {})

    level = b.get("level", 1) if isinstance(b, dict) else 1
    xp = b.get("xp", 0) if isinstance(b, dict) else 0
    inventory = b.get("inventory", {}) if isinstance(b, dict) and isinstance(b.get("inventory"), dict) else {}

    # Prioritize official beetle count if provided directly by API
    official_beetle_count = b.get("beetle_count")

    rarity_map = {1: "Común", 2: "Poco común", 3: "Raro", 4: "Épico", 5: "Legendario"}

    beetles_list = []
    flowers_list = []
    computed_beetles_total = 0

    if isinstance(c, dict):
        for slug, card_info in c.items():
            if not isinstance(card_info, dict):
                continue

            cat = card_info.get("category")
            icon = card_info.get("icon") or ""
            name = card_info.get("beetle_name") or card_info.get("name") or slug.replace("_", " ").title()
            qty = card_info.get("count", 0)
            if not qty and slug in inventory:
                qty = inventory[slug]
            if not isinstance(qty, int):
                qty = 0

            rarity_num = card_info.get("rarity", 1)
            rarity_str = rarity_map.get(rarity_num, f"Tier {rarity_num}")

            # Category 2: Beetles / Bugs
            if cat == 2 or "/beetles/" in icon:
                beetles_list.append({
                    "slug": slug,
                    "name": name,
                    "count": qty,
                    "rarity": rarity_str,
                    "rarity_num": rarity_num,
                    "species": card_info.get("species", "")
                })
                computed_beetles_total += qty

            # Category 5: Flowers
            elif cat == 5 or "/flowers/" in icon:
                flowers_list.append({
                    "slug": slug,
                    "name": name,
                    "count": qty,
                    "rarity": rarity_str,
                    "rarity_num": rarity_num,
                    "is_pollen": "pollen" in slug.lower()
                })

    # Fallback to inventory keyword search if cards_data is empty
    if not beetles_list and inventory:
        for k, v in inventory.items():
            qty = v if isinstance(v, int) else (v.get("count", 1) if isinstance(v, dict) else 1)
            k_lower = str(k).lower()
            if any(term in k_lower for term in ("beetle", "ladybug", "monarch", "cucumber", "escarabajo", "scarab")):
                beetles_list.append({
                    "slug": k,
                    "name": str(k).replace("_", " ").title(),
                    "count": qty,
                    "rarity": "Común",
                    "rarity_num": 1,
                    "species": ""
                })
                computed_beetles_total += qty
            elif any(term in k_lower for term in ("rose", "daisy", "poppy", "sunflower", "marigold", "thistle", "flower")):
                flowers_list.append({
                    "slug": k,
                    "name": str(k).replace("_", " ").title(),
                    "count": qty,
                    "rarity": "Común",
                    "rarity_num": 1,
                    "is_pollen": "pollen" in k_lower
                })

    # Sort by count, then by rarity
    beetles_list.sort(key=lambda x: (x["count"], x["rarity_num"]), reverse=True)
    flowers_list.sort(key=lambda x: (x["count"], x["rarity_num"]), reverse=True)

    total_beetles = official_beetle_count if isinstance(official_beetle_count, int) else computed_beetles_total
    unique_beetles = len(beetles_list)
    unique_flowers = len([f for f in flowers_list if not f.get("is_pollen")])

    # Equipped hammers
    equipped_hammers = []
    raw_hammers = b.get("hammers", [])
    if isinstance(raw_hammers, list):
        for h in raw_hammers:
            if isinstance(h, dict) and h.get("hammer"):
                h_slug = h.get("hammer")
                h_name = h_slug.replace("_", " ").title()
                if isinstance(c, dict) and h_slug in c:
                    h_name = c[h_slug].get("beetle_name", h_name)
                crafts = h.get("craft_count", 0)
                equipped_hammers.append({
                    "slug": h_slug,
                    "name": h_name,
                    "craft_count": crafts,
                })

    # Hunting cooldown
    cooldowns = b.get("cooldowns", {}) if isinstance(b, dict) else {}
    hunt_cd_ms = cooldowns.get("catchBeetle", 0) if isinstance(cooldowns, dict) else 0

    return {
        "level": level,
        "xp": xp,
        "total_beetles": total_beetles,
        "unique_beetles": unique_beetles,
        "unique_flowers": unique_flowers,
        "beetles_list": beetles_list,
        "flowers_list": flowers_list,
        "hammers": equipped_hammers,
        "hunt_cd_ms": hunt_cd_ms,
    }


@router.message(Command("beetleranking", "beetleboard", "beetles", "escarabajos"))
async def handle_beetleranking(message: types.Message, bot: Bot) -> None:
    if message.chat.type not in ("group", "supergroup"):
        await message.reply(
            "ℹ️ el ranking de escarabajos solo está disponible dentro de un grupo ( ˙꒳​˙ )",
            parse_mode="HTML"
        )
        return

    async with get_db_session() as session:
        users = await get_group_linked_users(bot, message.chat.id, session)

        if not users:
            await message.reply(
                "🪲 ningún miembro de este grupo ha vinculado su cuenta de RemiliaNET todavía ( ˙꒳​˙ )\n"
                "usá <code>/login</code> para conectar tu cuenta.",
                parse_mode="HTML"
            )
            return

        user_tokens = []
        scope_needed_users = []
        user_metrics_map = {}

        for user in users:
            if not user.refresh_token:
                cached = user.extra_data.get("beetle_metrics") if user.extra_data else None
                if cached:
                    user_metrics_map[user.remilia_handle] = (user, cached, None)
                continue

            try:
                token = await get_valid_access_token(user, session)
                user_tokens.append((user, token))
            except InsufficientScopeError:
                scope_needed_users.append(user.remilia_handle)
                cached = user.extra_data.get("beetle_metrics") if user.extra_data else None
                if cached:
                    user_metrics_map[user.remilia_handle] = (user, cached, "necesita_permisos")
            except TokenRevokedError:
                cached = user.extra_data.get("beetle_metrics") if user.extra_data else None
                if cached:
                    user_metrics_map[user.remilia_handle] = (user, cached, "sesion_expirada")
            except Exception as e:
                logger.warning(f"Error getting token for @{user.remilia_handle}: {e}")
                cached = user.extra_data.get("beetle_metrics") if user.extra_data else None
                if cached:
                    user_metrics_map[user.remilia_handle] = (user, cached, "error")

        async def fetch_for_user(u, tok):
            try:
                st, cd = await asyncio.gather(
                    fetch_beetle_state(tok),
                    fetch_beetle_cards(tok),
                    return_exceptions=True
                )
                if isinstance(st, InsufficientScopeError) or isinstance(cd, InsufficientScopeError):
                    return u, None, "necesita_permisos"
                st_data = st if not isinstance(st, Exception) else {}
                cd_data = cd if not isinstance(cd, Exception) else {}
                m = parse_beetle_metrics(st_data, cd_data)
                return u, m, None
            except InsufficientScopeError:
                return u, None, "necesita_permisos"
            except Exception as err:
                logger.warning(f"Error fetching beetlegame for @{u.remilia_handle}: {err}")
                return u, None, "error"

        if user_tokens:
            results = await asyncio.gather(*[fetch_for_user(u, tok) for u, tok in user_tokens])
            for u, metrics, status_err in results:
                if status_err == "necesita_permisos":
                    if u.remilia_handle not in scope_needed_users:
                        scope_needed_users.append(u.remilia_handle)
                    cached = u.extra_data.get("beetle_metrics") if u.extra_data else None
                    if cached:
                        user_metrics_map[u.remilia_handle] = (u, cached, "necesita_permisos")
                elif metrics:
                    user_metrics_map[u.remilia_handle] = (u, metrics, None)
                    extra = dict(u.extra_data) if u.extra_data else {}
                    extra["beetle_metrics"] = metrics
                    extra["beetle_last_updated"] = datetime.now(timezone.utc).isoformat()
                    u.extra_data = extra
                    session.add(u)
                else:
                    cached = u.extra_data.get("beetle_metrics") if u.extra_data else None
                    if cached:
                        user_metrics_map[u.remilia_handle] = (u, cached, status_err)

        await session.commit()

        ranking_items = list(user_metrics_map.values())
        ranking_items.sort(
            key=lambda item: (
                item[1].get("total_beetles", 0),
                item[1].get("level", 1),
                item[1].get("xp", 0)
            ),
            reverse=True
        )

        if not ranking_items:
            msg = (
                "🪲 <b>beetleboard</b> ⸝⸝ ranking ( ˙꒳​˙ )\n\n"
                "<i>No hay datos de escarabajos disponibles todavía.</i>\n\n"
            )
            if scope_needed_users:
                msg += (
                    "Para aparecer en la tabla, autorizá permisos con <code>/login</code>:\n"
                    + " ".join([f"<code>~{html.escape(h)}</code>" for h in scope_needed_users])
                )
            await message.reply(msg, parse_mode="HTML")
            return

        lines = [
            "🪲 <b>beetleboard</b> ⸝⸝ ranking de coleccionistas (˶ᵔ ᵕ ᵔ˶)",
            "──────────────────────────",
            ""
        ]

        total_beetles_all = sum(item[1].get("total_beetles", 0) for item in ranking_items)

        for idx, (u, metrics, status_err) in enumerate(ranking_items):
            rank_num = f"{idx+1:02d}."
            total_b = metrics.get("total_beetles", 0)
            unique_b = metrics.get("unique_beetles", 0)
            unique_f = metrics.get("unique_flowers", 0)
            lvl = metrics.get("level", 1)
            xp = metrics.get("xp", 0)
            name_display = f" ({html.escape(u.remilia_display_name)})" if u.remilia_display_name else ""
            raw_disp = f"@{u.telegram_username}" if u.telegram_username else f"~{u.remilia_handle}"
            user_disp = html.escape(raw_disp)

            lines.append(f"<b>{rank_num} {user_disp}</b>{name_display} — <b>{total_b}</b> bichos")
            lines.append(f"   ↳ lvl {lvl} ({xp:,} xp) · {unique_b} especies · {unique_f} flores")
            lines.append("")

        lines.append("──────────────────────────")
        lines.append(f"total del grupo: <b>{total_beetles_all}</b> bichos ( ˘͈ ᵕ ˘͈ )")

        if scope_needed_users:
            lines.append("")
            lines.append("⚠️ <i>precisan actualizar permisos con /login:</i>")
            lines.append(" ".join([f"<code>~{html.escape(h)}</code>" for h in scope_needed_users]))

        await message.reply("\n".join(lines), parse_mode="HTML")


@router.message(Command("beetle", "beetlestats", "escarabajo"))
async def handle_beetle(message: types.Message, command: CommandObject) -> None:
    caller = message.from_user
    if not caller:
        return

    subject_handle = None

    async with get_db_session() as session:
        # Always sync caller data
        await sync_telegram_user(caller, session)

        # Case 1: Argument provided (/beetle handle, /beetle @handle, or /beetle ~handle)
        if command.args and command.args.strip():
            raw_arg = command.args.strip()
            subject_handle, err = await resolve_target_handle(raw_arg, session)
            if err:
                await message.reply(
                    f"☝️ {html.escape(err)}\n"
                    "si querés ver el perfil por su handle de RemiliaNET, usá <code>/beetle ~&lt;remilia_handle&gt;</code> ( ˙꒳​˙ )",
                    parse_mode="HTML"
                )
                return

        # Case 2: Reply to another user's message in group
        elif message.reply_to_message and message.reply_to_message.from_user:
            replied_user = message.reply_to_message.from_user
            replied_corr = await sync_telegram_user(replied_user, session)
            if replied_corr and replied_corr.remilia_handle:
                subject_handle = replied_corr.remilia_handle
            else:
                await message.reply(
                    f"☝️ el usuario {html.escape(replied_user.first_name)} no tiene su cuenta vinculada aún ( ˙꒳​˙ )\n"
                    "podés consultar con: <code>/beetle ~&lt;handle&gt;</code>",
                    parse_mode="HTML"
                )
                return

        # Case 3: Self user
        else:
            stmt = select(UserCorrelation).where(UserCorrelation.telegram_id == caller.id)
            res = await session.execute(stmt)
            corr = res.scalar_one_or_none()
            if corr and corr.remilia_handle:
                subject_handle = corr.remilia_handle
            else:
                await message.reply(
                    "☝️ para ver tu perfil de escarabajos primero tenés que vincular tu cuenta con <code>/login</code> ( ˙꒳​˙ )\n"
                    "o podés consultar a otro usuario con <code>/beetle ~&lt;handle&gt;</code>.",
                    parse_mode="HTML"
                )
                return

        clean_subject = subject_handle.strip().lstrip("@").lstrip("~")
        clean_subject_esc = html.escape(clean_subject)
        stmt_target = select(UserCorrelation).where(
            func.lower(UserCorrelation.remilia_handle) == clean_subject.lower()
        )
        res_target = await session.execute(stmt_target)
        target_corr = res_target.scalar_one_or_none()

        if not target_corr:
            await message.reply(
                f"ℹ️ el usuario <b>~{clean_subject_esc}</b> no está registrado en este bot o no vinculó su cuenta aún ( ˙꒳​˙ )",
                parse_mode="HTML"
            )
            return

        metrics = None
        scope_error = False

        if target_corr.refresh_token:
            try:
                access_token = await get_valid_access_token(target_corr, session)
                st, cd = await asyncio.gather(
                    fetch_beetle_state(access_token),
                    fetch_beetle_cards(access_token),
                    return_exceptions=True
                )
                if isinstance(st, InsufficientScopeError) or isinstance(cd, InsufficientScopeError):
                    scope_error = True
                else:
                    st_data = st if not isinstance(st, Exception) else {}
                    cd_data = cd if not isinstance(cd, Exception) else {}
                    metrics = parse_beetle_metrics(st_data, cd_data)
                    extra = dict(target_corr.extra_data) if target_corr.extra_data else {}
                    extra["beetle_metrics"] = metrics
                    extra["beetle_raw_state"] = st_data
                    extra["beetle_raw_cards"] = cd_data
                    extra["beetle_last_updated"] = datetime.now(timezone.utc).isoformat()
                    target_corr.extra_data = extra
                    session.add(target_corr)
                    await session.commit()
            except InsufficientScopeError:
                scope_error = True
            except Exception as e:
                logger.warning(f"Error fetching beetlegame for ~{clean_subject}: {e}")

        if not metrics and target_corr.extra_data:
            metrics = target_corr.extra_data.get("beetle_metrics")

        if scope_error and not metrics:
            await message.reply(
                f"⚠️ La cuenta <b>~{clean_subject_esc}</b> necesita actualizar permisos en RemiliaNET.\n"
                "Por favor enviá <code>/login</code> para autorizar el scope <code>remilia:beetle.read</code> 🪲.",
                parse_mode="HTML"
            )
            return

        if not metrics:
            await message.reply(
                f"🌱 <b>~{clean_subject_esc}</b> no tiene datos registrados en Beetlegame aún ( ˘͈ ᵕ ˘͈ )",
                parse_mode="HTML"
            )
            return

        lvl = metrics.get("level", 1)
        xp = metrics.get("xp", 0)
        total_b = metrics.get("total_beetles", 0)
        unique_b = metrics.get("unique_beetles", 0)
        unique_f = metrics.get("unique_flowers", 0)
        beetles_list = metrics.get("beetles_list", [])
        flowers_list = metrics.get("flowers_list", [])
        hammers = metrics.get("hammers", [])
        hunt_cd_ms = metrics.get("hunt_cd_ms", 0)
        display_name = html.escape(target_corr.remilia_display_name or target_corr.remilia_handle)
        raw_target_title = f"@{target_corr.telegram_username}" if target_corr.telegram_username else f"~{target_corr.remilia_handle}"
        target_title = html.escape(raw_target_title)
        remilia_handle_esc = html.escape(target_corr.remilia_handle)

        lines = [
            f"🪲 <b>beetlegame</b> ⸝⸝ {target_title} (˶ᵔ ᵕ ᵔ˶)",
            "──────────────────────────",
            f"• <b>nombre:</b> {display_name}",
            f"• <b>cuenta:</b> <code>~{remilia_handle_esc}</code>",
            f"• <b>progreso:</b> lvl {lvl} · {xp:,} xp",
            f"• <b>colección:</b> {total_b} bichos ({unique_b} especies) · {unique_f} flores",
        ]

        # Equipped hammers
        if hammers:
            lines.append("\n🔨 <b>martillos equipados</b>")
            for h in hammers:
                craft_str = f" · {h['craft_count']} crafts" if h.get("craft_count") else ""
                lines.append(f"• {html.escape(h['name'])}{craft_str}")

        # Collected beetles
        if beetles_list:
            lines.append("\n🪲 <b>bichos en vitrina</b>")
            with_inv = [b for b in beetles_list if b["count"] > 0]
            discovered = [b for b in beetles_list if b["count"] == 0]

            for b_item in with_inv[:8]:
                lines.append(f"• {html.escape(b_item['name'])} ×{b_item['count']} · <i>{html.escape(b_item['rarity'])}</i>")
            if len(with_inv) > 8:
                lines.append(f"  <i>(+{len(with_inv) - 8} especies más en inventario)</i>")

            if discovered:
                disc_names = ", ".join([html.escape(d["name"]) for d in discovered[:4]])
                lines.append(f"  <i>descubiertos:</i> {disc_names}")

        # Collected flowers
        if flowers_list:
            real_flowers = [f for f in flowers_list if not f.get("is_pollen")]
            flowers_with_inv = [f for f in real_flowers if f["count"] > 0]
            if flowers_with_inv:
                lines.append("\n🌸 <b>jardín botánico</b>")
                for f_item in flowers_with_inv[:5]:
                    lines.append(f"• {html.escape(f_item['name'])} ×{f_item['count']} · <i>{html.escape(f_item['rarity'])}</i>")

        # Hunting cooldown
        if hunt_cd_ms > 0:
            mins = round(hunt_cd_ms / 60000)
            if mins > 60:
                hours = mins // 60
                rem_mins = mins % 60
                cd_str = f"⏳ <b>caza:</b> disponible en {hours}h {rem_mins}m (｡•́︿•̀｡)"
            else:
                cd_str = f"⏳ <b>caza:</b> disponible en {mins}m (｡•́︿•̀｡)"
            lines.append(f"\n{cd_str}")
        else:
            lines.append("\n✨ <b>caza:</b> lista para buscar bichos (๑•̀ㅂ•́)و")

        await message.reply("\n".join(lines), parse_mode="HTML")
