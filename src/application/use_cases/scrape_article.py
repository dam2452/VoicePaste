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
        self.__clipboard = clipboard
        self.__scraper = scraper
        self.__cache = cache
        self.__notifier = notifier

    def execute(self) -> bool:
        # pylint: disable=too-many-try-statements
        try:
            url = self.__clipboard.read_text().strip().strip('"')
            if not url:
                log.warn("Clipboard is empty")
                return False

            cached = self.__cache.get(url)
            if cached:
                self.__clipboard.write_text(cached.text)
                log.clip("Cached article copied to clipboard")
                return True

            log.info(f"Article: [dim]{url}[/dim]")
            self.__notifier.update_status("downloading")

            article = self.__scraper.fetch(url)
            if not article or len(article.text) < 200:
                log.warn("No readable article on this page")
                self.__notifier.update_status("idle")
                return False

            log.info(f"Extracted: [italic]{article.title}[/italic] ({len(article.text)} chars)")
            self.__notifier.update_status("processing")

            header = f"{article.title}\n\n" if article.title != url else ""
            full_text = f"{header}{article.text}"
            self.__cache.put(
                url, CacheEntry(
                    text=full_text, timestamp=time.time(),
                    source_type='web', title=article.title,
                ),
            )
            log.xscr(full_text)
            self.__clipboard.write_text(full_text)
            log.clip(f"Article copied to clipboard ({len(full_text)} chars)")
            self.__notifier.update_status("idle")
            return True

        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Article scraping error: {e}")
            self.__notifier.update_status("idle")
            return False
