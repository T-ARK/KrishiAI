"""Supabase Auth, PostgREST, pgvector RPC, and Storage integration client.

Executes all database reads/writes and storage uploads under the caller's
verified Supabase Auth JWT and publishable key so PostgreSQL Row-Level Security
enforces strict per-farmer data isolation without exposing any secret keys.
"""

from datetime import date, datetime
import hashlib
import logging
import re
import threading
import time
from typing import Any, Optional

from fastapi import HTTPException, status
import httpx

from app.core.config import get_settings
from app.core.security_log import log_security_event

logger = logging.getLogger(__name__)

SAFE_USER_SELECT_COLUMNS = (
    "id,auth_user_id,name,email,state,district,"
    "preferred_language,is_onboarded,token_version,created_at,updated_at"
)

_TOKEN_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_TOKEN_CACHE_LOCK = threading.Lock()
_CACHE_TTL_SECONDS = 15.0
_MAX_TOKEN_CACHE_ENTRIES = 2048
_CLIENT: Optional[httpx.Client] = None


def _get_client() -> httpx.Client:
    global _CLIENT
    if _CLIENT is None or _CLIENT.is_closed:
        _CLIENT = httpx.Client(timeout=12.0)
    return _CLIENT


def _base_url() -> str:
    return get_settings().SUPABASE_URL.strip().rstrip("/")


def _pub_key() -> str:
    return get_settings().SUPABASE_PUBLISHABLE_KEY.strip()


def _token_cache_key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _headers(
    token: Optional[str] = None,
    prefer: Optional[str] = None,
    extra: Optional[dict[str, str]] = None,
) -> dict[str, str]:
    """Build Supabase headers using apikey only for unauthenticated calls and Bearer for user JWTs."""
    key = _pub_key()
    headers = {"apikey": key}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if prefer:
        headers["Prefer"] = prefer
    if extra:
        headers.update(extra)
    return headers


def _jsonable(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


def _raise_for_supabase_error(resp: httpx.Response, action: str) -> None:
    if resp.status_code < 400:
        return
    if resp.status_code in (401, 403):
        log_security_event(
            "upstream_auth_denied",
            level=logging.WARNING,
            status_code=resp.status_code,
            reason=f"supabase_{action}",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Supabase session is invalid or unauthorized for this record.",
        )
    logger.warning("Supabase %s failed with HTTP %s.", action, resp.status_code)
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Upstream data service could not complete the request. Please try again.",
    )


def is_supabase_user(user: Any) -> bool:
    """Return True when the current request authenticated with a live Supabase JWT."""
    return bool(
        getattr(user, "_supabase_token", None)
        and getattr(user, "_auth_user_id", None)
        and getattr(user, "_supabase_user_id", None)
    )


def sb_user_context(user: Any) -> tuple[str, str, int]:
    """Return (jwt_token, auth_user_uuid, public_users_int_id) for an authenticated Supabase user."""
    return (
        getattr(user, "_supabase_token"),
        getattr(user, "_auth_user_id"),
        int(getattr(user, "_supabase_user_id")),
    )


def sb_sign_in_password(identifier: str, password: str) -> Optional[dict[str, Any]]:
    """Authenticate an email and password against Supabase Auth."""
    settings = get_settings()
    if not settings.is_supabase_enabled:
        return None
    email = identifier.strip().lower()
    try:
        resp = _get_client().post(
            f"{_base_url()}/auth/v1/token",
            params={"grant_type": "password"},
            headers=_headers(),
            json={"email": email, "password": password},
        )
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code == 400:
            body = resp.json() or {}
            err_code = str(body.get("error_code") or "").lower()
            err_msg = str(body.get("msg") or body.get("error_description") or "").lower()
            if err_code == "email_not_confirmed" or "email not confirmed" in err_msg:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Email not confirmed. Please enter the verification code sent to your inbox before signing in.",
                )
    except HTTPException:
        raise
    except Exception:
        return None
    return None


