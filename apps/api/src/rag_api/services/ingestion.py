import asyncio
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from rag_api.config import Settings
from rag_api.models import Document, DocumentChunk, DocumentStatus
from rag_api.services.embedding_service import EmbeddingService
from rag_api.services.text import chunk_text


def extract_pdf_text(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages)


async def process_document(
    session: AsyncSession,
    *,
    document_id: UUID,
    tenant_id: str | None = None,
    user_id: str | None = None,
    settings: Settings,
    llm: EmbeddingService,
) -> None:
    query = select(Document).where(Document.id == document_id)
    if tenant_id is not None:
        query = query.where(Document.tenant_id == tenant_id)
    if user_id is not None:
        query = query.where(Document.user_id == user_id)
    document = (await session.execute(query)).scalar_one_or_none()
    if document is None:
        return
    source_path = Path(document.storage_path)
    document.status = DocumentStatus.processing
    await session.commit()
    try:
        text = await _read_source(source_path, document.content_type)
        pieces = chunk_text(text)
        if not pieces:
            document.status = DocumentStatus.failed
            document.error_message = "Documento sem texto extraivel."
            await session.commit()
            return
        embeddings = await llm.embed_documents(pieces)
        await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
        for index, (content, vector) in enumerate(zip(pieces, embeddings, strict=True)):
            session.add(
                DocumentChunk(
                    document_id=document.id,
                    user_id=document.user_id,
                    tenant_id=document.tenant_id,
                    chunk_text=content,
                    chunk_index=index,
                    doc_type="user_upload",
                    embedding=vector,
                )
            )
        document.status = DocumentStatus.ready
        document.error_message = None
        await session.commit()
    except Exception:
        await session.rollback()
        stored = (
            await session.execute(select(Document).where(Document.id == document_id))
        ).scalar_one_or_none()
        if stored is not None:
            stored.status = DocumentStatus.failed
            stored.error_message = "Falha ao vetorizar o documento."
            await session.commit()
        raise


async def _read_source(path: Path, content_type: str) -> str:
    if content_type == "application/pdf" or path.suffix.lower() == ".pdf":
        return await asyncio.to_thread(extract_pdf_text, path)
    return await asyncio.to_thread(path.read_text, "utf-8")


async def get_tenant_document(
    session: AsyncSession,
    *,
    document_id: UUID,
    tenant_id: str,
    user_id: str,
) -> Document | None:
    result = await session.execute(
        select(Document).where(
            Document.id == document_id,
            Document.tenant_id == tenant_id,
            Document.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()
