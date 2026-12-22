# Russian translations catalog for Remibot
#
# Counts use the "noun: N" form (e.g. "жуков: 5") so the text stays grammatical
# for any number without needing Russian plural rules in t().

MESSAGES: dict[str, str] = {
    # ── Auth & Session ──────────────────────────────────────────────
    "auth.help": (
        "<code>remibot - remilianet telegram bot\n\n"
        "usage:\n"
        "  /login                  привязать аккаунт remilianet\n"
        "  /status                 статус сессии и привязки\n"
        "  /logout                 отвязать аккаунт\n"
        "  /lang [es|en|ru]        сменить язык (админы в группах)\n\n"
        "  /echo [\"фраза\"]         добавить эхо-фразу или ответом (админы)\n"
        "  /echolist               список эхо-фраз в чате\n"
        "  /echoremove [\"фраза\"]   удалить эхо-фразу или ответом (админы)\n\n"
        "  /poke &lt;handle&gt;          ткнуть (@user, ~handle или ответом)\n"
        "  /pokestats [handle]     статистика тычков в группе\n"
        "  /pokeranking            рейтинг тычков группы\n"
        "  /friend &lt;handle&gt;        отправить заявку в друзья (@user, ~handle или ответом)\n\n"
        "  /beetle [handle]        профиль и инвентарь beetlegame\n"
        "  /beetleranking          рейтинг коллекционеров группы\n\n"
        "  /help                   показать эту справку</code>"
    ),
    "auth.login_dm_prompt": "<code>привязать аккаунт remilianet (ссылка действует 15 мин):</code>",
    "auth.login_button_dm": "Войти в RemiliaNET",
    "auth.login_group_prompt": "<code>привязать аккаунт remilianet в личных сообщениях:</code>",
    "auth.login_button_group": "Подключить RemiliaNET (ЛС)",
    "auth.login_success_dm": (
        "🎉 <b>аккаунт успешно привязан</b> (˶ᵔ ᵕ ᵔ˶)\n"
        "──────────────────────────\n"
        "• <b>remilia:</b> <code>~{handle}</code> ({name})\n\n"
        "сессия сохранена навсегда — теперь можно использовать <code>/poke</code> и <code>/beetle</code> в группах (•̀ᴗ•́)و"
    ),
    "auth.status_linked": (
        "<b>привязанный аккаунт</b>\n"
        "──────────────────────────\n"
        "• <b>remilia:</b> <code>~{handle}</code> ({name})\n"
        "• <b>сессия:</b> {session}\n"
        "• <b>дата:</b> <code>{created_at}</code>"
    ),
    "auth.status_session_active": "активна",
    "auth.status_session_readonly": "только чтение",
    "auth.status_unlinked": (
        "аккаунт не привязан.\n"
        "<code>usage: /login</code>"
    ),
    "auth.logout_success": "аккаунт успешно отвязан.",
    "auth.logout_no_session": "<code>error: нет активной сессии</code>",

    # ── Language Settings ───────────────────────────────────────────
    "lang.current": (
        "текущий язык: <b>{current_lang}</b> ({current_name})\n"
        "<code>usage: /lang &lt;{available}&gt;</code>"
    ),
    "lang.changed": "язык изменён на <b>{name}</b>.",
    "lang.admin_only": "<code>error: только администраторы могут менять язык группы</code>",
    "lang.invalid": "<code>error: язык не поддерживается. варианты: {available}</code>",

    # ── Pokes ───────────────────────────────────────────────────────
    "poke.usage": (
        "<code>usage: /poke &lt;@user | ~handle&gt;\n"
        "       /poke (ответом на сообщение)</code>"
    ),
    "poke.error_bot": "<code>error: нельзя ткнуть бота</code>",
    "poke.replied_unlinked": (
        "у пользователя {name} не привязан аккаунт.\n"
        "<code>usage: /poke ~&lt;remilia_handle&gt;</code>"
    ),
    "poke.caller_unlinked": (
        "аккаунт не привязан.\n"
        "<code>usage: /login</code>"
    ),
    "poke.session_expired": (
        "сессия истекла или отозвана.\n"
        "<code>usage: /login</code>"
    ),
    "poke.error_verify_session": "<code>error: не удалось проверить сессию</code>",
    "poke.first_poke": "<i>первый тычок между ними (˶ᵔ ᵕ ᵔ˶)</i>",
    "poke.nth_poke": "<i>тычок #{count} между ними (๑•̀ㅂ•́)و</i>",
    "poke.poked": "👉 <b>{caller}</b> ткнул(а) <b>{target}</b>\n{count_str}",
    "poke.cooldown": "<code>error: для {target} действует кулдаун ({reason})</code>",
    "poke.not_found": "<code>error: ~{target} не найден в remilianet</code>",
    "poke.insufficient_scope": "<code>error: недостаточно прав (нужен scope: remilia:pokes.write)</code>",
    "poke.error_generic": "<code>error: не удалось ткнуть {target}</code>",

    # ── Poke Stats ──────────────────────────────────────────────────
    "pokestats.error_groups_only": "<code>error: команда доступна только в группах</code>",
    "pokestats.no_linked_users": (
        "никто в этой группе ещё не привязал аккаунт.\n"
        "<code>usage: /login</code>"
    ),
    "pokestats.usage_handle": "<code>usage: /pokestats ~&lt;remilia_handle&gt;</code>",
    "pokestats.replied_unlinked": (
        "у пользователя {name} не привязан аккаунт.\n"
        "<code>usage: /pokestats &lt;handle&gt;</code>"
    ),
    "pokestats.caller_unlinked": (
        "аккаунт не привязан.\n"
        "<code>usage: /login\n"
        "       /pokestats &lt;handle&gt;</code>"
    ),
    "pokestats.target_not_in_group": "<code>error: ~{handle} не состоит в этой группе</code>",
    "pokestats.empty": "у {target} пока нет тычков.",
    "pokestats.card_title": "📊 <b>статистика тычков</b> ⸝⸝ {target} (˶ᵔ ᵕ ᵔ˶)",
    "pokestats.sent_in_group": "• отправлено в группе: <b>{count}</b>",
    "pokestats.received_in_group": "• получено в группе: <b>{count}</b>",
    "pokestats.favorite_targets": "\n🎯 <b>любимые цели:</b>",
    "pokestats.top_stalkers": "\n🐢 <b>кто чаще всех тыкал:</b>",
    "pokestats.pokes_count": "тычков: {count}",

    # ── Poke Ranking ────────────────────────────────────────────────
    "pokeranking.error_groups_only": "<code>error: команда доступна только в группах</code>",
    "pokeranking.no_linked_users": (
        "никто в этой группе ещё не привязал аккаунт.\n"
        "<code>usage: /login</code>"
    ),
    "pokeranking.empty": (
        "в этой группе пока нет тычков.\n"
        "<code>usage: /poke &lt;handle&gt;</code>"
    ),
    "pokeranking.card_title": "🏆 <b>рейтинг тычков группы</b> (˶ᵔ ᵕ ᵔ˶)",
    "pokeranking.total_pokes": "всего тычков: <b>{count}</b>\n",
    "pokeranking.top_senders": "👑 <b>главные тыкальщики (отправлено):</b>",
    "pokeranking.top_receivers": "🎯 <b>чаще всех тыкали (получено):</b>",
    "pokeranking.top_rivalries": "⚔️ <b>главные противостояния:</b>",

    # ── Beetlegame ──────────────────────────────────────────────────
    "beetle.usage_handle": "<code>usage: /beetle ~&lt;remilia_handle&gt;</code>",
    "beetle.replied_unlinked": (
        "у пользователя {name} не привязан аккаунт.\n"
        "<code>usage: /beetle ~&lt;handle&gt;</code>"
    ),
    "beetle.caller_unlinked": (
        "аккаунт не привязан.\n"
        "<code>usage: /login\n"
        "       /beetle ~&lt;handle&gt;</code>"
    ),
    "beetle.target_not_registered": "пользователь ~{handle} не зарегистрирован или не привязан.",
    "beetle.scope_error": (
        "аккаунту ~{handle} нужно обновить права.\n"
        "<code>usage: /login (scope: remilia:beetle.read)</code>"
    ),
    "beetle.no_data": "нет данных beetlegame для ~{handle}.",
    "beetle.profile_title": "🪲 <b>beetlegame</b> ⸝⸝ {target} (˶ᵔ ᵕ ᵔ˶)",
    "beetle.name": "• <b>имя:</b> {name}",
    "beetle.account": "• <b>аккаунт:</b> <code>~{handle}</code>",
    "beetle.progress": "• <b>прогресс:</b> lvl {lvl} · {xp:,} xp",
    "beetle.collection": "• <b>коллекция:</b> жуки — {total} (видов: {unique_b}) · цветы — {unique_f}",
    "beetle.equipped_hammers": "\n🔨 <b>экипированные молотки</b>",
    "beetle.vitrine": "\n🪲 <b>витрина жуков</b>",
    "beetle.more_in_inv": "  <i>(ещё видов в инвентаре: {count})</i>",
    "beetle.discovered": "  <i>найдены:</i> {names}",
    "beetle.garden": "\n🌸 <b>ботанический сад</b>",
    "beetle.hunt_cooldown": "⏳ <b>охота:</b> доступна через {time} (｡•́︿•̀｡)",
    "beetle.hunt_ready": "✨ <b>охота:</b> можно искать жуков (๑•̀ㅂ•́)و",

    # ── Beetle Ranking ──────────────────────────────────────────────
    "beetleranking.error_groups_only": "<code>error: команда доступна только в группах</code>",
    "beetleranking.no_linked_users": (
        "никто в этой группе ещё не привязал аккаунт.\n"
        "<code>usage: /login</code>"
    ),
    "beetleranking.empty": (
        "в этой группе пока нет данных о жуках.\n"
        "<code>usage: /login</code>"
    ),
    "beetleranking.pending_permissions": "\nаккаунты, которым нужно обновить права:\n{accounts}",
    "beetleranking.title": "🪲 <b>beetleboard</b> ⸝⸝ рейтинг коллекционеров (˶ᵔ ᵕ ᵔ˶)",
    "beetleranking.group_total": "жуков в группе: <b>{total}</b> ( ˘͈ ᵕ ˘͈ )",
    "beetleranking.update_notice": "⚠️ <i>нужно обновить права через /login:</i>",
    "beetleranking.item_summary": (
        "<b>{rank} {user}</b>{name} — жуков: <b>{total}</b>\n"
        "   ↳ lvl {lvl} ({xp:,} xp) · видов: {unique_b} · цветов: {unique_f}"
    ),

    # ── Echo Configuration ──────────────────────────────────────────
    "echo.admin_only": "<code>error: только администраторы могут настраивать эхо-фразы</code>",
    "echo.usage": (
        "<code>usage: /echo &lt;\"фраза\" | фраза&gt;\n"
        "       /echo (ответом на сообщение)\n"
        "       /echolist\n"
        "       /echoremove &lt;\"фраза\"&gt;</code>"
    ),
    "echo.remove_usage": (
        "<code>usage: /echoremove &lt;\"фраза\" | фраза&gt;\n"
        "       /echoremove (ответом на сообщение)</code>"
    ),
    "echo.list_title": "<b>эхо-фразы в этом чате:</b>",
    "echo.added": "эхо-фраза добавлена: <code>{phrase}</code>",
    "echo.already_exists": "<code>error: эта фраза уже добавлена в этом чате</code>",
    "echo.removed": "эхо-фраза удалена: <code>{phrase}</code>",
    "echo.not_found": "<code>error: такой фразы нет в этом чате</code>",
    "echo.cleared": "все эхо-фразы этого чата удалены.",
    "echo.empty": "в этом чате нет эхо-фраз.",

    # ── Friends ─────────────────────────────────────────────────────
    "friend.usage": (
        "<code>usage: /friend &lt;@user | ~handle&gt;\n"
        "       /friend (ответом на сообщение)</code>"
    ),
    "friend.error_bot": "<code>error: нельзя добавить бота в друзья</code>",
    "friend.error_self": "<code>error: нельзя отправить заявку в друзья самому себе</code>",
    "friend.replied_unlinked": (
        "у пользователя {name} не привязан аккаунт.\n"
        "<code>usage: /friend ~&lt;remilia_handle&gt;</code>"
    ),
    "friend.caller_unlinked": (
        "аккаунт не привязан.\n"
        "<code>usage: /login</code>"
    ),
    "friend.insufficient_scope": "<code>error: недостаточно прав (выполните /login для remilia:social.write)</code>",
    "friend.not_found": "<code>error: ~{target} не найден в remilianet</code>",
    "friend.error_api": "<code>error: {reason}</code>",
    "friend.error_generic": "<code>error: не удалось отправить заявку {target}</code>",
    "friend.request_sent": "💌 <b>{caller}</b> отправил(а) заявку в друзья <b>{target}</b> (˶ᵔ ᵕ ᵔ˶)",
    "friend.dm_incoming": (
        "💌 <b>новая заявка в друзья на remilianet</b> (˶ᵔ ᵕ ᵔ˶)\n"
        "──────────────────────────\n"
        "• <b>от:</b> {sender_tg} (<code>~{sender_handle}</code>)\n\n"
        "принять заявку?"
    ),
    "friend.btn_accept": "✅ Принять",
    "friend.btn_reject": "❌ Отклонить",
    "friend.accepted_toast": "Заявка принята!",
    "friend.rejected_toast": "Заявка отклонена",
    "friend.dm_accepted": (
        "🤝 <b>заявка принята</b> (˶ᵔ ᵕ ᵔ˶)\n"
        "──────────────────────────\n"
        "теперь вы друзья с <code>~{sender_handle}</code> на remilianet (•̀ᴗ•́)و"
    ),
    "friend.dm_rejected": "заявка в друзья от <code>~{sender_handle}</code> отклонена.",
    "friend.dm_sender_accepted": "🎉 <code>~{target_handle}</code> принял(а) вашу заявку в друзья на remilianet (˶ᵔ ᵕ ᵔ˶)",

    # ── Helpers ─────────────────────────────────────────────────────
    "helpers.not_linked": "@{username} не привязал(а) аккаунт через /login",
}
