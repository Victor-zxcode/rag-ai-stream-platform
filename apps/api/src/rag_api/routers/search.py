from fastapi import APIRouter

from rag_api.deps import EmbeddingDep, IdentityDep, SessionDep, SettingsDep
from rag_api.errors import AppError
from rag_api.schemas import VectorQueryResponse, VectorQuerySchema
from rag_api.services.retrieval import search_chunks

router = APIRouter(prefix="/api/v1/search", tags=["search"])


@router.post("", response_model=VectorQueryResponse)
async def vector_search(
    payload: VectorQuerySchema,
    identity: IdentityDep,
    session: SessionDep,
    settings: SettingsDep,
    embeddings_service: EmbeddingDep,
) -> VectorQueryResponse:
    try:
        embedding = await embeddings_service.embed_query(payload.query)
    except AppError as exc:
        if exc.status == 429:
            raise
        raise AppError(
            type=exc.type,
            title=exc.title,
            status=exc.status,
            detail=exc.detail,
            instance="/api/v1/search",
        ) from exc
    hits = await search_chunks(
        session,
        identity=identity,
        embedding=embedding,
        settings=settings,
        top_k=payload.top_k,
        query=payload.query,
    )
    return VectorQueryResponse(hits=hits)
