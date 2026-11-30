from google import genai

from rag_api.config import Settings
from rag_api.errors import AppError


def create_gemini_client(settings: Settings) -> genai.Client | None:
    """Create the Gemini API client; never falls back to Vertex or a paid provider."""
    if settings.gemini_api_key is None or not settings.gemini_api_key.get_secret_value().strip():
        return None
    return genai.Client(api_key=settings.gemini_api_key.get_secret_value())


async def close_gemini_client(client: genai.Client | None) -> None:
    if client is not None:
        await client.aio.aclose()
        client.close()


def map_gemini_error(exc: Exception, *, instance: str) -> AppError:
    """Map provider failures to the API's RFC 7807 error contract."""
    status_code = getattr(exc, "status_code", getattr(exc, "code", None))
    if status_code == 429:
        return AppError(
            type="https://api.rag.local/errors/llm-rate-limit",
            title="Cota gratuita do provedor de IA excedida",
            status=429,
            detail="A cota ou o limite de requisicoes Gemini foi excedido. Tente novamente mais tarde.",
            instance=instance,
        )
    return AppError(
        type="https://api.rag.local/errors/llm-unavailable",
        title="Falha no provedor de IA",
        status=503,
        detail="Nao foi possivel completar a chamada ao Gemini.",
        instance=instance,
    )
