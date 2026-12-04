import time

from src import log
from src.core.dtos import CacheEntry
from src.core.interfaces import (
    IAppNotifier,
    ICacheManager,
    IClipboard,
    ITranscriber,
    IYouTubeDownloader,
)


class TranscribeYouTubeUseCase:
    def __init__(
        self,
        clipboard: IClipboard,
        downloader: IYouTubeDownloader,
        transcriber: ITranscriber,
        cache: ICacheManager,
        notifier: IAppNotifier,
    ) -> None:
        self.__clipboard = clipboard
        self._downloader = downloader
        self.__transcriber = transcriber
        self.__cache = cache
        self.__notifier = notifier

    def execute(self) -> None:
        # pylint: disable=too-many-try-statements
        try:
            url = self.__clipboard.read_text().strip()
            if not url:
                log.warn("Clipboard is empty")
                return

            if not self._downloader.is_valid_url(url):
                log.warn(f"Not a link: [dim]{url[:80]}[/dim]")
                return

            cached = self.__cache.get(url)
            if cached:
                self.__clipboard.write_text(cached.text)
                log.clip("Cached transcription copied to clipboard")
                return

            log.info(f"Link: [dim]{url}[/dim]")
            self.__notifier.update_status("downloading")

            audio = self._downloader.download_audio(url)
            if not audio:
                log.error("Audio download failed")
                self.__notifier.update_status("idle")
                return

            log.info(f"Transcribing: [italic]{audio.source_name}[/italic]")
            self.__notifier.update_status("processing")

            text = self.__transcriber.transcribe(audio)
            if text:
                self.__cache.put(
                    url, CacheEntry(
                        text=text, timestamp=time.time(),
                        source_type='youtube', title=audio.source_name,
                    ),
                )
                log.xscr(text)
                self.__clipboard.write_text(text)
                log.clip(f"Copied to clipboard ({len(text)} chars)")
            else:
                log.warn("No transcription result")

            self.__notifier.update_status("idle")

        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"YouTube transcription error: {e}")
            self.__notifier.update_status("idle")
