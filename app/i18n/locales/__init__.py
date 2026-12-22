from typing import Any
from app.i18n.locales.en import MESSAGES as EN_MESSAGES
from app.i18n.locales.es import MESSAGES as ES_MESSAGES
from app.i18n.locales.ru import MESSAGES as RU_MESSAGES

DEFAULT_LOCALE = "en"

SUPPORTED_LOCALES: dict[str, str] = {
    "es": "Español",
    "en": "English",
    "ru": "Русский",
}

LOCALES: dict[str, dict[str, Any]] = {
    "es": ES_MESSAGES,
    "en": EN_MESSAGES,
    "ru": RU_MESSAGES,
}

__all__ = [
    "DEFAULT_LOCALE",
    "SUPPORTED_LOCALES",
    "LOCALES",
]
