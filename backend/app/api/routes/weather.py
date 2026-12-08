"""Weather Intelligence routes integrating live meteorological data."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User
from app.schemas.schemas import WeatherCurrentResponse, WeatherForecastResponse
from app.services.weather_service import fetch_live_weather

router = APIRouter(prefix="/api/weather", tags=["Weather Intelligence"])


@router.get("/current", response_model=WeatherCurrentResponse)
async def get_current_weather(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await fetch_live_weather(
        db=db,
        user=current_user,
        state=state,
        district=district,
        language=language or current_user.preferred_language,
    )
    return WeatherCurrentResponse(**{k: v for k, v in data.items() if k != "forecast"})


@router.get("/forecast", response_model=WeatherForecastResponse)
async def get_weather_forecast(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await fetch_live_weather(
        db=db,
        user=current_user,
        state=state,
        district=district,
        language=language or current_user.preferred_language,
    )
    return WeatherForecastResponse(**data)
