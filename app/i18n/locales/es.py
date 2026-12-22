# Spanish translations catalog for Remibot

MESSAGES: dict[str, str] = {
    # ── Auth & Session ──────────────────────────────────────────────
    "auth.help": (
        "<code>remibot - remilianet telegram bot\n\n"
        "usage:\n"
        "  /login                  vincular cuenta de remilianet\n"
        "  /status                 estado de sesion y vinculacion\n"
        "  /logout                 desvincular cuenta\n"
        "  /lang [es|en|ru]        cambiar idioma (admins en grupo)\n\n"
        "  /echo [\"frase\"]         agregar frase de eco o en reply (admins)\n"
        "  /echolist               listar frases de eco del chat\n"
        "  /echoremove [\"frase\"]   eliminar frase de eco o en reply (admins)\n\n"
        "  /poke &lt;handle&gt;          enviar poke (@user, ~handle o reply)\n"
        "  /pokestats [handle]     estadisticas de pokes en el grupo\n"
        "  /pokeranking            ranking de pokes del grupo\n"
        "  /friend &lt;handle&gt;        enviar solicitud de amistad (@user, ~handle o reply)\n\n"
        "  /beetle [handle]        perfil e inventario de beetlegame\n"
        "  /beetleranking          ranking de coleccionistas del grupo\n\n"
        "  /help                   mostrar esta ayuda</code>"
    ),
    "auth.login_dm_prompt": "<code>vincular cuenta remilianet (expira en 15m):</code>",
    "auth.login_button_dm": "Iniciar sesión en RemiliaNET",
    "auth.login_group_prompt": "<code>vincular cuenta remilianet en privado:</code>",
    "auth.login_button_group": "Conectar con RemiliaNET (DM)",
    "auth.login_success_dm": (
        "🎉 <b>cuenta vinculada con éxito</b> (˶ᵔ ᵕ ᵔ˶)\n"
        "──────────────────────────\n"
        "• <b>remilia:</b> <code>~{handle}</code> ({name})\n\n"
        "tu sesión quedó guardada de forma permanente para usar <code>/poke</code> y <code>/beetle</code> en el grupo (•̀ᴗ•́)و"
    ),
    "auth.status_linked": (
        "<b>cuenta vinculada</b>\n"
        "──────────────────────────\n"
        "• <b>remilia:</b> <code>~{handle}</code> ({name})\n"
        "• <b>sesión:</b> {session}\n"
        "• <b>fecha:</b> <code>{created_at}</code>"
    ),
    "auth.status_session_active": "activa",
    "auth.status_session_readonly": "solo lectura",
    "auth.status_unlinked": (
        "cuenta no vinculada.\n"
        "<code>usage: /login</code>"
    ),
    "auth.logout_success": "cuenta desvinculada exitosamente.",
    "auth.logout_no_session": "<code>error: no active session</code>",

    # ── Language Settings ───────────────────────────────────────────
    "lang.current": (
        "idioma actual: <b>{current_lang}</b> ({current_name})\n"
        "<code>usage: /lang &lt;{available}&gt;</code>"
    ),
    "lang.changed": "idioma configurado a <b>{name}</b>.",
    "lang.admin_only": "<code>error: solo administradores pueden cambiar el idioma del grupo</code>",
    "lang.invalid": "<code>error: idioma no soportado. opciones: {available}</code>",

    # ── Pokes ───────────────────────────────────────────────────────
    "poke.usage": (
        "<code>usage: /poke &lt;@user | ~handle&gt;\n"
        "       /poke (en reply)</code>"
    ),
    "poke.error_bot": "<code>error: cannot poke a bot</code>",
    "poke.replied_unlinked": (
        "usuario {name} no vinculado.\n"
        "<code>usage: /poke ~&lt;remilia_handle&gt;</code>"
    ),
    "poke.caller_unlinked": (
        "cuenta no vinculada.\n"
        "<code>usage: /login</code>"
    ),
    "poke.session_expired": (
        "sesión expirada o revocada.\n"
        "<code>usage: /login</code>"
    ),
    "poke.error_verify_session": "<code>error: fallo al verificar sesion</code>",
    "poke.first_poke": "<i>primer poke entre ambos (˶ᵔ ᵕ ᵔ˶)</i>",
    "poke.nth_poke": "<i>poke #{count} entre ambos (๑•̀ㅂ•́)و</i>",
    "poke.poked": "👉 <b>{caller}</b> pokeó a <b>{target}</b>\n{count_str}",
    "poke.cooldown": "<code>error: cooldown activo para {target} ({reason})</code>",
    "poke.not_found": "<code>error: ~{target} no existe en remilianet</code>",
    "poke.insufficient_scope": "<code>error: permisos insuficientes (scope requerido: remilia:pokes.write)</code>",
    "poke.error_generic": "<code>error: fallo al enviar poke a {target}</code>",

    # ── Poke Stats ──────────────────────────────────────────────────
    "pokestats.error_groups_only": "<code>error: comando solo disponible en grupos</code>",
    "pokestats.no_linked_users": (
        "ningún miembro de este grupo vinculó su cuenta.\n"
        "<code>usage: /login</code>"
    ),
    "pokestats.usage_handle": "<code>usage: /pokestats ~&lt;remilia_handle&gt;</code>",
    "pokestats.replied_unlinked": (
        "usuario {name} no vinculado.\n"
        "<code>usage: /pokestats &lt;handle&gt;</code>"
    ),
    "pokestats.caller_unlinked": (
        "cuenta no vinculada.\n"
        "<code>usage: /login\n"
        "       /pokestats &lt;handle&gt;</code>"
    ),
    "pokestats.target_not_in_group": "<code>error: ~{handle} no pertenece a este grupo</code>",
    "pokestats.empty": "sin pokes registrados para {target}.",
    "pokestats.card_title": "📊 <b>poke stats</b> ⸝⸝ {target} (˶ᵔ ᵕ ᵔ˶)",
    "pokestats.sent_in_group": "• enviados en el grupo: <b>{count}</b>",
    "pokestats.received_in_group": "• recibidos en el grupo: <b>{count}</b>",
    "pokestats.favorite_targets": "\n🎯 <b>blancos favoritos:</b>",
    "pokestats.top_stalkers": "\n🐢 <b>quiénes más lo/la pokearon:</b>",
    "pokestats.pokes_count": "{count} pokes",

    # ── Poke Ranking ────────────────────────────────────────────────
    "pokeranking.error_groups_only": "<code>error: comando solo disponible en grupos</code>",
    "pokeranking.no_linked_users": (
        "ningún miembro de este grupo vinculó su cuenta.\n"
        "<code>usage: /login</code>"
    ),
    "pokeranking.empty": (
        "sin pokes registrados en este grupo.\n"
        "<code>usage: /poke &lt;handle&gt;</code>"
    ),
    "pokeranking.card_title": "🏆 <b>ranking de pokes del grupo</b> (˶ᵔ ᵕ ᵔ˶)",
    "pokeranking.total_pokes": "total pokes registrados: <b>{count}</b>\n",
    "pokeranking.top_senders": "👑 <b>top tirapokes (enviados):</b>",
    "pokeranking.top_receivers": "🎯 <b>más pokeados (recibidos):</b>",
    "pokeranking.top_rivalries": "⚔️ <b>mayores rivalidades:</b>",

    # ── Beetlegame ──────────────────────────────────────────────────
    "beetle.usage_handle": "<code>usage: /beetle ~&lt;remilia_handle&gt;</code>",
    "beetle.replied_unlinked": (
        "usuario {name} no vinculado.\n"
        "<code>usage: /beetle ~&lt;handle&gt;</code>"
    ),
    "beetle.caller_unlinked": (
        "cuenta no vinculada.\n"
        "<code>usage: /login\n"
        "       /beetle ~&lt;handle&gt;</code>"
    ),
    "beetle.target_not_registered": "usuario ~{handle} no registrado o no vinculado.",
    "beetle.scope_error": (
        "cuenta ~{handle} requiere actualizar permisos.\n"
        "<code>usage: /login (scope: remilia:beetle.read)</code>"
    ),
    "beetle.no_data": "sin datos de beetlegame para ~{handle}.",
    "beetle.profile_title": "🪲 <b>beetlegame</b> ⸝⸝ {target} (˶ᵔ ᵕ ᵔ˶)",
    "beetle.name": "• <b>nombre:</b> {name}",
    "beetle.account": "• <b>cuenta:</b> <code>~{handle}</code>",
    "beetle.progress": "• <b>progreso:</b> lvl {lvl} · {xp:,} xp",
    "beetle.collection": "• <b>colección:</b> {total} bichos ({unique_b} especies) · {unique_f} flores",
    "beetle.equipped_hammers": "\n🔨 <b>martillos equipados</b>",
    "beetle.vitrine": "\n🪲 <b>bichos en vitrina</b>",
    "beetle.more_in_inv": "  <i>(+{count} especies más en inventario)</i>",
    "beetle.discovered": "  <i>descubiertos:</i> {names}",
    "beetle.garden": "\n🌸 <b>jardín botánico</b>",
    "beetle.hunt_cooldown": "⏳ <b>caza:</b> disponible en {time} (｡•́︿•̀｡)",
    "beetle.hunt_ready": "✨ <b>caza:</b> lista para buscar bichos (๑•̀ㅂ•́)و",

    # ── Beetle Ranking ──────────────────────────────────────────────
    "beetleranking.error_groups_only": "<code>error: comando solo disponible en grupos</code>",
    "beetleranking.no_linked_users": (
        "ningún miembro de este grupo vinculó su cuenta.\n"
        "<code>usage: /login</code>"
    ),
    "beetleranking.empty": (
        "sin datos de escarabajos registrados en este grupo.\n"
        "<code>usage: /login</code>"
    ),
    "beetleranking.pending_permissions": "\ncuentas pendientes de actualizar permisos:\n{accounts}",
    "beetleranking.title": "🪲 <b>beetleboard</b> ⸝⸝ ranking de coleccionistas (˶ᵔ ᵕ ᵔ˶)",
    "beetleranking.group_total": "total del grupo: <b>{total}</b> bichos ( ˘͈ ᵕ ˘͈ )",
    "beetleranking.update_notice": "⚠️ <i>precisan actualizar permisos con /login:</i>",
    "beetleranking.item_summary": (
        "<b>{rank} {user}</b>{name} — <b>{total}</b> bichos\n"
        "   ↳ lvl {lvl} ({xp:,} xp) · {unique_b} especies · {unique_f} flores"
    ),

    # ── Echo Configuration ──────────────────────────────────────────
    "echo.admin_only": "<code>error: solo administradores pueden configurar frases de eco</code>",
    "echo.usage": (
        "<code>usage: /echo &lt;\"frase\" | frase&gt;\n"
        "       /echo (en reply a un mensaje)\n"
        "       /echolist\n"
        "       /echoremove &lt;\"frase\"&gt;</code>"
    ),
    "echo.remove_usage": (
        "<code>usage: /echoremove &lt;\"frase\" | frase&gt;\n"
        "       /echoremove (en reply a un mensaje)</code>"
    ),
    "echo.list_title": "<b>frases de eco en este chat:</b>",
    "echo.added": "frase agregada al eco: <code>{phrase}</code>",
    "echo.already_exists": "<code>error: la frase ya está configurada en este chat</code>",
    "echo.removed": "frase eliminada del eco: <code>{phrase}</code>",
    "echo.not_found": "<code>error: la frase no estaba configurada en este chat</code>",
    "echo.cleared": "se eliminaron todas las frases de eco de este chat.",
    "echo.empty": "no hay frases de eco configuradas en este chat.",

    # ── Friends ─────────────────────────────────────────────────────
    "friend.usage": (
        "<code>usage: /friend &lt;@user | ~handle&gt;\n"
        "       /friend (en reply)</code>"
    ),
    "friend.error_bot": "<code>error: cannot add a bot as friend</code>",
    "friend.error_self": "<code>error: no podés enviarte una solicitud a vos mismo</code>",
    "friend.replied_unlinked": (
        "usuario {name} no vinculado.\n"
        "<code>usage: /friend ~&lt;remilia_handle&gt;</code>"
    ),
    "friend.caller_unlinked": (
        "cuenta no vinculada.\n"
        "<code>usage: /login</code>"
    ),
    "friend.insufficient_scope": "<code>error: permisos insuficientes (ejecutá /login para habilitar remilia:social.write)</code>",
    "friend.not_found": "<code>error: ~{target} no existe en remilianet</code>",
    "friend.error_api": "<code>error: {reason}</code>",
    "friend.error_generic": "<code>error: fallo al enviar solicitud a {target}</code>",
    "friend.request_sent": "💌 <b>{caller}</b> le envió una solicitud de amistad a <b>{target}</b> (˶ᵔ ᵕ ᵔ˶)",
    "friend.dm_incoming": (
        "💌 <b>nueva solicitud de amistad en remilianet</b> (˶ᵔ ᵕ ᵔ˶)\n"
        "──────────────────────────\n"
        "• <b>de:</b> {sender_tg} (<code>~{sender_handle}</code>)\n\n"
        "¿querés aceptar la solicitud?"
    ),
    "friend.btn_accept": "✅ Aceptar",
    "friend.btn_reject": "❌ Rechazar",
    "friend.accepted_toast": "¡Solicitud aceptada!",
    "friend.rejected_toast": "Solicitud rechazada",
    "friend.dm_accepted": (
        "🤝 <b>solicitud aceptada</b> (˶ᵔ ᵕ ᵔ˶)\n"
        "──────────────────────────\n"
        "ahora sos amigo de <code>~{sender_handle}</code> en remilianet (•̀ᴗ•́)و"
    ),
    "friend.dm_rejected": "solicitud de amistad de <code>~{sender_handle}</code> rechazada.",
    "friend.dm_sender_accepted": "🎉 <code>~{target_handle}</code> aceptó tu solicitud de amistad en remilianet (˶ᵔ ᵕ ᵔ˶)",

    # ── Helpers ─────────────────────────────────────────────────────
    "helpers.not_linked": "@{username} no vinculó su cuenta con /login",
}
