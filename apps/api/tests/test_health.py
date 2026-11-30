import pytest
from httpx import AsyncClient
from tests.conftest import FakeSession


@pytest.mark.asyncio
async def test_health_ok(client: AsyncClient) -> None:
    """GIVEN postgres e redis saudaveis WHEN GET /health THEN 200 e status ok."""
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    names = {item["name"] for item in body["components"]}
    assert names == {"postgres", "redis"}


@pytest.mark.asyncio
async def test_health_degraded_when_db_fails(client: AsyncClient, session: FakeSession) -> None:
    session.fail_execute = True
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
