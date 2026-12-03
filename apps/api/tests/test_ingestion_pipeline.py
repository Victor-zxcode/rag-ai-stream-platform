from pathlib import Path
from uuid import uuid4

import pytest
from httpx import AsyncClient
from tests.conftest import FakeArq, FakeLlm, FakeSession, seed_document

from rag_api.config import Settings
from rag_api.models import Document, DocumentStatus
from rag_api.services.ingestion import process_document


@pytest.mark.asyncio
async def test_upload_returns_202(
    client: AsyncClient,
    auth_header: dict[str, str],
    arq: FakeArq,
) -> None:
    """GIVEN usuario autenticado e TXT valido WHEN POST /documents THEN 202 e job enfileirado."""
    response = await client.post(
        "/api/v1/documents",
        headers=auth_header,
        files={"file": ("nota.txt", b"conteudo corporativo", "text/plain")},
    )
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "pending"
    assert arq.jobs
    assert arq.jobs[0][0] == "ingest_document"
    assert arq.jobs[0][2]["tenant_id"] == "tenant-a"
    assert arq.jobs[0][2]["user_id"] == "user-a"


@pytest.mark.asyncio
async def test_upload_rejects_unsupported_type(
    client: AsyncClient, auth_header: dict[str, str]
) -> None:
    response = await client.post(
        "/api/v1/documents",
        headers=auth_header,
        files={"file": ("foto.png", b"xxx", "image/png")},
    )
    assert response.status_code == 415


@pytest.mark.asyncio
async def test_upload_rejects_pdf_with_invalid_signature(
    client: AsyncClient, auth_header: dict[str, str]
) -> None:
    response = await client.post(
        "/api/v1/documents",
        headers=auth_header,
        files={"file": ("falso.pdf", b"nao e pdf", "application/pdf")},
    )
    assert response.status_code == 415
    assert response.json()["type"].endswith("invalid-file-signature")


@pytest.mark.asyncio
async def test_upload_rejects_mismatched_extension(
    client: AsyncClient, auth_header: dict[str, str]
) -> None:
    response = await client.post(
        "/api/v1/documents",
        headers=auth_header,
        files={"file": ("nota.png", b"texto valido", "text/plain")},
    )
    assert response.status_code == 415


@pytest.mark.asyncio
async def test_upload_rejects_empty_file(client: AsyncClient, auth_header: dict[str, str]) -> None:
    response = await client.post(
        "/api/v1/documents",
        headers=auth_header,
        files={"file": ("vazio.txt", b"", "text/plain")},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_upload_rejects_file_over_configured_limit(
    client: AsyncClient,
    auth_header: dict[str, str],
    settings: Settings,
) -> None:
    settings.max_upload_bytes = 4
    response = await client.post(
        "/api/v1/documents",
        headers=auth_header,
        files={"file": ("nota.txt", b"conteudo", "text/plain")},
    )
    assert response.status_code == 413
    assert response.headers["content-type"].startswith("application/problem+json")


@pytest.mark.asyncio
async def test_get_document_isolated_by_tenant(
    client: AsyncClient,
    session: FakeSession,
    auth_header: dict[str, str],
    other_auth_header: dict[str, str],
) -> None:
    document = seed_document(session)
    own = await client.get(f"/api/v1/documents/{document.id}", headers=auth_header)
    assert own.status_code == 200
    foreign = await client.get(f"/api/v1/documents/{document.id}", headers=other_auth_header)
    assert foreign.status_code == 404


@pytest.mark.asyncio
async def test_process_document_ready(
    tmp_path: Path, settings: Settings, session: FakeSession
) -> None:
    source = tmp_path / "doc.txt"
    source.write_text("texto suficiente para gerar chunks e embeddings.", encoding="utf-8")
    document = Document(
        id=uuid4(),
        user_id="user-a",
        tenant_id="tenant-a",
        filename="doc.txt",
        content_type="text/plain",
        storage_path=str(source),
        status=DocumentStatus.pending,
    )
    session.add(document)
    llm = FakeLlm()
    await process_document(session, document_id=document.id, settings=settings, llm=llm)
    stored = session.documents[document.id]
    assert stored.status == DocumentStatus.ready
    assert any(getattr(item, "chunk_text", None) for item in session.added)
    assert source.exists()


@pytest.mark.asyncio
async def test_process_document_empty_fails(
    tmp_path: Path, settings: Settings, session: FakeSession
) -> None:
    source = tmp_path / "empty.txt"
    source.write_text("   ", encoding="utf-8")
    document = Document(
        id=uuid4(),
        user_id="user-a",
        tenant_id="tenant-a",
        filename="empty.txt",
        content_type="text/plain",
        storage_path=str(source),
        status=DocumentStatus.pending,
    )
    session.add(document)
    await process_document(session, document_id=document.id, settings=settings, llm=FakeLlm())
    assert session.documents[document.id].status == DocumentStatus.failed


@pytest.mark.asyncio
async def test_process_missing_document(settings: Settings, session: FakeSession) -> None:
    await process_document(session, document_id=uuid4(), settings=settings, llm=FakeLlm())


@pytest.mark.asyncio
async def test_process_document_enforces_identity_scope(
    tmp_path: Path, settings: Settings, session: FakeSession
) -> None:
    source = tmp_path / "private.txt"
    source.write_text("informacao privada", encoding="utf-8")
    document = Document(
        id=uuid4(),
        user_id="user-a",
        tenant_id="tenant-a",
        filename="private.txt",
        content_type="text/plain",
        storage_path=str(source),
        status=DocumentStatus.pending,
    )
    session.add(document)
    await process_document(
        session,
        document_id=document.id,
        tenant_id="tenant-b",
        user_id="user-b",
        settings=settings,
        llm=FakeLlm(),
    )
    assert session.documents[document.id].status == DocumentStatus.pending
    assert source.exists()


@pytest.mark.asyncio
async def test_upload_marks_document_failed_when_queue_is_unavailable(
    client: AsyncClient,
    auth_header: dict[str, str],
    arq: FakeArq,
    session: FakeSession,
) -> None:
    async def fail_enqueue(*_args, **_kwargs):
        raise RuntimeError("redis unavailable")

    arq.enqueue_job = fail_enqueue
    response = await client.post(
        "/api/v1/documents",
        headers=auth_header,
        files={"file": ("nota.txt", b"conteudo corporativo", "text/plain")},
    )
    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/problem+json")
    assert next(iter(session.documents.values())).status == DocumentStatus.failed
