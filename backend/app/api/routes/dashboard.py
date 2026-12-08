"""Dashboard summary and Indian location reference routes."""

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.data.indian_locations import INDIAN_STATES_DISTRICTS
from app.models.models import Crop, Farm, FarmerProfile, FarmingActivity, User
from app.services.i18n_service import LANGUAGE_METADATA
from app.services.supabase_rest import is_supabase_user, sb_select, sb_select_one, sb_user_context

router = APIRouter(tags=["Dashboard & Metadata"])


def current_indian_season(today: date) -> str:
    m = today.month
    if 6 <= m <= 10:
        return "Kharif"
    if m >= 11 or m <= 3:
        return "Rabi"
    return "Zaid"


@router.get("/api/locations")
def get_locations():
    return {
        "states": {
            st: [d["name"] for d in districts] for st, districts in INDIAN_STATES_DISTRICTS.items()
        },
        "languages": LANGUAGE_METADATA,
    }


@router.get("/api/dashboard/overview")
def get_dashboard_overview(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    india_timezone = timezone(timedelta(hours=5, minutes=30))
    today = datetime.now(india_timezone).date()
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        profile = sb_select_one("farmer_profiles", token, {"auth_user_id": f"eq.{auth_uid}"})
        farms = sb_select("farms", token, {"auth_user_id": f"eq.{auth_uid}"})
        crops = sb_select("crops", token, {"auth_user_id": f"eq.{auth_uid}"})
        activities = sb_select(
            "farming_activities",
            token,
            {
                "auth_user_id": f"eq.{auth_uid}",
                "order": "activity_date.desc,created_at.desc",
                "limit": "6",
            },
        )
        total_area = round(sum(float(f.get("area_acres") or 0) for f in farms), 2)
        if total_area == 0 and profile:
            total_area = float(profile.get("farm_size_acres") or 0)
        profile_crops = (profile or {}).get("main_crops") or []
        main_crops = sorted({*profile_crops, *(c["crop_name"] for c in crops)})
        return {
            "farmer_name": profile["farmer_name"] if profile else current_user.name,
            "state": profile["state"] if profile else current_user.state,
            "district": profile["district"] if profile else current_user.district,
            "village": profile.get("village") if profile else None,
            "preferred_language": current_user.preferred_language,
            "today_date": today.isoformat(),
            "current_season": current_indian_season(today),
            "total_farm_area_acres": total_area,
            "soil_type": profile["soil_type"] if profile else (farms[0]["soil_type"] if farms else "Loamy"),
            "irrigation_type": (
                profile["irrigation_type"] if profile else (farms[0]["irrigation_type"] if farms else "Rainfed")
            ),
            "main_crops": main_crops,
            "farms_count": len(farms),
            "active_crops_count": len([c for c in crops if c.get("status") == "active"]),
            "recent_activities": [
                {
                    "id": a["id"],
                    "activity_type": a["activity_type"],
                    "title": a["title"],
                    "description": a.get("description"),
                    "activity_date": a["activity_date"],
                    "status": a["status"],
                }
                for a in activities
            ],
        }

    profile = db.query(FarmerProfile).filter(FarmerProfile.user_id == current_user.id).first()
    farms = db.query(Farm).filter(Farm.user_id == current_user.id).all()
    crops = db.query(Crop).filter(Crop.user_id == current_user.id).all()
    activities = (
        db.query(FarmingActivity)
        .filter(FarmingActivity.user_id == current_user.id)
        .order_by(FarmingActivity.activity_date.desc(), FarmingActivity.created_at.desc())
        .limit(6)
        .all()
    )

    total_area = round(sum(f.area_acres for f in farms), 2)
    if total_area == 0 and profile:
        total_area = profile.farm_size_acres

    main_crops = sorted(
        {*(profile.main_crops if profile and profile.main_crops else []), *(c.crop_name for c in crops)}
    )

    return {
        "farmer_name": profile.farmer_name if profile else current_user.name,
        "state": profile.state if profile else current_user.state,
        "district": profile.district if profile else current_user.district,
        "village": profile.village if profile else None,
        "preferred_language": current_user.preferred_language,
        "today_date": today.isoformat(),
        "current_season": current_indian_season(today),
        "total_farm_area_acres": total_area,
        "soil_type": profile.soil_type if profile else (farms[0].soil_type if farms else "Loamy"),
        "irrigation_type": profile.irrigation_type if profile else (farms[0].irrigation_type if farms else "Rainfed"),
        "main_crops": main_crops,
        "farms_count": len(farms),
        "active_crops_count": len([c for c in crops if c.status == "active"]),
        "recent_activities": [
            {
                "id": a.id,
                "activity_type": a.activity_type,
                "title": a.title,
                "description": a.description,
                "activity_date": a.activity_date.isoformat(),
                "status": a.status,
            }
            for a in activities
        ],
    }
