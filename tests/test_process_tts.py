from unittest.mock import ANY
from unittest.mock import Mock

from src.application.services.speech_preparer import SpeechPreparer
from src.application.use_cases.process_tts import ProcessTTSUseCase

MARKDOWN = "# Title\n\nBody **text** with [a link](https://x.y).\n\n```python\nprint(1)\n```"
CLEAN = "Title.\nBody text with a link."


def _use_case(text, paths=None, summarizer=None, prompt="", pre_summarize=False, cache=None, preparer=None):
    clipboard = Mock()
    clipboard.read_text.return_value = text
    clipboard.read_file_paths.return_value = list(paths or [])
    tts = Mock()
    tts.is_speaking = False
    notifier = Mock()
    use_case = ProcessTTSUseCase(
        clipboard=clipboard, tts=tts, notifier=notifier, summarizer=summarizer or Mock(),
        tts_system_prompt=prompt, pre_summarize=pre_summarize, audio_cache=cache,
        preparer=preparer,
    )
    return use_case, tts, notifier


def test_plain_text_is_spoken_as_is():
    use_case, tts, notifier = _use_case("First line.\nSecond line.\n")

    use_case.toggle()

    tts.speak.assert_called_once_with("First line.\nSecond line.")
    assert [call.args[0] for call in notifier.update_status.call_args_list] == ["speaking", "idle"]


def test_markdown_is_cleaned_before_speaking():
    use_case, tts, _notifier = _use_case(MARKDOWN)

    use_case.toggle()

    tts.speak.assert_called_once_with(CLEAN)


def test_markdown_file_in_clipboard_is_read(tmp_path):
    (tmp_path / "doc.md").write_text(MARKDOWN, encoding="utf-8")
    use_case, tts, _notifier = _use_case("C:/tmp/doc.md", paths=[str(tmp_path / "doc.md")])

    use_case.toggle()

    tts.speak.assert_called_once_with(CLEAN)


def test_text_with_nothing_to_speak_never_starts():
    use_case, tts, notifier = _use_case("```\nx = 1\n```")

    use_case.toggle()

    tts.speak.assert_not_called()
    notifier.update_status.assert_not_called()


def test_empty_clipboard_does_nothing():
    use_case, tts, notifier = _use_case("  \n ")

    use_case.toggle()

    tts.speak.assert_not_called()
    notifier.update_status.assert_not_called()


def test_pre_summary_receives_clean_text_and_its_result_is_spoken():
    summarizer = Mock()
    summarizer.summarize.return_value = "Short summary."
    use_case, tts, _notifier = _use_case(MARKDOWN, summarizer=summarizer, prompt="shorten", pre_summarize=True)

    use_case.toggle()

    summarizer.summarize.assert_called_once_with(CLEAN, "shorten")
    tts.speak.assert_called_once_with("Short summary.")


def test_empty_summary_cancels_reading():
    summarizer = Mock()
    summarizer.summarize.return_value = ""
    use_case, tts, notifier = _use_case("Text.", summarizer=summarizer, prompt="shorten", pre_summarize=True)

    use_case.toggle()

    tts.speak.assert_not_called()
    assert notifier.update_status.call_args.args[0] == "idle"


def test_with_cache_the_original_clipboard_text_is_the_cache_key(tmp_path):
    class FakeCache:
        def __init__(self):
            self.keys = []
            self.saved = tmp_path / "cached.wav"

        def get(self, key):
            self.keys.append(("get", key))

        def put(self, key, _audio, _extension):
            self.keys.append(("put", key))
            self.saved.write_bytes(_audio)
            return self.saved

    cache = FakeCache()
    use_case, tts, _notifier = _use_case(MARKDOWN, cache=cache)
    tts.generate.return_value = (b"wav", ".wav")

    use_case.toggle()

    tts.generate.assert_called_once_with(CLEAN)
    tts.play_file.assert_called_once_with(str(cache.saved))
    assert cache.keys == [("get", MARKDOWN), ("put", MARKDOWN)]


def test_tts_prepares_text_without_touching_the_clipboard():
    normalizer = Mock()
    normalizer.normalize.side_effect = lambda text, _on_status=None: f"prepared: {text}"
    speech_cache = Mock()
    speech_cache.get.return_value = None
    clipboard = Mock()
    clipboard.read_text.return_value = MARKDOWN
    clipboard.read_file_paths.return_value = []
    clipboard.write_text = Mock()
    tts = Mock()
    tts.is_speaking = False
    use_case = ProcessTTSUseCase(
        clipboard=clipboard, tts=tts, notifier=Mock(), summarizer=Mock(),
        audio_cache=None, preparer=SpeechPreparer(normalizer, speech_cache),
    )

    use_case.toggle()

    normalizer.normalize.assert_called_once_with(CLEAN, ANY)
    tts.speak.assert_called_once_with(f"prepared: {CLEAN}")
    clipboard.write_text.assert_not_called()
    speech_cache.put.assert_called_once_with(MARKDOWN, f"prepared: {CLEAN}")


def test_prepared_text_is_read_from_the_cache_and_failures_fall_back():
    normalizer = Mock()
    normalizer.normalize.return_value = "ok"
    speech_cache = Mock()
    speech_cache.get.return_value = "from cache"
    clipboard = Mock()
    clipboard.read_text.return_value = MARKDOWN
    clipboard.read_file_paths.return_value = []
    tts = Mock()
    tts.is_speaking = False
    preparer = SpeechPreparer(normalizer, speech_cache)
    use_case = ProcessTTSUseCase(
        clipboard=clipboard, tts=tts, notifier=Mock(), summarizer=Mock(),
        audio_cache=None, preparer=preparer,
    )

    use_case.toggle()

    normalizer.normalize.assert_not_called()
    tts.speak.assert_called_once_with("from cache")

    speech_cache.get.return_value = None
    normalizer.normalize.side_effect = RuntimeError("LLM down")
    use_case.toggle()

    tts.speak.assert_called_with(CLEAN)
