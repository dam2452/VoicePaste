from typing import Callable
from typing import Optional
from typing import Tuple

from src import log
from src.infrastructure.system.speech_text import clipboard_text
from src.infrastructure.system.speech_text import to_speech_text


class SpeechPreparer:
    def __init__(self, normalizer=None, speech_cache=None) -> None:
        self._normalizer = normalizer
        self.__speech_cache = speech_cache

    def from_clipboard(self, clipboard, on_status: Optional[Callable[[str], None]] = None) -> Optional[Tuple[str, str]]:
        original = clipboard_text(clipboard)
        if not original.strip():
            log.warn("Clipboard is empty")
            return None
        return original, self.prepare(original, on_status)

    def prepare(self, original: str, on_status: Optional[Callable[[str], None]] = None) -> Optional[str]:
        text = to_speech_text(original)
        if not text:
            log.warn("Nothing to read aloud in this text")
            return None
        prepared = text
        if self._normalizer is not None:
            prepared = self.__speech_cache.get(original) if self.__speech_cache else None
            if prepared is None:
                prepared = self.__normalize(text, original, on_status)
                if prepared is None:
                    return None
        if prepared != text:
            log.tts(f"Prepared text ({len(prepared)} chars):\n{prepared}")
        return prepared

    def __normalize(self, text: str, original: str, on_status: Optional[Callable[[str], None]]) -> Optional[str]:
        log.tts(f"Preparing {len(text)} chars for speech...")
        if on_status:
            on_status("processing")
        try:
            prepared = self._normalizer.normalize(text, on_status) if on_status else self._normalizer.normalize(text)
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.warn(f"LLM text preparation failed ({e}) - using the Markdown-cleaned text")
            return text
        if not prepared.strip():
            log.warn("LLM returned nothing - using the Markdown-cleaned text")
            return text
        if self.__speech_cache:
            self.__speech_cache.put(original, prepared)
        return prepared
