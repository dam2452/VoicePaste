from pathlib import Path
import re
import tempfile
import time
from typing import (
    Optional,
    Tuple,
)

from src import log
from src.application.services.speech_preparer import SpeechPreparer
from src.application.services.tts_audio_cache import TTSAudioCache
from src.infrastructure.system.audio_encoder import AudioEncoder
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
        preparer: Optional[SpeechPreparer] = None,
    ) -> None:
        self._clipboard = clipboard
        self._tts = tts
        self._notifier = notifier
        self._audio_cache = audio_cache
        self._output_dir = output_dir or Path(tempfile.gettempdir()) / 'aitoys_audio'
        self.__encoder = encoder
        self._preparer = preparer or SpeechPreparer()

    def execute(self) -> None:
        pair = self._preparer.from_clipboard(self._clipboard, self._notifier.update_status)
        if pair is None:
            return
        original, text = pair
        if not text:
            return

        try:
            self._notifier.update_status("processing")
            audio_bytes, ext = self._generate(original, text)
            path = self._save(text, *self.__encode(audio_bytes, ext))
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Audio file error: {e}")
            self._notifier.update_status("idle")
            return

        if self._clipboard.write_file_paths([str(path)]):
            log.clip(f"Audio file in clipboard: {path.name}")
        else:
            log.error(f"Clipboard busy - audio file saved at: {path}")
        self._notifier.update_status("idle")

    def _generate(self, cache_key: str, text: str) -> Tuple[bytes, str]:
        if self._audio_cache is not None:
            cached = self._audio_cache.get(cache_key)
            if cached is not None:
                log.tts("Audio from cache")
                return cached.read_bytes(), cached.suffix
        log.tts("Generating audio...")
        audio_bytes, ext = self._tts.generate(text)
        if self._audio_cache is not None:
            self._audio_cache.put(cache_key, audio_bytes, ext)
        return audio_bytes, ext

    def __encode(self, audio_bytes: bytes, ext: str) -> Tuple[bytes, str]:
        return self.__encoder.encode(audio_bytes, ext) if self.__encoder else (audio_bytes, ext)

    def _save(self, text: str, audio_bytes: bytes, ext: str) -> Path:
        self._output_dir.mkdir(parents=True, exist_ok=True)
        path = self._output_dir / f"{_slug(text)}_{time.strftime('%Y%m%d-%H%M%S')}{ext}"
        path.write_bytes(audio_bytes)
        return path
