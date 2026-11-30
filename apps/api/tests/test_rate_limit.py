import pytest
from tests.conftest import FakeRedis

from rag_api.errors import AppError
from rag_api.services.rate_limit import enforce_rate_limit


@pytest.mark.asyncio
async def test_rate_limit_allows_then_blocks() -> None:
    redis = FakeRedis()
    await enforce_rate_limit(redis, key="k", limit=2)  # type: ignore[arg-type]
    await enforce_rate_limit(redis, key="k", limit=2)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        await enforce_rate_limit(redis, key="k", limit=2)  # type: ignore[arg-type]
    assert exc.value.status == 429
