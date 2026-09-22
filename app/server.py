from datetime import datetime, timedelta, timezone
import html
import logging
from fastapi import FastAPI, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy import select

from app.bot import bot
from app.database import get_db_session
from app.models import OAuthSession, UserCorrelation
from app.oauth import exchange_code_for_tokens, fetch_user_profile

logger = logging.getLogger("remibot.server")

app = FastAPI(title="Remibot OAuth Server")


SUCCESS_HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>RemiliaNET</title>
    <style>
        body {{
            font-family: monospace;
            text-align: center;
            margin-top: 15vh;
            background-color: #ffffff;
            color: #000000;
        }}
        .beetle {{
            font-size: 48px;
            margin-bottom: 15px;
        }}
        h1 {{
            font-size: 20px;
            font-weight: normal;
            margin-bottom: 10px;
        }}
        p {{
            font-size: 14px;
            color: #555555;
        }}
    </style>
</head>
<body>
    <div class="beetle">🪲</div>
    <h1>Usuario de RemiliaNet Vinculado con éxito</h1>
    <p>~{handle}</p>
</body>
</html>
"""

ERROR_HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Error de Autenticación</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: #0d1117;
            color: #c9d1d9;
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100vh;
            margin: 0;
        }}
        .card {{
            background-color: #161b22;
            border: 1px solid #f85149;
            border-radius: 12px;
            padding: 32px;
            text-align: center;
            max-width: 420px;
        }}
        .badge {{ font-size: 48px; margin-bottom: 16px; }}
        h1 {{ font-size: 22px; margin-bottom: 8px; color: #f85149; }}
        p {{ font-size: 14px; color: #8b949e; line-height: 1.5; }}
    </style>
</head>
<body>
    <div class="card">
        <div class="badge">⚠️</div>
        <h1>Error al autenticar</h1>
        <p>{message}</p>
        <p>Por favor, intentá iniciar sesión nuevamente desde Telegram con /login.</p>
    </div>
</body>
</html>
"""


