import threading
from typing import (
    Callable,
    Optional,
)


def restart(timer: Optional[threading.Timer], ttl: float, callback: Callable[[], None]) -> threading.Timer:
    if timer:
        timer.cancel()
    timer = threading.Timer(ttl, callback)
    timer.daemon = True
    timer.start()
    return timer


def cancel(timer: Optional[threading.Timer]) -> None:
    if timer:
        timer.cancel()
