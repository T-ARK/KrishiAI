"""Database engine, session management, and pgvector-compatible column support."""

from typing import Generator

from sqlalchemy import JSON, String, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.core.config import get_settings

USER_SCOPED_TABLES = (
    "users",
    "farmer_profiles",
    "farms",
    "crops",
    "conversations",
    "messages",
    "disease_analyses",
    "weather_records",
    "farming_alerts",
    "crop_recommendations",
    "soil_records",
    "farming_activities",
)

settings = get_settings()


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all KrishiAI models."""


class AuthUUID(TypeDecorator):
    """Stores Supabase auth_user_id natively as UUID on PostgreSQL and String(36) on SQLite."""

    impl = String(36)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import UUID as PG_UUID

            return dialect.type_descriptor(PG_UUID(as_uuid=False))
        return dialect.type_descriptor(String(36))


class EmbeddingVector(TypeDecorator):
    """Stores 384-d embeddings natively in pgvector on PostgreSQL and JSON on SQLite."""

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int = 384):
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            try:
                from pgvector.sqlalchemy import Vector

                return dialect.type_descriptor(Vector(self.dim))
            except Exception:
                return dialect.type_descriptor(JSON())
        return dialect.type_descriptor(JSON())


database_url = settings.DATABASE_URL
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}

engine = create_engine(
    database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def ensure_pgvector_extension() -> None:
    """Enable pgvector extension when running against PostgreSQL."""
    if not settings.is_postgres:
        return
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))


def ensure_schema_columns(target_engine=None) -> None:
    """Idempotently add auth_user_id columns/indexes and widen URL columns on existing DBs."""
    db_engine = target_engine or engine
    insp = inspect(db_engine)
    dialect_name = db_engine.dialect.name

    with db_engine.begin() as conn:
        for tbl in USER_SCOPED_TABLES:
            if not insp.has_table(tbl):
                continue
            cols = {c["name"] for c in insp.get_columns(tbl)}
            if "auth_user_id" not in cols:
                if dialect_name == "postgresql":
                    conn.execute(text(f"ALTER TABLE public.{tbl} ADD COLUMN IF NOT EXISTS auth_user_id UUID"))
                else:
                    conn.execute(text(f'ALTER TABLE "{tbl}" ADD COLUMN auth_user_id VARCHAR(36)'))
            indexes = {idx["name"] for idx in insp.get_indexes(tbl)}
            idx_name = f"ix_{tbl}_auth_user_id"
            if idx_name not in indexes:
                if dialect_name == "postgresql":
                    conn.execute(text(f"CREATE INDEX IF NOT EXISTS {idx_name} ON public.{tbl} (auth_user_id)"))
                else:
                    conn.execute(text(f'CREATE INDEX IF NOT EXISTS "{idx_name}" ON "{tbl}" (auth_user_id)'))

        if dialect_name == "postgresql":
            for tbl, col in (("messages", "image_path"), ("disease_analyses", "image_url")):
                if insp.has_table(tbl):
                    col_info = next((c for c in insp.get_columns(tbl) if c["name"] == col), None)
                    if col_info is not None and getattr(col_info["type"], "length", None) is not None:
                        conn.execute(text(f"ALTER TABLE public.{tbl} ALTER COLUMN {col} TYPE TEXT"))


def get_db() -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
