import re
from typing import (
    Callable,
    List,
    Optional,
    Tuple,
)

from src import log
from src.infrastructure.system.number_words import (
    number_typos,
    numbers_to_words,
)

_CHUNK_SIZE = 6000
_ATTEMPTS = 3
_SENTENCE_GAP = re.compile(r"(?<=[.!?…])\s+")
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
_POLISH_LETTERS = set("ąćęłńóśźż")
_ENGLISH_WORDS = frozenset(
    "the and of to in is for with on that this are was it as at by from be have has not you your we our".split()
)
_POLISH_WORDS = frozenset("i w z na do nie jest to się że ale oraz dla od po jak też są".split())


def is_polish(text: str) -> bool:
    words = _WORD.findall(text.lower())
    if not words:
        return True
    letters = sum(len(word) for word in words)
    if letters and sum(letter in _POLISH_LETTERS for word in words for letter in word) * 500 >= letters:
        return True
    english = sum(word in _ENGLISH_WORDS for word in words)
    polish = sum(word in _POLISH_WORDS for word in words)
    return not (english >= 3 and english > 2 * polish)


class SpeechNormalizer:
    def __init__(self, summarizer, system_prompt: str, system_prompt_en: str = "", chunk_size: int = _CHUNK_SIZE) -> None:
        self.__summarizer = summarizer
        self._system_prompt = system_prompt
        self.__system_prompt_en = system_prompt_en
        self.__chunk_size = chunk_size

    def normalize(self, text: str, on_status: Optional[Callable[[str], None]] = None) -> str:
        chunks = self.__chunks(text, self.__chunk_size)
        if len(chunks) > 1:
            log.info(f"Preparing in [cyan]{len(chunks)}[/cyan] chunks...")
        parts = []
        for index, chunk in enumerate(chunks, 1):
            if len(chunks) > 1:
                log.info(f"Chunk {index}/{len(chunks)}")
                if on_status:
                    on_status(f"processing {index}/{len(chunks)}")
            polish = is_polish(chunk)
            prompt = self._system_prompt if polish or not self.__system_prompt_en else self.__system_prompt_en
            parts.append(self._prepare(numbers_to_words(chunk, polish), prompt, polish))
        return "\n\n".join(part.strip() for part in parts if part.strip())

    def _prepare(self, text: str, prompt: str, polish: bool) -> str:
        best: Tuple[str, List[str]] = ("", [])
        for attempt in range(_ATTEMPTS):
            result = self.__summarizer.summarize(text, prompt)
            typos = number_typos(result, text, polish)
            if not typos:
                return result
            if attempt < _ATTEMPTS - 1:
                log.warn(f"Misspelled number words {typos} - asking the model again ({attempt + 1}/{_ATTEMPTS - 1})")
            if not best[0] or len(typos) < len(best[1]):
                best = (result, typos)
        log.warn(f"Number words still misspelled after {_ATTEMPTS} attempts: {best[1]}")
        return best[0]

    @classmethod
    def __chunks(cls, text: str, size: int) -> List[str]:
        pieces: List[str] = []
        for paragraph in text.split("\n\n"):
            pieces.extend(cls.__split(paragraph, size) if len(paragraph) > size else [paragraph])
        return cls.__join(pieces, size, "\n\n")

    @classmethod
    def __split(cls, paragraph: str, size: int) -> List[str]:
        sentences: List[str] = []
        for sentence in _SENTENCE_GAP.split(paragraph):
            sentences.extend(sentence[i:i + size] for i in range(0, len(sentence), size))
        return cls.__join(sentences, size, " ")

    @staticmethod
    def __join(pieces: List[str], size: int, separator: str) -> List[str]:
        pieces = [piece for piece in pieces if piece.strip()]
        chunks: List[str] = []
        for piece in pieces:
            if chunks and len(chunks[-1]) + len(piece) + len(separator) <= size:
                chunks[-1] = f"{chunks[-1]}{separator}{piece}"
            else:
                chunks.append(piece)
        return chunks
