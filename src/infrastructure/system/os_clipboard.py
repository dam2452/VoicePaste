from pathlib import Path
import struct
import sys
import time
from typing import List

import pyperclip


def _drop_files_bytes(file_paths: List[str]) -> bytes:
    payload = ''.join(f'{path}\0' for path in file_paths) + '\0'
    return struct.pack('IiiII', 20, 0, 0, 0, 1) + payload.encode('utf-16-le')


class OsClipboard:
    @staticmethod
    def read_text() -> str:
        try:
            return pyperclip.paste()
        except Exception:  # pylint: disable=broad-exception-caught
            return ""

    @staticmethod
    def write_text(text: str) -> None:
        try:
            pyperclip.copy(text)
        except Exception:  # pylint: disable=broad-exception-caught
            pass

    @staticmethod
    def write_file_paths(file_paths: List[str]) -> bool:
        if not file_paths:
            return False
        if sys.platform != 'win32':
            OsClipboard.write_text('\n'.join(file_paths))
            return True
        # pylint: disable=import-outside-toplevel
        try:
            import win32clipboard
            for _ in range(5):
                try:
                    win32clipboard.OpenClipboard()
                except Exception:  # pylint: disable=broad-exception-caught
                    time.sleep(0.05)
                    continue
                try:
                    win32clipboard.EmptyClipboard()
                    win32clipboard.SetClipboardData(win32clipboard.CF_HDROP, _drop_files_bytes(file_paths))
                    return True
                finally:
                    win32clipboard.CloseClipboard()
        except Exception:  # pylint: disable=broad-exception-caught
            return False
        # pylint: enable=import-outside-toplevel
        return False

    @staticmethod
    def __read_windows_file_paths() -> List[str]:
        # pylint: disable=import-outside-toplevel
        try:
            import win32clipboard
            win32clipboard.OpenClipboard()
            try:
                if not win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_HDROP):
                    return []
                files = win32clipboard.GetClipboardData(win32clipboard.CF_HDROP)
                return [f for f in files or [] if Path(f).is_file()]
            finally:
                win32clipboard.CloseClipboard()
        except Exception:  # pylint: disable=broad-exception-caught
            return []
        # pylint: enable=import-outside-toplevel

    @staticmethod
    def __read_macos_file_paths() -> List[str]:
        # pylint: disable=import-outside-toplevel
        try:
            from AppKit import (
                NSFilenamesPboardType,
                NSPasteboard,
            )
            pasteboard = NSPasteboard.generalPasteboard()
            if NSFilenamesPboardType not in pasteboard.types():
                return []
            files = pasteboard.propertyListForType_(NSFilenamesPboardType)
            return [f for f in files or [] if Path(f).is_file()]
        except Exception:  # pylint: disable=broad-exception-caught
            return []
        # pylint: enable=import-outside-toplevel

    @staticmethod
    def __paths_from_text() -> List[str]:
        text = OsClipboard.read_text()
        if not text:
            return []
        return [
            cleaned for line in text.strip().split('\n')
            if Path(cleaned := line.strip().strip('"').strip("'")).is_file()
        ]

    @staticmethod
    def read_file_paths() -> List[str]:
        if sys.platform == 'win32':
            file_paths = OsClipboard.__read_windows_file_paths()
        elif sys.platform == 'darwin':
            file_paths = OsClipboard.__read_macos_file_paths()
        else:
            file_paths = []
        return file_paths or OsClipboard.__paths_from_text()
