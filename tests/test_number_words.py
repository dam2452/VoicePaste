import pytest

from src.infrastructure.system.number_words import (
    en_cardinal,
    number_typos,
    numbers_to_words,
    pl_cardinal,
    pl_noun,
    pl_ordinal,
)


@pytest.mark.parametrize("number, words", [
    (0, "zero"), (1, "jeden"), (5, "pięć"), (12, "dwanaście"), (22, "dwadzieścia dwa"), (100, "sto"),
    (200, "dwieście"), (1013, "tysiąc trzynaście"), (1234, "tysiąc dwieście trzydzieści cztery"),
    (22000, "dwadzieścia dwa tysiące"), (25000, "dwadzieścia pięć tysięcy"), (1000, "tysiąc"),
    (1001, "tysiąc jeden"), (1234567, "milion dwieście trzydzieści cztery tysiące pięćset sześćdziesiąt siedem"),
    (2000000, "dwa miliony"), (5000000000, "pięć miliardów"), (22, "dwadzieścia dwa"),
])
def test_polish_cardinal(number, words):
    assert pl_cardinal(number) == words


@pytest.mark.parametrize("number, case, words", [
    (1, "nom", "pierwszy"), (3, "nom", "trzeci"), (13, "nom", "trzynasty"), (21, "nom", "dwudziesty pierwszy"),
    (100, "nom", "setny"), (105, "nom", "sto piąty"), (200, "nom", "dwusetny"), (27, "gen", "dwudziestego siódmego"),
    (1990, "gen", "tysiąc dziewięćset dziewięćdziesiątego"), (2026, "gen", "dwa tysiące dwudziestego szóstego"),
    (2025, "loc", "dwa tysiące dwudziestym piątym"), (2000, "gen", "dwutysięcznego"),
    (7, "femloc", "siódmej"), (23, "femloc", "dwudziestej trzeciej"), (3, "femloc", "trzeciej"),
])
def test_polish_ordinal(number, case, words):
    assert pl_ordinal(number, case) == words


@pytest.mark.parametrize("count, forms, word", [
    (1, ("złoty", "złote", "złotych"), "złoty"), (2, ("złoty", "złote", "złotych"), "złote"),
    (5, ("złoty", "złote", "złotych"), "złotych"), (12, ("złoty", "złote", "złotych"), "złotych"),
    (22, ("złoty", "złote", "złotych"), "złote"), (111, ("złoty", "złote", "złotych"), "złotych"),
])
def test_polish_noun_forms(count, forms, word):
    assert pl_noun(count, forms) == word


@pytest.mark.parametrize("number, words", [
    (0, "zero"), (42, "forty-two"), (105, "one hundred five"), (1250000, "one million two hundred fifty thousand"),
])
def test_english_cardinal(number, words):
    assert en_cardinal(number) == words


@pytest.mark.parametrize("text, expected", [
    ("WER 4,2%", "WER cztery przecinek dwa procent"),
    ("osiągnął 99,98% wyniku", "osiągnął dziewięćdziesiąt dziewięć przecinek dziewięćdziesiąt osiem procent wyniku"),
    ("przy 4,3212 zł", "przy cztery przecinek trzy dwa jeden dwa złotych"),
    ("koszt 1299,99 zł", "koszt tysiąc dwieście dziewięćdziesiąt dziewięć złotych dziewięćdziesiąt dziewięć groszy"),
    ("1 234 567 szt.", "milion dwieście trzydzieści cztery tysiące pięćset sześćdziesiąt siedem szt."),
    ("do 3,5 mld zł", "do trzy przecinek pięć miliardów złotych"),
    ("12,4 mln", "dwanaście przecinek cztery milionów"),
    ("350 EUR i 5 dolarów", "trzysta pięćdziesiąt euro i pięć dolarów"),
    ("$1,250,000", "milion dwieście pięćdziesiąt tysięcy dolarów"),
    ("€300,000", "trzysta tysięcy euro"),
    ("płacimy 49,99 PLN", "płacimy czterdzieści dziewięć złotych dziewięćdziesiąt dziewięć groszy"),
    ("ciśnienie 1013 hPa", "ciśnienie tysiąc trzynaście hektopaskali"),
    ("14 km/h", "czternaście kilometrów na godzinę"),
    ("42 ms i 10 dB", "czterdzieści dwie milisekundy i dziesięć decybeli"),
    ("24 GB VRAM", "dwadzieścia cztery gigabajty VRAM"),
    ("1 GB, 2 GB, 5 GB", "jeden gigabajt, dwa gigabajty, pięć gigabajtów"),
    ("przy -5 °C", "przy minus pięć stopni Celsjusza"),
    ("wersja 1.2.1", "wersja jeden kropka dwa kropka jeden"),
    ("Python 3.11", "Python trzy kropka jedenaście"),
    ("Testy 03.01.2026 o 7:30", "Testy trzeciego stycznia dwa tysiące dwudziestego szóstego roku o siódmej trzydzieści"),
    ("o 23:59 i o 0:05", "o dwudziestej trzeciej pięćdziesiąt dziewięć i o zero zero pięć"),
    ("w 2026 roku", "w dwa tysiące dwudziestym szóstym roku"),
    ("w 2026", "w dwa tysiące dwudziestym szóstym"),
    ("Raport 2025 r.", "Raport dwa tysiące dwudziesty piąty rok"),
    ("spotkanie 2026-11-27 rano", "spotkanie dwudziestego siódmego listopada dwa tysiące dwudziestego szóstego roku rano"),
    ("błąd 403", "błąd czterysta trzy"),
    ("błąd 404 i strona 5", "błąd czterysta cztery i strona pięć"),
    ("3-5 dni", "trzy do pięć dni"),
    ("wersja 3.5.", "wersja trzy kropka pięć."),
    ("Rok 2026", "Rok dwa tysiące dwadzieścia sześć"),
])
def test_polish_numbers_become_words(text, expected):
    assert numbers_to_words(text) == expected


