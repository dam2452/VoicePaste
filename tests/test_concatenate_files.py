from pathlib import Path
import time
from unittest.mock import Mock

from src.application.use_cases.concatenate_files import ConcatenateFilesUseCase


def _use_case(clipboard_text="", file_paths=()):
    clipboard = Mock()
    clipboard.read_text.return_value = clipboard_text
    clipboard.read_file_paths.return_value = list(file_paths)
    session = Mock()
    session.concat_paths.return_value = "Done"
    opened = []
    use_case = ConcatenateFilesUseCase(
        clipboard=clipboard,
        concat_session=session,
        open_dialog=opened.append,
    )
    return use_case, session, opened


def test_files_copied_in_explorer_are_concatenated(tmp_path):
    files = [tmp_path / "a.py", tmp_path / "b.py"]
    for f in files:
        f.write_text("x")
    use_case, session, opened = _use_case(file_paths=[str(f) for f in files])

    use_case.execute()
    time.sleep(0.2)

    assert not opened
    session.concat_paths.assert_called_once_with(files)


def test_single_file_concatenates_only_that_file(tmp_path):
    file_path = tmp_path / "a.py"
    file_path.write_text("pass\n")
    use_case, session, opened = _use_case(f'  "{file_path}"  ')

    use_case.execute()

    assert not opened
    session.concat_paths.assert_called_once_with([file_path])


def test_paths_pasted_as_text_keep_order_and_drop_junk(tmp_path):
    first, second = tmp_path / "z.py", tmp_path / "a.py"
    first.write_text("z")
    second.write_text("a")
    text = f'"{first}"' + chr(10) * 2 + f"'{second}'"
    use_case, session, _ = _use_case(text)

    use_case.execute()

    session.concat_paths.assert_called_once_with([first, second])


def test_folder_in_clipboard_opens_dialog_without_touching_session(tmp_path):
    use_case, session, opened = _use_case(f'"{tmp_path}"')

    use_case.execute()
    time.sleep(0.2)

    assert opened == [str(tmp_path)]
    session.concat_paths.assert_not_called()


def test_plain_text_warns():
    use_case, session, opened = _use_case("hello")

    use_case.execute()
    time.sleep(0.2)

    assert not opened
    session.concat_paths.assert_not_called()


def test_empty_clipboard_does_nothing():
    use_case, session, opened = _use_case("   ")

    use_case.execute()
    time.sleep(0.2)

    assert not opened
    session.concat_paths.assert_not_called()


def test_paths_from_text_ignores_non_path_lines():
    assert list(ConcatenateFilesUseCase._paths_from_text("a.py" + chr(10) * 2 + "  b.py  ")) == [Path("a.py"), Path("b.py")]
