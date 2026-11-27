from unittest.mock import Mock

from src.application.services.speech_normalizer import SpeechNormalizer


def _normalizer(answer, calls):
    summarizer = Mock()

    def summarize(text, _prompt):
        calls.append(text)
        return answer

    summarizer.summarize.side_effect = summarize
    return SpeechNormalizer(summarizer, "prompt", chunk_size=50)


def test_single_call_for_short_text():
    calls = []
    normalizer = _normalizer("done", calls)

    assert normalizer.normalize("short text") == "done"
    assert calls == ["short text"]


def test_long_text_is_chunked_by_paragraph_and_joined():
    calls = []
    normalizer = _normalizer("part", calls)
    text = "\n\n".join(["para " + "x" * 20] * 4)

    result = normalizer.normalize(text)

    assert result == "part\n\npart\n\npart\n\npart"
    assert all(len(chunk) <= 50 for chunk in calls)
    assert len(calls) == 4


def test_empty_chunk_answers_are_dropped():
    summarizer = Mock()
    summarizer.summarize.side_effect = lambda _t, _p: ""
    normalizer = SpeechNormalizer(summarizer, "prompt", chunk_size=10)

    assert normalizer.normalize("a\n\nb") == ""
