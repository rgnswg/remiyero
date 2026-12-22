import asyncio
import logging
import sys
import uvicorn

from app.bot import bot, dp
from app.config import settings
from app.database import init_db
from app.oauth import close_http_client
from app.server import app as web_app

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

logger = logging.getLogger("remibot.main")


async def run_server(server: uvicorn.Server) -> None:
    """Runs FastAPI/Uvicorn web server."""
    await server.serve()


async def main() -> None:
    logger.info("Iniciando Remibot...")

    # 1. Initialize database
    logger.info("Inicializando base de datos SQLite...")
    await init_db()
    logger.info("Base de datos lista.")

    # 2. Configure Uvicorn
    uvicorn_config = uvicorn.Config(
        app=web_app,
        host=settings.server_host,
        port=settings.server_port,
        log_level="warning",  # keep console output clean
        access_log=False
    )
    server = uvicorn.Server(uvicorn_config)

    logger.info(f"Servidor OAuth callback escuchando en http://{settings.server_host}:{settings.server_port}")
    logger.info(f"Redirect URI configurado: {settings.remilia_redirect_uri}")

    # 3. Start web server and Telegram bot concurrently
    server_task = asyncio.create_task(run_server(server))
    bot_task = asyncio.create_task(dp.start_polling(bot))

    bot_info = await bot.get_me()
    logger.info(f"Bot de Telegram conectado: @{bot_info.username}")
    print("\n" + "=" * 65)
    print(f"🤖 Remibot está activo y listo!")
    print(f"• Bot Telegram: @{bot_info.username}")
    print(f"• Servidor Web: http://{settings.server_host}:{settings.server_port}")
    print("=" * 65 + "\n")

    pending: set[asyncio.Task] = set()
    try:
        # Wait for either task to complete (e.g. bot on SIGINT)
        done, pending = await asyncio.wait(
            [server_task, bot_task],
            return_when=asyncio.FIRST_COMPLETED
        )
    except (asyncio.CancelledError, KeyboardInterrupt):
        logger.info("Interrupción recibida, deteniendo Remibot...")
    finally:
        server.should_exit = True
        # Allow Uvicorn a grace period to shut down cleanly without forced cancellation
        if not server_task.done():
            try:
                await asyncio.wait_for(asyncio.shield(server_task), timeout=1.5)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                server_task.cancel()

        for task in pending:
            if not task.done():
                task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        await close_http_client()
        await bot.session.close()
        logger.info("Remibot detenido correctamente.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
