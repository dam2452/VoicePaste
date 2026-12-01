import time

from src import log
from src.core.dtos import CacheEntry
from src.core.interfaces import (
    IAppNotifier,
    ICacheManager,
    IClipboard,
)


class ScrapeArticleUseCase:
    def __init__(
        self,
        clipboard: IClipboard,
        scraper,
        cache: ICacheManager,
        notifier: IAppNotifier,
    ) -> None:
        self._clipboard = clipboard
        self.__scraper = scraper
        self._cache = cache
        self._notifier = notifier

    def execute(self) -> bool:
        # pylint: disable=too-many-try-statements
        try:
            url = self._clipboard.read_text().strip().strip('"')
            if not url:
                log.warn("Clipboard is empty")
                return False

            cached = self._cache.get(url)
            if cached:
                self._clipboard.write_text(cached.text)
                log.clip("Cached article copied to clipboard")
                return True

            log.info(f"Article: [dim]{url}[/dim]")
            self._notifier.update_status("downloading")

            article = self.__scraper.fetch(url)
            if not article or len(article.text) < 200:
                log.warn("No readable article on this page")
                self._notifier.update_status("idle")
                return False

            log.info(f"Extracted: [italic]{article.title}[/italic] ({len(article.text)} chars)")
            self._notifier.update_status("processing")

            header = f"{article.title}\n\n" if article.title != url else ""
            full_text = f"{header}{article.text}"
            self._cache.put(
                url, CacheEntry(
                    text=full_text, timestamp=time.time(),
                    source_type='web', title=article.title,
                ),
            )
            log.xscr(full_text)
            self._clipboard.write_text(full_text)
            log.clip(f"Article copied to clipboard ({len(full_text)} chars)")
            self._notifier.update_status("idle")
            return True

        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Article scraping error: {e}")
            self._notifier.update_status("idle")
            return False
