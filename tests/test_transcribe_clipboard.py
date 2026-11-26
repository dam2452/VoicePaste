from unittest.mock import (
    Mock,
)

import pytest

from src.application.use_cases.transcribe_clipboard import TranscribeClipboardUseCase


def _use_case(paths, text):
    clipboard = Mock()
    clipboard.read_file_paths.return_value = paths
    clipboard.read_text.return_value = text
    downloader = Mock()
    downloader.is_valid_url.side_effect = lambda url: url.startswith("http")
    url, local, scrape = Mock(), Mock(), Mock()
    use_case = TranscribeClipboardUseCase(clipboard, downloader, url, local, scrape)
    return use_case, url, local, scrape


def test_file_path_in_clipboard_transcribes_locally():
    use_case, url, local, _scrape = _use_case(["C:/a/video.mp4"], "https://www.youtube.com/watch?v=x")

    use_case.execute()

    local.assert_called_once_with()
    url.assert_not_called()


def test_file_copied_in_explorer_transcribes_locally():
    use_case, url, local, _scrape = _use_case(["C:/a/podcast.mp3"], "")

    use_case.execute()

    local.assert_called_once_with()
    url.assert_not_called()


@pytest.mark.parametrize(
    "text",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        '"https://vimeo.com/123456"',
        "  https://example.com/podcast/episode-7  ",
    ],
)
def test_link_in_clipboard_downloads_from_any_site(text):
    use_case, url, local, _scrape = _use_case([], text)

    use_case.execute()

    url.assert_called_once_with()
    local.assert_not_called()


def test_plain_text_does_nothing():
    use_case, url, local, _scrape = _use_case([], "just some notes")

    use_case.execute()

    url.assert_not_called()
    local.assert_not_called()


def test_empty_clipboard_does_nothing():
    use_case, url, local, _scrape = _use_case([], "")

    use_case.execute()

    url.assert_not_called()
    local.assert_not_called()


def test_article_link_is_read_without_touching_the_downloader():
    use_case, url, local, scrape = _use_case([], "https://example.com/article")
    use_case._downloader.is_media_site.return_value = False
    scrape.return_value = True

    use_case.execute()

    url.assert_not_called()
    local.assert_not_called()
    scrape.assert_called_once_with()


def test_page_without_article_text_falls_back_to_generic_download():
    use_case, url, local, scrape = _use_case([], "https://example.com/podcast/episode-7")
    use_case._downloader.is_media_site.return_value = False
    scrape.return_value = False

    use_case.execute()

    url.assert_called_once_with()
    local.assert_not_called()


def test_media_site_link_goes_straight_to_the_downloader():
    use_case, url, local, scrape = _use_case([], "https://www.youtube.com/watch?v=x")
    use_case._downloader.is_media_site.return_value = True

    use_case.execute()

    url.assert_called_once_with()
    local.assert_not_called()
    scrape.assert_not_called()
