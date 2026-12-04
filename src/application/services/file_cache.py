import hashlib
import json
from pathlib import Path
import threading
import time
from typing import (
    Any,
    Callable,
    Dict,
    Optional,
)

from src import log
from src.infrastructure.system import ttl_timer


class TtlFileCache:
    _TTL = 604800  # 7 days
    _CACHE_DIR: Path
    _INDEX_FILE: Path
    _LABEL = "cache"
    _NOUN = "item"
    _EXT = ""

    def __init__(self, profile: Optional[Callable[[], str]] = None) -> None:
        self._index: Dict[str, float] = {}
        self.__lock = threading.Lock()
        self.__cleanup_timer: Optional[threading.Timer] = None
        self.__profile = profile or (lambda: "")
        self._CACHE_DIR.mkdir(exist_ok=True)
        self.__load_index()

    def __key(self, text: str) -> str:
        profile = self.__profile()
        return hashlib.sha256((f"{profile}\n{text}" if profile else text).encode('utf-8')).hexdigest()

    def get(self, text: str, default: Optional[Any] = None) -> Any:
        key = self.__key(text)
        with self.__lock:
            stamp = self._index.get(key)
            if stamp is None:
                return default
            if time.time() - stamp >= self._TTL:
                self.__evict(key)
                return default
            path = self.__first(key)
            if path is None:
                del self._index[key]
                self._save_index()
                return default
        log.info(f"{self._LABEL} cache hit: [dim]{key[:12]}...[/dim]")
        return self._read(path)

    def put(self, text: str, value: Any, ext: Optional[str] = None) -> Any:
        key = self.__key(text)
        path = self._CACHE_DIR / f"{key}{self._EXT if ext is None else ext}"
        self._write(path, value)
        with self.__lock:
            self._index[key] = time.time()
            self._save_index()
        self.__schedule_cleanup()
        return self._read(path)

    def shutdown(self) -> None:
        ttl_timer.cancel(self.__cleanup_timer)

    def __first(self, key: str) -> Optional[Path]:
        return next(iter(path for path in self._CACHE_DIR.glob(f"{key}.*") if path.is_file()), None)

    @staticmethod
    def _read(path: Path) -> Any:
        raise NotImplementedError

    @staticmethod
    def _write(path: Path, value: Any) -> None:
        raise NotImplementedError

    def __evict(self, key: str) -> None:
        for path in self._CACHE_DIR.glob(f"{key}.*"):
            self.__remove(path)
        if key in self._index:
            del self._index[key]
        self._save_index()

    def __schedule_cleanup(self) -> None:
        self.__cleanup_timer = ttl_timer.restart(self.__cleanup_timer, self._TTL, self.__cleanup_expired)

    def __cleanup_expired(self) -> None:
        with self.__lock:
            now = time.time()
            expired = [k for k, ts in self._index.items() if now - ts >= self._TTL]
            for key in expired:
                self.__evict(key)
                log.info(f"{self._LABEL} cache expired: [dim]{key[:12]}...[/dim]")
        if self._index:
            self.__schedule_cleanup()

    def __load_index(self) -> None:
        try:
            if not self._INDEX_FILE.exists():
                return
            data = json.loads(self._INDEX_FILE.read_text(encoding='utf-8'))
            now = time.time()
            self._index = {k: ts for k, ts in data.items() if now - ts < self._TTL}
            for path in self._CACHE_DIR.iterdir():
                if path != self._INDEX_FILE and path.stem not in self._index:
                    self.__remove(path)
            if self._index:
                log.info(f"{self._LABEL} cache: [cyan]{len(self._index)}[/cyan] cached {self._NOUN}(s)")
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Failed to load {self._LABEL.lower()} cache index: {e}")

    @staticmethod
    def __remove(path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass

    def _save_index(self) -> None:
        try:
            self._INDEX_FILE.write_text(
                json.dumps(self._index, ensure_ascii=False, indent=2),
                encoding='utf-8',
            )
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Failed to save {self._LABEL.lower()} cache index: {e}")
