import pytest

from src.infrastructure.system.yt_dlp_downloader import YtDlpDownloader


def test_downloader_initialization():
    downloader = YtDlpDownloader()

    assert downloader._temp_dir is not None
    assert downloader._cookies_from_browser == "firefox"


def test_is_valid_url_accepts_links_from_any_site():
    valid_urls = [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
        "http://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtube.com/watch?v=dQw4w9WgXcQ",
        "https://vimeo.com/123456",
        "https://example.com/podcast/episode-7",
    ]

    for url in valid_urls:
        assert YtDlpDownloader.is_valid_url(url) is True


def test_is_valid_url_rejects_non_links():
    invalid_urls = [
        "not a url",
        "C:/Users/me/video.mp4",
        "",
        "ftp://youtube.com/video",
    ]

    for url in invalid_urls:
        assert YtDlpDownloader.is_valid_url(url) is False


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=t6OlkpO4leM",
    "https://youtu.be/t6OlkpO4leM",
    "https://vimeo.com/123456",
    "https://www.tiktok.com/@user/video/123",
    "https://soundcloud.com/user/track",
])
def test_is_media_site_recognises_video_platforms(url):
    assert YtDlpDownloader.is_media_site(url) is True


@pytest.mark.parametrize("url", [
    "https://en.wikipedia.org/wiki/Poland",
    "https://example.com/news/article.html",
    "https://blog.example.org/",
])
def test_is_media_site_rejects_plain_pages(url):
    assert YtDlpDownloader.is_media_site(url) is False


def test_is_media_site_survives_broken_extractor(monkeypatch):
    broken = type("Broken", (), {"IE_NAME": "broken", "suitable": staticmethod(lambda _url: 1 / 0)})
    monkeypatch.setattr(YtDlpDownloader, "_site_extractors", [broken])

    assert YtDlpDownloader.is_media_site("https://x.example/") is False


def test_download_audio_rejects_non_link():
    assert YtDlpDownloader().download_audio("not a url") is None


def test_download_audio_returns_error_instead_of_raising(monkeypatch):
    class FailingYoutubeDL:
        def __init__(self, _opts):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

        def extract_info(self, _url, download=True):
            raise RuntimeError("network down")

    monkeypatch.setattr("src.infrastructure.system.yt_dlp_downloader.yt_dlp.YoutubeDL", FailingYoutubeDL)

    assert YtDlpDownloader().download_audio("https://youtu.be/dQw4w9WgXcQ") is None


def test_cleanup():
    YtDlpDownloader().cleanup()


@pytest.mark.skipif(True, reason="Requires internet and actual YouTube video")
def test_download_audio():
    downloader = YtDlpDownloader()
    result = downloader.download_audio("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    if result:
        assert len(result.data) > 0
        assert isinstance(result.source_name, str)
    downloader.cleanup()
