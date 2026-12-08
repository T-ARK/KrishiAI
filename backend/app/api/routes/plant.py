"""AI Plant Doctor routes with strict upload validation and analysis history."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import limiter
from app.core.security import get_current_user
from app.models.models import DiseaseAnalysis, Farm, User
from app.schemas.schemas import DiseaseAnalysisOut
from app.services.plant_doctor import analyze_plant_image, validate_and_save_image
from app.services.supabase_rest import (
    is_supabase_user,
    sb_insert,
    sb_select,
    sb_select_one,
    sb_upload_plant_image,
    sb_user_context,
)

router = APIRouter(prefix="/api/plant", tags=["AI Plant Doctor"])


@router.post("/analyze", response_model=DiseaseAnalysisOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("15/minute")
async def analyze_plant(
    request: Request,
    crop_name: str = Form(..., min_length=2, max_length=100),
    affected_part: str = Form(default="Leaf", min_length=2, max_length=60),
    symptoms_text: str = Form(default="Visible discoloration or spots", max_length=1000),
    farm_id: Optional[int] = Form(default=None),
    language: Optional[str] = Form(default=None),
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    use_sb = is_supabase_user(current_user)
    if farm_id is not None:
        if use_sb:
            token, auth_uid, _ = sb_user_context(current_user)
            farm = sb_select_one("farms", token, {"id": f"eq.{farm_id}", "auth_user_id": f"eq.{auth_uid}"})
        else:
            farm = db.query(Farm).filter(Farm.id == farm_id, Farm.user_id == current_user.id).first()
        if not farm:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target farm not found.")

    raw_bytes = await image.read()
    try:
        safe_name, image_url, pil_img = validate_and_save_image(
            raw_bytes, image.filename or "crop.jpg", image.content_type
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    supabase_token = None
    if use_sb:
        supabase_token, auth_uid, _ = sb_user_context(current_user)
        sb_url = sb_upload_plant_image(
            supabase_token, auth_uid, safe_name, raw_bytes, image.content_type
        )
        if sb_url:
            image_url = sb_url

    result = await analyze_plant_image(
        db=db,
        pil_img=pil_img,
        image_filename=safe_name,
        image_url=image_url,
        crop_name=crop_name.strip(),
        affected_part=affected_part.strip(),
        symptoms_text=symptoms_text.strip(),
        language=language or current_user.preferred_language,
        supabase_token=supabase_token,
    )

    if use_sb:
        token, auth_uid, sb_uid = sb_user_context(current_user)
        saved = sb_insert(
            "disease_analyses",
            token,
            {"user_id": sb_uid, "auth_user_id": auth_uid, "farm_id": farm_id, **result},
        )
        return DiseaseAnalysisOut.model_validate(saved)

    row = DiseaseAnalysis(
        user_id=current_user.id,
        farm_id=farm_id,
        **result,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return DiseaseAnalysisOut.model_validate(row)


@router.get("/history", response_model=list[DiseaseAnalysisOut])
def get_plant_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select(
            "disease_analyses",
            token,
            {"auth_user_id": f"eq.{auth_uid}", "order": "created_at.desc", "limit": "30"},
        )
        return [DiseaseAnalysisOut.model_validate(r) for r in rows]

    rows = (
        db.query(DiseaseAnalysis)
        .filter(DiseaseAnalysis.user_id == current_user.id)
        .order_by(DiseaseAnalysis.created_at.desc())
        .limit(30)
        .all()
    )
    return [DiseaseAnalysisOut.model_validate(r) for r in rows]
