import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import (
    Optional,
)

from src import log

_NO_WINDOW = 0x08000000
_TIMEOUT_MS = 45000


@dataclass
class ScrapedArticle:
    title: str
    text: str


class ArticleScraper:
    def __init__(self, enabled: bool = True) -> None:
        self._enabled = enabled

    @property
    def enabled(self) -> bool:
        return self._enabled

    def fetch(self, url: str) -> Optional[ScrapedArticle]:
        if not self._enabled:
            return None
        self._ensure_browser()
        html = self._fetch_html(url)
        if not html:
            return None
        article = self._extract(html, url)
        if not article:
            log.warn(f"No article text found at [dim]{url}[/dim]")
            return None
        return article

    @staticmethod
    def _fetch_html(url: str) -> Optional[str]:
        try:
            from scrapling.fetchers import StealthyFetcher  # pylint: disable=import-outside-toplevel

            log.model(f"Fetching page with a stealth browser: [dim]{url}[/dim]")
            page = StealthyFetcher.fetch(
                url,
                headless=True,
                network_idle=True,
                block_ads=True,
                disable_resources=True,
                timeout=_TIMEOUT_MS,
            )
            if page.status not in (0, 200):
                log.warn(f"Page returned status {page.status}")
                return None
            html = page.html_content
            if not html:
                html = page.body_content if hasattr(page, "body_content") else str(page.body)
            return html or None
        except ImportError as exc:
            log.error(f"Scraping needs the scrapling package: {exc}")
            return None
        except Exception as exc:  # pylint: disable=broad-exception-caught
            log.error(f"Stealth fetch failed: {str(exc)[:200]}")
            return None

    @staticmethod
    def _extract(html: str, url: str) -> Optional[ScrapedArticle]:
        try:
            import trafilatura  # pylint: disable=import-outside-toplevel
        except ImportError:
            log.error("Scraping needs the trafilatura package")
            return None
        text = trafilatura.extract(html, url=url, include_comments=False, include_tables=False) or ""
        text = text.strip()
        if not text:
            return None
        metadata = trafilatura.extract_metadata(html)
        title = (metadata.title if metadata and metadata.title else "") or url
        return ScrapedArticle(title=title.strip(), text=text)

    @staticmethod
    def _ensure_browser() -> None:
        try:
            from patchright.sync_api import sync_playwright  # pylint: disable=import-outside-toplevel

            with sync_playwright() as playwright:
                if playwright.chromium.executable_path:
                    return
        except Exception:  # pylint: disable=broad-exception-caught
            pass
        log.model("First use: downloading the stealth browser (~120 MB)...")
        installer = shutil.which("patchright") or str(_script("patchright.exe"))
        options = {"creationflags": _NO_WINDOW} if sys.platform == "win32" else {}
        result = subprocess.run(
            [installer, "install", "chromium"], capture_output=True, text=True, timeout=900, check=False, **options,
        )
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout).strip()[:200] or "browser install failed")
        log.model("Stealth browser installed")


def _script(name: str):
    from pathlib import Path  # pylint: disable=import-outside-toplevel

    return Path(sys.executable).parent / name
