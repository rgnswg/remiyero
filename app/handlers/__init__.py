from aiogram import Dispatcher

from app.handlers.auth import router as auth_router
from app.handlers.lang import router as lang_router
from app.handlers.pokes import router as pokes_router
from app.handlers.beetle import router as beetle_router
from app.handlers.friends import router as friends_router
from app.handlers.echo import router as echo_router


def setup_routers(dp: Dispatcher) -> None:
    """
    Registers all modular routers in the Aiogram Dispatcher.
    The echo router is registered last as it intercepts arbitrary text messages.
    """
    dp.include_router(auth_router)
    dp.include_router(lang_router)
    dp.include_router(pokes_router)
    dp.include_router(beetle_router)
    dp.include_router(friends_router)
    dp.include_router(echo_router)


__all__ = [
    "setup_routers",
    "auth_router",
    "lang_router",
    "pokes_router",
    "beetle_router",
    "friends_router",
    "echo_router",
]
