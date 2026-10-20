import logging
from aiogram import Bot, Dispatcher

from app.anti_spam import AntiSpamMiddleware
from app.config import settings
from app.handlers import setup_routers
from app.i18n import I18nMiddleware

logger = logging.getLogger("remibot.bot")

bot = Bot(token=settings.telegram_bot_token)
dp = Dispatcher()

# Register global anti-spam middleware (runs first to drop command spam)
dp.message.middleware(AntiSpamMiddleware())

# Register global i18n middleware
dp.message.middleware(I18nMiddleware())
dp.callback_query.middleware(I18nMiddleware())

# Register all modular routers
setup_routers(dp)

__all__ = ["bot", "dp"]
