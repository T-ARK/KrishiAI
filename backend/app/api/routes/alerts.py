"""Verified Farming Alerts routes."""

from fastapi import APIRouter, Depends, HTTPException, Path as ApiPath, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import FarmingAlert, User
from app.schemas.schemas import FarmingAlertOut
from app.services.supabase_rest import is_supabase_user, sb_patch, sb_select, sb_user_context

router = APIRouter(prefix="/api/alerts", tags=["Farming Alerts"])


@router.get("", response_model=list[FarmingAlertOut])
def list_alerts(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select(
            "farming_alerts",
            token,
            {
                "auth_user_id": f"eq.{auth_uid}",
                "verified": "is.true",
                "order": "is_read.asc,created_at.desc",
                "limit": "30",
            },
        )
        return [FarmingAlertOut.model_validate(r) for r in rows]

    rows = (
        db.query(FarmingAlert)
        .filter(FarmingAlert.user_id == current_user.id, FarmingAlert.verified.is_(True))
        .order_by(FarmingAlert.is_read.asc(), FarmingAlert.created_at.desc())
        .limit(30)
        .all()
    )
    return [FarmingAlertOut.model_validate(r) for r in rows]


@router.put("/{alert_id}/read", response_model=FarmingAlertOut)
def mark_alert_read(
    alert_id: int = ApiPath(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        updated = sb_patch(
            "farming_alerts",
            token,
            {"id": f"eq.{alert_id}", "auth_user_id": f"eq.{auth_uid}"},
            {"is_read": True},
        )
        if not updated:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
        return FarmingAlertOut.model_validate(updated[0])

    alert = (
        db.query(FarmingAlert)
        .filter(FarmingAlert.id == alert_id, FarmingAlert.user_id == current_user.id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    alert.is_read = True
    db.commit()
    db.refresh(alert)
    return FarmingAlertOut.model_validate(alert)
