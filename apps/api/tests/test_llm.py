import json

import httpx
import pytest

from rag_api.services.embedding_service import EmbeddingService
from rag_api.services.llm_service import LlmService


@pytest.mark.asyncio
async def test_embedding_uses_ollama_and_normalizes_output(settings) -> None:
    settings.embedding_dimension = 768
    values = [0.5] * 768
    calls: list[dict] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content))
        return httpx.Response(200, json={"embeddings": [values]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        vectors = await EmbeddingService(settings, client).embed_documents(["conteudo"])

    assert calls[0]["model"] == "nomic-embed-text"
    assert len(vectors[0]) == 768
    assert sum(value * value for value in vectors[0]) == pytest.approx(1.0)


@pytest.mark.asyncio
async def test_chat_stream_yields_ollama_chunks(settings) -> None:
    calls: list[dict] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content))
        content = '{"message":{"content":"ola"}}\n{"message":{"content":" mundo"}}\n{"done":true}\n'
        return httpx.Response(200, content=content)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        tokens = [
            token
            async for token in LlmService(settings, client).stream_chat(
                prompt="pergunta",
                context="trecho autorizado",
            )
        ]

    assert tokens == ["ola", " mundo"]
    assert calls[0]["model"] == "qwen2.5:3b"
    assert "trecho autorizado" in calls[0]["messages"][1]["content"]
    assert "aplica-se somente ao dispositivo identificado" in calls[0]["messages"][0]["content"]
    assert calls[0]["options"]["temperature"] == 0
