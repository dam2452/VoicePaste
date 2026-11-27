import re
from unittest.mock import Mock

from src.application.services.speech_normalizer import SpeechNormalizer

PROMPT = "prompt"


def _normalizer(answer, calls, size=50):
    def summarize(text, prompt):
        calls.append((text, prompt))
        return answer(text)

    summarizer = Mock()
    summarizer.summarize.side_effect = summarize
    return SpeechNormalizer(summarizer, PROMPT, chunk_size=size)


def _sentences(count):
    return [f"To jest zdanie numer {i}." for i in range(count)]


def test_short_text_is_one_call_with_the_prompt():
    calls = []
    normalizer = _normalizer(lambda text: text.upper(), calls)

    assert normalizer.normalize("short") == "SHORT"
    assert calls == [("short", PROMPT)]


def test_short_paragraphs_are_merged_up_to_the_chunk_size():
    calls = []
    normalizer = _normalizer(lambda text: text, calls, size=60)

    result = normalizer.normalize("\n\n".join(_sentences(12)))

    assert result == "\n\n".join(_sentences(12))
    assert len(calls) == 6
    assert all(len(text) <= 60 for text, _prompt in calls)


def test_paragraph_longer_than_the_chunk_is_split_at_sentences():
    calls = []
    paragraph = " ".join(_sentences(30))
    normalizer = _normalizer(lambda text: text, calls, size=200)

    result = normalizer.normalize(paragraph)

    assert len(calls) == 4
    assert all(len(text) <= 200 for text, _prompt in calls)
    assert re.sub(r"\s+", "", result) == re.sub(r"\s+", "", paragraph)
    assert all(text.endswith(".") for text, _prompt in calls)


def test_sentence_longer_than_the_chunk_is_cut_without_losing_a_character():
    calls = []
    normalizer = _normalizer(lambda text: text, calls, size=20)

    result = normalizer.normalize("a" * 55)

    assert [text for text, _prompt in calls] == ["a" * 20, "a" * 20, "a" * 15]
    assert re.sub(r"\s+", "", result) == "a" * 55


def test_empty_answers_are_dropped():
    summarizer = Mock()
    summarizer.summarize.return_value = "  "
    normalizer = SpeechNormalizer(summarizer, PROMPT, chunk_size=10)

    assert normalizer.normalize("a\n\nb") == ""