@pytest.mark.parametrize("text", [
    "GPT-5", "p95", "Q1", "1/2", "numer 32/2024", "CTranslate2 4.x", "pkt.3", "telefon +48 601 234 567",
    "Gemma-4", "U8:0", "w latach 2020-2025", "16:9", "model 5B", "w 2500",
])
def test_identifiers_and_ambiguous_digits_are_left_alone(text):
    assert numbers_to_words(text) == text


def test_english_numbers_follow_english_rules():
    convert = lambda text: numbers_to_words(text, polish=False)  # noqa: E731  pylint: disable=unnecessary-lambda-assignment
    assert convert("99.98% and 42 ms") == "ninety-nine point ninety-eight percent and forty-two milliseconds"
    assert convert("$1,250,000 and $4.50") == "one million two hundred fifty thousand dollars and four dollars and fifty cents"
    assert convert("Headcount: 28 FTE") == "Headcount: twenty-eight FTE"
    assert convert("on 2026-11-03 at 9:45 AM") == "on November third, twenty twenty-six at nine forty-five AM"
    assert convert("in 1999 and in 2000") == "in nineteen ninety-nine and in two thousand"
    assert convert("3.5.1 and 1 gigabyte") == "three point five point one and one gigabyte"
    assert convert("v3.2.1") == "v3.2.1"
    assert convert("3.21 billion") == "three point twenty-one billion"
    assert convert("GPT-5, 2010-2015, 16:9") == "GPT-5, 2010-2015, 16:9"
    assert convert("U8:0") == "U8:0"
    assert convert("14 km/h and 7:30") == "fourteen kilometers per hour and seven thirty"


def test_every_sentence_still_ends_with_a_period():
    text = "Ala ma 2 koty. Bodzio ma 3 psy.\n\nKoty zjadły 12,5 kg karmy."

    assert numbers_to_words(text) == "Ala ma dwa koty. Bodzio ma trzy psy.\n\nKoty zjadły dwanaście przecinek pięć kilogramów karmy."


@pytest.mark.parametrize("text, expected", [
    ("Zakres: 1-32. i 5-600.", "Zakres: jeden do trzydzieści dwa. i pięć do sześćset."),
    ("zmiana +0,15% i +3,8 °C", "zmiana plus zero przecinek piętnaście procent i plus trzy przecinek osiem stopni Celsjusza"),
    ("telefon +48 601 234 567", "telefon +48 601 234 567"),
    ("łącze 10 Mb/s", "łącze dziesięć megabitów na sekundę"),
])
def test_ranges_plus_signs_and_bitrates(text, expected):
    assert numbers_to_words(text) == expected


def test_misspelled_number_words_are_found_but_ordinary_words_are_not():
    source = "Opóźnienie: sto osiemdziesiąt milisekund. Działa dwóch programów."

    typos = number_typos("Było osiemdziesięt i dziewadzieścia, trzy programy, dwóch nowych.", source, True)

    assert typos == ["dziewadzieścia", "osiemdziesięt"]
    assert number_typos("It took fourty-two point ninteen milliseconds.", "forty-two", False) == ["fourty"]
    assert number_typos("The tent was tense and they waited one hour.", "one", False) == []
