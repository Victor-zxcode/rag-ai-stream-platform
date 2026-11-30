import os

import pytest
from httpx import ASGITransport, AsyncClient

from rag_api.config import get_settings
from rag_api.main import create_app


@pytest.mark.skipif(
    os.getenv("RUN_SERVICE_INTEGRATION") != "1",
    reason="Requer Postgres e Redis locais; ativado no CI com servicos de teste.",
)
async def test_health_with_postgres_redis_and_arq() -> None:
    """GIVEN servicos locais migrados WHEN health e consultado THEN componentes estao prontos."""
    app = create_app(get_settings())
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert {component["name"] for component in body["components"]} == {"postgres", "redis"}
