
"""KrishiAI FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from urllib.parse import urlparse
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import httpx
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIASGIMiddleware
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import ai, alerts, auth, crops, dashboard, farmer, farms, files, market, plant, soil, weather
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine, ensure_pgvector_extension, ensure_schema_columns, normalize_database_url
from app.core.rate_limit import limiter
from app.core.security_log import log_security_event
import app.models  # noqa: F401
from app.services.rag_service import seed_knowledge_base

settings = get_settings()
logger = logging.getLogger(__name__)

LEGACY_SCHEMA_TABLES = {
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
    "market_prices",
    "farming_activities",
    "knowledge_chunks",
    "password_reset_tokens",
    "revoked_tokens",
}


def _upgrade_database_schema(cfg, database_engine=engine) -> None:
    from alembic import command

    inspector = inspect(database_engine)
    schema = "public" if database_engine.dialect.name == "postgresql" else None
    existing_tables = set(inspector.get_table_names(schema=schema))
    has_alembic_version = inspector.has_table("alembic_version", schema=schema)
    existing_app_tables = LEGACY_SCHEMA_TABLES.intersection(existing_tables)

    if not has_alembic_version and existing_app_tables:
        missing_tables = LEGACY_SCHEMA_TABLES - existing_tables
        if missing_tables:
            raise RuntimeError(
                "Existing KrishiAI database schema is incomplete. "
                f"Missing tables: {sorted(missing_tables)}. "
                "Alembic migration was not stamped."
            )

        logger.warning(
            "Existing KrishiAI tables detected without Alembic version history. "
            "Recording the initial migration as applied before upgrading."
        )
        command.stamp(cfg, "001_initial_schema")

    command.upgrade(cfg, "head")


def _build_csp_header(active_settings) -> str:
    """Build strict Content-Security-Policy header for SPA + FastAPI deployment."""
    connect_sources = ["'self'", "https://*.supabase.co", "wss://*.supabase.co", "https://api.github.com"]
    img_sources = ["'self'", "blob:", "data:", "https:"]

    sb_url = active_settings.SUPABASE_URL.strip()
    if sb_url:
        parsed = urlparse(sb_url)
        if parsed.scheme and parsed.netloc:
            connect_sources.append(f"{parsed.scheme}://{parsed.netloc}")
            ws_scheme = "wss" if parsed.scheme == "https" else "ws"
            connect_sources.append(f"{ws_scheme}://{parsed.netloc}")

    if not active_settings.is_production:
        dev_http = ["http://localhost:*", "http://127.0.0.1:*"]
        dev_ws = ["ws://localhost:*", "ws://127.0.0.1:*"]
        connect_sources.extend(dev_http + dev_ws)
        img_sources.extend(dev_http)

    directives = [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src 'self' https://fonts.gstatic.com data:",
        f"img-src {' '.join(dict.fromkeys(img_sources))}",
        f"connect-src {' '.join(dict.fromkeys(connect_sources))}",
        "object-src 'none'",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "form-action 'self'",
    ]
    return "; ".join(directives)


@asynccontextmanager
async def lifespan(app: FastAPI):
    active_settings = get_settings()

    if active_settings.is_production and (
        active_settings.SECRET_KEY
        in (
            "dev-insecure-change-me-before-production-deployment-krishiai",
            "dev-secret-change-in-production",
        )
        or len(active_settings.SECRET_KEY) < 32
    ):
        raise RuntimeError(
            "Set SECRET_KEY to a unique random value of at least 32 characters in production."
        )

    _ = active_settings.cors_origins_list

    if active_settings.is_postgres:
        from alembic.config import Config

        backend_dir = Path(__file__).resolve().parent.parent
        cfg = Config(str(backend_dir / "alembic.ini"))
        cfg.set_main_option("script_location", str(backend_dir / "alembic"))
        cfg.set_main_option(
            "sqlalchemy.url",
            normalize_database_url(active_settings.DATABASE_URL).replace("%", "%%"),
        )

        _upgrade_database_schema(cfg)

        if active_settings.is_supabase_enabled:
            verify_supabase_rls()

    ensure_pgvector_extension()

    Base.metadata.create_all(bind=engine)
    ensure_schema_columns(engine)

    Path(active_settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

    with SessionLocal() as db:
        seed_knowledge_base(db)

    logger.info(
        "KrishiAI startup complete: env=%s postgres=%s supabase=%s managed_cloud=%s static_frontend=%s",
        active_settings.APP_ENV,
        active_settings.is_postgres,
        active_settings.is_supabase_enabled,
        active_settings.is_managed_cloud_runtime,
        bool(active_settings.resolved_static_frontend_dir),
    )

    yield


app = FastAPI(
    title="KrishiAI API",
    version="1.0.0",
    description="AI-Powered Smart Farming Assistant Platform for Indian Farmers",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

app.state.limiter = limiter

# Registered inside-out: SlowAPIASGI -> CORS -> HTTPS redirect + Security Headers
app.add_middleware(SlowAPIASGIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


def verify_supabase_rls() -> None:
    """Fail closed if Supabase tenant tables do not have RLS enabled and owner policies."""

    user_scoped_tables = (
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

    all_tables = (
        *user_scoped_tables,
        "knowledge_chunks",
        "market_prices",
        "password_reset_tokens",
        "revoked_tokens",
        "alembic_version",
    )

    with engine.connect() as connection:
        for table_name in all_tables:
            rls_enabled = connection.execute(
                text(
                    """
                    SELECT c.relrowsecurity
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public'
                      AND c.relname = :table_name
                    """
                ),
                {"table_name": table_name},
            ).scalar()

            if rls_enabled is not True:
                raise RuntimeError(
                    f"Supabase RLS is not enabled on public.{table_name}."
                )

        for table_name in user_scoped_tables:
            policy_count = connection.execute(
                text(
                    """
                    SELECT count(*)
                    FROM pg_policies
                    WHERE schemaname = 'public'
                      AND tablename = :table_name
                      AND policyname IN (
                        :select_policy,
                        :insert_policy,
                        :update_policy,
                        :delete_policy
                      )
                    """
                ),
                {
                    "table_name": table_name,
                    "select_policy": f"{table_name}_owner_select",
                    "insert_policy": f"{table_name}_owner_insert",
                    "update_policy": f"{table_name}_owner_update",
                    "delete_policy": f"{table_name}_owner_delete",
                },
            ).scalar()

            if policy_count != 4:
                raise RuntimeError(
                    f"Supabase owner policies are incomplete on public.{table_name}."
                )


@app.middleware("http")
async def enforce_https_and_security_headers(request: Request, call_next):
    active_settings = get_settings()

    if active_settings.is_production:
        peer_host = request.client.host if request.client else ""
        forwarded_proto = (
            request.headers.get("x-forwarded-proto") or ""
        ).split(",")[0].strip().lower()

        use_https = request.url.scheme == "https"

        if active_settings.is_trusted_proxy(peer_host) and forwarded_proto:
            use_https = forwarded_proto == "https"

        if not use_https and request.url.path != "/health":
            https_url = request.url.replace(scheme="https")
            return RedirectResponse(url=str(https_url), status_code=307)

    response = await call_next(request)

    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault(
        "Referrer-Policy",
        "strict-origin-when-cross-origin",
    )
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), geolocation=(), microphone=(self)",
    )
    response.headers.setdefault(
        "Content-Security-Policy",
        _build_csp_header(active_settings),
    )

    if active_settings.is_production:
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )

    return response


Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

app.include_router(auth.router)
app.include_router(farmer.router)
app.include_router(farms.router)
app.include_router(ai.router)
app.include_router(plant.router)
app.include_router(files.router)
app.include_router(weather.router)
app.include_router(crops.router)
app.include_router(soil.router)
app.include_router(market.router)
app.include_router(alerts.router)
app.include_router(dashboard.router)


@app.get("/health")
@limiter.exempt
def health_check():
    active_settings = get_settings()

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    except SQLAlchemyError as exc:
        logger.error(
            "Database health check failed (%s).",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Database is unavailable.",
        ) from exc

    if active_settings.is_production:
        return {
            "status": "ok",
            "service": active_settings.APP_NAME,
        }

    return {
        "status": "ok",
        "service": active_settings.APP_NAME,
        "database_dialect": (
            "postgresql" if active_settings.is_postgres else "sqlite"
        ),
        "supabase_configured": active_settings.is_supabase_enabled,
        "ai_provider": active_settings.AI_PROVIDER,
        "groq_configured": bool(active_settings.GROQ_API_KEY),
        "gemini_configured": bool(active_settings.GEMINI_API_KEY),
        "openai_configured": bool(active_settings.OPENAI_API_KEY),
        "agmarknet_configured": bool(active_settings.DATA_GOV_API_KEY),
    }


static_frontend_dir = settings.resolved_static_frontend_dir

if static_frontend_dir is not None:
    assets_dir = static_frontend_dir / "assets"
    images_dir = static_frontend_dir / "images"

    if assets_dir.exists():
        app.mount(
            "/assets",
            StaticFiles(directory=str(assets_dir)),
            name="frontend_assets",
        )

    if images_dir.exists():
        app.mount(
            "/images",
            StaticFiles(directory=str(images_dir)),
            name="frontend_images",
        )

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "uploads/")):
            raise HTTPException(status_code=404, detail="Not Found")

        base_resolved = static_frontend_dir.resolve()
        candidate = (base_resolved / full_path).resolve()

        if (
            full_path
            and full_path != "index.html"
            and candidate.is_file()
            and candidate.is_relative_to(base_resolved)
        ):
            return FileResponse(str(candidate))

        index_path = static_frontend_dir / "index.html"
        html_content = index_path.read_text(encoding="utf-8")

        active_settings = get_settings()

        runtime_json = json.dumps(
            {
                "supabaseUrl": active_settings.SUPABASE_URL.strip(),
                "supabasePublishableKey": (
                    active_settings.SUPABASE_PUBLISHABLE_KEY.strip()
                ),
                "storageBucket": (
                    active_settings.SUPABASE_STORAGE_BUCKET.strip()
                ),
            }
        ).replace("<", "\\u003c")

        script_tag = (
            '<script id="krishiai-runtime-config" '
            f'type="application/json">{runtime_json}</script>'
        )

        if "</head>" in html_content:
            html_content = html_content.replace(
                "</head>",
                f"    {script_tag}\n  </head>",
                1,
            )

        return HTMLResponse(
            content=html_content,
            status_code=200,
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )


def _error_payload(
    status_code: int,
    detail: str,
    error_code: str,
    extra: dict | None = None,
) -> dict:
    payload = {
        "detail": detail,
        "error_code": error_code,
        "status_code": status_code,
        "request_id": uuid.uuid4().hex[:12],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    if extra:
        payload.update(extra)

    return payload


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
):
    detail = (
        exc.detail
        if isinstance(exc.detail, str)
        else str(exc.detail or "Request error")
    )

    payload = _error_payload(
        exc.status_code,
        detail,
        f"HTTP_{exc.status_code}",
    )

    if exc.status_code in (401, 403) and not getattr(
        request.state,
        "_auth_logged",
        False,
    ):
        log_security_event(
            "auth_denied",
            level=logging.WARNING,
            request=request,
            status_code=exc.status_code,
            reason=f"http_{exc.status_code}",
            request_id=payload["request_id"],
        )

    return JSONResponse(
        status_code=exc.status_code,
        content=payload,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    formatted_errors = []
    messages = []

    for err in exc.errors():
        loc = [
            str(x)
            for x in err.get("loc", ())
            if x not in ("body", "query", "path")
        ]

        field_name = ".".join(loc) if loc else "request"
        msg = err.get("msg", "Invalid value")

        formatted_errors.append(
            {
                "field": field_name,
                "message": msg,
            }
        )

        messages.append(f"{field_name}: {msg}")

    summary = (
        "; ".join(messages)
        if messages
        else "One or more input fields are invalid."
    )

    return JSONResponse(
        status_code=422,
        content=_error_payload(
            422,
            summary,
            "VALIDATION_ERROR",
            {"errors": formatted_errors},
        ),
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_exception_handler(
    request: Request,
    exc: RateLimitExceeded,
):
    payload = _error_payload(
        429,
        "Too many requests in a short window. Please wait a few seconds and try again.",
        "RATE_LIMIT_EXCEEDED",
    )

    log_security_event(
        "rate_limit_exceeded",
        level=logging.WARNING,
        request=request,
        status_code=429,
        reason="rate_limit_exceeded",
        request_id=payload["request_id"],
    )

    return JSONResponse(
        status_code=429,
        content=payload,
    )


@app.exception_handler(SQLAlchemyError)
async def db_exception_handler(
    request: Request,
    exc: SQLAlchemyError,
):
    err_id = uuid.uuid4().hex[:12]

    logger.error(
        "Database error [%s] on %s %s: %s",
        err_id,
        request.method,
        request.url.path,
        type(exc).__name__,
    )

    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database operation could not be completed. Please try again shortly.",
            "error_code": "DATABASE_ERROR",
            "status_code": 503,
            "request_id": err_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


@app.exception_handler(httpx.HTTPError)
async def upstream_http_exception_handler(
    request: Request,
    exc: httpx.HTTPError,
):
    err_id = uuid.uuid4().hex[:12]

    logger.warning(
        "Upstream HTTP error [%s] on %s %s: %s",
        err_id,
        request.method,
        request.url.path,
        type(exc).__name__,
    )

    return JSONResponse(
        status_code=502,
        content={
            "detail": "An external agricultural or weather service did not respond in time. Please try again.",
            "error_code": "UPSTREAM_ERROR",
            "status_code": 502,
            "request_id": err_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(
    request: Request,
    exc: Exception,
):
    err_id = uuid.uuid4().hex[:12]

    logger.error(
        "Unhandled exception [%s] while handling %s %s",
        err_id,
        request.method,
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    active_settings = get_settings()

    detail = (
        (
            str(exc) or "An unexpected error occurred."
        )
        if active_settings.DEBUG and not active_settings.is_production
        else "An unexpected internal error occurred. Please try again."
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": detail,
            "error_code": "INTERNAL_ERROR",
            "status_code": 500,
            "request_id": err_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

