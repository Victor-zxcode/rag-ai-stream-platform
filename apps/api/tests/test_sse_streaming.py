import asyncio
from collections.abc import AsyncGenerator
from typing import cast

import pytest
from fastapi import Request
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession
from tests.conftest import FakeLlm, FakeRedis, FakeSession

from rag_api.config import Settings
from rag_api.errors import AppError
from rag_api.routers.chat import stream_chat
from rag_api.schemas import Identity, StreamChatRequest


@pytest.mark.asyncio
async def test_sse_streams_tokens(
    client: AsyncClient,
    auth_header: dict[str, str],
) -> None:
    """GIVEN LLM gera tokens WHEN POST /chat/stream THEN eventos data com token."""
    async with client.stream(
        "POST",
        "/api/v1/chat/stream",
        headers=auth_header,
        json={"prompt": "resumo", "stream": True},
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        body = "".join([chunk async for chunk in response.aiter_text()])
    assert "ola" in body
    assert "done" in body


@pytest.mark.asyncio
async def test_sse_emits_error_event(
    client: AsyncClient,
    auth_header: dict[str, str],
    llm: FakeLlm,
) -> None:
    llm.stream_error = AppError(
        type="https://api.rag.local/errors/llm-rate-limit",
        title="Limite de Taxa do Provedor de IA Excedido",
        status=429,
        detail="O provedor de LLM retornou 429.",
        instance="/api/v1/chat/stream",
    )
    async with client.stream(
        "POST",
        "/api/v1/chat/stream",
        headers=auth_header,
        json={"prompt": "resumo"},
    ) as response:
        body = "".join([chunk async for chunk in response.aiter_text()])
    assert "event: error" in body
    assert "llm-rate-limit" in body


@pytest.mark.asyncio
async def test_sse_closes_llm_generator_when_response_is_cancelled(
    settings: Settings,
    session: FakeSession,
    redis: FakeRedis,
) -> None:
    class ClosableLlm(FakeLlm):
        closed = False

        async def stream_chat(self, *, prompt: str, context: str) -> AsyncGenerator[str, None]:
            try:
                yield "primeiro token"
                await asyncio.Event().wait()
            finally:
                self.closed = True

    class ConnectedRequest:
        async def is_disconnected(self) -> bool:
            return False

    class FakeEmbeddings:
        async def embed_query(self, _prompt: str) -> list[float]:
            return [0.1, 0.2]

    llm = ClosableLlm()
    response = await stream_chat(
        StreamChatRequest(prompt="resumo"),
        cast(Request, ConnectedRequest()),
        Identity(user_id="user-a", tenant_id="tenant-a"),
        cast(AsyncSession, session),
        settings,
        cast(Redis, redis),
        cast(object, FakeEmbeddings()),
        llm,
    )
    stream = response.body_iterator
    await anext(stream)
    await stream.aclose()

    assert llm.closed


@pytest.mark.asyncio
async def test_rate_limit_before_stream(
    client: AsyncClient,
    auth_header: dict[str, str],
    redis: FakeRedis,
    settings,
) -> None:
    redis.counts["rl:tenant-a:user-a"] = settings.rate_limit_per_minute
    response = await client.post(
        "/api/v1/chat/stream",
        headers=auth_header,
        json={"prompt": "resumo"},
    )
    assert response.status_code == 429
    payload = response.json()
    assert payload["status"] == 429
