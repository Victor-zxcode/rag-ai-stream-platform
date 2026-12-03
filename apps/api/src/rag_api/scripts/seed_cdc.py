"""Seed the primary Brazilian Consumer Defense Code into pgvector.

Run from ``apps/api`` after applying migrations::

    python -m alembic upgrade head
    python -m rag_api.scripts.seed_cdc

GIVEN the UTF-8 source file is available and the database is migrated,
WHEN this script runs, THEN only Lei 8.078/1990 is embedded and stored as
public ``legislation`` data under the ``system_default`` tenant.
"""

import asyncio
import re
from pathlib import Path

from sqlalchemy import delete, select

from rag_api.config import PROJECT_ROOT, Settings, get_settings
from rag_api.data_sources import CDC_DOCUMENT_ID, CDC_FILENAME, CDC_TENANT_ID, CDC_USER_ID
from rag_api.db import create_engine, create_session_factory
from rag_api.models import Document, DocumentChunk, DocumentStatus
from rag_api.services.embedding_service import EmbeddingService

CDC_PATH = PROJECT_ROOT / "apps" / "api" / "data" / "cdc.txt"
MAX_CHUNK_CHARACTERS = 6_000
_LEGAL_DOCUMENT_START = re.compile(
    r"^\s*(?:LEI|DECRETO)\s+N[º°]\s*[\d.]+,\s+DE\s+\d+"
)

_ARTICLE_START = re.compile(
    r"^\s*Art\.\s*\d+(?:[º°o])?(?:-[A-Za-z0-9]+)?(?=\s|[.:]|$)", re.IGNORECASE
)
_STRUCTURE_START = re.compile(
    r"^\s*(?:LIVRO|T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|PARTE)\b",
    re.IGNORECASE,
)
_PAGE_NUMBER = re.compile(r"^\s*\d{1,4}\s*$")


def chunk_cdc_text(text: str) -> list[str]:
    """Split the CDC at legal-unit boundaries, retaining article and section context."""
    if "\ufffd" in text:
        raise ValueError(
            "cdc.txt contém caracteres de substituição; corrija a codificação UTF-8."
        )

    chunks: list[str] = []
    structural_context: list[str] = []
    current_article: list[str] = []
    article_context = ""

    def split_oversized_article(content: str) -> list[str]:
        """Split long articles on paragraph/inciso boundaries and enforce the size limit."""
        if len(content) <= MAX_CHUNK_CHARACTERS:
            contextual_content = "\n".join(
                part for part in (article_context, content) if part
            )
            return [contextual_content]

        lines = content.splitlines()
        heading, body_lines = lines[0], lines[1:]
        unit_start = re.compile(
            r"^\s*(?:(?:\u00a7|Â\u00a7|\ufffd)+\s*\d|[IVXLCDM]+\s*[-\u2013\u2014]|[a-z]\)|\d+[.)])",
            re.IGNORECASE,
        )
        units: list[str] = []
        current_unit: list[str] = []
        for line in body_lines:
            if unit_start.match(line) and current_unit:
                units.append("\n".join(current_unit).strip())
                current_unit = []
            current_unit.append(line)
        if current_unit:
            units.append("\n".join(current_unit).strip())

        prefix = "\n".join(part for part in (article_context, heading) if part)
        limit = MAX_CHUNK_CHARACTERS - len(prefix) - 2
        output: list[str] = []
        for unit in units:
            piece = ""
            for word in unit.split():
                candidate = f"{piece} {word}".strip()
                if len(candidate) > limit and piece:
                    output.append(f"{prefix}\n{piece}")
                    piece = word
                else:
                    piece = candidate
            if piece:
                output.append(f"{prefix}\n{piece}")
        return output

    def finish_article() -> None:
        nonlocal current_article
        content = "\n".join(current_article).strip()
        if content:
            chunks.extend(split_oversized_article(content))
        current_article = []

    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if _LEGAL_DOCUMENT_START.match(line) and (chunks or current_article):
            finish_article()
            break
        if _PAGE_NUMBER.fullmatch(line):
            continue
        if _STRUCTURE_START.match(line):
            finish_article()
            structural_context.append(line.strip())
        elif _ARTICLE_START.match(line):
            finish_article()
            article_context = "\n".join(structural_context).strip()
            current_article = [line.strip()]
            structural_context.clear()
        elif current_article:
            current_article.append(line)
        else:
            structural_context.append(line)

    finish_article()
    if not chunks:
        raise ValueError(f"Nenhum artigo foi encontrado em {CDC_PATH}.")
    return chunks


async def seed_cdc(settings: Settings | None = None) -> int:
    """Re-embed the CDC corpus locally and remove chunks beyond its current source."""
    settings = settings or get_settings()
    source = Path(CDC_PATH)
    if not source.is_file():
        raise FileNotFoundError(f"Arquivo CDC ausente: {source}")
    chunks = chunk_cdc_text(source.read_text(encoding="utf-8"))
    engine = create_engine(settings)
    try:
        factory = create_session_factory(engine)
        async with factory() as session:
            document = await session.get(Document, CDC_DOCUMENT_ID)
            if document is None:
                session.add(Document(id=CDC_DOCUMENT_ID, user_id=CDC_USER_ID,
                    tenant_id=CDC_TENANT_ID, filename=CDC_FILENAME,
                    content_type="text/plain", storage_path=str(source),
                    status=DocumentStatus.processing))
            else:
                document.status = DocumentStatus.processing
                document.error_message = None
            await session.commit()
        async with factory() as session:
            await session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.document_id == CDC_DOCUMENT_ID,
                    DocumentChunk.chunk_index >= len(chunks),
                )
            )
            await session.commit()
        embedder = EmbeddingService(settings)
        for index, content in enumerate(chunks):
            vector = (await embedder.embed_documents([content]))[0]
            async with factory() as session:
                row = await session.scalar(select(DocumentChunk).where(
                    DocumentChunk.document_id == CDC_DOCUMENT_ID,
                    DocumentChunk.chunk_index == index))
                if row is None:
                    session.add(DocumentChunk(document_id=CDC_DOCUMENT_ID,
                        user_id=CDC_USER_ID, tenant_id=CDC_TENANT_ID,
                        doc_type="legislation", chunk_text=content,
                        chunk_index=index, embedding=vector))
                else:
                    row.user_id, row.tenant_id = CDC_USER_ID, CDC_TENANT_ID
                    row.doc_type, row.chunk_text, row.embedding = "legislation", content, vector
                await session.commit()
            print(f"CDC: {index + 1}/{len(chunks)} salvos")
        async with factory() as session:
            document = await session.get(Document, CDC_DOCUMENT_ID)
            if document:
                document.status = DocumentStatus.ready
                await session.commit()
        print(f"CDC semeado: {len(chunks)} trechos.")
        return len(chunks)
    finally:
        await engine.dispose()


def main() -> None:
    asyncio.run(seed_cdc())


if __name__ == "__main__":
    main()
