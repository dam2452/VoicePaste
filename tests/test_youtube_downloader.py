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
