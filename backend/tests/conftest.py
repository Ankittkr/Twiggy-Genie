from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Force isolated test environment before importing app
PROJECT_ROOT = Path(__file__).resolve().parents[2]
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-at-least-32-chars-long"
os.environ["LLM_PROVIDER"] = "groq"
os.environ["GROQ_API_KEY"] = ""  # Keep unit tests deterministic & offline

from backend.app.core import config as config_mod  # noqa: E402
from backend.app.core import database as db_mod  # noqa: E402

config_mod.get_settings.cache_clear()

from backend.app.core.database import Base, get_db  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.app.services.seed import seed_database  # noqa: E402
from mcp_server import auth as mcp_auth  # noqa: E402
from mcp_server import server as mcp_server_mod  # noqa: E402


@pytest.fixture(scope="session")
def test_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    # Seed the real dataset once into the isolated test database
    with TestingSessionLocal() as session:
        seed_database(session, data_dir=PROJECT_ROOT / "data")

    # Point global engine/session factory & MCP override to test DB
    db_mod._engine = engine
    db_mod._session_factory = TestingSessionLocal
    mcp_server_mod.set_session_factory_override(TestingSessionLocal)
    yield engine
    mcp_server_mod.set_session_factory_override(None)
    engine.dispose()


@pytest.fixture()
def db_session(test_engine) -> Generator[Session, None, None]:
    TestingSessionLocal = db_mod._session_factory
    assert TestingSessionLocal is not None
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(test_engine) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_get_db():
        assert db_mod._session_factory is not None
        s = db_mod._session_factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def issue_token(client: TestClient, **profile_overrides) -> str:
    payload = {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Bengaluru",
        "budget": 500,
    }
    payload.update(profile_overrides)
    resp = client.post("/api/eval/token", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["token"]
