# AGENTS.md — Guide and Context for AI Agents

This repository contains **Remibot**, a Telegram bot integrated with the **RemiliaNET** social network using OAuth 2.0 / OIDC with PKCE (`S256`).

---

## 📌 Project Overview

* **Purpose:** Correlate Telegram group participants with their identities on RemiliaNET (`https://www.remilia.net`).
* **Group Behavior:** The bot stays quiet until triggered by commands such as `/login` or `/poke`.
* **Persistent Session:** Stores OAuth tokens (`access_token` and `refresh_token`) in SQLite so the bot can perform actions on behalf of the user (for instance, poking users on RemiliaNET) indefinitely without requiring constant re-authentication.

---

## 🛠️ Tech Stack & Environment

* **Language:** Python 3.11+ (Current environment: Python 3.14)
* **Package & Environment Manager:** **`uv` exclusively**.
  * Create venv: `uv venv`
  * Install dependencies: `uv pip install -e .`
  * Run application: `uv run python -m app.main`
* **Telegram Bot:** `aiogram` (v3.x).
* **Web Server:** `FastAPI` + `uvicorn` (runs concurrently in the same asyncio loop as the bot).
* **Database:** Asynchronous SQLite with `SQLAlchemy 2.0`, `aiosqlite`, and `greenlet`.
* **HTTP Client:** `httpx`.
* **Configuration:** `pydantic-settings` reading from `.env`.

---

## 📂 Code Architecture

```text
remibot/
├── app/
│   ├── __init__.py
│   ├── anti_spam.py    # Command throttling, rate-limiting, and poke cooldown tracker
│   ├── config.py       # Configuration loading and validation from .env (Pydantic Settings)
│   ├── database.py     # Asynchronous SQLite engine and SQLAlchemy session manager
│   ├── models.py       # UserCorrelation, OAuthSession, and PokeRecord models
│   ├── oauth.py        # PKCE S256, token exchange, refresh_token rotation, and Remilia API
│   ├── i18n/           # Internationalization manager, middleware, and catalogs
│   │   ├── __init__.py # get_chat_language, set_chat_language, t(), and I18nMiddleware
│   │   └── locales/    # Modular translation dictionaries (es.py, en.py, ru.py)
│   ├── handlers/       # Modular Aiogram routers
│   │   ├── __init__.py # Central router registry (setup_routers)
│   │   ├── auth.py     # /start, /login, /status, /logout, /help
│   │   ├── lang.py     # /lang, /language, /idioma
│   │   ├── pokes.py    # /poke, /pokestats, /pokeranking
│   │   ├── beetle.py   # /beetle, /beetleranking, parse_beetle_metrics
│   │   ├── friends.py  # /friend, /addfriend + interactive DM callbacks
│   │   └── echo.py     # Silent echo listener forwarding to Remilia Global Chat
│   ├── bot.py          # Bot and Dispatcher initialization + router setup
│   ├── server.py       # FastAPI server handling GET /callback and GET /health
│   └── main.py         # Entrypoint: initializes DB and runs Uvicorn + Aiogram concurrently
├── .env                # Local credentials and configuration (GIT IGNORED)
├── .env.example        # Environment variables template
├── pyproject.toml      # Dependencies and packaging configuration (Hatchling)
├── README.md           # User-facing documentation
└── AGENTS.md           # This file (context for AI agents)
```

---

## 🔑 OIDC Authentication Flow (RemiliaNET)

1. **Public Client (Login App):**
   * RemiliaNET uses public clients (*Login* type). **No `client_secret` exists or is used**, only `client_id` and PKCE (`S256`).
   * The `REMILIA_REDIRECT_URI` (e.g. `http://localhost:8000/callback`) must match **character-by-character** with the URI registered in Remilia's developer portal.
2. **Telegram Initiation:**
   * In groups: `/login` replies with a deep-link button (`https://t.me/<bot_username>?start=login`) to avoid exposing session initiation in public groups.
   * In DM: Generates a PKCE pair (`verifier` and `challenge` S256) and a CSRF `state`. Temporarily stores `OAuthSession` in DB and sends the authorization link.
3. **Callback:**
   * Remilia redirects to `GET /callback?code=...&state=...`.
   * The server validates `state`, exchanges `code` + `verifier` for tokens at `POST https://www.remilia.net/oidc/realms/remilia/protocol/openid-connect/token`.
   * Queries user profile at `GET https://www.remilia.net/api/v1/me`.
   * Saves `UserCorrelation` in SQLite with `access_token`, `refresh_token`, `token_expires_at`, and profile in `extra_data`.
   * Notifies user on Telegram and renders an HTML success screen.
4. **Automatic Renewal:**
   * `get_valid_access_token()` in `app/oauth.py` detects if `access_token` is expired and utilizes `refresh_token` with transparent rotation.

---

## 💬 Telegram Commands

* `/login`: Initiates authentication with RemiliaNET.
* `/status`: Displays linked account status, Remilia handle, and session health.
* `/lang [es|en|ru]` (or `/language`, `/idioma`): Changes group or DM language (restricted to admins in groups).
* `/echo ["phrase"]` (or replying `/echo` to a message): Adds a silent echo trigger phrase contextual to the chat (restricted to admins in groups).
* `/echolist` (or `/echos`): Lists all active silent echo phrases configured in the chat.
* `/echoremove ["phrase"]` (or `/echorm`, `/echodel`, or replying `/echoremove` to a message): Removes an echo phrase from the chat's list (restricted to admins in groups).
* `/echoclear`: Clears all echo phrases configured in the chat (restricted to admins in groups).
* `/poke <handle>`: Pokes a user on RemiliaNET and logs the event in DB.
  * *Smart resolution:* Accepts Telegram usernames (`@user`), native RemiliaNET handles (`~handle`), or direct replies to messages in groups.
