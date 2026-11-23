from pathlib import Path
import subprocess

import pytest

from src.infrastructure.system.local_file_processor import LocalFileProcessor


def test_local_file_processor_initialization():
    processor = LocalFileProcessor()
    assert processor._temp_dir is not None


def test_is_valid_path_invalid_types():
    processor = LocalFileProcessor()

    invalid_inputs = [
        None,
        123,
        [],
        {},
        "",
    ]

    for input_val in invalid_inputs:
        assert processor.is_valid_path(input_val) is False


def test_is_valid_path_nonexistent_files():
    processor = LocalFileProcessor()

    nonexistent_files = [
        "C:\\nonexistent\\file.mp3",
        "/nonexistent/file.wav",
        "not_a_real_file.mp4",
    ]

    for file_path in nonexistent_files:
        assert processor.is_valid_path(file_path) is False


def test_is_valid_path_unsupported_extensions():
    processor = LocalFileProcessor()

    unsupported = [
        "file.txt",
        "document.pdf",
        "image.jpg",
        "data.csv",
    ]

    for file_path in unsupported:
        assert processor.is_valid_path(file_path) is False


def test_supported_audio_formats():
    processor = LocalFileProcessor()

    expected_audio = {'.mp3', '.wav', '.m4a', '.flac', '.ogg', '.aac', '.wma'}
    assert processor._SUPPORTED_AUDIO == expected_audio


def test_supported_video_formats():
    processor = LocalFileProcessor()

    expected_video = {'.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.m4v'}
    assert processor._SUPPORTED_VIDEO == expected_video


def test_cleanup():
    processor = LocalFileProcessor()
    processor.cleanup()


@pytest.mark.parametrize(
    "size_mb, expected_timeout",
    [
        (1, 300),
        (149, 300),
        (150, 300),
        (151, 302),
        (975, 1950),
    ],
)
def test_ffmpeg_timeout_scales_with_file_size(tmp_path, monkeypatch, size_mb, expected_timeout):
    big_file = tmp_path / 'big.mp4'
    with open(big_file, 'wb') as handle:
        handle.truncate(size_mb * 1024 * 1024)
    seen = {}

    def fake_run(cmd, **kwargs):
        seen['timeout'] = kwargs['timeout']
        Path(cmd[-1]).write_bytes(b'partial')
        raise subprocess.TimeoutExpired(cmd, kwargs['timeout'])

    monkeypatch.setattr('src.infrastructure.system.local_file_processor.subprocess.run', fake_run)
    processor = LocalFileProcessor()
    monkeypatch.setattr(processor, '_temp_dir', tmp_path)

    assert processor.process(str(big_file)) is None

    assert seen['timeout'] == expected_timeout
    assert not (tmp_path / 'aitoys_local_audio.wav').exists()


@pytest.mark.skipif(True, reason="Requires actual audio/video file")
def test_process_file():
    processor = LocalFileProcessor()
    result = processor.process("C:\\path\\to\\test\\file.mp3")
    if result:
        assert len(result.data) > 0
        assert isinstance(result.source_name, str)
    processor.cleanup()
