import threading
from typing import Optional

from src import log
from src.application.services.speech_preparer import SpeechPreparer
from src.application.services.tts_audio_cache import TTSAudioCache
from src.core.interfaces import (
    IAppNotifier,
    IClipboard,
    ISummarizer,
    ITTSEngine,
)


class ProcessTTSUseCase:
    def __init__(
        self,
        clipboard: IClipboard,
        tts: ITTSEngine,
        notifier: IAppNotifier,
        summarizer: ISummarizer,
        tts_system_prompt: str = "",
        pre_summarize: bool = False,
        audio_cache: Optional[TTSAudioCache] = None,
        preparer: Optional[SpeechPreparer] = None,
    ) -> None:
        self.__clipboard = clipboard
        self.__tts = tts
        self.__notifier = notifier
        self.__summarizer = summarizer
        self.__tts_system_prompt = tts_system_prompt
        self.__pre_summarize = pre_summarize
        self.__audio_cache = audio_cache
        self.__preparer = preparer or SpeechPreparer()
        self.__active_lock = threading.Lock()
        self.__is_active = False
        self.__stop_event = threading.Event()

    def toggle(self) -> None:
        if self.__tts.is_speaking or self.__is_active:
            self.__stop_event.set()
            self.__tts.stop()
            log.tts("Stopped")
            self.__notifier.update_status("idle")
            return

        with self.__active_lock:
            if self.__is_active:
                return
            self.__is_active = True
            self.__stop_event.clear()

        try:
            self.__run()
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"TTS error: {e}")
            self.__notifier.update_status("idle")
        finally:
            with self.__active_lock:
                self.__is_active = False

    def __run(self) -> None:
        pair = self.__preparer.from_clipboard(self.__clipboard, self.__notifier.update_status)
        if pair is None:
            return
        original, text = pair
        if not text or self.__stop_event.is_set():
            return
        text = self.__shorten(text)
        if not text or self.__stop_event.is_set():
            return
        log.tts(f"Speaking {len(text)} chars...")
        self.__notifier.update_status("speaking")
        self.__play(text, cache_key=original)
        self.__notifier.update_status("idle")

    def __shorten(self, text: str) -> Optional[str]:
        if not (self.__pre_summarize and self.__tts_system_prompt):
            return text
        log.tts(f"Summarizing for TTS ({len(text)} chars)...")
        self.__notifier.update_status("processing")
        summarized = self.__summarizer.summarize(text, self.__tts_system_prompt)
        if not summarized:
            log.warn("TTS summarization returned nothing")
            self.__notifier.update_status("idle")
            return None
        return summarized

    def __play(self, text: str, cache_key: Optional[str] = None) -> None:
        key = cache_key if cache_key is not None else text

        if self.__audio_cache is None:
            self.__tts.speak(text)
            return

        cached = self.__audio_cache.get(key)
        if cached is not None:
            log.tts("Playing from cache")
            self.__tts.play_file(str(cached))
            return

        log.tts("Generating audio...")
        audio_bytes, ext = self.__tts.generate(text)

        if self.__stop_event.is_set():
            log.tts("Generation cancelled")
            return

        cached_path = self.__audio_cache.put(key, audio_bytes, ext)
        self.__tts.play_file(str(cached_path))
