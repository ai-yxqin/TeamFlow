"""Pytest fixtures providing an isolated SQLite database per test session/function."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.config import settings
from backend.database import Base, get_db, seed_default_project
from backend.main import app


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_teamflow.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    with TestingSessionLocal() as db:
        seed_default_project(db)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Ensure tests always start in mock mode with clean key state
    prev_mode = settings.llm_mode
    prev_key = settings.llm_api_key
    settings.llm_mode = "mock"

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
    test_engine.dispose()
    settings.llm_mode = prev_mode
    settings.llm_api_key = prev_key
