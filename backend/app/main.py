"""KrishiAI FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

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
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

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
        return FileResponse(str(base_resolved / "index.html"))


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error(
        "Unhandled exception while handling %s %s",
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
        content={"detail": detail},
    )
