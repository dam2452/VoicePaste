import json
from pathlib import Path
import threading
import time
from typing import (
    Dict,
    Optional,
)

from src import log
from src.infrastructure.system import ttl_timer
from src.core.dtos import CacheEntry


class TranscriptionCacheManager:
    _TTL = 86400
    __CACHE_FILE = Path.home() / '.aitoys_cache.json'

    def __init__(self) -> None:
        self.__cache: Dict[str, CacheEntry] = {}
        self.__lock = threading.Lock()
        self.__cleanup_timer: Optional[threading.Timer] = None
        self.__load()

    def get(self, key: str) -> Optional[CacheEntry]:
        with self.__lock:
            entry = self.__cache.get(key)
            if entry is None:
                return None
            if time.time() - entry.timestamp >= self._TTL:
                del self.__cache[key]
                self.__save()
                return None
            log.info(f"Cache hit: [dim]{key[:80]}[/dim]")
            return entry

    def put(self, key: str, entry: CacheEntry) -> None:
        with self.__lock:
            self.__cache[key] = entry
            self.__save()
        self.__schedule_cleanup()

    def delete(self, key: str) -> bool:
        with self.__lock:
            if key not in self.__cache:
                return False
            title = self.__cache[key].title
            del self.__cache[key]
            self.__save()
        log.info(f"Deleted from history: {title}")
        return True

    def get_all(self) -> Dict[str, CacheEntry]:
        with self.__lock:
            return dict(self.__cache)

    def shutdown(self) -> None:
        ttl_timer.cancel(self.__cleanup_timer)
        with self.__lock:
            self.__save()

    def __schedule_cleanup(self) -> None:
        self.__cleanup_timer = ttl_timer.restart(self.__cleanup_timer, self._TTL, self.__cleanup_expired)

    def __cleanup_expired(self) -> None:
        with self.__lock:
            current_time = time.time()
            keys_to_remove = [k for k, e in self.__cache.items() if current_time - e.timestamp >= self._TTL]
            for key in keys_to_remove:
                del self.__cache[key]
                log.info(f"Cache expired: [dim]{key[:80]}[/dim]")
            if keys_to_remove:
                self.__save()
        if self.__cache:
            self.__schedule_cleanup()

    def __load(self) -> None:
        try:
            if not self.__CACHE_FILE.exists():
                return
            with open(self.__CACHE_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            current_time = time.time()
            for key, value in data.items():
                if isinstance(value, dict) and current_time - value.get('timestamp', 0) < self._TTL:
                    self.__cache[key] = CacheEntry(
                        text=value['text'],
                        timestamp=value['timestamp'],
                        source_type=value.get('source_type', 'unknown'),
                        title=value.get('title', 'Unknown'),
                    )
                elif isinstance(value, (list, tuple)) and len(value) == 2:
                    text, timestamp = value
                    if current_time - timestamp < self._TTL:
                        self.__cache[key] = CacheEntry(
                            text=text, timestamp=timestamp,
                            source_type='unknown', title='Legacy Entry',
                        )
            if self.__cache:
                log.info(f"Loaded [cyan]{len(self.__cache)}[/cyan] cached transcription(s)")
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Failed to load cache: {e}")

    def __save(self) -> None:
        try:
            data = {
                key: {
                    'text': e.text,
                    'timestamp': e.timestamp,
                    'source_type': e.source_type,
                    'title': e.title,
                }
                for key, e in self.__cache.items()
            }
            with open(self.__CACHE_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Failed to save cache: {e}")