@app.get("/")
async def root():
    return {"status": "ok", "app": "Remibot OAuth Server"}


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.get("/callback", response_class=HTMLResponse)
async def oauth_callback(
    code: str | None = Query(None),
    state: str | None = Query(None),
    error: str | None = Query(None),
    error_description: str | None = Query(None)
):
    if error:
        logger.warning(f"OAuth error reportado por Remilia: {error} - {error_description}")
        return HTMLResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=ERROR_HTML_TEMPLATE.format(message=f"{error}: {error_description or 'Acceso denegado'}")
        )

    if not code or not state:
        return HTMLResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=ERROR_HTML_TEMPLATE.format(message="Parámetros inválidos recibidos en la respuesta.")
        )

    async with get_db_session() as session:
        # 1. Validate state and retrieve session
        stmt = select(OAuthSession).where(OAuthSession.state == state)
        result = await session.execute(stmt)
        oauth_session = result.scalar_one_or_none()

        if not oauth_session:
            return HTMLResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content=ERROR_HTML_TEMPLATE.format(message="Sesión no encontrada o token de estado inválido (posible CSRF).")
            )

        now = datetime.now(timezone.utc)
        expires_at = oauth_session.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at < now:
            await session.delete(oauth_session)
            return HTMLResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content=ERROR_HTML_TEMPLATE.format(message="La sesión de inicio de sesión ha expirado.")
            )

        telegram_id = oauth_session.telegram_id
        code_verifier = oauth_session.code_verifier

        # Delete temporary session to prevent replay attacks
        await session.delete(oauth_session)

        # 2. Exchange authorization_code for tokens
        try:
            tokens = await exchange_code_for_tokens(code=code, code_verifier=code_verifier)
            access_token = tokens["access_token"]
            refresh_token = tokens.get("refresh_token")
            expires_in = tokens.get("expires_in", 300)
            token_expires_at = now + timedelta(seconds=expires_in)
        except Exception as e:
            logger.error(f"Error en intercambio de tokens: {e}", exc_info=True)
            return HTMLResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content=ERROR_HTML_TEMPLATE.format(message="Error al intercambiar el código con RemiliaNET.")
            )

        # 3. Fetch user profile from GET /api/v1/me
        try:
            profile_data = await fetch_user_profile(access_token)
        except Exception as e:
            logger.error(f"Error al obtener perfil de Remilia: {e}", exc_info=True)
            return HTMLResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content=ERROR_HTML_TEMPLATE.format(message="Error al consultar el perfil en RemiliaNET.")
            )

        user_info = profile_data.get("user", profile_data)
        remilia_handle = user_info.get("username") or user_info.get("handle") or "usuario"
        remilia_display_name = user_info.get("displayName") or user_info.get("display_name")

        # 4. Upsert correlation in database with stored tokens
        stmt_corr = select(UserCorrelation).where(UserCorrelation.telegram_id == telegram_id)
        result_corr = await session.execute(stmt_corr)
        correlation = result_corr.scalar_one_or_none()

        extra_meta = {
            "raw_profile": profile_data,
            "token_scope": tokens.get("scope"),
        }

        # Fetch fresh Telegram info (username, first name)
        try:
            tg_chat = await bot.get_chat(telegram_id)
            tg_username = tg_chat.username.lower() if tg_chat.username else None
            tg_first_name = tg_chat.first_name
        except Exception:
            tg_username = None
            tg_first_name = None

        if not correlation:
            correlation = UserCorrelation(
                telegram_id=telegram_id,
                telegram_username=tg_username,
                telegram_first_name=tg_first_name,
                remilia_handle=remilia_handle,
                remilia_display_name=remilia_display_name,
                access_token=access_token,
                refresh_token=refresh_token,
                token_expires_at=token_expires_at,
                extra_data=extra_meta
            )
            session.add(correlation)
        else:
            if tg_username:
                correlation.telegram_username = tg_username
            if tg_first_name:
                correlation.telegram_first_name = tg_first_name
            correlation.remilia_handle = remilia_handle
            correlation.remilia_display_name = remilia_display_name
            correlation.access_token = access_token
            correlation.refresh_token = refresh_token
            correlation.token_expires_at = token_expires_at

            extra = dict(correlation.extra_data) if correlation.extra_data else {}
            extra.update(extra_meta)
            correlation.extra_data = extra

    # 5. Console debug output
    print("\n" + "=" * 65)
    print("✨ [DEBUG / NUEVA VINCULACIÓN CON SESIÓN PERSISTENTE]")
    print(f"   • Telegram ID:        {telegram_id}")
    print(f"   • Remilia Handle:     @{remilia_handle}")
    print(f"   • Remilia Nombre:     {remilia_display_name or 'N/A'}")
    print(f"   • Refresh Token:      {'Almacenado' if refresh_token else 'No provisto'}")
    print("=" * 65 + "\n")

    # 6. Notify user via private message on Telegram
    try:
        r_handle_esc = html.escape(remilia_handle)
        r_name_esc = html.escape(remilia_display_name or "N/A")
        await bot.send_message(
            chat_id=telegram_id,
            text=(
                "🎉 <b>cuenta vinculada con éxito</b> (˶ᵔ ᵕ ᵔ˶)\n"
                "──────────────────────────\n"
                f"• <b>remilia:</b> <code>~{r_handle_esc}</code> ({r_name_esc})\n\n"
                "tu sesión quedó guardada de forma permanente para usar <code>/poke</code> y <code>/beetle</code> en el grupo (•̀ᴗ•́)و"
            ),
            parse_mode="HTML"
        )
    except Exception as e:
        logger.warning(f"Could not send confirmation message on Telegram to user {telegram_id}: {e}")

    return HTMLResponse(
        status_code=status.HTTP_200_OK,
        content=SUCCESS_HTML_TEMPLATE.format(handle=remilia_handle)
    )
