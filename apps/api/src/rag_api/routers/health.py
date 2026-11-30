from fastapi import APIRouter, Request
from sqlalchemy import text

from rag_api.schemas import HealthComponent, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    components: list[HealthComponent] = []
    postgres_ok = False
    redis_ok = False

    try:
        async with request.app.state.session_factory() as session:
            await session.execute(text("SELECT 1"))
        postgres_ok = True
        components.append(HealthComponent(name="postgres", ok=True))
    except Exception:
        components.append(HealthComponent(name="postgres", ok=False, detail="Falha na conexao."))

    try:
        pong = await request.app.state.redis.ping()
        redis_ok = bool(pong)
        components.append(HealthComponent(name="redis", ok=redis_ok))
    except Exception:
        components.append(HealthComponent(name="redis", ok=False, detail="Falha na conexao."))

    status = "ok" if postgres_ok and redis_ok else "degraded"
    return HealthResponse(status=status, components=components)
