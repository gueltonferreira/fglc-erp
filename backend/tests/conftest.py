import os

# Disable DB development-create enforcement for unit/integration fixtures.
# Production uvicorn leaves FGLC_ENFORCE_DEVELOPMENT_CREATE=1 (default).
os.environ.setdefault('FGLC_ENFORCE_DEVELOPMENT_CREATE', '0')

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.database import engine
from app.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
async def dispose_async_engine_connections():
    yield
    await engine.dispose()
