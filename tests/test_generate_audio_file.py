from pathlib import Path
import tempfile
from unittest.mock import Mock

import pytest

from src.application.use_cases.generate_audio_file import (
    GenerateAudioFileUseCase,
    _slug,
)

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


def _use_case(tmp_path, text=TEXT, cache=None, write_ok=True):
    clipboard = Mock()
    clipboard.read_text.return_value = text
    clipboard.write_file_paths.return_value = write_ok
    tts = Mock()
    tts.generate.return_value = WAV
    notifier = Mock()
    output_dir = tmp_path / "out"
    use_case = GenerateAudioFileUseCase(clipboard, tts, notifier, audio_cache=cache, output_dir=output_dir)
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
    assert path.name.startswith("To-jest-test-lokalnej-syntezy-mowy_")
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
        ("word " * 30, "-".join(["word"] * 9) + "-wor"),
    ],
)
def test_slug(text, expected):
    assert _slug(text) == expected


def test_long_slug_never_ends_with_dash():
    slug = _slug("ab " * 60)

    assert len(slug) <= 48
    assert not slug.endswith("-")


def test_default_output_dir_is_in_temp_dir():
    use_case = GenerateAudioFileUseCase(Mock(), Mock(), Mock())

    assert use_case._output_dir.name == "aitoys_audio"
    assert use_case._output_dir.parent == Path(tempfile.gettempdir())
