"""SQLAlchemy ORM models for all KrishiAI database tables."""

from datetime import date, datetime, timezone
from typing import Any, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import AuthUUID, Base, EmbeddingVector


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """1. users — registered farmer/user accounts and credentials."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    is_onboarded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    profile: Mapped[Optional["FarmerProfile"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    farms: Mapped[List["Farm"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class FarmerProfile(Base):
    """2. farmer_profiles — personalized agronomic context collected during onboarding."""

    __tablename__ = "farmer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    farmer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    village: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    farm_size_acres: Mapped[float] = mapped_column(Float, nullable=False)
    soil_type: Mapped[str] = mapped_column(String(80), nullable=False)
    main_crops: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    irrigation_type: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="profile")


class Farm(Base):
    """3. farms — individual land parcels belonging to a farmer."""

    __tablename__ = "farms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    village: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    area_acres: Mapped[float] = mapped_column(Float, nullable=False)
    soil_type: Mapped[str] = mapped_column(String(80), nullable=False)
    soil_ph: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    irrigation_type: Mapped[str] = mapped_column(String(80), nullable=False)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="farms")
    crops: Mapped[List["Crop"]] = relationship(back_populates="farm", cascade="all, delete-orphan")


class Crop(Base):
    """4. crops — crops planted on a user's farm."""

    __tablename__ = "crops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    farm_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("farms.id", ondelete="CASCADE"), index=True, nullable=False
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    crop_name: Mapped[str] = mapped_column(String(100), nullable=False)
    variety: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    season: Mapped[str] = mapped_column(String(40), nullable=False)
    sowing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    growth_stage: Mapped[str] = mapped_column(String(60), default="vegetative", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="active", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    farm: Mapped["Farm"] = relationship(back_populates="crops")


class Conversation(Base):
    """5. conversations — AI farming assistant chat threads."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(200), default="New Farming Consultation", nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    crop_context: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    messages: Mapped[List["Message"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at"
    )


class Message(Base):
    """6. messages — individual chat messages and structured AI responses."""

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    conversation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    structured_response: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    image_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


class DiseaseAnalysis(Base):
    """7. disease_analyses — Plant Doctor image + symptom analysis history."""

    __tablename__ = "disease_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    farm_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farms.id", ondelete="SET NULL"), nullable=True
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    crop_name: Mapped[str] = mapped_column(String(100), nullable=False)
    affected_part: Mapped[str] = mapped_column(String(60), nullable=False)
    symptoms_text: Mapped[str] = mapped_column(Text, nullable=False)
    image_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    image_url: Mapped[str] = mapped_column(Text, nullable=False)
    possible_condition: Mapped[str] = mapped_column(String(160), nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(20), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    visual_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    detected_symptoms: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    possible_causes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    recommended_next_steps: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    prevention_guidance: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    expert_consultation_warning: Mapped[str] = mapped_column(Text, nullable=False)
    analysis_mode: Mapped[str] = mapped_column(String(60), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class WeatherRecord(Base):
    """8. weather_records — live weather snapshots & 5-day forecast logs per user location."""

    __tablename__ = "weather_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    humidity_pct: Mapped[float] = mapped_column(Float, nullable=False)
    rain_probability_pct: Mapped[float] = mapped_column(Float, nullable=False)
    precipitation_mm: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    wind_speed_kmh: Mapped[float] = mapped_column(Float, nullable=False)
    condition: Mapped[str] = mapped_column(String(100), nullable=False)
    forecast_json: Mapped[List[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    advisory_notes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FarmingAlert(Base):
    """9. farming_alerts — verified weather-derived alerts and user crop reminders."""

    __tablename__ = "farming_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    alert_type: Mapped[str] = mapped_column(String(40), nullable=False)  # weather | crop_reminder | soil
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # info | warning | high
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CropRecommendation(Base):
    """10. crop_recommendations — logged recommendation queries and scored outputs."""

    __tablename__ = "crop_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    farm_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farms.id", ondelete="SET NULL"), nullable=True
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    input_params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    recommended_crops: Mapped[List[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(40), default="agronomy-v1", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SoilRecord(Base):
    """11. soil_records — user soil tests and nutrient management guidance logs."""

    __tablename__ = "soil_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    farm_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farms.id", ondelete="SET NULL"), nullable=True
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    crop_target: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    soil_type: Mapped[str] = mapped_column(String(80), nullable=False)
    soil_ph: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nitrogen_kg_ha: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    phosphorus_kg_ha: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    potassium_kg_ha: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    organic_carbon_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    soil_condition: Mapped[str] = mapped_column(String(120), nullable=False)
    deficiencies: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    guidance: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    soil_test_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MarketPrice(Base):
    """12. market_prices — agricultural commodity price records with explicit provenance."""

    __tablename__ = "market_prices"
    __table_args__ = (
        Index("ix_market_prices_lookup", "state", "commodity", "market", "price_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    commodity: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    variety: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    market: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    district: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    state: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    min_price: Mapped[float] = mapped_column(Float, nullable=False)
    max_price: Mapped[float] = mapped_column(Float, nullable=False)
    modal_price: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), default="INR/Quintal", nullable=False)
    price_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(180), nullable=False)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FarmingActivity(Base):
    """13. farming_activities — farmer field operations, irrigation, sowing, and harvest logs."""

    __tablename__ = "farming_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    farm_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farms.id", ondelete="SET NULL"), nullable=True
    )
    crop_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("crops.id", ondelete="SET NULL"), nullable=True
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(AuthUUID(), index=True, nullable=True)
    activity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    activity_date: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="completed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class KnowledgeChunk(Base):
    """RAG agricultural knowledge corpus stored with pgvector embeddings."""

    __tablename__ = "knowledge_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    crop: Mapped[Optional[str]] = mapped_column(String(80), index=True, nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    source_name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Optional[List[float]]] = mapped_column(EmbeddingVector(384), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PasswordResetToken(Base):
    """Password reset token storage (hashed, single-use, time-limited)."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class RevokedToken(Base):
    """Revoked JWT token JTIs so logout immediately invalidates the active token."""

    __tablename__ = "revoked_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    jti_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
