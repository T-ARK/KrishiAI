"""Multilingual language metadata helper for all 10 supported Indian languages."""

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


def get_language_display_name(lang_code: str) -> str:
    meta = LANGUAGE_METADATA.get(lang_code, LANGUAGE_METADATA["en"])
    return f"{meta['name']} ({meta['native_name']})"
