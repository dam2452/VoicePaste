from typing import (
    List,
)

from src import log

_CHUNK_SIZE = 6000


class SpeechNormalizer:
    def __init__(self, summarizer, system_prompt: str, chunk_size: int = _CHUNK_SIZE) -> None:
        self._summarizer = summarizer
        self._system_prompt = system_prompt
        self._chunk_size = chunk_size

    def normalize(self, text: str) -> str:
        chunks = self._chunks(text, self._chunk_size)
        if len(chunks) > 1:
            log.info(f"Normalizing in [cyan]{len(chunks)}[/cyan] chunks...")
        parts = []
        for index, chunk in enumerate(chunks, 1):
            if len(chunks) > 1:
                log.info(f"Chunk {index}/{len(chunks)}")
            parts.append(self._summarizer.summarize(chunk, self._system_prompt))
        return "\n\n".join(part.strip() for part in parts if part.strip())

    @staticmethod
    def _chunks(text: str, size: int) -> List[str]:
        chunks: List[str] = []
        current = ""
        for paragraph in text.split("\n\n"):
            candidate = f"{current}\n\n{paragraph}" if current else paragraph
            if len(candidate) <= size or not current:
                current = candidate
                continue
            chunks.append(current)
            current = paragraph
        if current:
            chunks.append(current)
        return chunks
