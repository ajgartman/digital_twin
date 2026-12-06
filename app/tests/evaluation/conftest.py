import os
import sys
from pathlib import Path
from app.core.config import Config

# Ensure imports work when pytest is launched by its console script from this
# directory (which may put app/tests/evaluation, not the repository root, first).
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.main import app
from app.models.database.orm_models import ProcessMeasurement, ElectricMeasurement, VibrationMeasurement


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def readonly_db_session():
    """Read-only session to configured PostgreSQL; no DDL or writes are issued."""
    engine = create_engine(Config.PG_DATABASE_URL)
    try:
        with engine.connect() as connection:
            connection.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
            with Session(bind=connection) as session:
                yield session
    finally:
        engine.dispose()
