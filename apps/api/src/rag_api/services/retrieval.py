from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from rag_api.config import Settings
from rag_api.schemas import Identity, VectorHit


async def search_chunks(
    session: AsyncSession,
    *,
    identity: Identity,
    embedding: list[float],
    settings: Settings,
    top_k: int,
) -> list[VectorHit]:
    vector_literal = "[" + ",".join(str(value) for value in embedding) + "]"
    stmt = text(
        """
        SELECT
            id,
            document_id,
            chunk_text,
            1 - (embedding <=> CAST(:embedding AS vector)) AS score
        FROM document_chunks
        WHERE tenant_id = :tenant_id
          AND user_id = :user_id
          AND embedding IS NOT NULL
          AND 1 - (embedding <=> CAST(:embedding AS vector)) >= :threshold
        ORDER BY embedding <=> CAST(:embedding AS vector)
        LIMIT :top_k
        """
    )
    result = await session.execute(
        stmt,
        {
            "embedding": vector_literal,
            "tenant_id": identity.tenant_id,
            "user_id": identity.user_id,
            "threshold": settings.vector_score_threshold,
            "top_k": top_k,
        },
    )
    hits: list[VectorHit] = []
    for row in result.mappings():
        hits.append(
            VectorHit(
                chunk_id=row["id"] if isinstance(row["id"], UUID) else UUID(str(row["id"])),
                document_id=(
                    row["document_id"]
                    if isinstance(row["document_id"], UUID)
                    else UUID(str(row["document_id"]))
                ),
                content=row["chunk_text"],
                score=float(row["score"]),
            )
        )
    return hits
