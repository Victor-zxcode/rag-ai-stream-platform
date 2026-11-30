from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from rag_api.auth import get_current_identity
from rag_api.config import Settings, get_settings
from rag_api.schemas import Identity
from rag_api.services.embedding_service import EmbeddingService
from rag_api.services.llm_service import LlmService


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    factory = request.app.state.session_factory
    async with factory() as session:
        yield session


async def get_redis(request: Request) -> Redis:
    return request.app.state.redis


def get_embedding_service(request: Request) -> EmbeddingService:
    return EmbeddingService(request.app.state.settings, request.app.state.gemini_client)


def get_llm_service(request: Request) -> LlmService:
    return LlmService(request.app.state.settings, request.app.state.gemini_client)


get_llm = get_llm_service


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
RedisDep = Annotated[Redis, Depends(get_redis)]
IdentityDep = Annotated[Identity, Depends(get_current_identity)]
EmbeddingDep = Annotated[EmbeddingService, Depends(get_embedding_service)]
LlmDep = Annotated[LlmService, Depends(get_llm_service)]
