"""Tests for health check endpoints."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from crypto_trader.api.app import create_app


@pytest.fixture
def app():
    """Create the FastAPI app for testing."""
    return create_app()


@pytest.mark.asyncio
async def test_health_endpoint(app) -> None:
    """Health endpoint should return 200 with service info."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "service" in data
    assert "version" in data


@pytest.mark.asyncio
async def test_health_ready_endpoint(app) -> None:
    """Readiness endpoint should return 200."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get("/health/ready")

    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "checks" in data
