import subprocess
import sys
from dataclasses import dataclass
from typing import Optional

from src import log

_NO_WINDOW = 0x08000000
_TIMEOUT_MS = 30000
_INSTALL_TIMEOUT = 1200
_CHALLENGE_MARKERS = (
    "challenge-platform", "cf-chl", "cf_chl", "_cf_chl_opt", "cf-turnstile", "cf-browser-verification",
    "<title>just a moment", "attention required! | cloudflare",
)
_MISSING_BROWSER = ("to download new browsers", "executable doesn't exist")


@dataclass
class ScrapedArticle:
    title: str
    text: str


def _has_challenge(html: str) -> bool:
    head = html.split("</head>", 1)[0].lower() if "</head>" in html[:200000].lower() else html[:20000].lower()
    return any(marker in head for marker in _CHALLENGE_MARKERS)


class ArticleScraper:
    def __init__(self, enabled: bool = True) -> None:
        self.__enabled = enabled

    @property
    def enabled(self) -> bool:
        return self.__enabled

    def fetch(self, url: str) -> Optional[ScrapedArticle]:
        if not self.__enabled:
            return None
        html = self.__fetch_html(url)
        return self.__extract(html, url) if html else None

    @classmethod
    def __fetch_html(cls, url: str) -> Optional[str]:
        html = cls.__load(url, solve=False)
        if html is not None and _has_challenge(html):
            log.model("Anti-bot challenge detected - solving it, this can take a minute or two")
            html = cls.__load(url, solve=True)
        return html

    @classmethod
    def __load(cls, url: str, solve: bool) -> Optional[str]:
        try:
            return _request(url, solve)
        except ImportError as exc:
            log.error(f"Scraping needs the scrapling package: {exc}")
            return None
        except Exception as exc:  # pylint: disable=broad-exception-caught
            if not any(mark in str(exc).lower() for mark in _MISSING_BROWSER):
                log.error(f"Stealth fetch failed: {str(exc)[:200]}")
                return None
        log.model("First use: downloading the stealth browser (~120 MB)...")
        try:
            _install_browser()
            return _request(url, solve)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            log.error(f"Stealth fetch failed: {str(exc)[:200]}")
            return None

    @staticmethod
    def __extract(html: str, url: str) -> Optional[ScrapedArticle]:
        try:
            import trafilatura  # pylint: disable=import-outside-toplevel
        except ImportError:
            log.error("Scraping needs the trafilatura package")
            return None
        text = (trafilatura.extract(html, url=url, include_comments=False, include_tables=False) or "").strip()
        if not text:
            return None
        metadata = trafilatura.extract_metadata(html)
        title = (metadata.title if metadata and metadata.title else "") or url
        return ScrapedArticle(title=title.strip(), text=text)


def _request(url: str, solve: bool) -> Optional[str]:
    from scrapling.fetchers import StealthyFetcher  # pylint: disable=import-outside-toplevel

    log.model(f"Fetching page with a stealth browser: [dim]{url}[/dim]")
    page = StealthyFetcher.fetch(url, headless=True, network_idle=True, solve_cloudflare=solve, timeout=_TIMEOUT_MS)
    html = page.html_content or ""
    if page.status != 200 and not _has_challenge(html):
        log.warn(f"Page returned status {page.status}")
        return None
    return html or None


def _install_browser() -> None:
    options = {"creationflags": _NO_WINDOW} if sys.platform == "win32" else {}
    result = subprocess.run(
        [sys.executable, "-m", "patchright", "install", "chromium"],
        capture_output=True, text=True, timeout=_INSTALL_TIMEOUT, check=False, **options,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout).strip()[:200] or "browser install failed")
    log.model("Stealth browser installed")