* `/pokestats [handle]`: Detailed poke stats for a group member (sent, received, favorites, nemesis). Accepts `@user`, `~handle`, or reply. Restricted to group interactions.
* `/pokeranking`: Group leaderboard featuring top pokers, most poked, and top rivalries between linked group members.
* `/friend <handle>` (or `/addfriend`): Sends a friend request on RemiliaNET (via `@user`, `~handle`, or replying to a message) and notifies the recipient in DM with Accept/Reject buttons.
* `/beetleranking` (or `/beetleboard`): Beetlegame leaderboard for group members (total beetles, unique species/cards, level, and XP).
* `/beetle [handle]` (or `/beetlestats`): Detailed Beetlegame profile showcasing vitrine, hammers, durability, and botanical garden. Accepts `@user`, `~handle`, or reply.
* `/help` (or `/ayuda`): Shows the complete commands reference.
* `/logout`: Unlinks account and deletes stored session tokens.

---

## 📋 Rules & Best Practices for Future Agents

1. **Package Management:**
   * All Python interactions must use **`uv`** (`uv pip install ...`, `uv run ...`).
   * Maintain `packages = ["app"]` under `[tool.hatch.build.targets.wheel]` in `pyproject.toml`.
2. **Database Extensibility:**
   * For new metrics, inventories (such as Beetlegame), or extra Remilia data, use the `extra_data` (JSON) column in `UserCorrelation` before introducing database migrations.
   * Chat settings (e.g. language preferences) are persisted in the `ChatSettings` table.
   * Chat-specific echo phrases are persisted in the `EchoPhrase` table.
3. **Credentials Handling:**
   * Never hardcode tokens or client IDs. Always retrieve configuration via `settings` in `app/config.py`.
4. **Concurrent Processes:**
   * The Telegram bot and web server run in the same asyncio event loop inside `app/main.py`. Keep all I/O strictly asynchronous (`httpx.AsyncClient`, SQLAlchemy async sessions).
5. **Language & Localization Policy (i18n):**
   * **All code, variable names, function/method names, class names, comments (`#`), docstrings, log messages, documentation, and agent context files must strictly be in English.**
   * **User-facing bot messages are managed via `app/i18n/`**.
   * Handlers receive `lang: str` automatically injected by `I18nMiddleware` and look up strings with `t("key.path", lang, **kwargs)`.
   * Default fallback language is English (`en`), with full support for Spanish (`es`) and Russian (`ru`). If a translation key is missing in the target language, `t()` transparently falls back to English (`en`).
6. **Anti-Spam & Rate Limiting:**
   * Handled by `AntiSpamMiddleware` in `app/anti_spam.py` running before handler dispatch.
   * Duplicate command spam (e.g. repeated `/poke` without arguments) is suppressed for 5 seconds.
   * Minimum 1.5s interval enforced between distinct commands per user in a chat; bursts (>4 commands in 3s) trigger a 10s lockout.
   * `anti_spam_manager.is_poke_in_cooldown()` suppresses repeated poke attempts to targets currently in cooldown without hitting RemiliaNET API or generating chat error noise.

---

## 🌐 Step-by-Step Guide: How to Add a New Language

Adding a new language (e.g. Portuguese `pt`) takes only 2 steps and zero handler modifications:

### Step 1: Create the translation catalog file
Create `app/i18n/locales/<lang_code>.py` (e.g. `app/i18n/locales/pt.py`) containing the `MESSAGES` dictionary. Use `app/i18n/locales/en.py` or `es.py` as a template for all required keys:

```python
# app/i18n/locales/pt.py

MESSAGES: dict[str, str] = {
    # Auth & Session
    "auth.help": "<code>remibot - remilianet telegram bot\n\n...</code>",
    "auth.login_dm_prompt": "<code>vincular conta remilianet (expira em 15m):</code>",
    "auth.login_button_dm": "Entrar no RemiliaNET",
    # ... all keys mapped to the new language
}
```

### Step 2: Register the locale in `app/i18n/locales/__init__.py`
Import the new catalog and register it in `SUPPORTED_LOCALES` and `LOCALES`:

```python
# app/i18n/locales/__init__.py

from app.i18n.locales.en import MESSAGES as EN_MESSAGES
from app.i18n.locales.es import MESSAGES as ES_MESSAGES
from app.i18n.locales.pt import MESSAGES as PT_MESSAGES  # 1. Import catalog

DEFAULT_LOCALE = "en"

SUPPORTED_LOCALES: dict[str, str] = {
    "es": "Español",
    "en": "English",
    "pt": "Português",  # 2. Add code and display name
}

LOCALES: dict[str, dict[str, Any]] = {
    "es": ES_MESSAGES,
    "en": EN_MESSAGES,
    "pt": PT_MESSAGES,  # 3. Register dictionary
}
```

### What happens automatically:
* `/lang` will immediately accept the new language (`/lang pt`), validate it, and include it in usage messages (`usage: /lang <es | en | pt>`).
* In groups, admins can select it; in private DMs, any user can set it (otherwise it defaults to English `en`).
* If any translation key is temporarily omitted in the new language catalog, `t()` automatically falls back to English (`en`) so the bot never crashes or outputs blank messages.
