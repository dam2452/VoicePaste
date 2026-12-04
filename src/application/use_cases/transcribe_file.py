from pathlib import Path
import time
from typing import List

from src import log
from src.core.dtos import CacheEntry
from src.core.interfaces import (
    IAppNotifier,
    ICacheManager,
    IClipboard,
    ILocalFileProcessor,
    ITranscriber,
)


class TranscribeFileUseCase:
    def __init__(
        self,
        clipboard: IClipboard,
        processor: ILocalFileProcessor,
        transcriber: ITranscriber,
        cache: ICacheManager,
        notifier: IAppNotifier,
    ) -> None:
        self.__clipboard = clipboard
        self.__processor = processor
        self.__transcriber = transcriber
        self.__cache = cache
        self.__notifier = notifier

    def execute(self) -> None:
        # pylint: disable=too-many-try-statements
        try:
            file_paths = self.__clipboard.read_file_paths()
            if not file_paths:
                log.warn("Clipboard does not contain a file path")
                return

            valid = [fp for fp in file_paths if self.__processor.is_valid_path(fp)]
            if not valid:
                log.warn("No supported audio/video files in clipboard")
                return

            total = len(valid)
            log.info(f"Found [cyan]{total}[/cyan] file(s) to process")
            self.__notifier.update_status("processing")

            results = self.__process_all(valid)

            if results:
                final_text = results[0] if len(results) == 1 else self.__merge(results)
                self.__clipboard.write_text(final_text)
                log.clip(f"{len(results)} transcription(s) copied to clipboard")
            else:
                log.warn("No transcriptions to copy")

            self.__notifier.update_status("idle")

        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"File transcription error: {e}")
            self.__notifier.update_status("idle")

    def __process_all(self, file_paths: List[str]) -> List[str]:
        results = []
        total = len(file_paths)
        for idx, file_path in enumerate(file_paths, 1):
            cached = self.__cache.get(file_path)
            if cached:
                log.info(f"[{idx}/{total}] Cache hit: [dim]{Path(file_path).name}[/dim]")
                results.append(cached.text)
                continue

            log.info(f"[{idx}/{total}] Processing: [dim]{Path(file_path).name}[/dim]")
            audio = self.__processor.process(file_path)
            if not audio:
                log.error(f"Failed to process: {Path(file_path).name}")
                continue

            log.info(f"Transcribing: [italic]{audio.source_name}[/italic]")
            text = self.__transcriber.transcribe(audio)
            if text:
                log.xscr(text)
                self.__cache.put(
                    file_path, CacheEntry(
                        text=text, timestamp=time.time(),
                        source_type='file', title=audio.source_name,
                    ),
                )
                results.append(text)
            else:
                log.warn(f"No transcription result for: {audio.source_name}")

        return results

    @staticmethod
    def __merge(transcriptions: List[str]) -> str:
        return "\n\n".join(transcriptions)
