import json
from pathlib import Path
from threading import Lock
from typing import (
    Any,
    Optional,
)

_FILE = Path.home() / ".aitoys_settings.json"
_LOCK = Lock()


def get(key: str, default: Optional[Any] = None) -> Optional[Any]:
    with _LOCK:
        try:
            return json.loads(_FILE.read_text(encoding="utf-8")).get(key, default)
        except (OSError, ValueError):
            return default


def set_value(key: str, value) -> None:
    with _LOCK:
        try:
            data = json.loads(_FILE.read_text(encoding="utf-8")) if _FILE.exists() else {}
        except (OSError, ValueError):
            data = {}
        data[key] = value
        try:
            _FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as e:
            from src import log  # pylint: disable=import-outside-toplevel
            log.error(f"Failed to save settings: {e}")
