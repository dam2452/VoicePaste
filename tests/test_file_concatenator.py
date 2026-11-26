from pathlib import Path
import tempfile

from src.infrastructure.ui.file_concatenator import (
    ConcatenatorSession,
    concatenate_files,
    concatenate_specific_files,
    is_excluded,
    read_file_safe,
)


def test_concatenate_single_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test.py"
        test_file.write_text("print('hello')\n", encoding='utf-8')

        result = concatenate_files(tmpdir, ['.py'], include_summary=False)

        assert "# FILE: test.py" in result
        assert "print('hello')" in result


def test_concatenate_multiple_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        (Path(tmpdir) / "a.py").write_text("# file a\n", encoding='utf-8')
        (Path(tmpdir) / "b.py").write_text("# file b\n", encoding='utf-8')

        result = concatenate_files(tmpdir, ['.py'], include_summary=False)

        assert "# FILE: a.py" in result
        assert "# FILE: b.py" in result
        assert result.index("a.py") < result.index("b.py")


def test_concatenate_nested_directories():
    with tempfile.TemporaryDirectory() as tmpdir:
        subdir = Path(tmpdir) / "sub" / "nested"
        subdir.mkdir(parents=True)
        (subdir / "deep.py").write_text("# deep\n", encoding='utf-8')

        result = concatenate_files(tmpdir, ['.py'], include_summary=False)

        assert "sub/nested/deep.py" in result.replace('\\', '/') or "sub\\nested\\deep.py" in result


def test_concatenate_excludes_directories():
    with tempfile.TemporaryDirectory() as tmpdir:
        (Path(tmpdir) / "main.py").write_text("# main\n", encoding='utf-8')
        excluded = Path(tmpdir) / "__pycache__"
        excluded.mkdir()
        (excluded / "cached.py").write_text("# cached\n", encoding='utf-8')

        result = concatenate_files(tmpdir, ['.py'], include_summary=False)

        assert "main.py" in result
        assert "cached.py" not in result


def test_concatenate_multiple_extensions():
    with tempfile.TemporaryDirectory() as tmpdir:
        (Path(tmpdir) / "script.py").write_text("# py\n", encoding='utf-8')
        (Path(tmpdir) / "app.js").write_text("// js\n", encoding='utf-8')
        (Path(tmpdir) / "data.txt").write_text("text\n", encoding='utf-8')

        result = concatenate_files(tmpdir, ['.py', '.js'], include_summary=False)

        assert "script.py" in result
        assert "app.js" in result
        assert "data.txt" not in result


def test_concatenate_with_summary():
    with tempfile.TemporaryDirectory() as tmpdir:
        (Path(tmpdir) / "test.py").write_text("pass\n", encoding='utf-8')

        result = concatenate_files(tmpdir, ['.py'], include_summary=True)

        assert "SUMMARY:" in result
        assert "1 files concatenated" in result


def test_concatenate_skips_large_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        small = Path(tmpdir) / "small.py"
        small.write_text("# small\n", encoding='utf-8')
        large = Path(tmpdir) / "large.py"
        large.write_text("x" * 2000, encoding='utf-8')

        result = concatenate_files(tmpdir, ['.py'], max_file_size_kb=1, include_summary=True)

        assert "small.py" in result
        assert "large.py" not in result or "too large" in result


def test_is_excluded():
    assert is_excluded(Path("__pycache__/test.py"), {"__pycache__"})
    assert is_excluded(Path("src/__pycache__/test.py"), {"__pycache__"})
    assert not is_excluded(Path("src/main.py"), {"__pycache__"})


def test_read_file_safe_utf8():
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test.txt"
        test_file.write_text("hello", encoding='utf-8')
        assert read_file_safe(test_file) == "hello"


def test_read_file_safe_latin1():
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test.txt"
        test_file.write_bytes(b'\xe9\xe8\xe0')
        content = read_file_safe(test_file)
        assert content is not None


def test_concatenate_extension_without_dot():
    with tempfile.TemporaryDirectory() as tmpdir:
        (Path(tmpdir) / "test.py").write_text("pass\n", encoding='utf-8')

        result = concatenate_files(tmpdir, ['py'], include_summary=False)

        assert "test.py" in result


def test_specific_files_keep_clipboard_order(tmp_path):
    for name in ("a.py", "b.py", "c.py"):
        (tmp_path / name).write_text(f"# {name}\n", encoding='utf-8')

    result = concatenate_specific_files([tmp_path / "c.py", tmp_path / "a.py"], include_summary=False)

    assert result.index("c.py") < result.index("a.py")
    assert "b.py" not in result


def test_specific_files_across_drives_use_file_names(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text("# a", encoding='utf-8')
    monkeypatch.setattr("src.infrastructure.ui.file_concatenator.os.path.commonpath", lambda _paths: (_ for _ in ()).throw(ValueError("drives differ")))

    result = concatenate_specific_files([Path("C:/x/a.py"), tmp_path / "a.py"], include_summary=False)

    assert "# FILE: a.py" in result


def test_session_concatenates_immediately_and_reports(tmp_path):
    for name in ("a.py", "b.py"):
        (tmp_path / name).write_text(f"# {name}\n", encoding='utf-8')
    (tmp_path / "big.py").write_text("x" * 600_000, encoding='utf-8')
    results = []
    statuses = []
    session = ConcatenatorSession(on_complete=results.append, on_status=statuses.append)

    message = session.concat_paths([tmp_path / "a.py", tmp_path / "b.py", tmp_path / "big.py"])

    assert len(results) == 1
    assert "a.py" in results[0] and "b.py" in results[0]
    assert message == "Done: 2 of 3 files (1 skipped) / " + str(len(results[0])) + " chars copied to clipboard"
    assert statuses[0] == "Concatenating 3 files..."
    assert statuses[-1] == message


def test_session_reports_files_it_could_not_read():
    statuses = []
    session = ConcatenatorSession(on_status=statuses.append)

    message = session.concat_paths([Path("Z:/missing/file.py")])

    assert message == "None of the files could be read as text"
    assert statuses[-1] == message
