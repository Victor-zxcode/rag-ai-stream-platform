import httpx

from rag_api.errors import AppError


def map_ollama_error(exc: Exception, *, instance: str) -> AppError:
    if isinstance(exc, httpx.ConnectError):
        return AppError(
            type="https://api.rag.local/errors/llm-unavailable",
            title="Ollama indisponivel",
            status=503,
            detail="O Ollama nao esta em execucao. Inicie o Ollama e tente novamente.",
            instance=instance,
        )
    if isinstance(exc, httpx.TimeoutException):
        return AppError(
            type="https://api.rag.local/errors/llm-unavailable",
            title="Ollama demorou para responder",
            status=503,
            detail=(
                "O modelo local ainda estava carregando. "
                "Aguarde alguns segundos e tente novamente."
            ),
            instance=instance,
        )
    if isinstance(exc, httpx.HTTPStatusError):
        detail = (
            "Um modelo Ollama configurado nao foi encontrado. Execute ollama pull no modelo."
            if exc.response.status_code == 404
            else "O Ollama encontrou um erro ao executar o modelo local."
        )
        return AppError(
            type="https://api.rag.local/errors/llm-unavailable",
            title="Falha no modelo Ollama",
            status=503,
            detail=detail,
            instance=instance,
        )
    return AppError(
        type="https://api.rag.local/errors/llm-unavailable",
        title="Falha no modelo Ollama",
        status=503,
        detail="Nao foi possivel executar a chamada local ao Ollama.",
        instance=instance,
    )
