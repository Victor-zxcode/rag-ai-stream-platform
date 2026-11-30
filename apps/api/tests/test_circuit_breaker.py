from rag_api.services.circuit_breaker import CircuitBreaker, CircuitState


def test_opens_after_threshold() -> None:
    breaker = CircuitBreaker(failure_threshold=2, reset_seconds=30)
    assert breaker.allow()
    breaker.record_failure()
    breaker.record_failure()
    assert breaker.state is CircuitState.open
    assert breaker.allow() is False


def test_half_open_after_timeout() -> None:
    breaker = CircuitBreaker(failure_threshold=1, reset_seconds=0)
    breaker.record_failure()
    assert breaker.allow() is True
    breaker.record_success()
    assert breaker.state is CircuitState.closed
