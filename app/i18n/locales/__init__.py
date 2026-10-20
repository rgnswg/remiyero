from typing import Any
from app.i18n.locales.en import MESSAGES as EN_MESSAGES
from app.i18n.locales.es import MESSAGES as ES_MESSAGES

DEFAULT_LOCALE = "es"

SUPPORTED_LOCALES: dict[str, str] = {
    "es": "Español",
    "en": "English",
}

LOCALES: dict[str, dict[str, Any]] = {
    "es": ES_MESSAGES,
    "en": EN_MESSAGES,
}

__all__ = [
    "DEFAULT_LOCALE",
    "SUPPORTED_LOCALES",
    "LOCALES",
]
