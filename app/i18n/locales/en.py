# English translations catalog for Remibot

MESSAGES: dict[str, str] = {
    # ── Auth & Session ──────────────────────────────────────────────
    "auth.help": (
        "<code>remibot - remilianet telegram bot\n\n"
        "usage:\n"
        "  /login                  link remilianet account\n"
        "  /status                 session and linking status\n"
        "  /logout                 unlink account\n"
        "  /lang [es|en|ru]        change language (admins in groups)\n\n"
        "  /echo [\"phrase\"]        add echo phrase or on reply (admins)\n"
        "  /echolist               list echo phrases in this chat\n"
        "  /echoremove [\"phrase\"]  remove echo phrase or on reply (admins)\n\n"
        "  /poke &lt;handle&gt;          send poke (@user, ~handle or reply)\n"
        "  /pokestats [handle]     poke statistics in this group\n"
        "  /pokeranking            group poke ranking\n"
        "  /friend &lt;handle&gt;        send friend request (@user, ~handle or reply)\n\n"
        "  /beetle [handle]        beetlegame profile and inventory\n"
        "  /beetleranking          group beetle collectors ranking\n\n"
        "  /help                   show this help</code>"
    ),
    "auth.login_dm_prompt": "<code>link remilianet account (expires in 15m):</code>",
    "auth.login_button_dm": "Log in to RemiliaNET",
    "auth.login_group_prompt": "<code>link remilianet account in private:</code>",
    "auth.login_button_group": "Connect with RemiliaNET (DM)",
    "auth.login_success_dm": (
        "🎉 <b>account successfully linked</b> (˶ᵔ ᵕ ᵔ˶)\n"
        "──────────────────────────\n"
        "• <b>remilia:</b> <code>~{handle}</code> ({name})\n\n"
        "your session is now permanently saved to use <code>/poke</code> and <code>/beetle</code> in groups (•̀ᴗ•́)و"
    ),
    "auth.status_linked": (
        "<b>linked account</b>\n"
        "──────────────────────────\n"
        "• <b>remilia:</b> <code>~{handle}</code> ({name})\n"
        "• <b>session:</b> {session}\n"
        "• <b>date:</b> <code>{created_at}</code>"
    ),
    "auth.status_session_active": "active",
    "auth.status_session_readonly": "read-only",
    "auth.status_unlinked": (
        "account not linked.\n"
        "<code>usage: /login</code>"
    ),
    "auth.logout_success": "account unlinked successfully.",
    "auth.logout_no_session": "<code>error: no active session</code>",

    # ── Language Settings ───────────────────────────────────────────
    "lang.current": (
        "current language: <b>{current_lang}</b> ({current_name})\n"
        "<code>usage: /lang &lt;{available}&gt;</code>"
    ),
    "lang.changed": "language set to <b>{name}</b>.",
    "lang.admin_only": "<code>error: only administrators can change the group language</code>",
    "lang.invalid": "<code>error: unsupported language. options: {available}</code>",

    # ── Pokes ───────────────────────────────────────────────────────
    "poke.usage": (
        "<code>usage: /poke &lt;@user | ~handle&gt;\n"
        "       /poke (on reply)</code>"
    ),
    "poke.error_bot": "<code>error: cannot poke a bot</code>",
    "poke.replied_unlinked": (
        "user {name} not linked.\n"
        "<code>usage: /poke ~&lt;remilia_handle&gt;</code>"
    ),
    "poke.caller_unlinked": (
        "account not linked.\n"
        "<code>usage: /login</code>"
    ),
    "poke.session_expired": (
        "session expired or revoked.\n"
        "<code>usage: /login</code>"
    ),
    "poke.error_verify_session": "<code>error: failed to verify session</code>",
    "poke.first_poke": "<i>first poke between both (˶ᵔ ᵕ ᵔ˶)</i>",
    "poke.nth_poke": "<i>poke #{count} between both (๑•̀ㅂ•́)و</i>",
    "poke.poked": "👉 <b>{caller}</b> poked <b>{target}</b>\n{count_str}",
    "poke.cooldown": "<code>error: cooldown active for {target} ({reason})</code>",
    "poke.not_found": "<code>error: ~{target} does not exist on remilianet</code>",
    "poke.insufficient_scope": "<code>error: insufficient permissions (required scope: remilia:pokes.write)</code>",
    "poke.error_generic": "<code>error: failed to send poke to {target}</code>",

    # ── Poke Stats ──────────────────────────────────────────────────
    "pokestats.error_groups_only": "<code>error: command only available in groups</code>",
    "pokestats.no_linked_users": (
        "no members of this group have linked their accounts.\n"
        "<code>usage: /login</code>"
    ),
    "pokestats.usage_handle": "<code>usage: /pokestats ~&lt;remilia_handle&gt;</code>",
    "pokestats.replied_unlinked": (
        "user {name} not linked.\n"
        "<code>usage: /pokestats &lt;handle&gt;</code>"
    ),
    "pokestats.caller_unlinked": (
        "account not linked.\n"
        "<code>usage: /login\n"
        "       /pokestats &lt;handle&gt;</code>"
    ),
    "pokestats.target_not_in_group": "<code>error: ~{handle} is not a member of this group</code>",
    "pokestats.empty": "no pokes recorded for {target}.",
    "pokestats.card_title": "📊 <b>poke stats</b> ⸝⸝ {target} (˶ᵔ ᵕ ᵔ˶)",
    "pokestats.sent_in_group": "• sent in this group: <b>{count}</b>",
    "pokestats.received_in_group": "• received in this group: <b>{count}</b>",
    "pokestats.favorite_targets": "\n🎯 <b>favorite targets:</b>",
    "pokestats.top_stalkers": "\n🐢 <b>top pokers to this user:</b>",
    "pokestats.pokes_count": "{count} pokes",

    # ── Poke Ranking ────────────────────────────────────────────────
    "pokeranking.error_groups_only": "<code>error: command only available in groups</code>",
    "pokeranking.no_linked_users": (
        "no members of this group have linked their accounts.\n"
        "<code>usage: /login</code>"
    ),
    "pokeranking.empty": (
        "no pokes recorded in this group.\n"
        "<code>usage: /poke &lt;handle&gt;</code>"
    ),
    "pokeranking.card_title": "🏆 <b>group poke ranking</b> (˶ᵔ ᵕ ᵔ˶)",
    "pokeranking.total_pokes": "total recorded pokes: <b>{count}</b>\n",
    "pokeranking.top_senders": "👑 <b>top pokers (sent):</b>",
    "pokeranking.top_receivers": "🎯 <b>most poked (received):</b>",
    "pokeranking.top_rivalries": "⚔️ <b>top rivalries:</b>",

    # ── Beetlegame ──────────────────────────────────────────────────
    "beetle.usage_handle": "<code>usage: /beetle ~&lt;remilia_handle&gt;</code>",
    "beetle.replied_unlinked": (
        "user {name} not linked.\n"
        "<code>usage: /beetle ~&lt;handle&gt;</code>"
    ),
    "beetle.caller_unlinked": (
        "account not linked.\n"
        "<code>usage: /login\n"
        "       /beetle ~&lt;handle&gt;</code>"
    ),
    "beetle.target_not_registered": "user ~{handle} not registered or not linked.",
    "beetle.scope_error": (
        "account ~{handle} needs to update permissions.\n"
        "<code>usage: /login (scope: remilia:beetle.read)</code>"
    ),
    "beetle.no_data": "no beetlegame data for ~{handle}.",
    "beetle.profile_title": "🪲 <b>beetlegame</b> ⸝⸝ {target} (˶ᵔ ᵕ ᵔ˶)",
    "beetle.name": "• <b>name:</b> {name}",
    "beetle.account": "• <b>account:</b> <code>~{handle}</code>",
    "beetle.progress": "• <b>progress:</b> lvl {lvl} · {xp:,} xp",
    "beetle.collection": "• <b>collection:</b> {total} beetles ({unique_b} species) · {unique_f} flowers",
    "beetle.equipped_hammers": "\n🔨 <b>equipped hammers</b>",
    "beetle.vitrine": "\n🪲 <b>beetle vitrine</b>",
    "beetle.more_in_inv": "  <i>(+{count} more species in inventory)</i>",
    "beetle.discovered": "  <i>discovered:</i> {names}",
    "beetle.garden": "\n🌸 <b>botanical garden</b>",
    "beetle.hunt_cooldown": "⏳ <b>hunt:</b> ready in {time} (｡•́︿•̀｡)",
    "beetle.hunt_ready": "✨ <b>hunt:</b> ready to search for beetles (๑•̀ㅂ•́)و",

    # ── Beetle Ranking ──────────────────────────────────────────────
    "beetleranking.error_groups_only": "<code>error: command only available in groups</code>",
    "beetleranking.no_linked_users": (
        "no members of this group have linked their accounts.\n"
        "<code>usage: /login</code>"
    ),
    "beetleranking.empty": (
        "no beetle data recorded in this group.\n"
        "<code>usage: /login</code>"
    ),
    "beetleranking.pending_permissions": "\naccounts pending permissions update:\n{accounts}",
    "beetleranking.title": "🪲 <b>beetleboard</b> ⸝⸝ collector leaderboard (˶ᵔ ᵕ ᵔ˶)",
    "beetleranking.group_total": "group total: <b>{total}</b> beetles ( ˘͈ ᵕ ˘͈ )",
    "beetleranking.update_notice": "⚠️ <i>need to update permissions with /login:</i>",
    "beetleranking.item_summary": (
        "<b>{rank} {user}</b>{name} — <b>{total}</b> beetles\n"
        "   ↳ lvl {lvl} ({xp:,} xp) · {unique_b} species · {unique_f} flowers"
    ),

    # ── Echo Configuration ──────────────────────────────────────────
    "echo.admin_only": "<code>error: only administrators can configure echo phrases</code>",
    "echo.usage": (
        "<code>usage: /echo &lt;\"phrase\" | phrase&gt;\n"
        "       /echo (on reply to a message)\n"
        "       /echolist\n"
        "       /echoremove &lt;\"phrase\"&gt;</code>"
    ),
    "echo.remove_usage": (
        "<code>usage: /echoremove &lt;\"phrase\" | phrase&gt;\n"
        "       /echoremove (on reply to a message)</code>"
    ),
    "echo.list_title": "<b>echo phrases in this chat:</b>",
    "echo.added": "phrase added to echo: <code>{phrase}</code>",
    "echo.already_exists": "<code>error: phrase is already configured in this chat</code>",
    "echo.removed": "phrase removed from echo: <code>{phrase}</code>",
    "echo.not_found": "<code>error: phrase was not configured in this chat</code>",
    "echo.cleared": "all custom echo phrases cleared for this chat.",
    "echo.empty": "no echo phrases configured in this chat.",

    # ── Friends ─────────────────────────────────────────────────────
    "friend.usage": (
        "<code>usage: /friend &lt;@user | ~handle&gt;\n"
        "       /friend (on reply)</code>"
    ),
    "friend.error_bot": "<code>error: cannot add a bot as friend</code>",
    "friend.error_self": "<code>error: you cannot send a friend request to yourself</code>",
    "friend.replied_unlinked": (
        "user {name} not linked.\n"
        "<code>usage: /friend ~&lt;remilia_handle&gt;</code>"
    ),
    "friend.caller_unlinked": (
        "account not linked.\n"
        "<code>usage: /login</code>"
    ),
    "friend.insufficient_scope": "<code>error: insufficient permissions (run /login to enable remilia:social.write)</code>",
    "friend.not_found": "<code>error: ~{target} does not exist on remilianet</code>",
    "friend.error_api": "<code>error: {reason}</code>",
    "friend.error_generic": "<code>error: failed to send friend request to {target}</code>",
    "friend.request_sent": "💌 <b>{caller}</b> sent a friend request to <b>{target}</b> (˶ᵔ ᵕ ᵔ˶)",
    "friend.dm_incoming": (
        "💌 <b>new friend request on remilianet</b> (˶ᵔ ᵕ ᵔ˶)\n"
        "──────────────────────────\n"
        "• <b>from:</b> {sender_tg} (<code>~{sender_handle}</code>)\n\n"
        "do you want to accept this request?"
    ),
    "friend.btn_accept": "✅ Accept",
    "friend.btn_reject": "❌ Reject",
    "friend.accepted_toast": "Request accepted!",
    "friend.rejected_toast": "Request declined",
    "friend.dm_accepted": (
        "🤝 <b>request accepted</b> (˶ᵔ ᵕ ᵔ˶)\n"
        "──────────────────────────\n"
        "you are now friends with <code>~{sender_handle}</code> on remilianet (•̀ᴗ•́)و"
    ),
    "friend.dm_rejected": "friend request from <code>~{sender_handle}</code> declined.",
    "friend.dm_sender_accepted": "🎉 <code>~{target_handle}</code> accepted your friend request on remilianet (˶ᵔ ᵕ ᵔ˶)",

    # ── Helpers ─────────────────────────────────────────────────────
    "helpers.not_linked": "@{username} has not linked their account with /login",
}
