"""Core application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent
ROOT_DIR = BASE_DIR.parent


class Settings(BaseSettings):
    """Application settings sourced strictly from environment variables."""

    APP_NAME: str = "KrishiAI"
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "dev-insecure-change-me-before-production-deployment-krishiai"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    RENDER_EXTERNAL_URL: str = ""

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'krishiai_local.db').as_posix()}"
    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "plant-images"

    AI_PROVIDER: str = "auto"  # auto | groq | gemini | openai | offline
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_FALLBACK_MODEL: str = "openai/gpt-oss-20b"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_EMBEDDING_MODEL: str = "text-embedding-004"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    WEATHER_PROVIDER: str = "open_meteo"
    OPENWEATHER_API_KEY: str = ""

    DATA_GOV_API_KEY: str = ""
    DATA_GOV_RESOURCE_ID: str = "9ef84268-d588-465a-a308-a864a43d0070"

    MAX_UPLOAD_SIZE_MB: int = 5
    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    STATIC_FRONTEND_DIR: str = ""
    RATE_LIMIT_DEFAULT: str = "120/minute"
    RATE_LIMIT_AI: str = "20/minute"

    model_config = SettingsConfigDict(
        env_file=[str(ROOT_DIR / ".env"), str(BASE_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [origin.strip().rstrip("/") for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        if self.RENDER_EXTERNAL_URL.strip():
            ext = self.RENDER_EXTERNAL_URL.strip().rstrip("/")
            if ext not in origins:
                origins.append(ext)
        return origins

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith(("postgresql", "postgres://"))

    @property
    def is_supabase_enabled(self) -> bool:
        return bool(self.SUPABASE_URL.strip() and self.SUPABASE_PUBLISHABLE_KEY.strip())

    @property
    def locales_dir(self) -> Path:
        candidate = ROOT_DIR / "locales"
        if candidate.exists():
            return candidate
        return Path("/locales")

    @property
    def resolved_static_frontend_dir(self) -> Path | None:
        candidates = []
        if self.STATIC_FRONTEND_DIR.strip():
            candidates.append(Path(self.STATIC_FRONTEND_DIR.strip()))
        candidates.extend([BASE_DIR / "static_frontend", ROOT_DIR / "frontend" / "dist"])
        for candidate in candidates:
            if (candidate / "index.html").exists():
                return candidate
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
