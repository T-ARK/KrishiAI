"""KrishiAI FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import ai, alerts, auth, crops, dashboard, farmer, farms, market, plant, soil, weather
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine, ensure_pgvector_extension
from app.core.rate_limit import limiter
import app.models  # noqa: F401
from app.services.rag_service import seed_knowledge_base

settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.APP_ENV.lower() == "production" and (
        settings.SECRET_KEY == "dev-insecure-change-me-before-production-deployment-krishiai"
        or len(settings.SECRET_KEY) < 32
    ):
        raise RuntimeError("Set SECRET_KEY to a unique random value of at least 32 characters in production.")
    ensure_pgvector_extension()
    Base.metadata.create_all(bind=engine)
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        seed_knowledge_base(db)
    yield


app = FastAPI(
    title="KrishiAI API",
    version="1.0.0",
    description="AI-Powered Smart Farming Assistant Platform for Indian Farmers",
    lifespan=lifespan,
)

app.state.limiter = limiter

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=(), microphone=(self)")
    return response

upload_path = Path(settings.UPLOAD_DIR)
upload_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

app.include_router(auth.router)
app.include_router(farmer.router)
app.include_router(farms.router)
app.include_router(ai.router)
app.include_router(plant.router)
app.include_router(weather.router)
app.include_router(crops.router)
app.include_router(soil.router)
app.include_router(market.router)
app.include_router(alerts.router)
app.include_router(dashboard.router)


@app.get("/health")
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.error("Database health check failed (%s).", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Database is unavailable.") from exc
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "database_dialect": "postgresql" if settings.is_postgres else "sqlite",
        "supabase_configured": settings.is_supabase_enabled,
        "ai_provider": settings.AI_PROVIDER,
        "groq_configured": bool(settings.GROQ_API_KEY),
        "gemini_configured": bool(settings.GEMINI_API_KEY),
        "openai_configured": bool(settings.OPENAI_API_KEY),
        "agmarknet_configured": bool(settings.DATA_GOV_API_KEY),
    }


static_frontend_dir = settings.resolved_static_frontend_dir
if static_frontend_dir is not None:
    assets_dir = static_frontend_dir / "assets"
    images_dir = static_frontend_dir / "images"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets")
    if images_dir.exists():
        app.mount("/images", StaticFiles(directory=str(images_dir)), name="frontend_images")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "uploads/")):
            raise HTTPException(status_code=404, detail="Not Found")
        base_resolved = static_frontend_dir.resolve()
        candidate = (base_resolved / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(base_resolved):
            return FileResponse(str(candidate))
        index_path = base_resolved / "index.html"
        html_content = index_path.read_text(encoding="utf-8")
        runtime_json = json.dumps(
            {
                "supabaseUrl": settings.SUPABASE_URL.strip(),
                "supabasePublishableKey": settings.SUPABASE_PUBLISHABLE_KEY.strip(),
                "storageBucket": settings.SUPABASE_STORAGE_BUCKET.strip(),
            }
        ).replace("<", "\\u003c")
        script_tag = f'<script id="krishiai-runtime-config" type="application/json">{runtime_json}</script>'
        if "</head>" in html_content:
            html_content = html_content.replace("</head>", f"    {script_tag}\n  </head>", 1)
        return HTMLResponse(content=html_content, status_code=200)


def _error_payload(status_code: int, detail: str, error_code: str, extra: dict | None = None) -> dict:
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
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail or "Request error")
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_payload(exc.status_code, detail, f"HTTP_{exc.status_code}"),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    formatted_errors = []
    messages = []
    for err in exc.errors():
        loc = [str(x) for x in err.get("loc", ()) if x not in ("body", "query", "path")]
        field_name = ".".join(loc) if loc else "request"
        msg = err.get("msg", "Invalid value")
        formatted_errors.append({"field": field_name, "message": msg})
        messages.append(f"{field_name}: {msg}")
    summary = "; ".join(messages) if messages else "One or more input fields are invalid."
    return JSONResponse(
        status_code=422,
        content=_error_payload(422, summary, "VALIDATION_ERROR", {"errors": formatted_errors}),
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_exception_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content=_error_payload(
            429,
            "Too many requests in a short window. Please wait a few seconds and try again.",
            "RATE_LIMIT_EXCEEDED",
        ),
    )


@app.exception_handler(SQLAlchemyError)
async def db_exception_handler(request: Request, exc: SQLAlchemyError):
    err_id = uuid.uuid4().hex[:12]
    logger.error("Database error [%s] on %s %s: %s", err_id, request.method, request.url.path, type(exc).__name__)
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
async def upstream_http_exception_handler(request: Request, exc: httpx.HTTPError):
    err_id = uuid.uuid4().hex[:12]
    logger.warning("Upstream HTTP error [%s] on %s %s: %s", err_id, request.method, request.url.path, type(exc).__name__)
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
async def global_exception_handler(request: Request, exc: Exception):
    err_id = uuid.uuid4().hex[:12]
    logger.error(
        "Unhandled exception [%s] while handling %s %s",
        err_id,
        request.method,
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    detail = (
        str(exc) or "An unexpected error occurred."
        if settings.DEBUG and settings.APP_ENV.lower() != "production"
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
