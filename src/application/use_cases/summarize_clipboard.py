from src import log
from src.core.interfaces import (
    IAppNotifier,
    IClipboard,
    ISummarizer,
)


class SummarizeClipboardUseCase:
    def __init__(
        self,
        clipboard: IClipboard,
        summarizer: ISummarizer,
        notifier: IAppNotifier,
    ) -> None:
        self.__clipboard = clipboard
        self.__summarizer = summarizer
        self.__notifier = notifier

    def execute(self) -> None:
        try:
            text = self.__clipboard.read_text()
            if not text:
                log.warn("Clipboard is empty")
                return
            log.info(f"Summarizing {len(text)} chars...")
            self.__notifier.update_status("processing")
            self.__run_summary(text)
            self.__notifier.update_status("idle")
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Summarization error: {e}")
            self.__notifier.update_status("idle")

    def __run_summary(self, text: str) -> None:
        summary = self.__summarizer.summarize(text)
        if summary:
            self.__clipboard.write_text(summary)
            log.xscr(summary)
            log.clip(f"Summary copied to clipboard ({len(summary)} chars)")
        else:
            log.warn("No summary returned")