def sb_verify_token(token: str) -> Optional[dict[str, Any]]:
    """Validate a Supabase Auth JWT via /auth/v1/user with a brief TTL cache."""
    settings = get_settings()
    if not settings.is_supabase_enabled or not token:
        return None

    cache_key = _token_cache_key(token)
    now = time.monotonic()
    with _TOKEN_CACHE_LOCK:
        cached = _TOKEN_CACHE.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]
        if cached:
            _TOKEN_CACHE.pop(cache_key, None)

    try:
        resp = _get_client().get(
            f"{_base_url()}/auth/v1/user",
            headers=_headers(token=token),
        )
        if resp.status_code == 200:
            data = resp.json()
            expires_at = time.monotonic() + _CACHE_TTL_SECONDS
            with _TOKEN_CACHE_LOCK:
                if len(_TOKEN_CACHE) >= _MAX_TOKEN_CACHE_ENTRIES:
                    expired_keys = [k for k, (exp, _) in _TOKEN_CACHE.items() if exp <= now]
                    for k in expired_keys:
                        _TOKEN_CACHE.pop(k, None)
                    while len(_TOKEN_CACHE) >= _MAX_TOKEN_CACHE_ENTRIES:
                        oldest_key = next(iter(_TOKEN_CACHE), None)
                        if oldest_key is None:
                            break
                        _TOKEN_CACHE.pop(oldest_key, None)
                _TOKEN_CACHE[cache_key] = (expires_at, data)
            return data
        with _TOKEN_CACHE_LOCK:
            _TOKEN_CACHE.pop(cache_key, None)
    except Exception:
        return None
    return None


def sb_invalidate_token(token: str) -> None:
    """Clear local verification cache and request Supabase Auth session logout."""
    with _TOKEN_CACHE_LOCK:
        _TOKEN_CACHE.pop(_token_cache_key(token), None)
    settings = get_settings()
    if not settings.is_supabase_enabled:
        return
    try:
        _get_client().post(
            f"{_base_url()}/auth/v1/logout",
            headers=_headers(token=token),
        )
    except Exception:
        pass


def _request(method: str, path: str, action: str, **kwargs: Any) -> httpx.Response:
    try:
        resp = _get_client().request(method, f"{_base_url()}{path}", **kwargs)
    except httpx.RequestError as exc:
        logger.warning("Supabase network error during %s (%s).", action, type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Upstream data service is temporarily unavailable.",
        ) from exc
    _raise_for_supabase_error(resp, action)
    return resp


def sb_select(
    table: str,
    token: str,
    params: Optional[dict[str, Any]] = None,
) -> list[dict[str, Any]]:
    default_select = SAFE_USER_SELECT_COLUMNS if table == "users" else "*"
    query_params = {"select": default_select}
    if params:
        query_params.update({k: str(v) for k, v in params.items() if v is not None})
    resp = _request(
        "GET",
        f"/rest/v1/{table}",
        f"select:{table}",
        headers=_headers(token=token),
        params=query_params,
    )
    data = resp.json()
    return data if isinstance(data, list) else []


def sb_select_one(
    table: str,
    token: str,
    params: Optional[dict[str, Any]] = None,
) -> Optional[dict[str, Any]]:
    merged = dict(params or {})
    merged["limit"] = "1"
    rows = sb_select(table, token, merged)
    return rows[0] if rows else None


def sb_insert(
    table: str,
    token: str,
    payload: dict[str, Any],
    on_conflict: Optional[str] = None,
) -> dict[str, Any]:
    prefer = "return=representation"
    params: dict[str, str] = {}
    if on_conflict:
        prefer = f"resolution=merge-duplicates,{prefer}"
        params["on_conflict"] = on_conflict
    resp = _request(
        "POST",
        f"/rest/v1/{table}",
        f"insert:{table}",
        headers=_headers(token=token, prefer=prefer),
        params=params or None,
        json=_jsonable(payload),
    )
    rows = resp.json()
    return rows[0] if isinstance(rows, list) and rows else rows


