"""Pydantic v2 request and response schemas for KrishiAI."""

from datetime import date, datetime
import re
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


SUPPORTED_LANGUAGES = {"en", "hi", "ml", "ta", "te", "kn", "mr", "bn", "pa", "gu"}


def validate_password_strength(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not re.search(r"[A-Z]", value):
        raise ValueError("Password must include at least one uppercase letter.")
    if not re.search(r"[a-z]", value):
        raise ValueError("Password must include at least one lowercase letter.")
    if not re.search(r"\d", value):
        raise ValueError("Password must include at least one number.")
    return value


def validate_email_format(value: str) -> str:
    cleaned = value.strip().lower()
    if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", cleaned):
        raise ValueError("Please provide a valid email address.")
    return cleaned


# --- Auth ---
class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    state: str = Field(min_length=2, max_length=100)
    district: str = Field(min_length=2, max_length=100)
    preferred_language: str = Field(default="en", max_length=10)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_format(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_strength(v)

    @field_validator("preferred_language")
    @classmethod
    def check_lang(cls, v: str) -> str:
        return v if v in SUPPORTED_LANGUAGES else "en"


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_format(v)


class ForgotPasswordRequest(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_format(v)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=255)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_strength(v)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    state: str
    district: str
    preferred_language: str
    is_onboarded: bool
    created_at: datetime


class LanguagePreferenceUpdate(BaseModel):
    preferred_language: str = Field(max_length=10)

    @field_validator("preferred_language")
    @classmethod
    def check_lang(cls, v: str) -> str:
        code = v.strip().lower()
        if code not in SUPPORTED_LANGUAGES:
            raise ValueError("Unsupported language code.")
        return code


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut


# --- Farmer Profile ---
class FarmerProfileUpsert(BaseModel):
    farmer_name: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=100)
    district: str = Field(min_length=2, max_length=100)
    village: Optional[str] = Field(default=None, max_length=120)
    preferred_language: str = Field(default="en", max_length=10)
    farm_size_acres: float = Field(gt=0, le=10000)
    soil_type: str = Field(min_length=2, max_length=80)
    main_crops: List[str] = Field(min_length=1, max_length=20)
    irrigation_type: str = Field(min_length=2, max_length=80)

    @field_validator("preferred_language")
    @classmethod
    def check_lang(cls, v: str) -> str:
        return v if v in SUPPORTED_LANGUAGES else "en"


class FarmerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    farmer_name: str
    state: str
    district: str
    village: Optional[str]
    preferred_language: str
    farm_size_acres: float
    soil_type: str
    main_crops: List[str]
    irrigation_type: str
    updated_at: datetime


# --- Farms, Crops, Activities ---
class FarmCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=100)
    district: str = Field(min_length=2, max_length=100)
    village: Optional[str] = Field(default=None, max_length=120)
    area_acres: float = Field(gt=0, le=10000)
    soil_type: str = Field(min_length=2, max_length=80)
    soil_ph: Optional[float] = Field(default=None, ge=3.0, le=10.5)
    irrigation_type: str = Field(min_length=2, max_length=80)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)


class FarmUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    state: Optional[str] = Field(default=None, min_length=2, max_length=100)
    district: Optional[str] = Field(default=None, min_length=2, max_length=100)
    village: Optional[str] = Field(default=None, max_length=120)
    area_acres: Optional[float] = Field(default=None, gt=0, le=10000)
    soil_type: Optional[str] = Field(default=None, min_length=2, max_length=80)
    soil_ph: Optional[float] = Field(default=None, ge=3.0, le=10.5)
    irrigation_type: Optional[str] = Field(default=None, min_length=2, max_length=80)


class FarmOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    state: str
    district: str
    village: Optional[str]
    area_acres: float
    soil_type: str
    soil_ph: Optional[float]
    irrigation_type: str
    latitude: Optional[float]
    longitude: Optional[float]
    created_at: datetime


class CropCreate(BaseModel):
    farm_id: int
    crop_name: str = Field(min_length=2, max_length=100)
    variety: Optional[str] = Field(default=None, max_length=100)
    season: str = Field(min_length=2, max_length=40)
    sowing_date: Optional[date] = None
    growth_stage: str = Field(default="vegetative", max_length=60)
    notes: Optional[str] = Field(default=None, max_length=500)


class CropOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    farm_id: int
    crop_name: str
    variety: Optional[str]
    season: str
    sowing_date: Optional[date]
    growth_stage: str
    status: str
    notes: Optional[str]
    created_at: datetime


class ActivityCreate(BaseModel):
    farm_id: Optional[int] = None
    crop_id: Optional[int] = None
    activity_type: str = Field(min_length=2, max_length=60)
    title: str = Field(min_length=2, max_length=180)
    description: Optional[str] = Field(default=None, max_length=1000)
    activity_date: Optional[date] = None
    status: str = Field(default="completed", max_length=40)


class ActivityUpdate(BaseModel):
    status: str = Field(min_length=2, max_length=40)


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    farm_id: Optional[int]
    crop_id: Optional[int]
    activity_type: str
    title: str
    description: Optional[str]
    activity_date: date
    status: str
    created_at: datetime


