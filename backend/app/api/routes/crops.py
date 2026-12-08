"""Smart Crop Recommendation routes using deterministic agronomic rules & ML similarity."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.data.crop_dataset import CROP_AGRONOMY_DATASET
from app.models.models import CropRecommendation, Farm, User
from app.schemas.schemas import CropRecommendRequest, CropRecommendResponse, RecommendedCropItem
from app.services.crop_advisor import recommend_crops
from app.services.supabase_rest import is_supabase_user, sb_insert, sb_select, sb_select_one, sb_user_context

router = APIRouter(prefix="/api/crops", tags=["Smart Crop Advisor"])


@router.post("/recommend", response_model=CropRecommendResponse, status_code=status.HTTP_201_CREATED)
def get_crop_recommendations(
    payload: CropRecommendRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.farm_id is not None:
        if is_supabase_user(current_user):
            token, auth_uid, _ = sb_user_context(current_user)
            farm = sb_select_one("farms", token, {"id": f"eq.{payload.farm_id}", "auth_user_id": f"eq.{auth_uid}"})
        else:
            farm = db.query(Farm).filter(Farm.id == payload.farm_id, Farm.user_id == current_user.id).first()
        if not farm:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target farm not found.")

    items = recommend_crops(
        state=payload.state,
        district=payload.district,
        soil_type=payload.soil_type,
        season=payload.season,
        irrigation_availability=payload.irrigation_availability,
        farm_size_acres=payload.farm_size_acres,
        soil_ph=payload.soil_ph,
        temperature_c=payload.temperature_c,
        rainfall_mm=payload.rainfall_mm,
        language=payload.language or current_user.preferred_language,
        top_k=5,
    )

    if is_supabase_user(current_user):
        token, auth_uid, sb_uid = sb_user_context(current_user)
        saved = sb_insert(
            "crop_recommendations",
            token,
            {
                "user_id": sb_uid,
                "auth_user_id": auth_uid,
                "farm_id": payload.farm_id,
                "input_params": payload.model_dump(),
                "recommended_crops": items,
                "engine_version": "agronomy-rules-sklearn-v1",
            },
        )
        return CropRecommendResponse(
            id=saved["id"],
            engine_version=saved["engine_version"],
            scoring_methodology="Deterministic multi-factor agronomic compatibility (Soil 25% + Season 25% + Temp 18% + Water 18% + pH 10% + Regional Fit & Cosine Similarity).",
            recommendations=[RecommendedCropItem(**item) for item in items],
            created_at=saved["created_at"],
        )

    row = CropRecommendation(
        user_id=current_user.id,
        farm_id=payload.farm_id,
        input_params=payload.model_dump(),
        recommended_crops=items,
        engine_version="agronomy-rules-sklearn-v1",
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    return CropRecommendResponse(
        id=row.id,
        engine_version=row.engine_version,
        scoring_methodology="Deterministic multi-factor agronomic compatibility (Soil 25% + Season 25% + Temp 18% + Water 18% + pH 10% + Regional Fit & Cosine Similarity).",
        recommendations=[RecommendedCropItem(**item) for item in items],
        created_at=row.created_at,
    )


@router.get("/history")
def list_recommendation_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select(
            "crop_recommendations",
            token,
            {"auth_user_id": f"eq.{auth_uid}", "order": "created_at.desc", "limit": "15"},
        )
        return [
            {
                "id": r["id"],
                "input_params": r["input_params"],
                "recommended_crops": r["recommended_crops"],
                "engine_version": r["engine_version"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    rows = (
        db.query(CropRecommendation)
        .filter(CropRecommendation.user_id == current_user.id)
        .order_by(CropRecommendation.created_at.desc())
        .limit(15)
        .all()
    )
    return [
        {
            "id": r.id,
            "input_params": r.input_params,
            "recommended_crops": r.recommended_crops,
            "engine_version": r.engine_version,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/catalog")
def list_supported_crops():
    return [c["crop_name"] for c in CROP_AGRONOMY_DATASET]
