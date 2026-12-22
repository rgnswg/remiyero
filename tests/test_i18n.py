import re
from string import Formatter

import pytest

from app.database import get_db_session
from app.i18n import DEFAULT_LOCALE, LOCALES, SUPPORTED_LOCALES, get_chat_language, set_chat_language, t
from tests.conftest import make_tg_user


def _extract_placeholders(template: str) -> set[str]:
    """Returns the set of format field names used in a translation template."""
    return {
        field_name
        for _, field_name, _, _ in Formatter().parse(template)
        if field_name is not None
    }


def test_default_locale_is_english():
    assert DEFAULT_LOCALE == "en"
    assert {"en", "es", "ru"}.issubset(set(SUPPORTED_LOCALES.keys()))
    assert set(SUPPORTED_LOCALES.keys()) == set(LOCALES.keys())


def test_all_locales_have_exact_key_parity():
    base_keys = set(LOCALES[DEFAULT_LOCALE].keys())
    assert len(base_keys) > 0

    for locale_code, catalog in LOCALES.items():
        locale_keys = set(catalog.keys())
        missing = base_keys - locale_keys
        extra = locale_keys - base_keys
        assert not missing, f"Locale '{locale_code}' is missing keys: {sorted(missing)}"
        assert not extra, f"Locale '{locale_code}' has unexpected extra keys: {sorted(extra)}"


def test_all_locales_have_matching_format_placeholders():
    base_catalog = LOCALES[DEFAULT_LOCALE]
    for locale_code, catalog in LOCALES.items():
        for key, base_template in base_catalog.items():
            expected_fields = _extract_placeholders(base_template)
            actual_fields = _extract_placeholders(catalog[key])
            assert actual_fields == expected_fields, (
                f"Placeholder mismatch in locale '{locale_code}' for key '{key}': "
                f"expected {expected_fields}, got {actual_fields}"
            )


def test_all_locale_strings_have_balanced_html_tags():
    tag_pattern = re.compile(r"<(/?)(b|i|code)>")
    for locale_code, catalog in LOCALES.items():
        for key, value in catalog.items():
            stack: list[str] = []
            for closing, tag in tag_pattern.findall(value):
                if not closing:
                    stack.append(tag)
                else:
                    assert stack and stack[-1] == tag, (
                        f"Unbalanced HTML tag </{tag}> in '{locale_code}:{key}'"
                    )
                    stack.pop()
            assert not stack, f"Unclosed HTML tags {stack} in '{locale_code}:{key}'"


def test_t_falls_back_to_english_for_unknown_locale():
    assert t("auth.logout_success", "fr") == LOCALES["en"]["auth.logout_success"]
    assert t("auth.logout_success", None) == LOCALES["en"]["auth.logout_success"]
    assert t("nonexistent.key", "ru") == "nonexistent.key"


@pytest.mark.asyncio
async def test_chat_language_defaults_to_english_and_persists(db_session_factory):
    # Even if user's Telegram client is Spanish, default must be English unless /lang is set
    tg_user = make_tg_user(user_id=42, language_code="es")
    lang = await get_chat_language(chat_id=42, user=tg_user)
    assert lang == "en"

    async with get_db_session() as session:
        await set_chat_language(chat_id=42, lang="ru", session=session)

    assert await get_chat_language(chat_id=42, user=tg_user) == "ru"
