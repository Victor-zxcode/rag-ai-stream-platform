from uuid import uuid4

import pytest
from tests.conftest import FakeLlm, FakeSession, SessionFactory

from rag_api.worker import ingest_document, shutdown


@pytest.mark.asyncio
async def test_ingest_document_job(settings, tmp_path, monkeypatch) -> None:
    source = tmp_path / "a.txt"
    source.write_text("conteudo legado para ingestao batch.", encoding="utf-8")
    session = FakeSession()
    from rag_api.models import Document, DocumentStatus

    document = Document(
        id=uuid4(),
        user_id="u",
        tenant_id="t",
        filename="a.txt",
        content_type="text/plain",
        storage_path=str(source),
        status=DocumentStatus.pending,
    )
    session.add(document)
    ctx = {
        "session_factory": SessionFactory(session),
        "settings": settings,
        "llm": FakeLlm(),
    }
    await ingest_document(ctx, str(document.id), "t", "u")
    assert session.documents[document.id].status == DocumentStatus.ready


@pytest.mark.asyncio
async def test_shutdown_without_engine() -> None:
    await shutdown({})
