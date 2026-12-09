"""Database engine, session management, and pgvector-compatible column support."""

from typing import Any, Generator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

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


def is_transaction_pooler_url(raw_url: str) -> bool:
    """Detect Supabase Supavisor transaction mode (:6543) or ?pgbouncer=true URLs."""
    url = (raw_url or "").strip()
    if not url or url.startswith("sqlite"):
        return False
    parsed = urlsplit(url)
    if parsed.port == 6543:
        return True
    return any(k.lower() == "pgbouncer" and v.lower() == "true" for k, v in parse_qsl(parsed.query))


def normalize_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL URLs for psycopg3, Supabase SSL, and Supavisor poolers."""
    url = (raw_url or "").strip()
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)

    if not url.startswith("postgresql"):
        return url

    parsed = urlsplit(url)
    qsl = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k.lower() != "pgbouncer"]
    host = (parsed.hostname or "").lower()
    if (host.endswith(".supabase.co") or host.endswith(".supabase.com")) and not any(
        k.lower() == "sslmode" for k, _ in qsl
    ):
        qsl.append(("sslmode", "require"))

    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(qsl), parsed.fragment))


def build_connect_args(raw_url: str) -> dict[str, Any]:
    """Build dialect-appropriate driver connect_args including pooler prepared-statement handling."""
    url = (raw_url or "").strip()
    if not url or url.startswith("sqlite"):
        return {"check_same_thread": False}

    args: dict[str, Any] = {"connect_timeout": 10}
    if is_transaction_pooler_url(url):
        # Transaction poolers (Supavisor :6543 / PgBouncer) cannot share named prepared statements across backends
        args["prepare_threshold"] = None
    return args


database_url = normalize_database_url(settings.DATABASE_URL)
connect_args = build_connect_args(settings.DATABASE_URL)

engine_kwargs: dict[str, Any] = {
    "connect_args": connect_args,
    "pool_pre_ping": True,
}
if not database_url.startswith("sqlite"):
    engine_kwargs.update(
        {
            "pool_size": 5,
            "max_overflow": 5,
            "pool_timeout": 15,
            "pool_recycle": 1800,
        }
    )

engine = create_engine(database_url, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def ensure_pgvector_extension() -> None:
    """Enable pgvector extension when running against PostgreSQL."""
    if not settings.is_postgres:
        return
    with engine.begin() as conn:
        already_installed = conn.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
        ).scalar()
        if already_installed:
            return
        has_extensions_schema = conn.execute(
            text("SELECT 1 FROM pg_namespace WHERE nspname = 'extensions'")
        ).scalar()
        if has_extensions_schema:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions"))
        else:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))


def _has_leading_auth_index(conn, insp, tbl: str, dialect_name: str) -> bool:
    """Return True if an index or unique constraint on tbl already starts with auth_user_id."""
    indexes_meta = insp.get_indexes(tbl)
    if any((idx.get("column_names") or [])[:1] == ["auth_user_id"] for idx in indexes_meta):
        return True
    unique_constraints = insp.get_unique_constraints(tbl)
    if any((uc.get("column_names") or [])[:1] == ["auth_user_id"] for uc in unique_constraints):
        return True
    if dialect_name == "sqlite":
        for row in conn.execute(text(f'PRAGMA index_list("{tbl}")')).fetchall():
            iname = str(row[1]).replace('"', '""')
            cols = conn.execute(text(f'PRAGMA index_info("{iname}")')).fetchall()
            if cols and cols[0][2] == "auth_user_id":
                return True
    return False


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
            if not _has_leading_auth_index(conn, insp, tbl, dialect_name) and idx_name not in indexes:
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
