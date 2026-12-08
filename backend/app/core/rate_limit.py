"""API rate limiting configuration via slowapi with per-IP and per-user keys."""

import time

from fastapi import Request
import jwt
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings

settings = get_settings()


def get_client_ip(request: Request) -> str:
    """Resolve the client IP address (honoring proxy headers when enabled on uvicorn)."""
    return get_remote_address(request) or "unknown"


def get_user_or_ip_key(request: Request) -> str:
    """Rate-limit key scoped to verified authenticated user ID, falling back to client IP."""
    active_settings = get_settings()
    auth_header = request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        if token:
            try:
                payload = jwt.decode(token, active_settings.SECRET_KEY, algorithms=["HS256"])
                sub = payload.get("sub")
                if sub:
                    return f"user:{sub}"
            except jwt.InvalidTokenError:
                if active_settings.is_supabase_enabled:
                    from app.services.supabase_rest import _TOKEN_CACHE, _token_cache_key

                    cached = _TOKEN_CACHE.get(_token_cache_key(token))
                    if cached and cached[0] > time.monotonic() and cached[1].get("id"):
                        return f"sb:{cached[1]['id']}"
    return f"ip:{get_client_ip(request)}"


def ai_rate_limit() -> str:
    """Return configured AI endpoint rate limit dynamically."""
    return get_settings().RATE_LIMIT_AI


limiter = Limiter(
    key_func=get_client_ip,
    default_limits=[settings.RATE_LIMIT_DEFAULT],
)
