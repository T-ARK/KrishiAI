"""Weather Intelligence routes integrating live meteorological data."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User
from app.schemas.schemas import WeatherCurrentResponse, WeatherForecastResponse, sanitize_clean_text, validate_language_code
from app.services.weather_service import fetch_live_weather

router = APIRouter(prefix="/api/weather", tags=["Weather Intelligence"])


def _clean_weather_query(state: Optional[str], district: Optional[str], language: Optional[str]) -> tuple[Optional[str], Optional[str], Optional[str]]:
    try:
        clean_state = sanitize_clean_text(state, field_name="state", max_len=100, allow_empty=True) or None if state is not None else None
        clean_district = sanitize_clean_text(district, field_name="district", max_len=100, allow_empty=True) or None if district is not None else None
        clean_lang = validate_language_code(language, required=False) if language is not None else None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return clean_state, clean_district, clean_lang


@router.get("/current", response_model=WeatherCurrentResponse)
async def get_current_weather(
    state: Optional[str] = Query(default=None, min_length=1, max_length=100),
    district: Optional[str] = Query(default=None, min_length=1, max_length=100),
    language: Optional[str] = Query(default=None, min_length=2, max_length=10),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    clean_state, clean_district, clean_lang = _clean_weather_query(state, district, language)
    data = await fetch_live_weather(
        db=db,
        user=current_user,
        state=clean_state,
        district=clean_district,
        language=clean_lang or current_user.preferred_language,
    )
    return WeatherCurrentResponse(**{k: v for k, v in data.items() if k != "forecast"})


@router.get("/forecast", response_model=WeatherForecastResponse)
async def get_weather_forecast(
    state: Optional[str] = Query(default=None, min_length=1, max_length=100),
    district: Optional[str] = Query(default=None, min_length=1, max_length=100),
    language: Optional[str] = Query(default=None, min_length=2, max_length=10),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    clean_state, clean_district, clean_lang = _clean_weather_query(state, district, language)
    data = await fetch_live_weather(
        db=db,
        user=current_user,
        state=clean_state,
        district=clean_district,
        language=clean_lang or current_user.preferred_language,
    )
    return WeatherForecastResponse(**data)
