from uuid import UUID

from arq.connections import RedisSettings

from rag_api.config import get_settings
from rag_api.db import create_engine, create_session_factory
from rag_api.services.embedding_service import EmbeddingService
from rag_api.services.gemini import close_gemini_client, create_gemini_client
from rag_api.services.ingestion import process_document


async def ingest_document(
    ctx: dict,
    document_id: str,
    tenant_id: str,
    user_id: str,
) -> None:
    session_factory = ctx["session_factory"]
    settings = ctx["settings"]
    llm: EmbeddingService = ctx["llm"]
    async with session_factory() as session:
        await process_document(
            session,
            document_id=UUID(document_id),
            tenant_id=tenant_id,
            user_id=user_id,
            settings=settings,
            llm=llm,
        )


async def startup(ctx: dict) -> None:
    settings = get_settings()
    engine = create_engine(settings)
    ctx["settings"] = settings
    ctx["engine"] = engine
    ctx["session_factory"] = create_session_factory(engine)
    ctx["gemini_client"] = create_gemini_client(settings)
    ctx["llm"] = EmbeddingService(settings, ctx["gemini_client"])


async def shutdown(ctx: dict) -> None:
    await close_gemini_client(ctx.get("gemini_client"))
    engine = ctx.get("engine")
    if engine is not None:
        await engine.dispose()


class WorkerSettings:
    functions = [ingest_document]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
