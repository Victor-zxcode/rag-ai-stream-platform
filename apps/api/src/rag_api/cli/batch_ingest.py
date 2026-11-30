import argparse
import asyncio
from pathlib import Path
from uuid import uuid4

from rag_api.config import get_settings
from rag_api.db import create_engine, create_session_factory
from rag_api.models import Document, DocumentStatus
from rag_api.services.embedding_service import EmbeddingService
from rag_api.services.gemini import close_gemini_client, create_gemini_client
from rag_api.services.ingestion import process_document

_CONTENT_TYPES = {".pdf": "application/pdf", ".txt": "text/plain"}


async def _run(folder: Path, user_id: str, tenant_id: str) -> None:
    if not folder.is_dir():
        raise NotADirectoryError(f"Pasta de entrada nao encontrada: {folder}")
    settings = get_settings()
    engine = create_engine(settings)
    gemini_client = create_gemini_client(settings)
    try:
        factory = create_session_factory(engine)
        llm = EmbeddingService(settings, gemini_client)
        upload_root = Path(settings.upload_dir)
        await asyncio.to_thread(upload_root.mkdir, parents=True, exist_ok=True)
        files = sorted(path for path in folder.rglob("*") if path.suffix.lower() in _CONTENT_TYPES)
        async with factory() as session:
            for source in files:
                document_id = uuid4()
                suffix = source.suffix.lower()
                dest = upload_root / f"{document_id}{suffix}"
                await asyncio.to_thread(
                    dest.write_bytes, await asyncio.to_thread(source.read_bytes)
                )
                session.add(
                    Document(
                        id=document_id,
                        user_id=user_id,
                        tenant_id=tenant_id,
                        filename=source.name,
                        content_type=_CONTENT_TYPES[suffix],
                        storage_path=str(dest),
                        status=DocumentStatus.pending,
                    )
                )
                await session.commit()
                try:
                    await process_document(
                        session,
                        document_id=document_id,
                        settings=settings,
                        llm=llm,
                    )
                except Exception as exc:
                    print(f"{source.name} -> {document_id} (falha: {exc})")
                    continue
                print(f"{source.name} -> {document_id}")
    finally:
        await close_gemini_client(gemini_client)
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch ingest legacy documents.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--tenant-id", required=True)
    args = parser.parse_args()
    asyncio.run(_run(args.folder, args.user_id, args.tenant_id))


if __name__ == "__main__":
    main()
