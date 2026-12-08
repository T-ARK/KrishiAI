"""Authenticated / HMAC-signed private file serving route replacing public /uploads."""

import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    bearer_scheme,
    get_current_user,
    is_safe_upload_filename,
    verify_file_signature,
)
from app.core.security_log import log_security_event
from app.models.models import Conversation, DiseaseAnalysis, Message
from app.services.supabase_rest import is_supabase_user, sb_select_one, sb_user_context

router = APIRouter(prefix="/api/files", tags=["Protected Files"])


def _user_owns_file(db: Session, user, filename: str) -> bool:
    """Verify the authenticated user owns a disease analysis or chat attachment for filename."""
    if is_supabase_user(user):
        token, auth_uid, _ = sb_user_context(user)
        if sb_select_one(
            "disease_analyses",
            token,
            {"image_filename": f"eq.{filename}", "auth_user_id": f"eq.{auth_uid}"},
        ):
            return True
        msg = sb_select_one(
            "messages",
            token,
            {"image_path": f"ilike.*{filename}*", "auth_user_id": f"eq.{auth_uid}"},
        )
        return msg is not None

    if (
        db.query(DiseaseAnalysis.id)
        .filter(DiseaseAnalysis.user_id == user.id, DiseaseAnalysis.image_filename == filename)
        .first()
        is not None
    ):
        return True

    msg_match = (
        db.query(Message.id)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .filter(
            Conversation.user_id == user.id,
            Message.image_path.isnot(None),
            Message.image_path.contains(filename),
        )
        .first()
    )
    return msg_match is not None


@router.get("/{filename}")
def get_protected_file(
    filename: str,
    request: Request,
    uid: Optional[int] = Query(default=None, gt=0),
    exp: Optional[int] = Query(default=None, gt=0),
    sig: Optional[str] = Query(default=None, min_length=32, max_length=128),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    """Serve plant images strictly via valid HMAC signature or authenticated owner Bearer token."""
    if not is_safe_upload_filename(filename):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")

    authorized = False
    if uid is not None or exp is not None or sig is not None:
        if uid is not None and exp is not None and sig and verify_file_signature(filename, uid, exp, sig):
            authorized = True
        else:
            log_security_event(
                "file_access_denied",
                level=logging.WARNING,
                request=request,
                status_code=status.HTTP_403_FORBIDDEN,
                user_id=uid,
                reason="invalid_or_expired_signature",
            )
            request.state._auth_logged = True
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or expired file link.")
    elif credentials and credentials.scheme.lower() == "bearer":
        user = get_current_user(request=request, credentials=credentials, db=db)
        if not _user_owns_file(db, user, filename):
            log_security_event(
                "file_access_denied",
                level=logging.WARNING,
                request=request,
                status_code=status.HTTP_403_FORBIDDEN,
                user_id=user.id,
                reason="not_file_owner",
            )
            request.state._auth_logged = True
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this file.")
        authorized = True

    if not authorized:
        log_security_event(
            "file_access_denied",
            level=logging.WARNING,
            request=request,
            status_code=status.HTTP_401_UNAUTHORIZED,
            reason="missing_file_credentials",
        )
        request.state._auth_logged = True
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    settings = get_settings()
    base_dir = Path(settings.UPLOAD_DIR).resolve()
    target = (base_dir / filename).resolve()
    if not target.is_relative_to(base_dir) or not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")

    return FileResponse(
        path=str(target),
        media_type="image/jpeg",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
            "Content-Disposition": f'inline; filename="{filename}"',
        },
    )
