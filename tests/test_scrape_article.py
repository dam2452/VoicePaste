import time

from src.application.use_cases.scrape_article import ScrapeArticleUseCase
from src.core.dtos import CacheEntry
from src.infrastructure.system.web_scraper import ScrapedArticle


class FakeScraper:
    def __init__(self, article=None, error=None):
        self.article = article
        self.error = error
        self.fetched = []

    def fetch(self, url):
        self.fetched.append(url)
        if self.error:
            raise self.error
        return self.article


class FakeNotifier:
    def __init__(self):
        self.states = []

    def update_status(self, state):
        self.states.append(state)


class FakeCache:
    def __init__(self):
        self.items = {}

    def get(self, key):
        return self.items.get(key)

    def put(self, key, entry):
        self.items[key] = entry


class FakeClipboard:
    def __init__(self, text=""):
        self.text = text
        self.written = None

    def read_text(self):
        return self.text

    def write_text(self, value):
        self.written = value


def _use_case(clipboard, scraper):
    notifier, cache = FakeNotifier(), FakeCache()
    return ScrapeArticleUseCase(clipboard, scraper, cache, notifier), cache, notifier


def test_article_is_extracted_copied_and_cached():
    clipboard = FakeClipboard('"https://example.com/news"')
    scraper = FakeScraper(ScrapedArticle(title="Title", text="Body " + "word " * 60))
    use_case, cache, notifier = _use_case(clipboard, scraper)

    assert use_case.execute() is True

    assert clipboard.written.startswith("Title\n\nBody")
    assert cache.get("https://example.com/news").source_type == "web"
    assert notifier.states == ["downloading", "processing", "idle"]


def test_page_without_title_uses_the_link_as_title():
    clipboard = FakeClipboard("https://example.com/news")
    scraper = FakeScraper(ScrapedArticle(title="https://example.com/news", text="word " * 60))
    use_case, _cache, _notifier = _use_case(clipboard, scraper)

    use_case.execute()

    assert clipboard.written == "word " * 60


def test_cached_article_is_copied_without_fetching():
    clipboard = FakeClipboard("https://example.com/news")
    scraper = FakeScraper()
    use_case, cache, _notifier = _use_case(clipboard, scraper)
    cache.put("https://example.com/news", CacheEntry(text="old", timestamp=time.time(), source_type="web", title="t"))

    assert use_case.execute() is True

    assert clipboard.written == "old"
    assert not scraper.fetched


def test_page_without_text_reports_failure():
    clipboard = FakeClipboard("https://example.com/broken")
    scraper = FakeScraper()
    use_case, _cache, notifier = _use_case(clipboard, scraper)

    assert use_case.execute() is False

    assert clipboard.written is None
    assert notifier.states == ["downloading", "idle"]


def test_short_extracts_are_rejected():
    clipboard = FakeClipboard("https://example.com/thin")
    scraper = FakeScraper(ScrapedArticle(title="t", text="too short"))
    use_case, cache, _notifier = _use_case(clipboard, scraper)

    assert use_case.execute() is False

    assert clipboard.written is None
    assert not cache.items


def test_scrape_error_is_caught():
    clipboard = FakeClipboard("https://example.com/x")
    scraper = FakeScraper(error=RuntimeError("browser crashed"))
    use_case, _cache, notifier = _use_case(clipboard, scraper)

    assert use_case.execute() is False

    assert clipboard.written is None
    assert notifier.states == ["downloading", "idle"]


def test_empty_clipboard_does_nothing():
    use_case, _cache, notifier = _use_case(FakeClipboard(""), FakeScraper())

    assert use_case.execute() is False

    assert not notifier.states
