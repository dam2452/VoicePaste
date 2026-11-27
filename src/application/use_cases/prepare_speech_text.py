from typing import (
    Optional,
)

from src import log
from src.core.interfaces import (
    IAppNotifier,
    IClipboard,
)
from src.infrastructure.system.speech_text import (
    clipboard_text,
    to_speech_text,
)


class PrepareSpeechTextUseCase:
    def __init__(self, clipboard: IClipboard, normalizer, notifier: IAppNotifier, cache) -> None:
        self._clipboard = clipboard
        self._normalizer = normalizer
        self._notifier = notifier
        self._cache = cache

    def execute(self) -> None:
        try:
            self._run()
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Speech preparation error: {e}")
            self._notifier.update_status("idle")

    def _run(self) -> None:
        original = clipboard_text(self._clipboard)
        if not original.strip():
            log.warn("Clipboard is empty")
            return
        log.info(f"Preparing {len(original)} chars for speech...")
        prepared = self._cache.get(original)
        if prepared is None:
            prepared = self._prepare_and_cache(original)
            if prepared is None:
                return
        self._clipboard.write_text(prepared)
        log.clip(f"Speech-ready text copied to clipboard ({len(prepared)} chars)")
        self._notifier.update_status("idle")

    def _prepare_and_cache(self, original: str) -> Optional[str]:
        base = to_speech_text(original)
        if not base.strip():
            log.warn("Nothing to read aloud in this text")
            return None
        self._notifier.update_status("processing")
        prepared = self._prepare(base)
        self._cache.put(original, prepared)
        return prepared

    def _prepare(self, base: str) -> str:
        try:
            prepared = self._normalizer.normalize(base)
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.warn(f"LLM normalization failed ({e}) - keeping the Markdown-cleaned text")
            return base
        if not prepared.strip():
            log.warn("LLM returned nothing - keeping the Markdown-cleaned text")
            return base
        return prepared
