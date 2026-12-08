"""Farmer profile and onboarding routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import Farm, FarmerProfile, User
from app.schemas.schemas import FarmerProfileOut, FarmerProfileUpsert
from app.services.supabase_rest import (
    is_supabase_user,
    sb_insert,
    sb_patch,
    sb_select,
    sb_select_one,
    sb_user_context,
)

router = APIRouter(prefix="/api/farmer", tags=["Farmer Profile"])


@router.get("/profile", response_model=FarmerProfileOut)
def get_farmer_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        row = sb_select_one("farmer_profiles", token, {"auth_user_id": f"eq.{auth_uid}"})
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Farmer onboarding profile not yet completed.",
            )
        return FarmerProfileOut.model_validate(row)

    profile = db.query(FarmerProfile).filter(FarmerProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Farmer onboarding profile not yet completed.",
        )
    return FarmerProfileOut.model_validate(profile)


@router.put("/profile", response_model=FarmerProfileOut)
def upsert_farmer_profile(
    payload: FarmerProfileUpsert,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, sb_uid = sb_user_context(current_user)
        profile_fields = {
            "farmer_name": payload.farmer_name.strip(),
            "state": payload.state.strip(),
            "district": payload.district.strip(),
            "village": payload.village.strip() if payload.village else None,
            "preferred_language": payload.preferred_language,
            "farm_size_acres": payload.farm_size_acres,
            "soil_type": payload.soil_type.strip(),
            "main_crops": [c.strip() for c in payload.main_crops if c.strip()],
            "irrigation_type": payload.irrigation_type.strip(),
        }
        existing = sb_select_one("farmer_profiles", token, {"auth_user_id": f"eq.{auth_uid}"})
        if existing:
            updated_rows = sb_patch(
                "farmer_profiles",
                token,
                {"auth_user_id": f"eq.{auth_uid}"},
                profile_fields,
            )
            saved = updated_rows[0]
        else:
            saved = sb_insert(
                "farmer_profiles",
                token,
                {**profile_fields, "user_id": sb_uid, "auth_user_id": auth_uid},
            )
            has_farm = sb_select("farms", token, {"auth_user_id": f"eq.{auth_uid}", "limit": "1"})
            if not has_farm:
                sb_insert(
                    "farms",
                    token,
                    {
                        "user_id": sb_uid,
                        "auth_user_id": auth_uid,
                        "name": f"{payload.district.strip()} Main Farm",
                        "state": payload.state.strip(),
                        "district": payload.district.strip(),
                        "village": payload.village.strip() if payload.village else None,
                        "area_acres": payload.farm_size_acres,
                        "soil_type": payload.soil_type.strip(),
                        "irrigation_type": payload.irrigation_type.strip(),
                    },
                )
        sb_patch(
            "users",
            token,
            {"auth_user_id": f"eq.{auth_uid}"},
            {
                "name": payload.farmer_name.strip(),
                "state": payload.state.strip(),
                "district": payload.district.strip(),
                "preferred_language": payload.preferred_language,
                "is_onboarded": True,
            },
        )
        return FarmerProfileOut.model_validate(saved)
    profile = db.query(FarmerProfile).filter(FarmerProfile.user_id == current_user.id).first()
    if profile:
        profile.farmer_name = payload.farmer_name.strip()
        profile.state = payload.state.strip()
        profile.district = payload.district.strip()
        profile.village = payload.village.strip() if payload.village else None
        profile.preferred_language = payload.preferred_language
        profile.farm_size_acres = payload.farm_size_acres
        profile.soil_type = payload.soil_type.strip()
        profile.main_crops = [c.strip() for c in payload.main_crops if c.strip()]
        profile.irrigation_type = payload.irrigation_type.strip()
    else:
        profile = FarmerProfile(
            user_id=current_user.id,
            farmer_name=payload.farmer_name.strip(),
            state=payload.state.strip(),
            district=payload.district.strip(),
            village=payload.village.strip() if payload.village else None,
            preferred_language=payload.preferred_language,
            farm_size_acres=payload.farm_size_acres,
            soil_type=payload.soil_type.strip(),
            main_crops=[c.strip() for c in payload.main_crops if c.strip()],
            irrigation_type=payload.irrigation_type.strip(),
        )
        db.add(profile)

        # Create primary farm automatically on initial onboarding if user has no farms yet
        has_farm = db.query(Farm.id).filter(Farm.user_id == current_user.id).first()
        if not has_farm:
            db.add(
                Farm(
                    user_id=current_user.id,
                    name=f"{payload.district.strip()} Main Farm",
                    state=payload.state.strip(),
                    district=payload.district.strip(),
                    village=payload.village.strip() if payload.village else None,
                    area_acres=payload.farm_size_acres,
                    soil_type=payload.soil_type.strip(),
                    irrigation_type=payload.irrigation_type.strip(),
                )
            )

    current_user.name = payload.farmer_name.strip()
    current_user.state = payload.state.strip()
    current_user.district = payload.district.strip()
    current_user.preferred_language = payload.preferred_language
    current_user.is_onboarded = True

    db.commit()
    db.refresh(profile)
    return FarmerProfileOut.model_validate(profile)
