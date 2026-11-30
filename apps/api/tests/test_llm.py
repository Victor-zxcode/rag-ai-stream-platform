from types import SimpleNamespace

import pytest

from rag_api.errors import AppError
from rag_api.services.embedding_service import EmbeddingService
from rag_api.services.llm_service import LlmService


class FakeModels:
    def __init__(self, *, embedding=None, chunks=None, error=None) -> None:
        self.embedding = embedding
        self.chunks = chunks or []
        self.error = error
        self.embed_calls: list[dict] = []
        self.generate_calls: list[dict] = []

    async def embed_content(self, **kwargs):
        self.embed_calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(embeddings=[SimpleNamespace(values=self.embedding) for _ in kwargs["contents"]])

    async def generate_content_stream(self, **kwargs):
        self.generate_calls.append(kwargs)
        if self.error:
            raise self.error

        async def stream():
            for text in self.chunks:
                yield SimpleNamespace(text=text)

        return stream()


@pytest.mark.asyncio
async def test_embedding_uses_gemini_and_normalizes_output(settings) -> None:
    settings.embedding_dimension = 768
    values = [0.5] * 768
    models = FakeModels(embedding=values)
    client = SimpleNamespace(aio=SimpleNamespace(models=models))

    vectors = await EmbeddingService(settings, client).embed_documents(["conteudo"])

    assert models.embed_calls[0]["model"] == "gemini-embedding-001"
    assert models.embed_calls[0]["config"].task_type == "RETRIEVAL_DOCUMENT"
    assert len(vectors[0]) == 768
    assert sum(value * value for value in vectors[0]) == pytest.approx(1.0)


@pytest.mark.asyncio
async def test_embedding_rate_limit_is_not_retried(settings) -> None:
    error = RuntimeError("quota exceeded")
    error.status_code = 429
    models = FakeModels(error=error)
    client = SimpleNamespace(aio=SimpleNamespace(models=models))

    with pytest.raises(AppError) as exc:
        await EmbeddingService(settings, client).embed_query("consulta")

    assert exc.value.status == 429
    assert len(models.embed_calls) == 1


@pytest.mark.asyncio
async def test_chat_stream_yields_text_chunks(settings) -> None:
    models = FakeModels(chunks=["ola", " mundo"])
    client = SimpleNamespace(aio=SimpleNamespace(models=models))

    tokens = [
        token
        async for token in LlmService(settings, client).stream_chat(
            prompt="pergunta", context="trecho autorizado"
        )
    ]

    assert tokens == ["ola", " mundo"]
    assert models.generate_calls[0]["model"] == "gemini-3.8-flash"
    assert "trecho autorizado" in str(models.generate_calls[0]["contents"])


@pytest.mark.asyncio
async def test_embedding_requires_api_key(settings) -> None:
    settings.gemini_api_key = None
    service = EmbeddingService(settings, None)

    with pytest.raises(AppError) as exc:
        await service.embed_query("consulta")

    assert exc.value.status == 503
    assert exc.value.type.endswith("llm-configuration")
