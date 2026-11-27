from pathlib import Path
from typing import (
    Any,
)

from src.application.services.file_cache import TtlFileCache


class SpeechTextCache(TtlFileCache):
    _CACHE_DIR = Path.home() / '.aitoys_speech_cache'
    _INDEX_FILE = _CACHE_DIR / 'index.json'
    _LABEL = "Speech text"
    _NOUN = "text"
    _EXT = ".txt"

    @staticmethod
    def _read(path: Path) -> str:
        return path.read_text(encoding='utf-8')

    @staticmethod
    def _write(path: Path, value: Any) -> None:
        path.write_text(value, encoding='utf-8')
