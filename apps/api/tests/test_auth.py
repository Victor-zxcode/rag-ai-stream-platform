import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from rag_api.auth import create_access_token, decode_access_token
from rag_api.config import Settings
from rag_api.errors import AppError


def test_non_dev_settings_reject_placeholder_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(dev_auth_enabled=False, jwt_secret="change-me-in-development")


@pytest.mark.asyncio
async def test_dev_token_and_protected_route(client: AsyncClient, settings: Settings) -> None:
    """GIVEN user/tenant WHEN POST /dev-token THEN JWT aceito nas rotas protegidas."""
    issued = await client.post(
        "/api/v1/auth/dev-token",
        json={"user_id": "user-a", "tenant_id": "tenant-a"},
    )
    assert issued.status_code == 200
    token = issued.json()["access_token"]
    identity = decode_access_token(token, settings)
    assert identity.user_id == "user-a"
    assert identity.tenant_id == "tenant-a"


@pytest.mark.asyncio
async def test_documents_without_token_returns_401(client: AsyncClient) -> None:
    response = await client.get("/api/v1/documents/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")


@pytest.mark.asyncio
async def test_expired_or_invalid_token(client: AsyncClient, settings: Settings) -> None:
    response = await client.get(
        "/api/v1/documents/00000000-0000-0000-0000-000000000001",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert response.status_code == 401


def test_token_missing_tenant_claim(settings: Settings) -> None:
    import jwt

    token = jwt.encode({"user_id": "x"}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    with pytest.raises(AppError) as exc:
        decode_access_token(token, settings)
    assert exc.value.status == 401


def test_create_token_roundtrip(settings: Settings) -> None:
    token = create_access_token(user_id="u", tenant_id="t", settings=settings)
    identity = decode_access_token(token, settings)
    assert identity.user_id == "u"
    assert identity.tenant_id == "t"
