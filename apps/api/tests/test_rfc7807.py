import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_validation_error_is_problem_json(client: AsyncClient) -> None:
    """GIVEN payload invalido WHEN POST /api/v1/auth/dev-token THEN RFC 7807."""
    response = await client.post("/api/v1/auth/dev-token", json={})
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["type"] == "https://api.rag.local/errors/validation"
    assert body["title"]
    assert body["status"] == 422
    assert body["detail"]
    assert body["instance"] == "/api/v1/auth/dev-token"
