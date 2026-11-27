import json
import os
from pathlib import Path
from tempfile import gettempdir
from threading import Lock
from typing import (
    Any,
    Optional,
)

_LOCK = Lock()


def _file() -> Path:
    base = os.environ.get("LOCALAPPDATA") or gettempdir()
    return Path(base) / "AIToys" / "settings.json"


def get(key: str, default: Optional[Any] = None) -> Optional[Any]:
    with _LOCK:
        try:
            return json.loads(_file().read_text(encoding="utf-8")).get(key, default)
        except (OSError, ValueError):
            return default


def set_value(key: str, value: Any) -> None:
    with _LOCK:
        path = _file()
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, ValueError):
            data = {}
        data[key] = value
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