# --- AI Assistant ---
class StructuredAIResponse(BaseModel):
    crop: str = ""
    problem: str = ""
    possible_causes: List[str] = Field(default_factory=list)
    observations_needed: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    prevention: List[str] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"] = "medium"
    expert_consultation_required: bool = False
    sources: List[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[int] = None
    language: Optional[str] = None
    crop_context: Optional[str] = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    structured_response: Optional[dict[str, Any]] = None
    image_path: Optional[str] = None
    language: str
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    language: str
    crop_context: Optional[str]
    created_at: datetime
    updated_at: datetime


class ConversationDetailOut(ConversationOut):
    messages: List[MessageOut] = Field(default_factory=list)


class ChatResponse(BaseModel):
    conversation_id: int
    user_message: MessageOut
    assistant_message: MessageOut
    structured: StructuredAIResponse
    ai_mode: str
    disclaimer: str


# --- Plant Doctor ---
class DiseaseAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    crop_name: str
    affected_part: str
    symptoms_text: str
    image_filename: str
    image_url: str
    possible_condition: str
    confidence_level: str
    confidence_score: float
    visual_metrics: dict[str, Any]
    detected_symptoms: List[str]
    possible_causes: List[str]
    recommended_next_steps: List[str]
    prevention_guidance: List[str]
    expert_consultation_warning: str
    analysis_mode: str
    created_at: datetime


# --- Weather ---
class ForecastDay(BaseModel):
    date: str
    temp_min_c: float
    temp_max_c: float
    rain_probability_pct: float
    precipitation_mm: float
    wind_speed_max_kmh: float
    condition: str


class WeatherCurrentResponse(BaseModel):
    available: bool
    state: str
    district: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    rain_probability_pct: Optional[float] = None
    precipitation_mm: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    soil_temperature_c: Optional[float] = None
    soil_moisture_m3_m3: Optional[float] = None
    evapotranspiration_mm: Optional[float] = None
    condition: Optional[str] = None
    advisory_notes: List[str] = Field(default_factory=list)
    source: str
    fetched_at: Optional[datetime] = None
    error_message: Optional[str] = None


class WeatherForecastResponse(WeatherCurrentResponse):
    forecast: List[ForecastDay] = Field(default_factory=list)


# --- Crop Advisor ---
class CropRecommendRequest(BaseModel):
    state: str = Field(min_length=2, max_length=100)
    district: str = Field(min_length=2, max_length=100)
    soil_type: str = Field(min_length=2, max_length=80)
    soil_ph: Optional[float] = Field(default=None, ge=3.0, le=10.5)
    temperature_c: Optional[float] = Field(default=None, ge=-5, le=55)
    rainfall_mm: Optional[float] = Field(default=None, ge=0, le=6000)
    season: Literal["Kharif", "Rabi", "Zaid", "Perennial", "All"] = "Kharif"
    irrigation_availability: str = Field(default="Moderate", max_length=60)
    farm_size_acres: float = Field(default=2.0, gt=0, le=10000)
    farm_id: Optional[int] = None
    language: str = Field(default="en", max_length=10)


class RecommendedCropItem(BaseModel):
    crop_name: str
    suitability_score: float
    growing_season: str
    water_requirements: str
    soil_requirements: str
    ideal_ph_range: str
    ideal_temp_range_c: str
    explanation: str
    score_breakdown: dict[str, float]


class CropRecommendResponse(BaseModel):
    id: int
    engine_version: str
    scoring_methodology: str
    recommendations: List[RecommendedCropItem]
    created_at: datetime


# --- Soil & Fertilizer Advisor ---
class SoilAnalyzeRequest(BaseModel):
    soil_type: str = Field(min_length=2, max_length=80)
    crop_target: Optional[str] = Field(default=None, max_length=100)
    farm_id: Optional[int] = None
    soil_ph: Optional[float] = Field(default=None, ge=3.0, le=10.5)
    nitrogen_kg_ha: Optional[float] = Field(default=None, ge=0, le=2000)
    phosphorus_kg_ha: Optional[float] = Field(default=None, ge=0, le=1000)
    potassium_kg_ha: Optional[float] = Field(default=None, ge=0, le=2000)
    organic_carbon_pct: Optional[float] = Field(default=None, ge=0, le=15)
    language: str = Field(default="en", max_length=10)


class SoilRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    farm_id: Optional[int]
    crop_target: Optional[str]
    soil_type: str
    soil_ph: Optional[float]
    nitrogen_kg_ha: Optional[float]
    phosphorus_kg_ha: Optional[float]
    potassium_kg_ha: Optional[float]
    organic_carbon_pct: Optional[float]
    soil_condition: str
    deficiencies: List[str]
    guidance: List[str]
    soil_test_required: bool
    created_at: datetime


# --- Market Prices ---
class MarketPriceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    commodity: str
    variety: Optional[str]
    market: str
    district: str
    state: str
    min_price: float
    max_price: float
    modal_price: float
    unit: str
    price_date: date
    source: str
    is_demo_data: bool
    fetched_at: datetime


class MarketPricesResponse(BaseModel):
    items: List[MarketPriceOut]
    total: int
    is_demo_data: bool
    source_label: str
    last_updated: Optional[datetime]
    notice: str


# --- Alerts ---
class FarmingAlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    alert_type: str
    severity: str
    title: str
    message: str
    source: str
    verified: bool
    is_read: bool
    expires_at: Optional[datetime]
    created_at: datetime
