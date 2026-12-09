"""Authentication, password hashing, JWT session verification, signed file URLs, and user isolation."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import re
import secrets
import time
from typing import Optional
from urllib.parse import urlencode

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security_log import log_security_event

bearer_scheme = HTTPBearer(auto_error=False)
ALGORITHM = "HS256"
MAX_BCRYPT_BYTES = 72
SAFE_UPLOAD_FILENAME_RE = re.compile(r"^plant_[a-f0-9]{32}\.jpg$")
_STORED_FILE_PATH_RE = re.compile(r"^/api/files/(plant_[a-f0-9]{32}\.jpg)(?:\?.*)?$")


def hash_password(password: str) -> str:
    """Hash a plaintext password securely with bcrypt (enforcing bcrypt's 72-byte UTF-8 limit)."""
    encoded = password.encode("utf-8")
    if len(encoded) > MAX_BCRYPT_BYTES:
        raise ValueError("Password must not exceed 72 bytes.")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(encoded, salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: Optional[str]) -> bool:
    """Verify a plaintext password against its stored bcrypt hash without crashing on >72-byte or NULL hash."""
    if not password_hash:
        return False
    try:
        encoded = plain_password.encode("utf-8")
        if len(encoded) > MAX_BCRYPT_BYTES:
            return False
        return bcrypt.checkpw(encoded, password_hash.encode("utf-8"))
    except Exception:
        return False


def hash_token(raw_token: str) -> str:
    """One-way SHA-256 hash for reset tokens and revoked token JTIs."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_reset_token() -> str:
    """Generate a URL-safe random token for password reset."""
    return secrets.token_urlsafe(32)


def is_safe_upload_filename(filename: str) -> bool:
    """Return True strictly for randomized plant upload filenames."""
    return bool(SAFE_UPLOAD_FILENAME_RE.fullmatch(filename or ""))


def sign_file_url(filename: str, user_id: int, expires_seconds: int = 3600) -> str:
    """Generate a short-lived HMAC-SHA256 signed URL path for /api/files/{filename}."""
    if not is_safe_upload_filename(filename):
        raise ValueError("Invalid upload filename.")
    exp = int(time.time()) + expires_seconds
    secret = get_settings().SECRET_KEY.encode("utf-8")
    msg = f"{filename}:{int(user_id)}:{exp}".encode("utf-8")
    sig = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    qs = urlencode({"uid": int(user_id), "exp": exp, "sig": sig})
    return f"/api/files/{filename}?{qs}"


def verify_file_signature(filename: str, uid: int, exp: int, sig: str) -> bool:
    """Verify an HMAC-SHA256 signed file URL query signature and expiration."""
    if not is_safe_upload_filename(filename) or not sig or exp < int(time.time()):
        return False
    secret = get_settings().SECRET_KEY.encode("utf-8")
    msg = f"{filename}:{int(uid)}:{int(exp)}".encode("utf-8")
    expected = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


def is_local_file_url(stored_path_or_url: Optional[str]) -> bool:
    """Return True if stored_path_or_url targets local /api/files/... storage."""
    return bool(stored_path_or_url and _STORED_FILE_PATH_RE.match(stored_path_or_url.strip()))


def resign_stored_file_url(stored_path_or_url: Optional[str], user_id: int, expires_seconds: int = 3600) -> Optional[str]:
    """Convert stored /api/files/... paths into fresh HMAC-signed URLs."""
    if not stored_path_or_url:
        return stored_path_or_url
    match = _STORED_FILE_PATH_RE.match(stored_path_or_url.strip())
    if match:
        return sign_file_url(match.group(1), user_id, expires_seconds=expires_seconds)
    return stored_path_or_url


def create_access_token(
    user_id: int,
    email: str,
    token_version: int = 1,
    expires_minutes: Optional[int] = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT token with unique JTI and user token_version."""
    active_settings = get_settings()
    now = datetime.now(timezone.utc)
    expire_delta = timedelta(minutes=expires_minutes or active_settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expires_at = now + expire_delta
    jti = secrets.token_hex(16)
    payload = {
        "sub": str(user_id),
        "email": email,
        "ver": token_version,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, active_settings.SECRET_KEY, algorithm=ALGORITHM)
    return token, jti, expires_at


def decode_access_token(token: str) -> dict:
    """Decode and validate JWT signature and expiration."""
    active_settings = get_settings()
    try:
        return jwt.decode(token, active_settings.SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials.",
        ) from exc


def _load_supabase_user(token: str, request: Optional[Request] = None):
    """Verify a Supabase JWT via /auth/v1/user and hydrate an unmanaged User instance."""
    from app.models.models import User
    from app.services.supabase_rest import SAFE_USER_SELECT_COLUMNS, sb_select_one, sb_verify_token

    auth_data = sb_verify_token(token)
    if not auth_data or not auth_data.get("id"):
        return None

    auth_uid = str(auth_data["id"])
    row = sb_select_one(
        "users",
        token,
        {"auth_user_id": f"eq.{auth_uid}", "select": SAFE_USER_SELECT_COLUMNS},
    )
    if not row:
        log_security_event(
            "auth_denied",
            level=logging.WARNING,
            request=request,
            status_code=401,
            reason="supabase_profile_missing",
        )
        if request is not None:
            request.state._auth_logged = True
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated farmer profile record not found in Supabase.",
        )

    created_raw = row.get("created_at")
    if isinstance(created_raw, str):
        created_at = datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
    else:
        created_at = datetime.now(timezone.utc)

    user = User(
        id=int(row["id"]),
        name=row.get("name") or "Indian Farmer",
        email=row.get("email") or auth_data.get("email", ""),
        password_hash="supabase-managed",
        state=row.get("state") or "Kerala",
        district=row.get("district") or "Wayanad",
        preferred_language=row.get("preferred_language") or "en",
        is_onboarded=bool(row.get("is_onboarded", False)),
        token_version=int(row.get("token_version", 1)),
        created_at=created_at,
    )
    user._supabase_token = token
    user._auth_user_id = auth_uid
    user._supabase_user_id = int(row["id"])
    return user


def _deny_auth(request: Request, detail: str, reason: str, user_id: Optional[int] = None) -> HTTPException:
    log_security_event(
        "auth_denied",
        level=logging.WARNING,
        request=request,
        status_code=status.HTTP_401_UNAUTHORIZED,
        user_id=user_id,
        reason=reason,
    )
    request.state._auth_logged = True
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    """Return the authenticated user, or the shared local guest user for public access."""
    from app.models.models import RevokedToken, User

    if not credentials or credentials.scheme.lower() != "bearer":
        guest = db.query(User).filter(User.email == "guest@krishiai.local").first()
        if guest is not None:
            return guest
        guest = User(
            name="Guest Farmer",
            email="guest@krishiai.local",
            password_hash="!disabled-no-password!",
            state="Kerala",
            district="Wayanad",
            preferred_language="en",
            is_onboarded=False,
        )
        db.add(guest)
        db.commit()
        db.refresh(guest)
        return guest


    token = credentials.credentials
    active_settings = get_settings()
    try:
        payload = jwt.decode(token, active_settings.SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise _deny_auth(request, "Session expired. Please log in again.", "expired_jwt") from exc
    except jwt.InvalidTokenError as exc:
        if active_settings.is_supabase_enabled:
            sb_user = _load_supabase_user(token, request=request)
            if sb_user is not None:
                return sb_user
        raise _deny_auth(request, "Invalid authentication credentials.", "invalid_jwt") from exc

    user_id_str = payload.get("sub")
    token_ver = payload.get("ver")
    jti = payload.get("jti")

    if not user_id_str or jti is None:
        raise _deny_auth(request, "Invalid authentication token.", "malformed_jwt_claims")

    revoked = db.query(RevokedToken).filter(RevokedToken.jti_hash == hash_token(jti)).first()
    if revoked is not None:
        raise _deny_auth(request, "Session has been logged out.", "revoked_jti", user_id=user_id_str)

    try:
        user_id = int(user_id_str)
    except ValueError as exc:
        raise _deny_auth(request, "Invalid user identifier.", "invalid_sub_claim") from exc

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or user.token_version != token_ver:
        raise _deny_auth(request, "Session is no longer valid.", "stale_token_version", user_id=user_id)
    return user
