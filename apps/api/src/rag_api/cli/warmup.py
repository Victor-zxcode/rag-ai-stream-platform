import asyncio

from sqlalchemy import text

from rag_api.config import get_settings
from rag_api.db import create_engine
from rag_api.redis_client import create_redis


async def _run() -> None:
    settings = get_settings()
    redis = create_redis(settings)
    engine = None
    try:
        pong = await redis.ping()
        if not pong:
            raise RuntimeError("Redis nao confirmou o ping.")
        await redis.set("warmup:ready", "1", ex=300)
        print(f"redis={pong}")
        engine = create_engine(settings)
        async with engine.begin() as connection:
            await connection.execute(text("SELECT 1"))
            index = await connection.execute(
                text(
                    """
                    SELECT indexname
                    FROM pg_indexes
                    WHERE tablename = 'document_chunks'
                      AND indexname = 'ix_chunks_embedding_hnsw'
                    """
                )
            )
            found = index.first()
            if not found:
                raise RuntimeError(
                    "Indice HNSW ausente; aplique as migracoes Alembic antes do warm-up."
                )
            print("hnsw_index=ok")
    finally:
        if engine is not None:
            await engine.dispose()
        await redis.aclose()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
