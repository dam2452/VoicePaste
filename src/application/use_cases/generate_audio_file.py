from pathlib import Path
import re
import tempfile
import time
from typing import (
    Optional,
    Tuple,
)

from src import log
from src.application.services.tts_audio_cache import TTSAudioCache
from src.infrastructure.system.audio_encoder import AudioEncoder
from src.infrastructure.system.speech_text import clipboard_text, to_speech_text
from src.core.interfaces import (
    IAppNotifier,
    IClipboard,
    ITTSEngine,
)

_MAX_SLUG = 48


def _slug(text: str) -> str:
    slug = re.sub(r'[^\w]+', '-', text.strip()).strip('-')
    return slug[:_MAX_SLUG].rstrip('-') or 'audio'


class GenerateAudioFileUseCase:
    def __init__(
        self,
        clipboard: IClipboard,
        tts: ITTSEngine,
        notifier: IAppNotifier,
        audio_cache: Optional[TTSAudioCache] = None,
        output_dir: Optional[Path] = None,
        encoder: Optional[AudioEncoder] = None,
    ) -> None:
        self._clipboard = clipboard
        self._tts = tts
        self._notifier = notifier
        self._audio_cache = audio_cache
        self._output_dir = output_dir or Path(tempfile.gettempdir()) / 'aitoys_audio'
        self._encoder = encoder

    def execute(self) -> None:
        original = clipboard_text(self._clipboard)
        if not original.strip():
            log.warn("Clipboard is empty")
            return
        text = to_speech_text(original)
        if not text:
            log.warn("Nothing to read aloud in this text")
            return

        try:
            self._notifier.update_status("processing")
            audio_bytes, ext = self._generate(text)
            path = self._save(text, audio_bytes, ext)
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Audio file error: {e}")
            self._notifier.update_status("idle")
            return

        if self._clipboard.write_file_paths([str(path)]):
            log.clip(f"Audio file in clipboard: {path.name}")
        else:
            log.error(f"Clipboard busy - audio file saved at: {path}")
        self._notifier.update_status("idle")

    def _generate(self, key: str) -> Tuple[bytes, str]:
        if self._audio_cache is not None:
            cached = self._audio_cache.get(key)
            if cached is not None:
                log.tts("Audio from cache")
                return self._encode(cached.read_bytes(), cached.suffix)
        log.tts("Generating audio...")
        audio_bytes, ext = self._encode(*self._tts.generate(key))
        if self._audio_cache is not None:
            self._audio_cache.put(key, audio_bytes, ext)
        return audio_bytes, ext

    def _encode(self, audio_bytes: bytes, ext: str) -> Tuple[bytes, str]:
        return self._encoder.encode(audio_bytes, ext) if self._encoder else (audio_bytes, ext)

    def _save(self, text: str, audio_bytes: bytes, ext: str) -> Path:
        self._output_dir.mkdir(parents=True, exist_ok=True)
        path = self._output_dir / f"{_slug(text)}_{time.strftime('%Y%m%d-%H%M%S')}{ext}"
        path.write_bytes(audio_bytes)
        return path
