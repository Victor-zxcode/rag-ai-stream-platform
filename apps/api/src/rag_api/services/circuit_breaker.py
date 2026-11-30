import time
from enum import StrEnum


class CircuitState(StrEnum):
    closed = "closed"
    open = "open"
    half_open = "half_open"


class CircuitBreaker:
    def __init__(self, *, failure_threshold: int, reset_seconds: float) -> None:
        self.failure_threshold = failure_threshold
        self.reset_seconds = reset_seconds
        self.failures = 0
        self.state = CircuitState.closed
        self.opened_at = 0.0

    def allow(self) -> bool:
        if self.state is CircuitState.closed:
            return True
        if time.monotonic() - self.opened_at >= self.reset_seconds:
            self.state = CircuitState.half_open
            return True
        return False

    def record_success(self) -> None:
        self.failures = 0
        self.state = CircuitState.closed

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.failure_threshold or self.state is CircuitState.half_open:
            self.state = CircuitState.open
            self.opened_at = time.monotonic()
