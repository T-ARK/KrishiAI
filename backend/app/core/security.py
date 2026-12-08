"""Authentication, password hashing, JWT session verification, and rate-safe user isolation."""

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db

settings = get_settings()
bearer_scheme = HTTPBearer(auto_error=False)
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """Hash a plaintext password securely with bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def hash_token(raw_token: str) -> str:
    """One-way SHA-256 hash for reset tokens and revoked token JTIs."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_reset_token() -> str:
    """Generate a URL-safe random token for password reset."""
    return secrets.token_urlsafe(32)


def create_access_token(
    user_id: int,
    email: str,
    token_version: int = 1,
    expires_minutes: Optional[int] = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT token with unique JTI and user token_version."""
    now = datetime.now(timezone.utc)
    expire_delta = timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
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
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)
    return token, jti, expires_at


def decode_access_token(token: str) -> dict:
    """Decode and validate JWT signature and expiration."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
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


def _load_supabase_user(token: str):
    """Verify a Supabase JWT via /auth/v1/user and hydrate an unmanaged User instance."""
    from app.models.models import User
    from app.services.supabase_rest import sb_select_one, sb_verify_token

    auth_data = sb_verify_token(token)
    if not auth_data or not auth_data.get("id"):
        return None

    auth_uid = str(auth_data["id"])
    row = sb_select_one("users", token, {"auth_user_id": f"eq.{auth_uid}"})
    if not row:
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


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    """FastAPI dependency returning the authenticated User (local JWT or Supabase Auth JWT)."""
    from app.models.models import RevokedToken, User

    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        if settings.is_supabase_enabled:
            sb_user = _load_supabase_user(token)
            if sb_user is not None:
                return sb_user
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials.",
        ) from exc

    user_id_str = payload.get("sub")
    token_ver = payload.get("ver")
    jti = payload.get("jti")

    if not user_id_str or jti is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    revoked = db.query(RevokedToken).filter(RevokedToken.jti_hash == hash_token(jti)).first()
    if revoked is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been logged out.",
        )

    try:
        user_id = int(user_id_str)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user identifier.",
        ) from exc

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or user.token_version != token_ver:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer valid.",
        )
    return user
