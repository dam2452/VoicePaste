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
    def read_file_paths() -> List[str]:
        file_paths = []

        if sys.platform == 'win32':
            # pylint: disable=import-outside-toplevel
            try:
                import win32clipboard
                win32clipboard.OpenClipboard()
                try:
                    if win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_HDROP):
                        files = win32clipboard.GetClipboardData(win32clipboard.CF_HDROP)
                        if files:
                            file_paths = [f for f in files if Path(f).is_file()]
                finally:
                    win32clipboard.CloseClipboard()
            except Exception:  # pylint: disable=broad-exception-caught
                pass
            # pylint: enable=import-outside-toplevel
        elif sys.platform == 'darwin':
            # pylint: disable=import-outside-toplevel
            try:
                from AppKit import (
                    NSFilenamesPboardType,
                    NSPasteboard,
                )
                pasteboard = NSPasteboard.generalPasteboard()
                if NSFilenamesPboardType in pasteboard.types():
                    files = pasteboard.propertyListForType_(NSFilenamesPboardType)
                    if files:
                        file_paths = [f for f in files if Path(f).is_file()]
            except Exception:  # pylint: disable=broad-exception-caught
                pass

        if not file_paths:
            text = OsClipboard.read_text()
            if text:
                file_paths = [
                    cleaned for line in text.strip().split('\n')
                    if Path(cleaned := line.strip().strip('"').strip("'")).is_file()
                ]

        return file_paths
