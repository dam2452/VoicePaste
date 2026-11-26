import struct

from src.infrastructure.system.os_clipboard import (
    OsClipboard,
    _drop_files_bytes,
)


def test_drop_files_bytes_lays_out_wide_file_list():
    data = _drop_files_bytes(["C:\\a.wav", "D:\\b c.wav"])

    offset, x, y, f_nc, f_wide = struct.unpack_from("IiiII", data)
    assert (offset, x, y, f_nc, f_wide) == (20, 0, 0, 0, 1)
    assert data[offset:].decode("utf-16-le") == "C:\\a.wav\0D:\\b c.wav\0\0"


def test_write_and_read_text():
    OsClipboard.write_text("Test transcription")

    assert OsClipboard.read_text() == "Test transcription"


def test_file_paths_from_text_path(tmp_path):
    temp_file = tmp_path / "file.txt"
    temp_file.write_text("test")

    OsClipboard.write_text(str(temp_file))

    assert OsClipboard.read_file_paths() == [str(temp_file)]


def test_file_paths_from_invalid_text():
    OsClipboard.write_text("not_a_real_file_path.xyz")

    assert OsClipboard.read_file_paths() == []


def test_write_and_read_file_paths(tmp_path):
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    first.write_bytes(b"RIFF")
    second.write_bytes(b"RIFF")

    assert OsClipboard.write_file_paths([str(first), str(second)]) is True

    assert sorted(OsClipboard.read_file_paths()) == [str(first), str(second)]


def test_write_file_paths_with_empty_list_declines():
    assert OsClipboard.write_file_paths([]) is False
