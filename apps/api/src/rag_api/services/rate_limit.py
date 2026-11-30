from redis.asyncio import Redis

from rag_api.errors import AppError


async def enforce_rate_limit(
    redis: Redis,
    *,
    key: str,
    limit: int,
    window_seconds: int = 60,
) -> None:
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, window_seconds)
    if count > limit:
        raise AppError(
            type="https://api.rag.local/errors/api-rate-limit",
            title="Limite de taxa excedido",
            status=429,
            detail="Limite de requisicoes por minuto atingido.",
            instance="/api/v1/chat/stream",
        )
