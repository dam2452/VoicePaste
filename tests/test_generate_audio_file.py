from pathlib import Path
import tempfile
from unittest.mock import ANY
from unittest.mock import Mock

import pytest

from src.application.services.speech_preparer import SpeechPreparer
from src.application.use_cases.generate_audio_file import (
    GenerateAudioFileUseCase,
    _slug,
)
from src.application.use_cases.process_tts import ProcessTTSUseCase

TEXT = "To jest test! lokalnej syntezy\nmowy."
WAV = (b"RIFF-wav", ".wav")


class FakeCache:
    def __init__(self, root):
        self.root = root
        self.files = {}
        self.gets = 0
        self.puts = 0

    def get(self, key):
        self.gets += 1
        return self.files.get(key)

    def put(self, key, audio_bytes, ext):
        self.puts += 1
        path = self.root / f"cached{ext}"
        path.write_bytes(audio_bytes)
        self.files[key] = path
        return path


def _use_case(tmp_path, text=TEXT, cache=None, write_ok=True, encoder=None, preparer=None):
    clipboard = Mock()
    clipboard.read_text.return_value = text
    clipboard.read_file_paths.return_value = []
    clipboard.write_file_paths.return_value = write_ok
    tts = Mock()
    tts.generate.return_value = WAV
    notifier = Mock()
    output_dir = tmp_path / "out"
    use_case = GenerateAudioFileUseCase(
        clipboard, tts, notifier, audio_cache=cache, output_dir=output_dir, encoder=encoder,
        preparer=preparer,
    )
    return use_case, clipboard, tts, notifier, output_dir


def _only_file(output_dir):
    files = list(output_dir.iterdir())
    assert len(files) == 1
    return files[0]


def test_writes_audio_file_named_after_text_and_puts_it_in_clipboard(tmp_path):
    use_case, clipboard, tts, notifier, output_dir = _use_case(tmp_path)

    use_case.execute()

    path = _only_file(output_dir)
    assert path.read_bytes() == b"RIFF-wav"
    assert path.name.startswith("test-lokalnej-syntezy-mowy_")
    assert path.suffix == ".wav"
    clipboard.write_file_paths.assert_called_once_with([str(path)])
    tts.generate.assert_called_once_with(TEXT)
    assert [c.args[0] for c in notifier.update_status.call_args_list] == ["processing", "idle"]


def test_keeps_backend_extension(tmp_path):
    use_case, _, tts, _, output_dir = _use_case(tmp_path)
    tts.generate.return_value = (b"ID3-mp3", ".mp3")

    use_case.execute()

    assert _only_file(output_dir).suffix == ".mp3"


def test_empty_clipboard_does_nothing(tmp_path):
    use_case, clipboard, tts, notifier, output_dir = _use_case(tmp_path, text="   \n")

    use_case.execute()

    tts.generate.assert_not_called()
    clipboard.write_file_paths.assert_not_called()
    notifier.update_status.assert_not_called()
    assert not output_dir.exists()


def test_generated_audio_is_cached_and_reused(tmp_path):
    cache = FakeCache(tmp_path)
    use_case, _, tts, _, output_dir = _use_case(tmp_path, cache=cache)
    use_case.execute()
    use_case, _, tts_again, _, _ = _use_case(tmp_path, cache=cache)

    use_case.execute()

    assert cache.puts == 1
    assert list(cache.files) == [TEXT]
    tts.generate.assert_called_once()
    tts_again.generate.assert_not_called()
    assert _only_file(output_dir).read_bytes() == b"RIFF-wav"


def test_clipboard_failure_reports_saved_file_and_resets_status(tmp_path):
    use_case, _, _, notifier, output_dir = _use_case(tmp_path, write_ok=False)

    use_case.execute()

    path = _only_file(output_dir)
    assert path.exists()
    assert notifier.update_status.call_args.args[0] == "idle"


def test_backend_error_leaves_clipboard_alone_and_resets_status(tmp_path):
    use_case, clipboard, tts, notifier, output_dir = _use_case(tmp_path)
    tts.generate.side_effect = RuntimeError("model not installed")

    use_case.execute()

    clipboard.write_file_paths.assert_not_called()
    assert not output_dir.exists()
    assert notifier.update_status.call_args.args[0] == "idle"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Hello, world!", "Hello-world"),
        ("Zażółć gęślą jaźń", "Zażółć-gęślą-jaźń"),
        ("  ...  ", "audio"),
        ("", "audio"),
        ("C:\\Users\\me\\file.txt", "C-Users-me-file-txt"),
        ("a" * 100, "a" * 48),
        ("word " * 30, "-".join(["word"] * 6)),
        ("To jest raport o przeglądzie protokołu sieci.", "raport-przeglądzie-protokołu-sieci"),
        ("The quick brown fox jumps over the lazy dog.", "quick-brown-fox-jumps-lazy-dog"),
    ],
)
def test_slug(text, expected):
    assert _slug(text) == expected


def test_slug_falls_back_to_raw_words_when_all_are_stopwords():
    assert _slug("i się w ze na") == "i-się-w-ze-na"


def test_long_slug_never_ends_with_dash():
    slug = _slug("ab " * 60)

    assert len(slug) <= 48
    assert not slug.endswith("-")


