from __future__ import annotations

import pytest
from httpx import AsyncClient, ASGITransport

from api.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def public_auth_header():
    return {}


@pytest.fixture
def internal_auth_header():
    return {"Authorization": "Bearer test-internal-token"}
