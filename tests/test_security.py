from __future__ import annotations

import threading

import pytest

from security.rate_limiter import SlidingWindowRateLimiter


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_sliding_window_enforces_limit_and_reports_retry():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(limit=3, window_seconds=10, clock=clock)
    assert limiter.allow("client").remaining == 2
    assert limiter.allow("client", cost=2).remaining == 0
    denied = limiter.allow("client")
    assert denied.allowed is False
    assert denied.retry_after_seconds == 10
    clock.advance(10)
    assert limiter.allow("client").allowed is True


def test_limiter_tracks_clients_independently_and_clears_keys():
    limiter = SlidingWindowRateLimiter(limit=1)
    assert limiter.allow("a").allowed
    assert limiter.allow("b").allowed
    assert limiter.clear("a") is True
    assert limiter.clear("a") is False
    assert limiter.active_keys() == 1


def test_key_cap_fails_closed_instead_of_evicting_active_buckets():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(limit=2, window_seconds=10, max_keys=1, clock=clock)
    assert limiter.allow("first").allowed
    denied = limiter.allow("second")
    assert denied.allowed is False
    assert denied.remaining == 0
    clock.advance(10)
    assert limiter.allow("second").allowed


def test_expired_entries_are_purged():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(limit=2, window_seconds=2, max_keys=2, clock=clock)
    limiter.allow("first")
    assert limiter.active_keys() == 1
    clock.advance(2.1)
    assert limiter.active_keys() == 0


def test_cost_validation_and_key_validation():
    limiter = SlidingWindowRateLimiter(limit=2)
    for key in ("", "x" * 257, "bad\nkey"):
        with pytest.raises(ValueError):
            limiter.allow(key)
    for cost in (0, 3, True, 1.5):
        with pytest.raises(ValueError):
            limiter.allow("client", cost=cost)


@pytest.mark.parametrize("kwargs", [
    {"limit": 0}, {"limit": True}, {"window_seconds": 0},
    {"window_seconds": float("inf")}, {"max_keys": 0}, {"max_keys": True},
])
def test_constructor_rejects_invalid_limits(kwargs):
    with pytest.raises(ValueError):
        SlidingWindowRateLimiter(**kwargs)


def test_limiter_is_thread_safe_under_concurrent_requests():
    limiter = SlidingWindowRateLimiter(limit=20, window_seconds=60)
    decisions = []
    lock = threading.Lock()

    def worker():
        result = limiter.allow("shared")
        with lock:
            decisions.append(result.allowed)

    threads = [threading.Thread(target=worker) for _ in range(100)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(decisions) == 20


def test_clock_rejects_non_numeric_and_non_finite_values():
    for value in (True, "not-a-clock", float("nan"), float("inf"), -1):
        limiter = SlidingWindowRateLimiter(clock=lambda value=value: value)
        with pytest.raises(RuntimeError, match="Zegar monotoniczny"):
            limiter.allow("client")


def test_full_key_table_throttles_global_purge_work():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(limit=2, window_seconds=10, max_keys=1, clock=clock)
    assert limiter.allow("first").allowed
    calls = 0
    original = limiter._purge

    def counted(now):
        nonlocal calls
        calls += 1
        return original(now)

    limiter._purge = counted
    for index in range(50):
        assert not limiter.allow(f"attacker-{index}").allowed
    assert calls == 1
    clock.advance(0.5)
    assert not limiter.allow("another").allowed
    assert calls == 1
    clock.advance(0.6)
    assert not limiter.allow("still-another").allowed
    assert calls == 2


def test_full_key_table_recovers_after_throttled_cleanup_interval():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(limit=2, window_seconds=2, max_keys=1, clock=clock)
    assert limiter.allow("first").allowed
    assert not limiter.allow("second").allowed
    clock.advance(2)
    assert limiter.allow("second").allowed
