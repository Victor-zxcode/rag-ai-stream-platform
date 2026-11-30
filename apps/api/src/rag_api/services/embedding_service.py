import math

from google import genai
from google.genai import types

from rag_api.config import Settings
from rag_api.errors import AppError
from rag_api.services.gemini import map_gemini_error


class EmbeddingService:
    def __init__(self, settings: Settings, client: genai.Client | None) -> None:
        self._settings = settings
        self._client = client

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._embed(texts, task_type="RETRIEVAL_DOCUMENT")

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self._embed([text], task_type="RETRIEVAL_QUERY")
        return vectors[0]

    async def _embed(self, texts: list[str], *, task_type: str) -> list[list[float]]:
        if not texts:
            return []
        if (
            not self._settings.gemini_api_key
            or not self._settings.gemini_api_key.get_secret_value().strip()
        ):
            raise AppError(
                type="https://api.rag.local/errors/llm-configuration",
                title="Chave da Gemini API nao configurada",
                status=503,
                detail="Defina GEMINI_API_KEY no arquivo .env para gerar embeddings.",
                instance="/api/v1/ai",
            )
        if self._client is None:
            raise AppError(
                type="https://api.rag.local/errors/llm-configuration",
                title="Cliente Gemini indisponivel",
                status=503,
                detail="Nao foi possivel inicializar o cliente Gemini.",
                instance="/api/v1/ai",
            )
        try:
            response = await self._client.aio.models.embed_content(
                model=self._settings.embedding_model,
                contents=texts,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=self._settings.embedding_dimension,
                ),
            )
            embeddings = response.embeddings or []
            if len(embeddings) != len(texts):
                raise ValueError("O Gemini retornou quantidade inesperada de embeddings.")
            vectors: list[list[float]] = []
            for embedding in embeddings:
                values = embedding.values or []
                if len(values) != self._settings.embedding_dimension:
                    raise ValueError("O Gemini retornou embedding com dimensao inesperada.")
                norm = math.sqrt(sum(value * value for value in values))
                if norm == 0:
                    raise ValueError("O Gemini retornou embedding de norma zero.")
                vectors.append([value / norm for value in values])
            return vectors
        except AppError:
            raise
        except Exception as exc:
            raise map_gemini_error(exc, instance="/api/v1/search") from exc
