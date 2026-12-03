import re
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
    settings: Settings,
) -> None:
    """GIVEN pergunta WHEN busca THEN so chunks acima do limite configurado."""
    session.search_rows = [
        {
            "id": uuid4(),
            "document_id": uuid4(),
            "chunk_text": "politica interna",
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
    assert hits[0]["score"] >= settings.vector_score_threshold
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
            "chunk_text": "trecho",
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
    assert "doc_type = 'user_upload'" in session.last_statement.text
    assert "doc_type = 'legislation'" in session.last_statement.text
    assert session.last_params["tenant_id"] == "tenant-a"
    assert session.last_params["user_id"] == "user-a"
    assert session.last_params["legislation_tenant_id"] == "system_default"


@pytest.mark.asyncio
async def test_exact_article_search_is_scoped_to_the_internal_cdc(
    session: FakeSession,
    settings: Settings,
) -> None:
    chunk_id = uuid4()
    document_id = uuid4()
    session.search_rows = [
        {
            "id": chunk_id,
            "document_id": document_id,
            "chunk_text": "Art. 11. (Vetado).",
            "score": 1.0,
        }
    ]

    hits = await search_chunks(
        session,  # type: ignore[arg-type]
        identity=Identity(user_id="user-a", tenant_id="tenant-a"),
        embedding=[0.1, 0.2],
        settings=settings,
        top_k=5,
        query="O que diz o décimo primeiro artigo do CDC?",
    )

    assert hits[0].content == "Art. 11. (Vetado)."
    assert "document_id = :cdc_document_id" in session.last_statement.text
    assert session.last_params["cdc_document_id"]


@pytest.mark.asyncio
async def test_exact_article_search_matches_article_after_section_heading(
    session: FakeSession,
    settings: Settings,
) -> None:
    chunk_id = uuid4()
    document_id = uuid4()
    content = "CAPÍTULO IV\nDa Proteção à Saúde\nArt. 8º Os produtos e serviços"
    session.search_rows = [
        {
            "id": chunk_id,
            "document_id": document_id,
            "chunk_text": content,
            "score": 1.0,
        }
    ]

    hits = await search_chunks(
        session,  # type: ignore[arg-type]
        identity=Identity(user_id="user-a", tenant_id="tenant-a"),
        embedding=[0.1, 0.2],
        settings=settings,
        top_k=5,
        query="fala sobre o artigo 8",
    )

    assert hits[0].content == content
    assert re.search(session.last_params["article_pattern"], content, re.IGNORECASE)


@pytest.mark.asyncio
async def test_cdc_overview_query_uses_the_internal_document_intro(
    session: FakeSession,
    settings: Settings,
) -> None:
    chunk_id = uuid4()
    document_id = uuid4()
    session.search_rows = [
        {
            "id": chunk_id,
            "document_id": document_id,
            "chunk_text": "Lei 8.078/1990: Código de Defesa do Consumidor",
            "score": 1.0,
        }
    ]

    hits = await search_chunks(
        session,  # type: ignore[arg-type]
        identity=Identity(user_id="user-a", tenant_id="tenant-a"),
        embedding=[0.1, 0.2],
        settings=settings,
        top_k=5,
        query="O que é o CDC?",
    )

    assert "Código de Defesa do Consumidor (CDC)" in hits[0].content
    assert "Art. 1º: estabelece normas de proteção e defesa do consumidor." in hits[0].content
    assert "Lei 8.078/1990: Código de Defesa do Consumidor" in hits[0].content
    assert "chunk_index = 0" in session.last_statement.text
    assert session.last_params["cdc_document_id"]
