"""AI Plant Doctor routes with strict upload validation, signed serving, and per-user/IP rate limits."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import ai_rate_limit, get_client_ip, get_user_or_ip_key, limiter
from app.core.security import get_current_user, is_local_file_url, resign_stored_file_url
from app.models.models import DiseaseAnalysis, Farm, User
from app.schemas.schemas import (
    DiseaseAnalysisOut,
    PlantAffectedPartLiteral,
    sanitize_clean_text,
    validate_language_code,
)
from app.services.plant_doctor import (
    analyze_plant_image,
    read_upload_with_limit,
    save_clean_image_locally,
    validate_and_save_image,
)
from app.services.supabase_rest import (
    is_supabase_user,
    sb_insert,
    sb_resign_storage_url,
    sb_select,
    sb_select_one,
    sb_upload_plant_image,
    sb_user_context,
)

router = APIRouter(prefix="/api/plant", tags=["AI Plant Doctor"])


def _sign_analysis_image(row: dict | DiseaseAnalysis, user: User) -> DiseaseAnalysisOut:
    out = DiseaseAnalysisOut.model_validate(row)
    if out.image_url:
        if is_local_file_url(out.image_url):
            out.image_url = resign_stored_file_url(out.image_url, user.id) or out.image_url
        elif is_supabase_user(user):
            token, _, _ = sb_user_context(user)
            out.image_url = sb_resign_storage_url(token, out.image_url) or out.image_url
    return out


@router.post("/analyze", response_model=DiseaseAnalysisOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(ai_rate_limit, key_func=get_user_or_ip_key)
@limiter.limit(ai_rate_limit, key_func=get_client_ip)
async def analyze_plant(
    request: Request,
    crop_name: str = Form(..., min_length=2, max_length=100),
    affected_part: PlantAffectedPartLiteral = Form(default="Leaf"),
    symptoms_text: str = Form(default="Visible discoloration or spots", max_length=1000),
    farm_id: Optional[int] = Form(default=None, gt=0),
    language: Optional[str] = Form(default=None, max_length=10),
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        clean_crop = sanitize_clean_text(crop_name, field_name="crop_name", min_len=2, max_len=100)
        clean_symptoms = sanitize_clean_text(
            symptoms_text, field_name="symptoms_text", max_len=1000, allow_empty=True
        )
        if not clean_symptoms:
            clean_symptoms = "Visible discoloration or spots"
        clean_lang = validate_language_code(language, required=False) if language is not None else None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    use_sb = is_supabase_user(current_user)
    if farm_id is not None:
        if use_sb:
            token, auth_uid, _ = sb_user_context(current_user)
            farm = sb_select_one("farms", token, {"id": f"eq.{farm_id}", "auth_user_id": f"eq.{auth_uid}"})
        else:
            farm = db.query(Farm).filter(Farm.id == farm_id, Farm.user_id == current_user.id).first()
        if not farm:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target farm not found.")

    raw_bytes = await read_upload_with_limit(image)
    try:
        safe_name, image_url, pil_img, clean_bytes = validate_and_save_image(
            raw_bytes, image.filename or "crop.jpg", image.content_type, save_local=not use_sb
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    supabase_token = None
    if use_sb:
        supabase_token, auth_uid, _ = sb_user_context(current_user)
        sb_url = sb_upload_plant_image(
            supabase_token, auth_uid, safe_name, clean_bytes, "image/jpeg"
        )
        if sb_url:
            image_url = sb_url
        else:
            image_url = save_clean_image_locally(safe_name, clean_bytes)

    result = await analyze_plant_image(
        db=db,
        pil_img=pil_img,
        image_filename=safe_name,
        image_url=image_url,
        crop_name=clean_crop,
        affected_part=affected_part,
        symptoms_text=clean_symptoms,
        language=clean_lang or current_user.preferred_language,
        supabase_token=supabase_token,
    )

    if use_sb:
        token, auth_uid, sb_uid = sb_user_context(current_user)
        saved = sb_insert(
            "disease_analyses",
            token,
            {"user_id": sb_uid, "auth_user_id": auth_uid, "farm_id": farm_id, **result},
        )
        return _sign_analysis_image(saved, current_user)

    row = DiseaseAnalysis(
        user_id=current_user.id,
        farm_id=farm_id,
        **result,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _sign_analysis_image(row, current_user)


@router.get("/history", response_model=list[DiseaseAnalysisOut])
def get_plant_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select(
            "disease_analyses",
            token,
            {"auth_user_id": f"eq.{auth_uid}", "order": "created_at.desc", "limit": "30"},
        )
        return [_sign_analysis_image(r, current_user) for r in rows]

    rows = (
        db.query(DiseaseAnalysis)
        .filter(DiseaseAnalysis.user_id == current_user.id)
        .order_by(DiseaseAnalysis.created_at.desc())
        .limit(30)
        .all()
    )
    return [_sign_analysis_image(r, current_user) for r in rows]
