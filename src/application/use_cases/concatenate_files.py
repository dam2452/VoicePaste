from pathlib import Path
import threading
from typing import (
    Callable,
    List,
    Optional,
)

from src import log
from src.core.interfaces import IClipboard


class ConcatenateFilesUseCase:
    def __init__(
        self,
        clipboard: IClipboard,
        concat_session: object,
        open_dialog: Optional[Callable[[Optional[str]], None]] = None,
    ) -> None:
        self.__clipboard = clipboard
        self.__concat_session = concat_session
        self.__open_dialog = open_dialog

    def execute(self) -> None:
        paths = [Path(p) for p in self.__clipboard.read_file_paths()]
        if not paths:
            paths = self._paths_from_text(self.__clipboard.read_text())

        folders = [p for p in paths if p.is_dir()]
        if folders:
            log.info(f"Folder detected - opening dialog: [dim]{folders[0]}[/dim]")
            if self.__open_dialog:
                threading.Thread(target=self.__open_dialog, args=(str(folders[0]),), daemon=True).start()
            return
        files = [p for p in paths if p.is_file()]
        if files:
            log.info(self.__concat_session.concat_paths(files))
        elif self.__clipboard.read_text().strip():
            log.warn("Clipboard has no file or folder path")
        else:
            log.warn("Clipboard is empty")

    @staticmethod
    def _paths_from_text(text: str) -> List[Path]:
        return [Path(line) for line in (l.strip().strip('"').strip("'") for l in text.splitlines()) if line]
