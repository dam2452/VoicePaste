import re
from unittest.mock import Mock

import pytest

from src.application.services.speech_normalizer import SpeechNormalizer, is_polish

PROMPT = "prompt"


def _normalizer(answer, calls, size=50):
    def summarize(text, prompt):
        calls.append((text, prompt))
        return answer(text)

    summarizer = Mock()
    summarizer.summarize.side_effect = summarize
    return SpeechNormalizer(summarizer, PROMPT, chunk_size=size)


def _sentences(count):
    return [f"To jest zdanie numer {chr(ord('a') + index)}." for index in range(count)]


def test_numbers_reach_the_model_already_spelled_out():
    calls = []
    normalizer = _normalizer(lambda text: text, calls)

    normalizer.normalize("Mamy 3 dni do 2026-11-27, czyli 72 h.")

    assert calls[0][0] == (
        "Mamy trzy dni do dwudziestego siódmego listopada dwa tysiące dwudziestego szóstego roku, "
        "czyli siedemdziesiąt dwie godziny."
    )


def test_numbers_in_a_foreign_text_are_spelled_in_that_language():
    calls = []
    normalizer = _normalizer(lambda text: text, calls)

    normalizer.normalize("The delay fell to 42 ms in 2026.")

    assert calls[0][0] == "The delay fell to forty-two milliseconds in twenty twenty-six."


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


@pytest.mark.parametrize("text, polish", [
    ("Model Whisper osiągnął WER 4,2% na zbiorze testowym.", True),
    ("Mamy 3 dni na rezerwację.", True),
    ("The team shipped v3.2.1 on Friday, with a 37% drop.", False),
    ("To be or not to be, that is the question.", False),
    ("GitHub, Docker i Kubernetes.", True),
    ("", True),
])
def test_language_is_told_from_letters_and_function_words(text, polish):
    assert is_polish(text) is polish


def test_each_chunk_is_prepared_with_the_prompt_in_its_own_language():
    calls = []
    summarizer = Mock()
    summarizer.summarize.side_effect = lambda text, prompt: calls.append(prompt) or "ok"

    SpeechNormalizer(summarizer, "prompt pl", "prompt en", chunk_size=40).normalize(
        "Ustawienia są przechowywane w pliku.\n\nThe settings are stored in a file."
    )

    assert calls == ["prompt pl", "prompt en"]


def test_english_prompt_is_never_used_when_it_is_missing():
    calls = []
    summarizer = Mock()
    summarizer.summarize.side_effect = lambda text, prompt: calls.append(prompt) or "ok"

    SpeechNormalizer(summarizer, "prompt pl").normalize("The settings are stored in a file.")

    assert calls == ["prompt pl"]


def test_misspelled_number_words_trigger_a_retry(monkeypatch):
    shown = []
    monkeypatch.setattr("src.application.services.speech_normalizer.log.warn", shown.append)
    answers = iter([
        "Opóźnienie: sto osiemdziesięt milisekund.", "Opóźnienie: sto osiemdziesiąt milisekund.", "unused",
    ])
    calls = []
    normalizer = _normalizer(lambda text: next(answers), calls)

    result = normalizer.normalize("Opóźnienie: 180 ms.")

    assert result == "Opóźnienie: sto osiemdziesiąt milisekund."
    assert len(calls) == 2
    assert len(shown) == 1 and "osiemdziesięt" in shown[0]


def test_the_answer_with_fewest_misspellings_is_kept(monkeypatch):
    shown = []
    monkeypatch.setattr("src.application.services.speech_normalizer.log.warn", shown.append)
    answers = iter(["Dziewadzieścia i dziewęć.", "Dziewadzieścia.", "Dziewadzieścia."])
    normalizer = _normalizer(lambda text: next(answers), [])

    assert normalizer.normalize("Mamy 20 i 9 dni.") == "Dziewadzieścia."
    assert any("still misspelled" in line for line in shown)


def test_ordinary_words_and_valid_inflections_do_not_trigger_a_retry():
    calls = []
    answer = "Opóźnienie dwóch programów spadło do trzech milisekund."
    normalizer = _normalizer(lambda text: answer, calls)

    assert normalizer.normalize("Opóźnienie 2 programów spadło do 3 ms.") == answer
    assert len(calls) == 1


def test_chunk_progress_is_reported_through_on_status():
    calls = []
    normalizer = _normalizer(lambda text: text, calls, size=50)
    statuses = []

    normalizer.normalize("\n\n".join(_sentences(6)), statuses.append)

    assert statuses == ["processing 1/3", "processing 2/3", "processing 3/3"]


def test_single_chunk_does_not_report_progress():
    calls = []
    normalizer = _normalizer(lambda text: text, calls, size=500)
    statuses = []

    normalizer.normalize(_sentences(2)[0], statuses.append)

    assert statuses == []
