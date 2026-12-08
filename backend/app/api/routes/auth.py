"""Authentication and session management routes."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_reset_token,
    get_current_user,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.models import FarmerProfile, FarmingAlert, PasswordResetToken, RevokedToken, User
from app.schemas.schemas import (
    AuthResponse,
    ForgotPasswordRequest,
    LanguagePreferenceUpdate,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)
settings = get_settings()


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
def register(request: Request, payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        email=payload.email,
        password_hash=hash_password(payload.password),
        state=payload.state.strip(),
        district=payload.district.strip(),
        preferred_language=payload.preferred_language,
        is_onboarded=False,
    )
    db.add(user)
    db.flush()

    welcome_alert = FarmingAlert(
        user_id=user.id,
        alert_type="crop_reminder",
        severity="info",
        title="Complete Your Farm Profile",
        message="Add your soil type, farm size, and crops in Onboarding so KrishiAI can personalize weather and crop guidance.",
        source="KrishiAI System Advisory",
        verified=True,
    )
    db.add(welcome_alert)
    db.commit()
    db.refresh(user)

    token, _, expires_at = create_access_token(user.id, user.email, user.token_version)
    return AuthResponse(access_token=token, expires_at=expires_at, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
@limiter.limit("30/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    if settings.is_supabase_enabled:
        from app.services.supabase_rest import sb_select_one, sb_sign_in_password

        sb_auth = sb_sign_in_password(payload.email, payload.password)
        if sb_auth and sb_auth.get("access_token") and sb_auth.get("user", {}).get("id"):
            access_token = sb_auth["access_token"]
            auth_uid = str(sb_auth["user"]["id"])
            row = sb_select_one("users", access_token, {"auth_user_id": f"eq.{auth_uid}"})
            if row:
                expires_at = datetime.now(timezone.utc) + timedelta(
                    seconds=int(sb_auth.get("expires_in", 3600))
                )
                return AuthResponse(
                    access_token=access_token,
                    expires_at=expires_at,
                    user=UserOut.model_validate(row),
                )

    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token, _, expires_at = create_access_token(user.id, user.email, user.token_version)
    return AuthResponse(access_token=token, expires_at=expires_at, user=UserOut.model_validate(user))


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.supabase_rest import is_supabase_user, sb_invalidate_token

    if is_supabase_user(current_user):
        if credentials:
            sb_invalidate_token(credentials.credentials)
        return {"message": "Logged out successfully.", "user_id": current_user.id}

    if credentials:
        payload = decode_access_token(credentials.credentials)
        jti = payload.get("jti")
        exp = payload.get("exp")
        if jti and exp:
            expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
            jti_h = hash_token(jti)
            if not db.query(RevokedToken).filter(RevokedToken.jti_hash == jti_h).first():
                db.add(RevokedToken(jti_hash=jti_h, expires_at=expires_at))
                db.commit()
    return {"message": "Logged out successfully.", "user_id": current_user.id}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.put("/language", response_model=UserOut)
def update_preferred_language(
    payload: LanguagePreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.supabase_rest import is_supabase_user, sb_patch, sb_user_context

    lang = payload.preferred_language
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        updated = sb_patch(
            "users",
            token,
            {"auth_user_id": f"eq.{auth_uid}"},
            {"preferred_language": lang},
        )
        sb_patch(
            "farmer_profiles",
            token,
            {"auth_user_id": f"eq.{auth_uid}"},
            {"preferred_language": lang},
        )
        if updated:
            return UserOut.model_validate(updated[0])
        current_user.preferred_language = lang
        return UserOut.model_validate(current_user)

    current_user.preferred_language = lang
    profile = db.query(FarmerProfile).filter(FarmerProfile.user_id == current_user.id).first()
    if profile:
        profile.preferred_language = lang
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/forgot-password")
@limiter.limit("10/minute")
def forgot_password(request: Request, payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    dev_token = None
    if user:
        raw_token = generate_reset_token()
        reset_row = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        db.add(reset_row)
        db.commit()
        if settings.APP_ENV == "development":
            dev_token = raw_token

    response = {
        "message": "If an account with that email exists, password reset instructions have been issued.",
    }
    if dev_token:
        response["dev_reset_token"] = dev_token
    return response


@router.post("/reset-password")
@limiter.limit("10/minute")
def reset_password(request: Request, payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    token_h = hash_token(payload.token)
    row = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == token_h,
            PasswordResetToken.used_at.is_(None),
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")

    exp = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired.")

    user = db.query(User).filter(User.id == row.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    row.used_at = now
    db.commit()
    return {"message": "Password updated successfully. Please sign in with your new password."}