def test_default_output_dir_is_in_temp_dir():
    use_case = GenerateAudioFileUseCase(Mock(), Mock(), Mock())

    assert use_case._output_dir.name == "aitoys_audio"
    assert use_case._output_dir.parent == Path(tempfile.gettempdir())


MARKDOWN = "# Title\n\nSome **bold** text with `code`.\n\n```python\nprint(1)\n```"


def test_markdown_is_cleaned_before_speaking(tmp_path):
    use_case, _, tts, _, output_dir = _use_case(tmp_path, text=MARKDOWN)

    use_case.execute()

    tts.generate.assert_called_once_with("Title.\nSome bold text with code.")
    assert _only_file(output_dir).name.startswith("Title-Some-bold-text-code_")


def test_normalizer_prepared_text_is_used_for_the_audio_file(tmp_path):
    normalizer = Mock()
    normalizer.normalize.return_value = "Prepared sentence."
    speech_cache = Mock()
    speech_cache.get.return_value = None
    preparer = SpeechPreparer(normalizer, speech_cache)
    use_case, _, tts, _, output_dir = _use_case(tmp_path, text=MARKDOWN, preparer=preparer)

    use_case.execute()

    normalizer.normalize.assert_called_once_with("Title.\nSome bold text with code.", ANY)
    tts.generate.assert_called_once_with("Prepared sentence.")
    speech_cache.put.assert_called_once_with(MARKDOWN, "Prepared sentence.")
    assert _only_file(output_dir).name.startswith("Prepared-sentence_")


def test_markdown_file_in_clipboard_is_read(tmp_path):
    (tmp_path / "notes.md").write_text("- one\n- two", encoding="utf-8")
    use_case, clipboard, tts, _, _ = _use_case(tmp_path, text="the path alone")
    clipboard.read_file_paths.return_value = [str(tmp_path / "notes.md")]

    use_case.execute()

    tts.generate.assert_called_once_with("one. two.")


def test_text_with_nothing_to_speak_is_skipped(tmp_path):
    use_case, clipboard, tts, notifier, output_dir = _use_case(tmp_path, text="```\nx = 1\n```")

    use_case.execute()

    tts.generate.assert_not_called()
    clipboard.write_file_paths.assert_not_called()
    notifier.update_status.assert_not_called()
    assert not output_dir.exists()


class FakeEncoder:
    def encode(self, audio, _extension):
        return b"ENC:" + audio, ".m4a"


def test_encoder_converts_wav_before_saving_but_cache_keeps_the_original(tmp_path):
    cache = FakeCache(tmp_path)
    use_case, _, _, _, output_dir = _use_case(tmp_path, cache=cache, encoder=FakeEncoder())

    use_case.execute()

    path = _only_file(output_dir)
    assert (path.suffix, path.read_bytes()) == (".m4a", b"ENC:RIFF-wav")
    assert (cache.files[TEXT].suffix, cache.files[TEXT].read_bytes()) == (".wav", b"RIFF-wav")


def test_cached_wav_from_playback_is_converted_for_the_file(tmp_path):
    cache = FakeCache(tmp_path)
    cache.put(TEXT, b"RIFF-wav", ".wav")
    use_case, _, tts, _, output_dir = _use_case(tmp_path, cache=cache, encoder=FakeEncoder())

    use_case.execute()

    tts.generate.assert_not_called()
    assert _only_file(output_dir).read_bytes() == b"ENC:RIFF-wav"


def test_audio_cache_is_keyed_on_the_original_text(tmp_path):
    normalizer = Mock()
    normalizer.normalize.return_value = "Prepared sentence."
    speech_cache = Mock()
    speech_cache.get.return_value = None
    preparer = SpeechPreparer(normalizer, speech_cache)
    cache = FakeCache(tmp_path)
    use_case, _, tts, _, _ = _use_case(tmp_path, text=MARKDOWN, cache=cache, preparer=preparer)

    use_case.execute()

    assert list(cache.files) == [MARKDOWN]
    tts.generate.assert_called_once_with("Prepared sentence.")


def test_cached_audio_from_the_audio_file_action_plays_back_unchanged(tmp_path):
    cache = FakeCache(tmp_path)
    use_case, _, _, _, _ = _use_case(tmp_path, cache=cache, encoder=FakeEncoder())
    use_case.execute()
    clipboard = Mock()
    clipboard.read_text.return_value = TEXT
    clipboard.read_file_paths.return_value = []
    tts, notifier = Mock(), Mock()
    tts.is_speaking = False
    tts.generate.return_value = WAV
    playback = ProcessTTSUseCase(clipboard=clipboard, tts=tts, notifier=notifier, summarizer=Mock(), audio_cache=cache)

    playback.toggle()

    tts.generate.assert_not_called()
    tts.play_file.assert_called_once_with(str(cache.files[TEXT]))
    assert cache.files[TEXT].read_bytes() == b"RIFF-wav"


def test_encoder_failure_leaves_clipboard_alone(tmp_path):
    class Broken:
        def encode(self, _audio, _extension):
            raise RuntimeError("ffmpeg not found - install FFmpeg")

    use_case, clipboard, _, notifier, output_dir = _use_case(tmp_path, encoder=Broken())

    use_case.execute()

    clipboard.write_file_paths.assert_not_called()
    assert not output_dir.exists()
    assert notifier.update_status.call_args.args[0] == "idle"
