import logging
from aiogram import Bot, Dispatcher

from app.config import settings
from app.handlers import setup_routers

logger = logging.getLogger("remibot.bot")

bot = Bot(token=settings.telegram_bot_token)
dp = Dispatcher()

# Register all modular routers
setup_routers(dp)

__all__ = ["bot", "dp"]
