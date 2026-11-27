import re
from typing import (
    List,
)

from src import log

_CHUNK_SIZE = 6000
_SENTENCE_GAP = re.compile(r"(?<=[.!?…])\s+")


class SpeechNormalizer:
    def __init__(self, summarizer, system_prompt: str, chunk_size: int = _CHUNK_SIZE) -> None:
        self._summarizer = summarizer
        self._system_prompt = system_prompt
        self._chunk_size = chunk_size

    def normalize(self, text: str) -> str:
        chunks = self._chunks(text, self._chunk_size)
        if len(chunks) > 1:
            log.info(f"Preparing in [cyan]{len(chunks)}[/cyan] chunks...")
        parts = []
        for index, chunk in enumerate(chunks, 1):
            if len(chunks) > 1:
                log.info(f"Chunk {index}/{len(chunks)}")
            parts.append(self._summarizer.summarize(chunk, self._system_prompt))
        return "\n\n".join(part.strip() for part in parts if part.strip())

    @classmethod
    def _chunks(cls, text: str, size: int) -> List[str]:
        pieces: List[str] = []
        for paragraph in text.split("\n\n"):
            pieces.extend(cls._split(paragraph, size) if len(paragraph) > size else [paragraph])
        return cls._join(pieces, size, "\n\n")

    @classmethod
    def _split(cls, paragraph: str, size: int) -> List[str]:
        sentences: List[str] = []
        for sentence in _SENTENCE_GAP.split(paragraph):
            sentences.extend(sentence[i:i + size] for i in range(0, len(sentence), size))
        return cls._join(sentences, size, " ")

    @staticmethod
    def _join(pieces: List[str], size: int, separator: str) -> List[str]:
        pieces = [piece for piece in pieces if piece.strip()]
        chunks: List[str] = []
        for piece in pieces:
            if chunks and len(chunks[-1]) + len(piece) + len(separator) <= size:
                chunks[-1] = f"{chunks[-1]}{separator}{piece}"
            else:
                chunks.append(piece)
        return chunks
