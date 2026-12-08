"""Pytest fixtures with isolated temporary SQLite database and TestClient."""

import io
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app


@pytest.fixture(scope="session")
def test_db_engine(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("db") / "test_krishiai.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture()
def db_session(test_db_engine):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_db_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session, tmp_path, monkeypatch):
    from app.core import config
    from app.core.rate_limit import limiter

    limiter.reset()
    settings = config.get_settings()
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(settings, "DEBUG", False)
    monkeypatch.setattr(settings, "SUPABASE_URL", "")
    monkeypatch.setattr(settings, "SUPABASE_PUBLISHABLE_KEY", "")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def make_test_leaf_image_bytes(yellow_spots: bool = True) -> bytes:
    """Create a valid synthetic RGB PNG leaf image for OpenCV + Pillow testing."""
    img = Image.new("RGB", (256, 256), (48, 132, 52))
    draw = ImageDraw.Draw(img)
    if yellow_spots:
        draw.ellipse((40, 40, 120, 120), fill=(220, 200, 45))
        draw.ellipse((140, 110, 195, 165), fill=(120, 75, 35))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
