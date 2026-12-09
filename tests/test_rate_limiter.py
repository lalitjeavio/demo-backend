from app.rate_limiter import FixedWindowCounter


class FakeClock:
    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def test_allows_up_to_limit_then_refuses_with_retry_after():
    counter = FixedWindowCounter(limit=2, clock=FakeClock(100.0))
    assert counter.hit("a").allowed and counter.hit("a").allowed
    refused = counter.hit("a")
    assert not refused.allowed and 1 <= refused.retry_after <= 60


def test_window_resets_after_sixty_seconds():
    clock = FakeClock(100.0)
    counter = FixedWindowCounter(limit=1, clock=clock)
    assert counter.hit("a").allowed
    assert not counter.hit("a").allowed
    clock.now += 60.1
    assert counter.hit("a").allowed


def test_keys_are_counted_separately():
    counter = FixedWindowCounter(limit=1, clock=FakeClock(0.0))
    assert counter.hit("a").allowed
    assert counter.hit("b").allowed
    assert not counter.hit("a").allowed


def test_memory_is_bounded():
    counter = FixedWindowCounter(limit=5, clock=FakeClock(0.0), max_clients=3)
    for i in range(10):
        counter.hit(f"ip-{i}")
    assert counter.size <= 3


def test_expired_windows_are_pruned():
    clock = FakeClock(0.0)
    counter = FixedWindowCounter(limit=5, clock=clock)
    counter.hit("a")
    clock.now += 61
    counter.hit("b")
    assert counter.size == 1
