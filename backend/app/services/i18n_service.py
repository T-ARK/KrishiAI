"""Multilingual helper loading centralized /locales/*.json definitions."""

from functools import lru_cache
import json
from typing import Any

from app.core.config import get_settings

LANGUAGE_METADATA = {
    "en": {"name": "English", "native_name": "English", "speech_code": "en-IN"},
    "hi": {"name": "Hindi", "native_name": "हिन्दी", "speech_code": "hi-IN"},
    "ml": {"name": "Malayalam", "native_name": "മലയാളം", "speech_code": "ml-IN"},
    "ta": {"name": "Tamil", "native_name": "தமிழ்", "speech_code": "ta-IN"},
    "te": {"name": "Telugu", "native_name": "తెలుగు", "speech_code": "te-IN"},
    "kn": {"name": "Kannada", "native_name": "ಕನ್ನಡ", "speech_code": "kn-IN"},
    "mr": {"name": "Marathi", "native_name": "मराठी", "speech_code": "mr-IN"},
    "bn": {"name": "Bengali", "native_name": "বাংলা", "speech_code": "bn-IN"},
    "pa": {"name": "Punjabi", "native_name": "ਪੰਜਾਬੀ", "speech_code": "pa-IN"},
    "gu": {"name": "Gujarati", "native_name": "ગુજરાતી", "speech_code": "gu-IN"},
}


@lru_cache(maxsize=16)
def load_locale(lang_code: str) -> dict[str, Any]:
    settings = get_settings()
    code = lang_code if lang_code in LANGUAGE_METADATA else "en"
    path = settings.locales_dir / f"{code}.json"
    if not path.exists():
        path = settings.locales_dir / "en.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def get_language_display_name(lang_code: str) -> str:
    meta = LANGUAGE_METADATA.get(lang_code, LANGUAGE_METADATA["en"])
    return f"{meta['name']} ({meta['native_name']})"
