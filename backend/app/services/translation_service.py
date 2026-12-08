"""Dynamic translation support across all 10 supported Indian languages with caching."""

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import re
from typing import Iterable

import httpx

from app.services.i18n_service import LANGUAGE_METADATA

BUILTIN_CORE_LANGS = {"en", "hi", "ml"}
MAX_TRANSLATE_CHARS = 480


def normalize_language_code(lang: str | None) -> str:
    code = (lang or "en").strip().lower()
    return code if code in LANGUAGE_METADATA else "en"


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


@lru_cache(maxsize=1024)
def translate_from_english(text: str, target_lang: str) -> str:
    """Translate short advisory text from English into any supported Indian language cleanly."""
    lang = normalize_language_code(target_lang)
    cleaned = _clean_text(text)
    if not cleaned or lang == "en":
        return cleaned

    chunk = cleaned[:MAX_TRANSLATE_CHARS]
    try:
        resp = httpx.get(
            "https://api.mymemory.translated.net/get",
            params={"q": chunk, "langpair": f"en|{lang}"},
            timeout=4.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            if int(data.get("responseStatus", 0) or 0) == 200:
                translated = (data.get("responseData") or {}).get("translatedText")
                if translated and isinstance(translated, str) and "MYMEMORY WARNING" not in translated.upper():
                    return translated.strip()
    except Exception:
        pass
    return cleaned


def translate_list_from_english(items: Iterable[str], target_lang: str) -> list[str]:
    """Translate a small list of strings concurrently, preserving order and safe fallback."""
    texts = [t for t in items if t]
    lang = normalize_language_code(target_lang)
    if not texts or lang == "en":
        return texts
    if len(texts) == 1:
        return [translate_from_english(texts[0], lang)]
    with ThreadPoolExecutor(max_workers=min(4, len(texts))) as pool:
        return list(pool.map(lambda s: translate_from_english(s, lang), texts))
