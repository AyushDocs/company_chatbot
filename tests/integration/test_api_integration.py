from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from api.main import app
from auth.models import AuthContext, AuthLevel


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


class TestHealthEndpoint:
    def test_health_check(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data


class TestMetricsEndpoint:
    def test_metrics_available(self, client):
        response = client.get("/admin/metrics")
        assert response.status_code == 200
        assert b"chatbot_requests_total" in response.content

    def test_dashboard_available(self, client):
        response = client.get("/admin/dashboard")
        assert response.status_code == 200
        data = response.json()
        assert "feedback" in data
        assert "demoted_chunks" in data


class TestSecurityHeadersMiddleware:
    def test_security_headers_present(self, client):
        response = client.get("/health")
        assert "X-Content-Type-Options" in response.headers
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert "X-Frame-Options" in response.headers
        assert response.headers["X-Frame-Options"] == "DENY"
