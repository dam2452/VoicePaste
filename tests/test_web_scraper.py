# pylint: disable=redefined-outer-name
from types import SimpleNamespace

import pytest

import src.infrastructure.system.web_scraper as ws
from src.infrastructure.system.web_scraper import ArticleScraper

BODY = "<p>" + "Body text. " * 40 + "</p>"
PAGE = f"<html><head><title>News site</title></head><body><article><h1>Headline</h1>{BODY}</article></body></html>"
CHALLENGE = "<html><head><title>Just a moment...</title><script src='/cdn-cgi/challenge-platform/x'></script></body></html>"
MISSING = "BrowserType.launch: Executable doesn't exist at C:/x/chrome.exe\nPlease run the following command " \
          "to download new browsers"
OPTIONS = {"headless": True, "network_idle": True, "solve_cloudflare": False, "timeout": ws._TIMEOUT_MS}


@pytest.fixture
def browser(monkeypatch):
    state = SimpleNamespace(pages=[], results=[], installs=[])
    fetchers = pytest.importorskip("scrapling.fetchers")

    def fetch(url, **kwargs):
        state.pages.append((url, kwargs))
        return state.results[min(len(state.pages), len(state.results)) - 1]

    monkeypatch.setattr(fetchers, "StealthyFetcher", SimpleNamespace(fetch=fetch))
    monkeypatch.setattr(ws, "_install_browser", lambda: state.installs.append(True))
    return state


def _page(status, html):
    return SimpleNamespace(status=status, html_content=html)


def _raising(error):
    def raise_error(*_args):
        raise error

    return raise_error


def test_page_is_fetched_rendered_and_extracted(browser):
    browser.results = [_page(200, PAGE)]

    article = ArticleScraper().fetch("https://example.com/news")

    assert article.title == "Headline"
    assert "Body text." in article.text
    assert browser.pages == [("https://example.com/news", OPTIONS)]


def test_disabled_scraper_never_opens_a_browser(browser):
    assert ArticleScraper(enabled=False).fetch("https://example.com/news") is None
    assert not browser.pages


def test_page_with_error_status_is_reported(browser, monkeypatch):
    shown = []
    monkeypatch.setattr(ws.log, "warn", shown.append)
    browser.results = [_page(404, "<html>not found</html>")]

    assert ArticleScraper().fetch("https://example.com/news") is None
    assert shown == ["Page returned status 404"]


def test_page_without_article_text_is_none(browser):
    browser.results = [_page(200, "<html><head><title>x</title></head><body></body></html>")]

    assert ArticleScraper().fetch("https://example.com/news") is None


def test_title_falls_back_to_the_link(browser):
    browser.results = [_page(200, f"<html><body><article>{BODY}</article></body></html>")]

    article = ArticleScraper().fetch("https://example.com/news")

    assert article.title == "https://example.com/news"
    assert "Body text." in article.text


def test_challenge_page_is_refetched_with_the_solver(browser):
    browser.results = [_page(403, CHALLENGE), _page(200, PAGE)]

    article = ArticleScraper().fetch("https://example.com/news")

    assert article.title == "Headline"
    assert [kwargs["solve_cloudflare"] for _url, kwargs in browser.pages] == [False, True]


def test_article_body_that_mentions_a_challenge_is_not_refetched(browser):
    browser.results = [_page(200, PAGE.replace("Body text.", "the challenge-platform debate."))]

    ArticleScraper().fetch("https://example.com/news")

    assert len(browser.pages) == 1


def test_missing_browser_is_installed_once(browser, monkeypatch):
    calls = []

    def request(_url, _solve):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError(MISSING)
        return PAGE

    monkeypatch.setattr(ws, "_request", request)

    article = ArticleScraper().fetch("https://example.com/news")

    assert article.title == "Headline"
    assert browser.installs == [True]


def test_other_fetch_errors_are_reported_without_installing(browser, monkeypatch):
    errors = []
    monkeypatch.setattr(ws.log, "error", errors.append)
    monkeypatch.setattr(ws, "_request", _raising(RuntimeError("net::ERR_NAME_NOT_RESOLVED")))

    assert ArticleScraper().fetch("https://example.com/news") is None
    assert errors == ["Stealth fetch failed: net::ERR_NAME_NOT_RESOLVED"]
    assert browser.installs == []


def test_failed_browser_install_is_reported(monkeypatch):
    errors = []
    monkeypatch.setattr(ws.log, "error", errors.append)
    monkeypatch.setattr(ws, "_request", _raising(RuntimeError(MISSING)))
    monkeypatch.setattr(ws, "_install_browser", _raising(RuntimeError("disk full")))

    assert ArticleScraper().fetch("https://example.com/news") is None
    assert errors == ["Stealth fetch failed: disk full"]


def test_browser_installer_runs_the_patchright_installer(monkeypatch):
    runs = []
    monkeypatch.setattr(ws.sys, "platform", "win32")
    monkeypatch.setattr(
        ws.subprocess, "run",
        lambda command, **kwargs: runs.append((command, kwargs)) or SimpleNamespace(returncode=0, stderr="", stdout=""),
    )

    ws._install_browser()

    assert len(runs) == 1
    command, options = runs[0]
    assert command[1:] == ["-m", "patchright", "install", "chromium"]
    assert command[0] == ws.sys.executable
    assert options == {"capture_output": True, "text": True, "timeout": ws._INSTALL_TIMEOUT, "check": False,
                       "creationflags": ws._NO_WINDOW}


def test_browser_install_failure_raises(monkeypatch):
    monkeypatch.setattr(
        ws.subprocess, "run", lambda command, **_kwargs: SimpleNamespace(returncode=1, stderr="x", stdout=""),
    )

    with pytest.raises(RuntimeError, match="x"):
        ws._install_browser()
