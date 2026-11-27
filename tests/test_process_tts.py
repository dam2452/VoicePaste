from unittest.mock import Mock

from src.application.use_cases.process_tts import ProcessTTSUseCase

MARKDOWN = "# Title\n\nBody **text** with [a link](https://x.y).\n\n```python\nprint(1)\n```"
CLEAN = "Title.\nBody text with a link."


def _use_case(text, paths=None, summarizer=None, prompt="", pre_summarize=False, cache=None):
    clipboard = Mock()
    clipboard.read_text.return_value = text
    clipboard.read_file_paths.return_value = list(paths or [])
    tts = Mock()
    tts.is_speaking = False
    notifier = Mock()
    use_case = ProcessTTSUseCase(
        clipboard=clipboard, tts=tts, notifier=notifier, summarizer=summarizer or Mock(),
        tts_system_prompt=prompt, pre_summarize=pre_summarize, audio_cache=cache,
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
