from collections.abc import AsyncGenerator

from google import genai
from google.genai import types

from rag_api.config import Settings
from rag_api.errors import AppError
from rag_api.services.gemini import map_gemini_error


class LlmService:
    def __init__(self, settings: Settings, client: genai.Client | None) -> None:
        self._settings = settings
        self._client = client

    async def stream_chat(self, *, prompt: str, context: str) -> AsyncGenerator[str, None]:
        if (
            not self._settings.gemini_api_key
            or not self._settings.gemini_api_key.get_secret_value().strip()
        ):
            raise AppError(
                type="https://api.rag.local/errors/llm-configuration",
                title="Chave da Gemini API nao configurada",
                status=503,
                detail="Defina GEMINI_API_KEY no arquivo .env para gerar respostas.",
                instance="/api/v1/chat/stream",
            )
        if self._client is None:
            raise AppError(
                type="https://api.rag.local/errors/llm-configuration",
                title="Cliente Gemini indisponivel",
                status=503,
                detail="Nao foi possivel inicializar o cliente Gemini.",
                instance="/api/v1/chat/stream",
            )
        contents = [
            types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text=(
                            "Responda apenas com base no contexto fornecido. "
                            "Se o contexto nao for suficiente, diga que nao encontrou.\n\n"
                            f"Contexto:\n{context}\n\nPergunta:\n{prompt}"
                        )
                    )
                ],
            )
        ]
        try:
            stream = await self._client.aio.models.generate_content_stream(
                model=self._settings.llm_model,
                contents=contents,
            )
            async for chunk in stream:
                if chunk.text:
                    yield chunk.text
        except AppError:
            raise
        except Exception as exc:
            raise map_gemini_error(exc, instance="/api/v1/chat/stream") from exc
