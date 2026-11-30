import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from rag_api.config import Settings, get_settings
from rag_api.db import create_engine, create_session_factory
from rag_api.errors import ProblemDetails, register_exception_handlers
from rag_api.redis_client import create_redis
from rag_api.routers import auth_dev, chat, documents, health, search
from rag_api.services.gemini import close_gemini_client, create_gemini_client


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    await asyncio.to_thread(Path(settings.upload_dir).mkdir, parents=True, exist_ok=True)
    engine = create_engine(settings)
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    app.state.redis = create_redis(settings)
    app.state.arq = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    app.state.gemini_client = create_gemini_client(settings)
    try:
        yield
    finally:
        await app.state.arq.close()
        await app.state.redis.aclose()
        await close_gemini_client(app.state.gemini_client)
        await engine.dispose()


def create_app(
    settings: Settings | None = None,
    *,
    lifespan_fn=lifespan,
) -> FastAPI:
    resolved = settings or get_settings()
    app = FastAPI(
        title="RAG AI-First API",
        version="0.1.0",
        lifespan=lifespan_fn,
        responses={400: {"model": ProblemDetails, "description": "RFC 7807 Problem Details"}},
    )
    app.state.settings = resolved
    app.state.gemini_client = None
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(auth_dev.router)
    app.include_router(documents.router)
    app.include_router(search.router)
    app.include_router(chat.router)
    return app


app = create_app()
