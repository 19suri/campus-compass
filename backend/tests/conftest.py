import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, get_db
from app.main import app
from app.seed_data import seed_jobs


@pytest.fixture()
def client(monkeypatch):
    from app.workspace import require_ai_ready
    from app.settings import settings
    monkeypatch.setattr(settings, "live_jobs_enabled", False)
    monkeypatch.setattr(settings, "career_sources_enabled", False)
    monkeypatch.setattr("app.workspace.runtime_credentials", {})
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    # Existing workflow tests isolate business rules from the separately tested setup gate.
    app.dependency_overrides[require_ai_ready] = lambda: None
    monkeypatch.setattr("app.workspace.ai_verification", {})
    with TestSession() as session:
        seed_jobs(session)

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
