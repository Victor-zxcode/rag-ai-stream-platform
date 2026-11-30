from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from httpx import AsyncClient
from pypdf import PdfWriter
from tests.conftest import FakeLlm, FakeSession

from rag_api.config import Settings, get_settings
from rag_api.errors import problem_response
from rag_api.models import Document, DocumentStatus
from rag_api.services.ingestion import extract_pdf_text, process_document


@pytest.mark.asyncio
async def test_dev_auth_disabled(client: AsyncClient, settings: Settings) -> None:
    settings.dev_auth_enabled = False
    response = await client.post(
        "/api/v1/auth/dev-token",
        json={"user_id": "u", "tenant_id": "t"},
    )
    assert response.status_code == 403
    settings.dev_auth_enabled = True


@pytest.mark.asyncio
async def test_process_document_embed_failure(
    tmp_path: Path, settings: Settings, session: FakeSession
) -> None:
    source = tmp_path / "doc.txt"
    source.write_text("conteudo para falhar embedding.", encoding="utf-8")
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
    llm.embed_error = RuntimeError("boom")
    with pytest.raises(RuntimeError):
        await process_document(session, document_id=document.id, settings=settings, llm=llm)
    assert session.documents[document.id].status == DocumentStatus.failed


def test_extract_pdf_text(tmp_path: Path) -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    buffer = BytesIO()
    writer.write(buffer)
    path = tmp_path / "blank.pdf"
    path.write_bytes(buffer.getvalue())
    text = extract_pdf_text(path)
    assert isinstance(text, str)


def test_problem_response_payload() -> None:
    response = problem_response(
        type="https://api.rag.local/errors/internal",
        title="Erro interno",
        status=500,
        detail="x",
        instance="/health",
    )
    assert response.media_type == "application/problem+json"


def test_get_settings_cache_clear() -> None:
    get_settings.cache_clear()
    first = get_settings()
    second = get_settings()
    assert first is second


@pytest.mark.asyncio
async def test_chat_requires_auth(client: AsyncClient) -> None:
    response = await client.post("/api/v1/chat/stream", json={"prompt": "oi"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_upload_pdf_by_filename(client: AsyncClient, auth_header: dict[str, str]) -> None:
    response = await client.post(
        "/api/v1/documents",
        headers=auth_header,
        files={"file": ("manual.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert response.status_code == 202
