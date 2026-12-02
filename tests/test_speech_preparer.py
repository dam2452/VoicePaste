from unittest.mock import ANY
from unittest.mock import Mock

from src.application.services.speech_preparer import SpeechPreparer

MARKDOWN = "# Title\n\nBody **text** with [a link](https://x.y).\n\n```python\nprint(1)\n```"
CLEAN = "Title.\nBody text with a link."


def _preparer(normalizer=None, speech_cache=None):
    if speech_cache is not None and not isinstance(speech_cache.get.return_value, str):
        speech_cache.get.return_value = None
    return SpeechPreparer(normalizer, speech_cache)


def test_markdown_is_cleaned_without_a_normalizer():
    assert _preparer().prepare(MARKDOWN) == CLEAN


def test_text_with_nothing_to_speak_returns_none():
    assert _preparer().prepare("```\nx = 1\n```") is None


def test_normalizer_prepares_text_and_it_goes_to_the_cache():
    normalizer = Mock()
    normalizer.normalize.return_value = "prepared"
    speech_cache = Mock()
    speech_cache.get.return_value = None

    assert _preparer(normalizer, speech_cache).prepare(MARKDOWN, Mock()) == "prepared"

    normalizer.normalize.assert_called_once_with(CLEAN, ANY)
    speech_cache.put.assert_called_once_with(MARKDOWN, "prepared")


def test_prepared_text_is_read_from_the_cache():
    normalizer = Mock()
    speech_cache = Mock()
    speech_cache.get.return_value = "from cache"

    assert _preparer(normalizer, speech_cache).prepare(MARKDOWN) == "from cache"

    normalizer.normalize.assert_not_called()


def test_normalizer_failure_falls_back_to_the_cleaned_text():
    normalizer = Mock()
    normalizer.normalize.side_effect = RuntimeError("LLM down")

    assert _preparer(normalizer, Mock()).prepare(MARKDOWN) == CLEAN


def test_empty_normalizer_output_falls_back_to_the_cleaned_text():
    normalizer = Mock()
    normalizer.normalize.return_value = "  "

    assert _preparer(normalizer, Mock()).prepare(MARKDOWN) == CLEAN


def test_normalizing_reports_processing_status():
    normalizer = Mock()
    normalizer.normalize.return_value = "prepared"
    status = Mock()

    _preparer(normalizer, Mock()).prepare(MARKDOWN, status)

    status.assert_called_once_with("processing")


def test_status_is_untouched_when_there_is_nothing_to_prepare():
    status = Mock()

    _preparer().prepare("```\nx = 1\n```", status)

    status.assert_not_called()
