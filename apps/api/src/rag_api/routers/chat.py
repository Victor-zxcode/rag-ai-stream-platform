import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from sse_starlette.sse import EventSourceResponse

from rag_api.deps import EmbeddingDep, IdentityDep, LlmDep, RedisDep, SessionDep, SettingsDep
from rag_api.errors import AppError
from rag_api.schemas import StreamChatRequest
from rag_api.services.rate_limit import enforce_rate_limit
from rag_api.services.retrieval import search_chunks

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


@router.post("/stream")
async def stream_chat(
    payload: StreamChatRequest,
    request: Request,
    identity: IdentityDep,
    session: SessionDep,
    settings: SettingsDep,
    redis: RedisDep,
    embeddings_service: EmbeddingDep,
    llm: LlmDep,
) -> EventSourceResponse:
    await enforce_rate_limit(
        redis,
        key=f"rl:{identity.tenant_id}:{identity.user_id}",
        limit=settings.rate_limit_per_minute,
    )
    try:
        embedding = await embeddings_service.embed_query(payload.prompt)
        hits = await search_chunks(
            session,
            identity=identity,
            embedding=embedding,
            settings=settings,
            top_k=payload.top_k,
            query=payload.prompt,
        )
    except AppError as exc:
        raise AppError(
            type=exc.type,
            title=exc.title,
            status=exc.status,
            detail=exc.detail,
            instance="/api/v1/chat/stream",
        ) from exc

    context = "\n\n".join(hit.content for hit in hits) or "Nenhum trecho relevante encontrado."

    async def event_publisher() -> AsyncIterator[dict[str, str]]:
        stream = llm.stream_chat(prompt=payload.prompt, context=context)
        try:
            async for token in stream:
                if await request.is_disconnected():
                    break
                yield {"data": json.dumps({"token": token})}
            else:
                yield {"data": json.dumps({"token": None, "done": True})}
        except AppError as exc:
            yield {
                "event": "error",
                "data": json.dumps(
                    {
                        "type": exc.type,
                        "title": exc.title,
                        "status": exc.status,
                        "detail": exc.detail,
                        "instance": "/api/v1/chat/stream",
                    }
                ),
            }
        except Exception:
            yield {
                "event": "error",
                "data": json.dumps(
                    {
                        "type": "https://api.rag.local/errors/llm-unavailable",
                        "title": "Falha no provedor de IA",
                        "status": 503,
                        "detail": "A geracao foi interrompida.",
                        "instance": "/api/v1/chat/stream",
                    }
                ),
            }
        finally:
            await stream.aclose()

    return EventSourceResponse(event_publisher())
