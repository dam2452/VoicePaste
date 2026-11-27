from unittest.mock import Mock

from src.application.use_cases.prepare_speech_text import PrepareSpeechTextUseCase

MARKDOWN = "# Title\n\n- **point one** `code`\n- point two"
CLEAN = "Title.\npoint one code.\npoint two."


class FakeCache:
    def __init__(self):
        self.entries = {}

    def get(self, key):
        return self.entries.get(key)

    def put(self, key, text):
        self.entries[key] = text


def _use_case(text, normalizer=None, cache=None, paths=None):
    clipboard = Mock()
    clipboard.read_text.return_value = text
    clipboard.read_file_paths.return_value = list(paths or [])
    notifier = Mock()
    use_case = PrepareSpeechTextUseCase(
        clipboard=clipboard, normalizer=normalizer or Mock(), notifier=notifier, cache=cache or FakeCache(),
    )
    return use_case, clipboard, notifier


def test_markdown_is_rendered_then_normalized_and_written_back():
    normalizer = Mock()
    normalizer.normalize.return_value = "Tytuł.\nPunkt pierwszy.\nPunkt drugi."
    use_case, clipboard, notifier = _use_case(MARKDOWN, normalizer=normalizer)

    use_case.execute()

    normalizer.normalize.assert_called_once_with(CLEAN)
    clipboard.write_text.assert_called_once_with("Tytuł.\nPunkt pierwszy.\nPunkt drugi.")
    assert [c.args[0] for c in notifier.update_status.call_args_list] == ["processing", "idle"]


def test_result_is_cached_by_original_clipboard_text():
    cache = FakeCache()
    normalizer = Mock()
    normalizer.normalize.return_value = "prepared"
    use_case, _clipboard, _notifier = _use_case(MARKDOWN, normalizer=normalizer, cache=cache)
    use_case.execute()
    normalizer.reset_mock()
    use_case, clipboard, _notifier = _use_case(MARKDOWN, normalizer=normalizer, cache=cache)

    use_case.execute()

    normalizer.normalize.assert_not_called()
    clipboard.write_text.assert_called_once_with("prepared")


def test_llm_failure_keeps_markdown_cleaned_text():
    normalizer = Mock()
    normalizer.normalize.side_effect = RuntimeError("model not loaded")
    use_case, clipboard, notifier = _use_case(MARKDOWN, normalizer=normalizer)

    use_case.execute()

    clipboard.write_text.assert_called_once_with(CLEAN)
    assert notifier.update_status.call_args.args[0] == "idle"


def test_empty_llm_answer_keeps_markdown_cleaned_text():
    normalizer = Mock()
    normalizer.normalize.return_value = "  "
    use_case, clipboard, _notifier = _use_case(MARKDOWN, normalizer=normalizer)

    use_case.execute()

    clipboard.write_text.assert_called_once_with(CLEAN)


def test_empty_clipboard_does_nothing():
    use_case, clipboard, notifier = _use_case("  \n")

    use_case.execute()

    clipboard.write_text.assert_not_called()
    notifier.update_status.assert_not_called()


def test_text_with_nothing_to_speak_does_nothing():
    use_case, clipboard, notifier = _use_case("```\nx = 1\n```")

    use_case.execute()

    clipboard.write_text.assert_not_called()
    notifier.update_status.assert_not_called()
