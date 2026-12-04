from dataclasses import dataclass
from typing import (
    Callable,
    NamedTuple,
    Optional,
)

import numpy as np


class ManagedModel(NamedTuple):
    name: str
    loaded: Callable[[], bool]
    load: Optional[Callable[[], None]] = None
    unload: Optional[Callable[[], None]] = None
    state: Optional[Callable[[], str]] = None




@dataclass
class AudioData:
    data: np.ndarray
    sample_rate: int
    source_name: str


@dataclass
class CacheEntry:
    text: str
    timestamp: float
    source_type: str
    title: str
