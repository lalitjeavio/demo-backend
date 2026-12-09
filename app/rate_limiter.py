import math
import time
from collections.abc import Callable
from dataclasses import dataclass

WINDOW_SECONDS = 60
MAX_TRACKED_CLIENTS = 10_000


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    retry_after: int


class FixedWindowCounter:
    def __init__(
        self,
        limit: int,
        clock: Callable[[], float] = time.monotonic,
        max_clients: int = MAX_TRACKED_CLIENTS,
    ) -> None:
        self._limit = limit
        self._clock = clock
        self._max_clients = max_clients
        self._windows: dict[str, tuple[float, int]] = {}

    @property
    def size(self) -> int:
        return len(self._windows)

    def hit(self, key: str) -> RateLimitDecision:
        now = self._clock()
        window = self._windows.get(key)
        if window is None or now - window[0] >= WINDOW_SECONDS:
            self._start_window(key, now)
            return RateLimitDecision(allowed=True, retry_after=0)
        start, count = window
        if count >= self._limit:
            remaining = start + WINDOW_SECONDS - now
            return RateLimitDecision(allowed=False, retry_after=max(1, math.ceil(remaining)))
        self._windows[key] = (start, count + 1)
        return RateLimitDecision(allowed=True, retry_after=0)

    def _start_window(self, key: str, now: float) -> None:
        self._windows.pop(key, None)
        self._prune(now)
        if len(self._windows) >= self._max_clients:
            del self._windows[next(iter(self._windows))]
        self._windows[key] = (now, 1)

    def _prune(self, now: float) -> None:
        expired = [k for k, (start, _) in self._windows.items() if now - start >= WINDOW_SECONDS]
        for key in expired:
            del self._windows[key]
