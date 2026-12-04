from typing import (
    Callable,
)

from src import log
from src.core.interfaces import (
    IClipboard,
    IYouTubeDownloader,
)


class TranscribeClipboardUseCase:
    def __init__(
        self,
        clipboard: IClipboard,
        downloader: IYouTubeDownloader,
        transcribe_url: Callable[[], bool],
        transcribe_paths: Callable[[], None],
        scrape_url: Callable[[], bool],
    ) -> None:
        self.__clipboard = clipboard
        self._downloader = downloader
        self.__transcribe_url = transcribe_url
        self.__transcribe_paths = transcribe_paths
        self.__scrape_url = scrape_url

    def execute(self) -> None:
        if self.__clipboard.read_file_paths():
            self.__transcribe_paths()
            return
        url = self.__clipboard.read_text().strip().strip('"')
        if self._downloader.is_valid_url(url):
            if self._downloader.is_media_site(url) or not self.__scrape_url():
                self.__transcribe_url()
            return
        if url:
            log.warn("Clipboard has no link and no media file path")
        else:
            log.warn("Clipboard is empty")
