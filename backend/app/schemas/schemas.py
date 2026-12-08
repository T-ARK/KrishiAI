"""Pydantic v2 request and response schemas with strict XSS/length/enum validation."""

from datetime import date, datetime
import re
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

SUPPORTED_LANGUAGES = {"en", "hi", "ml", "ta", "te", "kn", "mr", "bn", "pa", "gu"}

CropSeasonLiteral = Literal["Kharif", "Rabi", "Zaid", "Perennial", "Whole Year", "All"]
CropGrowthStageLiteral = Literal[
    "seedling",
    "vegetative",
    "flowering",
    "fruiting",
    "ripening",
    "harvest",
    "dormant",
]
ActivityTypeLiteral = Literal[
    "Irrigation",
    "Sowing",
    "Composting",
    "Scouting",
    "Harvest",
    "Fertilizing",
    "Weeding",
    "Pruning",
    "Spraying",
    "Other",
]
ActivityStatusLiteral = Literal["planned", "in_progress", "completed", "skipped"]
PlantAffectedPartLiteral = Literal[
    "Leaf",
    "Stem / Collar",
    "Fruit / Pod",
    "Root Zone",
    "Whole Plant",
]

_HTML_TAG_RE = re.compile(r"<\s*/?\s*[a-zA-Z!][a-zA-Z0-9:-]*(?:\s+[^>]*)?>|<!--", re.IGNORECASE)
_DANGEROUS_URI_RE = re.compile(r"(?:javascript|vbscript)\s*:|data\s*:\s*text/html", re.IGNORECASE)
_EVENT_HANDLER_RE = re.compile(r"\bon[a-z]{2,24}\s*=", re.IGNORECASE)
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_clean_text(
    value: str,
    *,
    field_name: str = "field",
    min_len: int = 0,
    max_len: Optional[int] = None,
    allow_empty: bool = False,
) -> str:
    """Trim whitespace, check bounds after stripping, and reject HTML/XSS payloads."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    if _CONTROL_CHAR_RE.search(value):
        raise ValueError(f"{field_name} contains invalid control characters.")
    cleaned = value.strip()
    if not cleaned:
        if allow_empty and min_len == 0:
            return ""
        raise ValueError(f"{field_name} must not be empty.")
    if len(cleaned) < min_len:
        raise ValueError(f"{field_name} must be at least {min_len} characters long.")
    if max_len is not None and len(cleaned) > max_len:
        raise ValueError(f"{field_name} must be at most {max_len} characters long.")
    if _HTML_TAG_RE.search(cleaned) or _DANGEROUS_URI_RE.search(cleaned) or _EVENT_HANDLER_RE.search(cleaned):
        raise ValueError(f"{field_name} must not contain HTML tags or executable script content.")
    return cleaned


def strip_unsafe_markup(text: str) -> str:
    """Strip any HTML tags or script/URI payloads from model-generated strings before storing."""
    if not isinstance(text, str):
        return ""
    cleaned = re.sub(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", "", text, flags=re.IGNORECASE | re.DOTALL)
    cleaned = _HTML_TAG_RE.sub("", cleaned)
    cleaned = _DANGEROUS_URI_RE.sub("", cleaned)
    cleaned = _EVENT_HANDLER_RE.sub("", cleaned)
    return _CONTROL_CHAR_RE.sub("", cleaned).strip()


def validate_language_code(
    value: Optional[str],
    *,
    required: bool = False,
    default: Optional[str] = None,
) -> Optional[str]:
    """Strictly validate ISO language codes against SUPPORTED_LANGUAGES."""
    if value is None:
        return default if not required else "en"
    code = sanitize_clean_text(value, field_name="language", min_len=2, max_len=10).lower()
    if code not in SUPPORTED_LANGUAGES:
        raise ValueError("Unsupported language code.")
    return code


def validate_password_strength(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 bytes.")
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
    cleaned = sanitize_clean_text(value, field_name="email", min_len=5, max_len=255).lower()
    if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", cleaned):
        raise ValueError("Please provide a valid email address.")
    return cleaned


def _normalize_season_input(v: Any) -> Any:
    if not isinstance(v, str):
        return v
    mapping = {
        "kharif": "Kharif",
        "rabi": "Rabi",
        "zaid": "Zaid",
        "perennial": "Perennial",
        "whole year": "Whole Year",
        "all": "All",
    }
    cleaned = sanitize_clean_text(v, field_name="season", min_len=2, max_len=40)
    return mapping.get(cleaned.lower(), cleaned)


def _normalize_lower_enum(v: Any, field_name: str) -> Any:
    if not isinstance(v, str):
        return v
    return sanitize_clean_text(v, field_name=field_name, min_len=2, max_len=60).lower()


def _normalize_activity_type(v: Any) -> Any:
    if not isinstance(v, str):
        return v
    mapping = {
        "irrigation": "Irrigation",
        "sowing": "Sowing",
        "composting": "Composting",
        "scouting": "Scouting",
        "harvest": "Harvest",
        "fertilizing": "Fertilizing",
        "weeding": "Weeding",
        "pruning": "Pruning",
        "spraying": "Spraying",
        "other": "Other",
    }
    cleaned = sanitize_clean_text(v, field_name="activity_type", min_len=2, max_len=60)
    return mapping.get(cleaned.lower(), cleaned)


# --- Auth ---
class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=72)
    state: str = Field(min_length=2, max_length=100)
    district: str = Field(min_length=2, max_length=100)
    preferred_language: str = Field(default="en", max_length=10)

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="name", min_len=2, max_len=120)

    @field_validator("state")
    @classmethod
    def check_state(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="state", min_len=2, max_len=100)

    @field_validator("district")
    @classmethod
    def check_district(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="district", min_len=2, max_len=100)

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
        return validate_language_code(v, required=True) or "en"


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_format(v)

    @field_validator("password")
    @classmethod
    def check_password_len(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes.")
        return v


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_format(v)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=255)
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("token")
    @classmethod
    def check_token(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="token", min_len=16, max_len=255)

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
    preferred_language: str = Field(min_length=2, max_length=10)

    @field_validator("preferred_language")
    @classmethod
    def check_lang(cls, v: str) -> str:
        return validate_language_code(v, required=True) or "en"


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

    @field_validator("farmer_name")
    @classmethod
    def check_farmer_name(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="farmer_name", min_len=2, max_len=120)

    @field_validator("state")
    @classmethod
    def check_state(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="state", min_len=2, max_len=100)

    @field_validator("district")
    @classmethod
    def check_district(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="district", min_len=2, max_len=100)

    @field_validator("village")
    @classmethod
    def check_village(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_clean_text(v, field_name="village", max_len=120, allow_empty=True)
        return cleaned or None

    @field_validator("soil_type")
    @classmethod
    def check_soil_type(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="soil_type", min_len=2, max_len=80)

    @field_validator("irrigation_type")
    @classmethod
    def check_irrigation(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="irrigation_type", min_len=2, max_len=80)

    @field_validator("main_crops")
    @classmethod
    def check_main_crops(cls, v: List[str]) -> List[str]:
        cleaned_items = [
            sanitize_clean_text(item, field_name="main_crops item", min_len=1, max_len=100)
            for item in v
        ]
        if not cleaned_items:
            raise ValueError("main_crops must contain at least one crop.")
        return cleaned_items

    @field_validator("preferred_language")
    @classmethod
    def check_lang(cls, v: str) -> str:
        return validate_language_code(v, required=True) or "en"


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

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="name", min_len=2, max_len=120)

    @field_validator("state")
    @classmethod
    def check_state(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="state", min_len=2, max_len=100)

    @field_validator("district")
    @classmethod
    def check_district(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="district", min_len=2, max_len=100)

    @field_validator("village")
    @classmethod
    def check_village(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_clean_text(v, field_name="village", max_len=120, allow_empty=True)
        return cleaned or None

    @field_validator("soil_type")
    @classmethod
    def check_soil_type(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="soil_type", min_len=2, max_len=80)

    @field_validator("irrigation_type")
    @classmethod
    def check_irrigation(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="irrigation_type", min_len=2, max_len=80)


class FarmUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    state: Optional[str] = Field(default=None, min_length=2, max_length=100)
    district: Optional[str] = Field(default=None, min_length=2, max_length=100)
    village: Optional[str] = Field(default=None, max_length=120)
    area_acres: Optional[float] = Field(default=None, gt=0, le=10000)
    soil_type: Optional[str] = Field(default=None, min_length=2, max_length=80)
    soil_ph: Optional[float] = Field(default=None, ge=3.0, le=10.5)
    irrigation_type: Optional[str] = Field(default=None, min_length=2, max_length=80)

    @field_validator("name")
    @classmethod
    def check_name(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None else sanitize_clean_text(v, field_name="name", min_len=2, max_len=120)

    @field_validator("state")
    @classmethod
    def check_state(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None else sanitize_clean_text(v, field_name="state", min_len=2, max_len=100)

    @field_validator("district")
    @classmethod
    def check_district(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None else sanitize_clean_text(v, field_name="district", min_len=2, max_len=100)

    @field_validator("village")
    @classmethod
    def check_village(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_clean_text(v, field_name="village", max_len=120, allow_empty=True)
        return cleaned or None

    @field_validator("soil_type")
    @classmethod
    def check_soil_type(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None else sanitize_clean_text(v, field_name="soil_type", min_len=2, max_len=80)

    @field_validator("irrigation_type")
    @classmethod
    def check_irrigation(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None else sanitize_clean_text(v, field_name="irrigation_type", min_len=2, max_len=80)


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
    farm_id: int = Field(gt=0)
    crop_name: str = Field(min_length=2, max_length=100)
    variety: Optional[str] = Field(default=None, max_length=100)
    season: CropSeasonLiteral
    sowing_date: Optional[date] = None
    growth_stage: CropGrowthStageLiteral = "vegetative"
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("crop_name")
    @classmethod
    def check_crop_name(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="crop_name", min_len=2, max_len=100)

    @field_validator("variety")
    @classmethod
    def check_variety(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_clean_text(v, field_name="variety", max_len=100, allow_empty=True)
        return cleaned or None

    @field_validator("season", mode="before")
    @classmethod
    def check_season(cls, v: Any) -> Any:
        return _normalize_season_input(v)

    @field_validator("growth_stage", mode="before")
    @classmethod
    def check_growth_stage(cls, v: Any) -> Any:
        return _normalize_lower_enum(v, "growth_stage")

    @field_validator("notes")
    @classmethod
    def check_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_clean_text(v, field_name="notes", max_len=500, allow_empty=True)
        return cleaned or None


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
    farm_id: Optional[int] = Field(default=None, gt=0)
    crop_id: Optional[int] = Field(default=None, gt=0)
    activity_type: ActivityTypeLiteral
    title: str = Field(min_length=2, max_length=180)
    description: Optional[str] = Field(default=None, max_length=1000)
    activity_date: Optional[date] = None
    status: ActivityStatusLiteral = "completed"

    @field_validator("activity_type", mode="before")
    @classmethod
    def check_activity_type(cls, v: Any) -> Any:
        return _normalize_activity_type(v)

    @field_validator("title")
    @classmethod
    def check_title(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="title", min_len=2, max_len=180)

    @field_validator("description")
    @classmethod
    def check_description(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_clean_text(v, field_name="description", max_len=1000, allow_empty=True)
        return cleaned or None

    @field_validator("status", mode="before")
    @classmethod
    def check_status(cls, v: Any) -> Any:
        return _normalize_lower_enum(v, "status")


class ActivityUpdate(BaseModel):
    status: ActivityStatusLiteral

    @field_validator("status", mode="before")
    @classmethod
    def check_status(cls, v: Any) -> Any:
        return _normalize_lower_enum(v, "status")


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
    conversation_id: Optional[int] = Field(default=None, gt=0)
    language: Optional[str] = Field(default=None, max_length=10)
    crop_context: Optional[str] = Field(default=None, max_length=100)

    @field_validator("message")
    @classmethod
    def check_message(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="message", min_len=1, max_len=2000)

    @field_validator("language")
    @classmethod
    def check_lang(cls, v: Optional[str]) -> Optional[str]:
        return validate_language_code(v, required=False)

    @field_validator("crop_context")
    @classmethod
    def check_crop_context(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_clean_text(v, field_name="crop_context", max_len=100, allow_empty=True)
        return cleaned or None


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
    season: CropSeasonLiteral = "Kharif"
    irrigation_availability: str = Field(default="Moderate", min_length=2, max_length=60)
    farm_size_acres: float = Field(default=2.0, gt=0, le=10000)
    farm_id: Optional[int] = Field(default=None, gt=0)
    language: str = Field(default="en", max_length=10)

    @field_validator("state")
    @classmethod
    def check_state(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="state", min_len=2, max_len=100)

    @field_validator("district")
    @classmethod
    def check_district(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="district", min_len=2, max_len=100)

    @field_validator("soil_type")
    @classmethod
    def check_soil_type(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="soil_type", min_len=2, max_len=80)

    @field_validator("season", mode="before")
    @classmethod
    def check_season(cls, v: Any) -> Any:
        return _normalize_season_input(v)

    @field_validator("irrigation_availability")
    @classmethod
    def check_irrigation(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="irrigation_availability", min_len=2, max_len=60)

    @field_validator("language")
    @classmethod
    def check_lang(cls, v: str) -> str:
        return validate_language_code(v, required=True) or "en"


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
    farm_id: Optional[int] = Field(default=None, gt=0)
    soil_ph: Optional[float] = Field(default=None, ge=3.0, le=10.5)
    nitrogen_kg_ha: Optional[float] = Field(default=None, ge=0, le=2000)
    phosphorus_kg_ha: Optional[float] = Field(default=None, ge=0, le=1000)
    potassium_kg_ha: Optional[float] = Field(default=None, ge=0, le=2000)
    organic_carbon_pct: Optional[float] = Field(default=None, ge=0, le=15)
    language: str = Field(default="en", max_length=10)

    @field_validator("soil_type")
    @classmethod
    def check_soil_type(cls, v: str) -> str:
        return sanitize_clean_text(v, field_name="soil_type", min_len=2, max_len=80)

    @field_validator("crop_target")
    @classmethod
    def check_crop_target(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_clean_text(v, field_name="crop_target", max_len=100, allow_empty=True)
        return cleaned or None

    @field_validator("language")
    @classmethod
    def check_lang(cls, v: str) -> str:
        return validate_language_code(v, required=True) or "en"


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
