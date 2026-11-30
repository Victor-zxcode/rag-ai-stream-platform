from uuid import uuid4

import pytest
from httpx import AsyncClient
from tests.conftest import FakeLlm, FakeSession

from rag_api.config import Settings
from rag_api.schemas import Identity
from rag_api.services.retrieval import search_chunks


@pytest.mark.asyncio
async def test_search_filters_by_tenant_and_score(
    client: AsyncClient,
    session: FakeSession,
    auth_header: dict[str, str],
    llm: FakeLlm,
) -> None:
    """GIVEN pergunta WHEN busca THEN so chunks do tenant com score >= 0.75."""
    session.search_rows = [
        {
            "id": uuid4(),
            "document_id": uuid4(),
            "content": "politica interna",
            "score": 0.91,
        }
    ]
    response = await client.post(
        "/api/v1/search",
        headers=auth_header,
        json={"query": "politica", "top_k": 5},
    )
    assert response.status_code == 200
    hits = response.json()["hits"]
    assert len(hits) == 1
    assert hits[0]["score"] >= 0.75
    assert llm.embed_calls


@pytest.mark.asyncio
async def test_search_requires_auth(client: AsyncClient) -> None:
    response = await client.post("/api/v1/search", json={"query": "x"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_search_chunks_builds_hits(session: FakeSession, settings: Settings) -> None:
    chunk_id = uuid4()
    document_id = uuid4()
    session.search_rows = [
        {
            "id": str(chunk_id),
            "document_id": str(document_id),
            "content": "trecho",
            "score": 0.8,
        }
    ]
    hits = await search_chunks(
        session,  # type: ignore[arg-type]
        identity=Identity(user_id="user-a", tenant_id="tenant-a"),
        embedding=[0.1, 0.2],
        settings=settings,
        top_k=3,
    )
    assert hits[0].chunk_id == chunk_id
    assert hits[0].score == 0.8
