"""Core application configuration loaded from environment variables."""

from functools import lru_cache
from ipaddress import ip_address, ip_network
import os
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent
ROOT_DIR = BASE_DIR.parent
DEFAULT_DEV_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
DEFAULT_TRUSTED_PROXY_IPS = "127.0.0.1,::1"
CLOUD_PRIVATE_PROXY_CIDRS = (
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",
    "fc00::/7",
)


class Settings(BaseSettings):
    """Application settings sourced strictly from environment variables."""

    APP_NAME: str = "KrishiAI"
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "dev-insecure-change-me-before-production-deployment-krishiai"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    CORS_ORIGINS: str = DEFAULT_DEV_CORS_ORIGINS
    RENDER_EXTERNAL_URL: str = ""
    TRUSTED_PROXY_IPS: str = DEFAULT_TRUSTED_PROXY_IPS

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
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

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

    @field_validator("CORS_ORIGINS")
    @classmethod
    def reject_wildcard_cors(cls, v: str) -> str:
        origins = [origin.strip() for origin in v.split(",") if origin.strip()]
        if "*" in origins:
            raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS.")
        return v

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    @property
    def cors_origins_list(self) -> List[str]:
        raw_cors = self.CORS_ORIGINS.strip()
        if self.is_production and raw_cors == DEFAULT_DEV_CORS_ORIGINS:
            origins: List[str] = []
        else:
            origins = [origin.strip().rstrip("/") for origin in raw_cors.split(",") if origin.strip()]
        if "*" in origins:
            raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS.")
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
    def is_managed_cloud_runtime(self) -> bool:
        return bool(
            self.RENDER_EXTERNAL_URL.strip()
            or os.getenv("RENDER")
            or os.getenv("K_SERVICE")
            or os.getenv("FLY_APP_NAME")
            or os.getenv("RAILWAY_ENVIRONMENT")
        )

    def is_trusted_proxy(self, host: str) -> bool:
        if not host:
            return False
        try:
            address = ip_address(host)
        except ValueError:
            return False
        entries = [raw.strip() for raw in self.TRUSTED_PROXY_IPS.split(",") if raw.strip()]
        if self.TRUSTED_PROXY_IPS.strip() == DEFAULT_TRUSTED_PROXY_IPS and self.is_managed_cloud_runtime:
            entries.extend(CLOUD_PRIVATE_PROXY_CIDRS)
        for entry in entries:
            try:
                network = ip_network(entry if "/" in entry else f"{entry}/{address.max_prefixlen}", strict=False)
                if address in network:
                    return True
            except ValueError:
                continue
        return False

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
