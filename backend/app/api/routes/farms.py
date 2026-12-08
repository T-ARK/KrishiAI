"""Farm, crop, and activity management routes with strict user isolation."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path as ApiPath, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import Crop, Farm, FarmingActivity, User
from app.schemas.schemas import (
    ActivityCreate,
    ActivityOut,
    ActivityUpdate,
    CropCreate,
    CropOut,
    FarmCreate,
    FarmOut,
    FarmUpdate,
)
from app.services.supabase_rest import (
    is_supabase_user,
    sb_delete,
    sb_insert,
    sb_patch,
    sb_select,
    sb_select_one,
    sb_user_context,
)

router = APIRouter(prefix="/api/farms", tags=["Farms & Activities"])


@router.get("", response_model=list[FarmOut])
def list_farms(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select("farms", token, {"auth_user_id": f"eq.{auth_uid}", "order": "created_at.desc"})
        return [FarmOut.model_validate(r) for r in rows]
    farms = db.query(Farm).filter(Farm.user_id == current_user.id).order_by(Farm.created_at.desc()).all()
    return [FarmOut.model_validate(f) for f in farms]


@router.post("", response_model=FarmOut, status_code=status.HTTP_201_CREATED)
def create_farm(
    payload: FarmCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, sb_uid = sb_user_context(current_user)
        row = sb_insert(
            "farms",
            token,
            {
                "user_id": sb_uid,
                "auth_user_id": auth_uid,
                "name": payload.name.strip(),
                "state": payload.state.strip(),
                "district": payload.district.strip(),
                "village": payload.village.strip() if payload.village else None,
                "area_acres": payload.area_acres,
                "soil_type": payload.soil_type.strip(),
                "soil_ph": payload.soil_ph,
                "irrigation_type": payload.irrigation_type.strip(),
                "latitude": payload.latitude,
                "longitude": payload.longitude,
            },
        )
        return FarmOut.model_validate(row)

    farm = Farm(
        user_id=current_user.id,
        name=payload.name.strip(),
        state=payload.state.strip(),
        district=payload.district.strip(),
        village=payload.village.strip() if payload.village else None,
        area_acres=payload.area_acres,
        soil_type=payload.soil_type.strip(),
        soil_ph=payload.soil_ph,
        irrigation_type=payload.irrigation_type.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
    )
    db.add(farm)
    db.commit()
    db.refresh(farm)
    return FarmOut.model_validate(farm)


@router.put("/{farm_id}", response_model=FarmOut)
def update_farm(
    payload: FarmUpdate,
    farm_id: int = ApiPath(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        updates = {
            k: (v.strip() if isinstance(v, str) else v)
            for k, v in payload.model_dump(exclude_unset=True).items()
        }
        updated = (
            sb_patch("farms", token, {"id": f"eq.{farm_id}", "auth_user_id": f"eq.{auth_uid}"}, updates)
            if updates
            else sb_select("farms", token, {"id": f"eq.{farm_id}", "auth_user_id": f"eq.{auth_uid}"})
        )
        if not updated:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found.")
        return FarmOut.model_validate(updated[0])

    farm = db.query(Farm).filter(Farm.id == farm_id, Farm.user_id == current_user.id).first()
    if not farm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(farm, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    db.refresh(farm)
    return FarmOut.model_validate(farm)


@router.delete("/{farm_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_farm(
    farm_id: int = ApiPath(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        deleted = sb_delete("farms", token, {"id": f"eq.{farm_id}", "auth_user_id": f"eq.{auth_uid}"})
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found.")
        return None

    farm = db.query(Farm).filter(Farm.id == farm_id, Farm.user_id == current_user.id).first()
    if not farm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found.")
    db.delete(farm)
    db.commit()
    return None


@router.get("/crops", response_model=list[CropOut])
def list_crops(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select("crops", token, {"auth_user_id": f"eq.{auth_uid}", "order": "created_at.desc"})
        return [CropOut.model_validate(r) for r in rows]

    rows = db.query(Crop).filter(Crop.user_id == current_user.id).order_by(Crop.created_at.desc()).all()
    return [CropOut.model_validate(r) for r in rows]


@router.post("/crops", response_model=CropOut, status_code=status.HTTP_201_CREATED)
def create_crop(
    payload: CropCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, sb_uid = sb_user_context(current_user)
        farm = sb_select_one("farms", token, {"id": f"eq.{payload.farm_id}", "auth_user_id": f"eq.{auth_uid}"})
        if not farm:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target farm not found.")
        row = sb_insert(
            "crops",
            token,
            {
                "user_id": sb_uid,
                "auth_user_id": auth_uid,
                "farm_id": farm["id"],
                "crop_name": payload.crop_name.strip(),
                "variety": payload.variety.strip() if payload.variety else None,
                "season": payload.season.strip(),
                "sowing_date": payload.sowing_date,
                "growth_stage": payload.growth_stage.strip(),
                "notes": payload.notes.strip() if payload.notes else None,
            },
        )
        return CropOut.model_validate(row)

    farm = db.query(Farm).filter(Farm.id == payload.farm_id, Farm.user_id == current_user.id).first()
    if not farm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target farm not found.")
    crop = Crop(
        user_id=current_user.id,
        farm_id=farm.id,
        crop_name=payload.crop_name.strip(),
        variety=payload.variety.strip() if payload.variety else None,
        season=payload.season.strip(),
        sowing_date=payload.sowing_date,
        growth_stage=payload.growth_stage.strip(),
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(crop)
    db.commit()
    db.refresh(crop)
    return CropOut.model_validate(crop)


@router.delete("/crops/{crop_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_crop(
    crop_id: int = ApiPath(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        deleted = sb_delete("crops", token, {"id": f"eq.{crop_id}", "auth_user_id": f"eq.{auth_uid}"})
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Crop not found.")
        return None

    crop = db.query(Crop).filter(Crop.id == crop_id, Crop.user_id == current_user.id).first()
    if not crop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Crop not found.")
    db.delete(crop)
    db.commit()
    return None


@router.get("/activities", response_model=list[ActivityOut])
def list_activities(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select(
            "farming_activities",
            token,
            {
                "auth_user_id": f"eq.{auth_uid}",
                "order": "activity_date.desc,created_at.desc",
                "limit": "50",
            },
        )
        return [ActivityOut.model_validate(r) for r in rows]

    rows = (
        db.query(FarmingActivity)
        .filter(FarmingActivity.user_id == current_user.id)
        .order_by(FarmingActivity.activity_date.desc(), FarmingActivity.created_at.desc())
        .limit(50)
        .all()
    )
    return [ActivityOut.model_validate(r) for r in rows]


@router.post("/activities", response_model=ActivityOut, status_code=status.HTTP_201_CREATED)
def create_activity(
    payload: ActivityCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, sb_uid = sb_user_context(current_user)
        if payload.farm_id is not None:
            farm = sb_select_one("farms", token, {"id": f"eq.{payload.farm_id}", "auth_user_id": f"eq.{auth_uid}"})
            if not farm:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target farm not found.")
        if payload.crop_id is not None:
            crop = sb_select_one("crops", token, {"id": f"eq.{payload.crop_id}", "auth_user_id": f"eq.{auth_uid}"})
            if not crop:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target crop not found.")
        row = sb_insert(
            "farming_activities",
            token,
            {
                "user_id": sb_uid,
                "auth_user_id": auth_uid,
                "farm_id": payload.farm_id,
                "crop_id": payload.crop_id,
                "activity_type": payload.activity_type.strip(),
                "title": payload.title.strip(),
                "description": payload.description.strip() if payload.description else None,
                "activity_date": payload.activity_date or date.today(),
                "status": payload.status.strip(),
            },
        )
        return ActivityOut.model_validate(row)

    if payload.farm_id is not None:
        farm = db.query(Farm).filter(Farm.id == payload.farm_id, Farm.user_id == current_user.id).first()
        if not farm:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target farm not found.")
    if payload.crop_id is not None:
        crop = db.query(Crop).filter(Crop.id == payload.crop_id, Crop.user_id == current_user.id).first()
        if not crop:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target crop not found.")

    activity = FarmingActivity(
        user_id=current_user.id,
        farm_id=payload.farm_id,
        crop_id=payload.crop_id,
        activity_type=payload.activity_type.strip(),
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        activity_date=payload.activity_date or date.today(),
        status=payload.status.strip(),
    )
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return ActivityOut.model_validate(activity)


@router.patch("/activities/{activity_id}", response_model=ActivityOut)
def update_activity_status(
    payload: ActivityUpdate,
    activity_id: int = ApiPath(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    new_status = payload.status.strip()
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        updated = sb_patch(
            "farming_activities",
            token,
            {"id": f"eq.{activity_id}", "auth_user_id": f"eq.{auth_uid}"},
            {"status": new_status},
        )
        if not updated:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found.")
        return ActivityOut.model_validate(updated[0])

    activity = (
        db.query(FarmingActivity)
        .filter(FarmingActivity.id == activity_id, FarmingActivity.user_id == current_user.id)
        .first()
    )
    if not activity:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found.")
    activity.status = new_status
    db.commit()
    db.refresh(activity)
    return ActivityOut.model_validate(activity)


@router.delete("/activities/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_activity(
    activity_id: int = ApiPath(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        deleted = sb_delete(
            "farming_activities",
            token,
            {"id": f"eq.{activity_id}", "auth_user_id": f"eq.{auth_uid}"},
        )
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found.")
        return None

    activity = (
        db.query(FarmingActivity)
        .filter(FarmingActivity.id == activity_id, FarmingActivity.user_id == current_user.id)
        .first()
    )
    if not activity:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found.")
    db.delete(activity)
    db.commit()
    return None
