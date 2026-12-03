import json
from collections.abc import AsyncGenerator

import httpx

from rag_api.config import Settings
from rag_api.errors import AppError
from rag_api.services.ollama import map_ollama_error


class LlmService:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def stream_chat(self, *, prompt: str, context: str) -> AsyncGenerator[str, None]:
        try:
            async with httpx.AsyncClient(timeout=None) as owned_client:
                client = self._client or owned_client
                async with client.stream(
                    "POST",
                    f"{self._settings.ollama_url.rstrip('/')}/api/chat",
                    json={
                        "model": self._settings.llm_model,
                        "stream": True,
                        "messages": [
                            {
                                "role": "system",
                                "content": (
                                    "Responda em portugues, em ate tres frases, usando apenas "
                                    "fatos expressamente presentes no contexto. Nao complete "
                                    "lacunas com conhecimento externo nem invente datas, motivos "
                                    "ou consequencias. Em texto legal, '(Vetado)' ou '(Revogado)' "
                                    "aplica-se somente ao dispositivo identificado, nunca a lei "
                                    "inteira. Se faltar informacao, diga que nao encontrou no "
                                    "contexto."
                                ),
                            },
                            {
                                "role": "user",
                                "content": f"Contexto:\n{context}\n\nPergunta:\n{prompt}",
                            },
                        ],
                        "options": {"temperature": 0},
                    },
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        payload = json.loads(line)
                        content = payload.get("message", {}).get("content")
                        if content:
                            yield content
        except AppError:
            raise
        except Exception as exc:
            raise map_ollama_error(exc, instance="/api/v1/chat/stream") from exc
