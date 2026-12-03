from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from rag_api.auth import create_access_token
from rag_api.config import Settings, get_settings
from rag_api.main import create_app
from rag_api.models import Document, DocumentStatus


class FakeResult:
    def __init__(self, *, rows: list | None = None, scalar=None) -> None:
        self._rows = rows or []
        self._scalar = scalar

    def mappings(self):
        return self._rows

    def scalar_one_or_none(self):
        return self._scalar


class FakeSession:
    def __init__(self) -> None:
        self.added: list = []
        self.documents: dict[UUID, Document] = {}
        self.search_rows: list[dict] = []
        self.fail_execute = False
        self.last_statement = None
        self.last_params = None

    def add(self, obj) -> None:
        self.added.append(obj)
        if isinstance(obj, Document):
            self.documents[obj.id] = obj

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def get(self, _model, pk):
        return self.documents.get(pk)

    async def execute(self, stmt, params=None):
        if self.fail_execute:
            raise RuntimeError("db down")
        self.last_statement = stmt
        self.last_params = params
        if params is not None:
            return FakeResult(rows=self.search_rows)
        try:
            compiled = stmt.compile()
            binds = dict(compiled.params)
        except Exception:
            return FakeResult()
        values = list(binds.values())
        tenant = next((v for k, v in binds.items() if "tenant" in k), None)
        user = next((v for k, v in binds.items() if "user" in k), None)
        matched: list[Document] = []
        for document in self.documents.values():
            if document.id not in values and str(document.id) not in values:
                continue
            if tenant and document.tenant_id != tenant:
                continue
            if user and document.user_id != user:
                continue
            matched.append(document)
        return FakeResult(scalar=matched[0] if matched else None)


class SessionFactory:
    def __init__(self, session: FakeSession) -> None:
        self.session = session

    def __call__(self):
        session = self.session

        class _Ctx:
            async def __aenter__(self):
                return session

            async def __aexit__(self, exc_type, exc, tb):
                return False

        return _Ctx()


class FakeRedis:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    async def ping(self) -> bool:
        return True

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, ttl: int) -> bool:
        return True

    async def aclose(self) -> None:
        return None

    async def set(self, *_args, **_kwargs) -> bool:
        return True


class FakeArq:
    def __init__(self) -> None:
        self.jobs: list[tuple] = []

    async def enqueue_job(self, name: str, *args, **kwargs):
        self.jobs.append((name, args, kwargs))
        return True

    async def close(self) -> None:
        return None


class FakeLlm:
    def __init__(self, tokens: list[str] | None = None) -> None:
        self.tokens = tokens or ["ola", " mundo"]
        self.embed_calls: list[list[str]] = []
        self.stream_error: Exception | None = None
        self.embed_error: Exception | None = None

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if self.embed_error:
            raise self.embed_error
        self.embed_calls.append(texts)
        return [[0.1] * 8 for _ in texts]

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self.embed_documents([text])
        return vectors[0]

    async def stream_chat(self, *, prompt: str, context: str):
        if self.stream_error:
            raise self.stream_error
        for token in self.tokens:
            yield token


@pytest.fixture
def settings(tmp_path) -> Settings:
    get_settings.cache_clear()
    return Settings(
        jwt_secret="test-secret-long-enough-for-hs256",
        database_url="postgresql+asyncpg://rag:rag@127.0.0.1:5432/rag",
        redis_url="redis://127.0.0.1:6379/0",
        upload_dir=str(tmp_path / "uploads"),
        dev_auth_enabled=True,
        rate_limit_per_minute=100,
    )


@pytest.fixture
def session() -> FakeSession:
    return FakeSession()


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def arq() -> FakeArq:
    return FakeArq()


@pytest.fixture
def llm() -> FakeLlm:
    return FakeLlm()


@pytest.fixture
async def client(settings, session, redis, arq, llm) -> AsyncIterator[AsyncClient]:
    factory = SessionFactory(session)
    app = create_app(settings)
    app.state.session_factory = factory
    app.state.redis = redis
    app.state.arq = arq
    app.dependency_overrides[get_settings] = lambda: settings

    from rag_api.deps import get_embedding_service, get_llm

    app.dependency_overrides[get_llm] = lambda: llm
    app.dependency_overrides[get_embedding_service] = lambda: llm

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        async_client.app = app  # type: ignore[attr-defined]
        yield async_client


@pytest.fixture
def auth_header(settings) -> dict[str, str]:
    token = create_access_token(user_id="user-a", tenant_id="tenant-a", settings=settings)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def other_auth_header(settings) -> dict[str, str]:
    token = create_access_token(user_id="user-b", tenant_id="tenant-b", settings=settings)
    return {"Authorization": f"Bearer {token}"}


def seed_document(
    session: FakeSession, *, tenant_id: str = "tenant-a", user_id: str = "user-a"
) -> Document:
    document = Document(
        id=uuid4(),
        user_id=user_id,
        tenant_id=tenant_id,
        filename="doc.txt",
        content_type="text/plain",
        storage_path="doc.txt",
        status=DocumentStatus.ready,
        created_at=datetime.now(UTC),
    )
    session.add(document)
    return document
