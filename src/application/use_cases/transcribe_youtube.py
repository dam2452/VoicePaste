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
        self._clipboard = clipboard
        self._downloader = downloader
        self._transcriber = transcriber
        self._cache = cache
        self._notifier = notifier

    def execute(self) -> bool:
        # pylint: disable=too-many-try-statements
        try:
            url = self._clipboard.read_text().strip()
            if not url:
                log.warn("Clipboard is empty")
                return True

            if not self._downloader.is_valid_url(url):
                log.warn(f"Not a link: [dim]{url[:80]}[/dim]")
                return True

            cached = self._cache.get(url)
            if cached:
                self._clipboard.write_text(cached.text)
                log.clip("Cached transcription copied to clipboard")
                return True

            log.info(f"Link: [dim]{url}[/dim]")
            self._notifier.update_status("downloading")

            audio = self._downloader.download_audio(url)
            if not audio:
                log.warn("Not a media link - trying to read it as an article")
                self._notifier.update_status("idle")
                return False

            log.info(f"Transcribing: [italic]{audio.source_name}[/italic]")
            self._notifier.update_status("processing")

            text = self._transcriber.transcribe(audio)
            if text:
                self._cache.put(
                    url, CacheEntry(
                        text=text, timestamp=time.time(),
                        source_type='youtube', title=audio.source_name,
                    ),
                )
                log.xscr(text)
                self._clipboard.write_text(text)
                log.clip(f"Copied to clipboard ({len(text)} chars)")
            else:
                log.warn("No transcription result")

            self._notifier.update_status("idle")
            return True

        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"YouTube transcription error: {e}")
            self._notifier.update_status("idle")
            return True