def sb_patch(
    table: str,
    token: str,
    match_params: dict[str, Any],
    payload: dict[str, Any],
) -> list[dict[str, Any]]:
    resp = _request(
        "PATCH",
        f"/rest/v1/{table}",
        f"patch:{table}",
        headers=_headers(token=token, prefer="return=representation"),
        params={k: str(v) for k, v in match_params.items()},
        json=_jsonable(payload),
    )
    data = resp.json()
    return data if isinstance(data, list) else []


def sb_delete(
    table: str,
    token: str,
    match_params: dict[str, Any],
) -> list[dict[str, Any]]:
    resp = _request(
        "DELETE",
        f"/rest/v1/{table}",
        f"delete:{table}",
        headers=_headers(token=token, prefer="return=representation"),
        params={k: str(v) for k, v in match_params.items()},
    )
    data = resp.json()
    return data if isinstance(data, list) else []


def sb_rpc(fn_name: str, token: str, payload: dict[str, Any]) -> Any:
    resp = _request(
        "POST",
        f"/rest/v1/rpc/{fn_name}",
        f"rpc:{fn_name}",
        headers=_headers(token=token),
        json=_jsonable(payload),
    )
    return resp.json()


def sb_create_signed_url(
    token: str,
    object_path: str,
    expires_in: int = 3600,
) -> Optional[str]:
    """Generate a private time-limited signed URL for a Supabase Storage object."""
    settings = get_settings()
    if not settings.is_supabase_enabled or not object_path:
        return None
    bucket = settings.SUPABASE_STORAGE_BUCKET.strip() or "plant-images"
    clean_path = object_path.lstrip("/")
    try:
        resp = _get_client().post(
            f"{_base_url()}/storage/v1/object/sign/{bucket}/{clean_path}",
            headers=_headers(token=token),
            json={"expiresIn": int(expires_in)},
        )
        if resp.status_code == 200:
            signed_rel = (resp.json() or {}).get("signedURL") or ""
            if signed_rel.startswith("http"):
                return signed_rel
            if signed_rel.startswith("/storage/v1"):
                return f"{_base_url()}{signed_rel}"
            if signed_rel.startswith("/"):
                return f"{_base_url()}/storage/v1{signed_rel}"
    except Exception:
        return None
    return None


def sb_resign_storage_url(token: str, url: Optional[str], expires_in: int = 3600) -> Optional[str]:
    """Re-sign stored Supabase storage URLs so private bucket objects stay accessible in history."""
    if not url:
        return url
    bucket = get_settings().SUPABASE_STORAGE_BUCKET.strip() or "plant-images"
    match = re.search(rf"/storage/v1/object/(?:sign|public)/{re.escape(bucket)}/([^?]+)", url)
    if match:
        signed = sb_create_signed_url(token, match.group(1), expires_in=expires_in)
        if signed:
            return signed
    return url


def sb_upload_plant_image(
    token: str,
    auth_user_id: str,
    safe_filename: str,
    clean_jpeg_bytes: bytes,
    content_type: Optional[str] = None,
) -> Optional[str]:
    """Upload EXIF-stripped JPEG bytes to user-scoped private Supabase Storage and return a signed URL."""
    settings = get_settings()
    if not settings.is_supabase_enabled:
        return None
    bucket = settings.SUPABASE_STORAGE_BUCKET.strip() or "plant-images"
    object_path = f"{auth_user_id}/{safe_filename}"
    try:
        resp = _get_client().post(
            f"{_base_url()}/storage/v1/object/{bucket}/{object_path}",
            headers=_headers(
                token=token,
                extra={
                    "x-upsert": "true",
                    "Content-Type": "image/jpeg",
                },
            ),
            content=clean_jpeg_bytes,
        )
        if resp.status_code in (200, 201):
            return sb_create_signed_url(token, object_path, expires_in=3600)
    except Exception:
        return None
    return None
