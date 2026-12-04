import time

from src.infrastructure.system import ttl_timer


def test_restart_cancels_previous_timer_and_starts_daemon():
    fired = []
    first = ttl_timer.restart(None, 60, lambda: fired.append("first"))

    second = ttl_timer.restart(first, 0.05, lambda: fired.append("second"))

    assert first.is_alive() is False or first.finished.is_set()
    assert second.daemon is True
    time.sleep(0.3)
    assert fired == ["second"]


def test_cancel_stops_timer():
    fired = []
    timer = ttl_timer.restart(None, 0.05, lambda: fired.append("x"))

    ttl_timer.cancel(timer)
    time.sleep(0.2)

    assert not fired


def test_cancel_handles_none():
    ttl_timer.cancel(None)
