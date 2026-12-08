"""Soil & Fertilizer Advisor routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import Farm, SoilRecord, User
from app.schemas.schemas import SoilAnalyzeRequest, SoilRecordOut
from app.services.soil_advisor import analyze_soil_profile
from app.services.supabase_rest import is_supabase_user, sb_insert, sb_select, sb_select_one, sb_user_context

router = APIRouter(prefix="/api/soil", tags=["Soil & Nutrient Advisor"])


@router.post("/analyze", response_model=SoilRecordOut, status_code=status.HTTP_201_CREATED)
def analyze_soil(
    payload: SoilAnalyzeRequest,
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

    analysis = analyze_soil_profile(
        soil_type=payload.soil_type,
        crop_target=payload.crop_target,
        soil_ph=payload.soil_ph,
        nitrogen_kg_ha=payload.nitrogen_kg_ha,
        phosphorus_kg_ha=payload.phosphorus_kg_ha,
        potassium_kg_ha=payload.potassium_kg_ha,
        organic_carbon_pct=payload.organic_carbon_pct,
        language=payload.language or current_user.preferred_language,
    )

    if is_supabase_user(current_user):
        token, auth_uid, sb_uid = sb_user_context(current_user)
        saved = sb_insert(
            "soil_records",
            token,
            {
                "user_id": sb_uid,
                "auth_user_id": auth_uid,
                "farm_id": payload.farm_id,
                "crop_target": payload.crop_target,
                "soil_type": payload.soil_type.strip(),
                "soil_ph": payload.soil_ph,
                "nitrogen_kg_ha": payload.nitrogen_kg_ha,
                "phosphorus_kg_ha": payload.phosphorus_kg_ha,
                "potassium_kg_ha": payload.potassium_kg_ha,
                "organic_carbon_pct": payload.organic_carbon_pct,
                "soil_condition": analysis["soil_condition"],
                "deficiencies": analysis["deficiencies"],
                "guidance": analysis["guidance"],
                "soil_test_required": analysis["soil_test_required"],
            },
        )
        return SoilRecordOut.model_validate(saved)

    row = SoilRecord(
        user_id=current_user.id,
        farm_id=payload.farm_id,
        crop_target=payload.crop_target,
        soil_type=payload.soil_type.strip(),
        soil_ph=payload.soil_ph,
        nitrogen_kg_ha=payload.nitrogen_kg_ha,
        phosphorus_kg_ha=payload.phosphorus_kg_ha,
        potassium_kg_ha=payload.potassium_kg_ha,
        organic_carbon_pct=payload.organic_carbon_pct,
        soil_condition=analysis["soil_condition"],
        deficiencies=analysis["deficiencies"],
        guidance=analysis["guidance"],
        soil_test_required=analysis["soil_test_required"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return SoilRecordOut.model_validate(row)


@router.get("/history", response_model=list[SoilRecordOut])
def get_soil_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select(
            "soil_records",
            token,
            {"auth_user_id": f"eq.{auth_uid}", "order": "created_at.desc", "limit": "20"},
        )
        return [SoilRecordOut.model_validate(r) for r in rows]

    rows = (
        db.query(SoilRecord)
        .filter(SoilRecord.user_id == current_user.id)
        .order_by(SoilRecord.created_at.desc())
        .limit(20)
        .all()
    )
    return [SoilRecordOut.model_validate(r) for r in rows]
