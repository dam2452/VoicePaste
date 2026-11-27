from pathlib import Path
from typing import (
    Any,
)

from src.application.services.file_cache import TtlFileCache


class TTSAudioCache(TtlFileCache):
    _CACHE_DIR = Path.home() / '.aitoys_tts_cache'
    _INDEX_FILE = _CACHE_DIR / 'index.json'
    _LABEL = "TTS"
    _NOUN = "audio"
    _EXT = ".wav"

    @staticmethod
    def _read(path: Path) -> Path:
        return path

    @staticmethod
    def _write(path: Path, value: Any) -> None:
        path.write_bytes(value)
