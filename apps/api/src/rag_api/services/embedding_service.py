import math

import httpx

from rag_api.config import Settings
from rag_api.errors import AppError
from rag_api.services.ollama import map_ollama_error


class EmbeddingService:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._embed(texts)

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self._embed([text])
        return vectors[0]

    async def _embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            async with httpx.AsyncClient(timeout=120) as owned_client:
                client = self._client or owned_client
                response = await client.post(
                    f"{self._settings.ollama_url.rstrip('/')}/api/embed",
                    json={"model": self._settings.embedding_model, "input": texts},
                )
                response.raise_for_status()
                embeddings = response.json().get("embeddings") or []
            if len(embeddings) != len(texts):
                raise ValueError("O Ollama retornou quantidade inesperada de embeddings.")
            vectors: list[list[float]] = []
            for values in embeddings:
                if len(values) != self._settings.embedding_dimension:
                    raise ValueError("O Ollama retornou embedding com dimensao inesperada.")
                norm = math.sqrt(sum(value * value for value in values))
                if norm == 0:
                    raise ValueError("O Ollama retornou embedding de norma zero.")
                vectors.append([value / norm for value in values])
            return vectors
        except AppError:
            raise
        except Exception as exc:
            raise map_ollama_error(exc, instance="/api/v1/search") from exc
