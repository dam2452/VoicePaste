import re
from typing import (
    Dict,
    List,
    NamedTuple,
    Optional,
    Tuple,
)


class Unit(NamedTuple):
    one: str
    few: str
    many: str
    en_one: str
    en_many: str
    feminine: bool = False


class Phrase(NamedTuple):
    polish: str
    english: str



_PL_UNITS = "zero jeden dwa trzy cztery pięć sześć siedem osiem dziewięć".split()
_PL_TEENS = "dziesięć jedenaście dwanaście trzynaście czternaście piętnaście szesnaście siedemnaście osiemnaście dziewiętnaście".split()
_PL_TENS = (
    "", "", "dwadzieścia", "trzydzieści", "czterdzieści", "pięćdziesiąt", "sześćdziesiąt",
    "siedemdziesiąt", "osiemdziesiąt", "dziewięćdziesiąt",
)
_PL_HUNDREDS = (
    "", "sto", "dwieście", "trzysta", "czterysta", "pięćset", "sześćset", "siedemset", "osiemset", "dziewięćset",
)
_PL_ORDINAL_UNITS = "pierwszy drugi trzeci czwarty piąty szósty siódmy ósmy dziewiąty".split()
_PL_ORDINAL_TEENS = (
    "dziesiąty jedenasty dwunasty trzynasty czternasty piętnasty szesnasty siedemnasty osiemnasty dziewiętnasty".split()
)
_PL_ORDINAL_TENS = (
    "", "", "dwudziesty", "trzydziesty", "czterdziesty", "pięćdziesiąty", "sześćdziesiąty",
    "siedemdziesiąty", "osiemdziesiąty", "dziewięćdziesiąty",
)
_PL_ORDINAL_HUNDREDS = (
    "", "setny", "dwusetny", "trzechsetny", "czterechsetny", "pięćsetny", "sześćsetny", "siedemsetny",
    "ośmusetny", "dziewięćsetny",
)
_PL_TRZECI = {"gen": "trzeciego", "loc": "trzecim", "fem": "trzecia", "femloc": "trzeciej"}
_PL_ENDINGS = {"gen": "ego", "loc": "ym", "fem": "a", "femloc": "ej"}
_PL_SCALES = (
    (10**9, "miliard", "miliardy", "miliardów"), (10**6, "milion", "miliony", "milionów"),
    (10**3, "tysiąc", "tysiące", "tysięcy"),
)
_PL_MONTHS_GEN = "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia".split()
_EN_UNITS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen"
    " eighteen nineteen"
).split()
_EN_TENS = "", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"
_EN_ORDINALS = (
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth"
    " sixteenth seventeenth eighteenth nineteenth twentieth"
).split()
_EN_MONTHS = "January February March April May June July August September October November December".split()
_UNIT_FORMS: Dict[str, Unit] = {
    "gb": Unit("gigabajt", "gigabajty", "gigabajtów", "gigabyte", "gigabytes"),
    "mb": Unit("megabajt", "megabajty", "megabajtów", "megabyte", "megabytes"),
    "kb": Unit("kilobajt", "kilobajty", "kilobajtów", "kilobyte", "kilobytes"),
    "tb": Unit("terabajt", "terabajty", "terabajtów", "terabyte", "terabytes"),
    "ghz": Unit("gigaherc", "gigaherce", "gigaherców", "gigahertz", "gigahertz"),
    "mhz": Unit("megaherc", "megaherce", "megaherców", "megahertz", "megahertz"),
    "km": Unit("kilometr", "kilometry", "kilometrów", "kilometer", "kilometers"),
    "kg": Unit("kilogram", "kilogramy", "kilogramów", "kilogram", "kilograms"),
    "m": Unit("metr", "metry", "metrów", "meter", "meters"),
    "ms": Unit("milisekunda", "milisekundy", "milisekund", "millisecond", "milliseconds", True),
    "s": Unit("sekunda", "sekundy", "sekund", "second", "seconds", True),
    "min": Unit("minuta", "minuty", "minut", "minute", "minutes", True),
    "h": Unit("godzina", "godziny", "godzin", "hour", "hours", True),
    "db": Unit("decybel", "decybele", "decybeli", "decibel", "decibels"),
    "hpa": Unit("hektopaskal", "hektopaskale", "hektopaskali", "hectopascal", "hectopascals"),
    "gbp": Unit("funt", "funty", "funtów", "pound", "pounds"),
    "usd": Unit("dolar", "dolary", "dolarów", "dollar", "dollars"),
    "eur": Unit("euro", "euro", "euro", "euro", "euros"),
}
_PHRASE_UNITS = {
    "km/h": Phrase("kilometrów na godzinę", "kilometers per hour"),
    "m/s": Phrase("metrów na sekundę", "meters per second"),
    "mb/s": Phrase("megabitów na sekundę", "megabits per second"),
    "kb/s": Phrase("kilobitów na sekundę", "kilobits per second"),
    "°c": Phrase("stopni Celsjusza", "degrees Celsius"),
    "°f": Phrase("stopni Fahrenheita", "degrees Fahrenheit"),
}
_ZLOTY = frozenset(("pln", "zł"))
_MINUS = frozenset(("-", "−"))
_PLN = ("złoty", "złote", "złotych")
_GROSZ = ("grosz", "grosze", "groszy")
_CENT = ("cent", "centy", "centów")
_PL_SCALES_SHORT = {
    "mld": "miliardów", "mln": "milionów", "bn": "miliardów", "tys.": "tysięcy", "k": "tysięcy",
    "mldzł": "miliardów złotych", "mlnzł": "milionów złotych",
}
_EN_SCALES_SHORT = {"mld": "billion", "mln": "million", "bn": "billion", "tys.": "thousand", "k": "thousand"}
_CURRENCY_SYMBOLS = {"$": "usd", "€": "eur", "£": "gbp"}
_WORD = re.compile(r"\w+", re.UNICODE)
_PL_NUMBER_START = re.compile(
    r"^(?:zero|jeden|jedn|dwa|dwaj|dwie|dwu|trzy|trzec|czter|pięć|piąt|pięci|pięt|sześć|sześ|szes|sześci"
    r"|siedem|osiem|ośm|dziewię|dziewi|dziew|tysią|tysie|milion|miliard|przecinek|pierwsz)",
    re.IGNORECASE,
)
_EN_NUMBER_START = re.compile(
    r"^(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fifteen|twenty|thirty|forty"
    r"|fifty|sixty|seventy|eighty|hundred|thousand|million|billion|first|second|third)",
    re.IGNORECASE,
)
_EN_LOOKS_LIKE_NUMBER = frozenset(
    {
        "one", "ones", "oneself", "tension", "tent", "tents", "tend", "tends", "tended", "tender", "tense",
        "tensed", "tensely", "tens",
    }
)
_PL_SIMPLE = frozenset(
    [*_PL_UNITS, *_PL_TEENS, *_PL_TENS, *_PL_HUNDREDS, *_PL_ORDINAL_UNITS, "przecinek"]
    + "tysiąc tysiące tysięcy tysiąca tysiącom tysiącami tysiącach tysiącu".split()
    + "milion miliony milionów milionu milionom milionami milionach".split()
    + "miliard miliardy miliardów miliardu miliardom miliardami miliardach".split()
    + "dwóch dwu dwie dwóm dwoma trzech trzej trzem trzema czterech czterem czteroma czterej".split()
    + "pięciu pięcioma sześciu sześcioma siedmiu siedmioma ośmiu ośmioma dziewięciu dziewięcioma".split()
    + "jednego jednej jednemu jednym jedną jedni jedno jedna zerem zera zeru".split()
    + ["trzeciego", "trzeciemu", "trzecim", "trzecią", "trzecie", "trzeciej"]
    + [word[:-1] + ending for word in _PL_ORDINAL_UNITS if word != "trzeci" for ending in "ego emu ym ą e ej a".split()]
)
_INT = r"\d{1,3}(?:[  ]\d{3})+(?!\d)|\d{1,3}(?:,\d{3})+(?!\d)|\d+"
_UNIT_ALTS = "|".join(sorted(
    [
        *(re.escape(key) for key in (*_PHRASE_UNITS, *_UNIT_FORMS)), "pln", "zł", "%", "r\\.",
        r"mld[ ]?(?:zł|pln)", r"mln[ ]?(?:zł|pln)", *(re.escape(key) for key in _PL_SCALES_SHORT),
    ],
    key=len, reverse=True,
))
_PATTERN = re.compile(
    rf"(?<![\w.,:/+#−-])(?:"
    rf"(?P<cur>[$€£])[ ]?(?P<cint>{_INT})(?P<cdec>[.,]\d{{2}})?(?!\d)"
    rf"|(?P<d>\d{{1,2}})\.(?P<mo>\d{{1,2}})\.(?P<y>\d{{4}})(?!\d)"
    rf"|(?P<Y>\d{{4}})-(?P<Mo>\d{{2}})-(?P<D>\d{{2}})(?!\d)"
    rf"|(?P<H>\d{{1,2}}):(?P<MI>\d{{2}})(?![\d:])"
    rf"|(?P<yg>\d{{4}})(?= roku(?!\w))"
    rf"|(?<=\bw )(?P<yw>\d{{4}})(?!\d)"
    rf"|(?<=\bin )(?P<ey>\d{{4}})(?!\d|,\d)"
    rf"|(?P<r1>\d{{1,4}})[–-](?P<r2>\d{{1,4}})(?!\.?\d)"
    rf"|(?P<v>\d+(?:\.\d+)+)(?!\.?\d)(?P<vunit>%)?"
    rf"|(?P<sign>[+−-])?(?P<int>{_INT})(?P<dec>[.,]\d+)?(?:[ ]?(?P<unit>{_UNIT_ALTS}))?(?![\w°]|\.\S|/|:\d)"
    rf")",
    re.IGNORECASE,
)


def pl_noun(count: int, forms: Tuple[str, str, str]) -> str:
    if count == 1:
        return forms[0]
    if count % 10 in {2, 3, 4} and count % 100 not in {12, 13, 14}:
        return forms[1]
    return forms[2]


def _pl_three(number: int) -> str:
    parts = [_PL_HUNDREDS[number // 100]] if number >= 100 else []
    number %= 100
    if 10 <= number < 20:
        parts.append(_PL_TEENS[number - 10])
    else:
        if number >= 20:
            parts.append(_PL_TENS[number // 10])
            number %= 10
        if number:
            parts.append(_PL_UNITS[number])
    return " ".join(parts)


def pl_cardinal(number: int) -> str:
    parts = []
    rest = number
    for value, one, few, many in _PL_SCALES:
        count, rest = divmod(rest, value)
        if count:
            parts.append(one if count == 1 else f"{pl_cardinal(count)} {pl_noun(count, ('', few, many))}")
    if rest or not parts:
        parts.append(_pl_three(rest))
    return " ".join(parts) or "zero"


def _pl_inflect(word: str, case: str) -> str:
    if case == "nom":
        return word
    if word == "trzeci":
        return _PL_TRZECI[case]
    return word[:-1] + _PL_ENDINGS[case] if word.endswith("y") else word


def _pl_ordinal_three(number: int) -> str:
    hundreds, rest = divmod(number, 100)
    if not rest:
        return _PL_ORDINAL_HUNDREDS[hundreds] if hundreds else ""
    if 10 <= rest < 20:
        return " ".join(filter(None, (_PL_HUNDREDS[hundreds], _PL_ORDINAL_TEENS[rest - 10])))
    tens, units = divmod(rest, 10)
    low = _PL_ORDINAL_UNITS[units - 1] if units else ""
    return " ".join(filter(None, (_PL_HUNDREDS[hundreds], _PL_ORDINAL_TENS[tens], low)))


def pl_ordinal(number: int, case: str = "nom") -> str:
    if number >= 10000:
        return pl_cardinal(number)
    thousands, rest = divmod(number, 1000)
    if number == 2000:
        return {"nom": "dwutysięczny", "gen": "dwutysięcznego", "loc": "dwutysięcznym", "femloc": "dwutysięcznej"}[case]
    parts = []
    if thousands:
        plural = pl_noun(thousands, ("", "tysiące", "tysięcy"))
        parts.append("tysiąc" if thousands == 1 else f"{pl_cardinal(thousands)} {plural}")
    tail = _pl_ordinal_three(rest)
    if tail:
        parts.append(" ".join(_pl_inflect(word, case) for word in tail.split()))
    return " ".join(parts) or "zero"


def _en_three(number: int) -> str:
    parts = []
    if number >= 100:
        parts.append(f"{_EN_UNITS[number // 100]} hundred")
        number %= 100
    if 10 <= number < 20:
        parts.append(_EN_UNITS[number])
    elif number:
        tens, units = divmod(number, 10)
        parts.append("-".join(filter(None, (_EN_TENS[tens], _EN_UNITS[units] if units else ""))))
    return " ".join(parts)


def en_cardinal(number: int) -> str:
    parts = []
    for value, name in ((10**9, "billion"), (10**6, "million"), (10**3, "thousand")):
        count, number = divmod(number, value)
        if count:
            parts.append(f"{en_cardinal(count)} {name}")
    if number or not parts:
        parts.append(_en_three(number))
    return " ".join(parts) or "zero"


def _en_ordinal(number: int) -> str:
    if number < 20:
        return _EN_ORDINALS[number - 1]
    if number < 30:
        return f"twenty-{_EN_ORDINALS[number - 21]}" if number % 10 else "twentieth"
    return "thirtieth"


def _en_year(year: int) -> str:
    century, rest = divmod(year, 100)
    if not rest:
        return "two thousand" if century == 20 else f"{en_cardinal(century)} hundred"
    if century == 20 and rest < 10:
        return f"two thousand {en_cardinal(rest)}"
    if rest < 10:
        return f"{en_cardinal(century)} oh {en_cardinal(rest)}"
    return f"{en_cardinal(century)} {_en_three(rest)}"


def _to_int(digit_text: str) -> int:
    for separator in (",", " ", " "):
        digit_text = digit_text.replace(separator, "")
    return int(digit_text)


def _digits(digit_text: str, cardinal) -> str:
    return " ".join(cardinal(int(digit)) for digit in digit_text)


def _signed(words: str, sign: Optional[str]) -> str:
    if sign in _MINUS:
        return f"minus {words}"
    return f"plus {words}" if sign == "+" else words


def _date_parts(groups: dict) -> Optional[tuple]:
    if not (groups["d"] or groups["Y"]):
        return None
    parts = (
        (int(groups["D"]), int(groups["Mo"]), int(groups["Y"])) if groups["Y"]
        else (int(groups["d"]), int(groups["mo"]), int(groups["y"]))
    )
    if not 1 <= parts[1] <= 12 or not 1 <= parts[0] <= 31:
        return None
    return parts


def _polish_match(match: re.Match) -> Optional[str]:
    groups = match.groupdict()
    parts = _date_parts(groups)
    if groups["d"] or groups["Y"]:
        if parts is None:
            return None
        day, month, year = parts
        return f"{pl_ordinal(day, 'gen')} {_PL_MONTHS_GEN[month - 1]} {pl_ordinal(year, 'gen')} roku"
    if groups["H"]:
        hour, minute = int(groups["H"]), int(groups["MI"])
        if hour > 23 or minute > 59:
            return None
        minutes = f" {_digits(groups['MI'], pl_cardinal)}" if 0 < minute < 10 else (
            f" {pl_cardinal(minute)}" if minute else ""
        )
        return f"{pl_ordinal(hour, 'femloc')}{minutes}"
    if groups["yg"]:
        before = match.string[max(0, match.start() - 2):match.start()]
        return pl_ordinal(int(groups["yg"]), "loc" if before == "w " else "gen")
    if groups["yw"]:
        year = int(groups["yw"])
        return pl_ordinal(year, "loc") if 1100 <= year <= 2199 else None
    if groups["r1"]:
        years = len(groups["r1"]) == 4 and len(groups["r2"]) == 4
        return None if years else f"{pl_cardinal(int(groups['r1']))} do {pl_cardinal(int(groups['r2']))}"
    if groups["v"]:
        words = " kropka ".join(pl_cardinal(int(part)) for part in groups["v"].split("."))
        return f"{words} procent" if groups["vunit"] else words
    return _polish_number(groups["sign"], groups["int"], groups["dec"], groups["unit"])


def _too_large(sign: Optional[str], integer: str) -> bool:
    return sign == "+" and len(re.sub(r"\D", "", integer)) >= 9


def _number_and_unit(sign: Optional[str], integer: str, unit: Optional[str]) -> Optional[tuple]:
    if _too_large(sign, integer):
        return None
    return _to_int(integer), unit.replace(" ", "").lower() if unit else ""


def _polish_number(sign: Optional[str], integer: str, decimal: Optional[str], unit: Optional[str]) -> Optional[str]:
    parsed = _number_and_unit(sign, integer, unit)
    if parsed is None:
        return None
    number, unit = parsed
    if unit == "r.":
        return f"{pl_ordinal(number)} rok"
    money = unit in _ZLOTY and decimal is not None and len(decimal) == 3
    words = pl_cardinal(number)
    forms = _UNIT_FORMS.get(unit)
    if forms is not None and forms.feminine and number % 10 == 2 and number % 100 != 12:
        words = words[:-3] + "dwie"
    if decimal and not money:
        fraction = decimal[1:]
        spoken = pl_cardinal(int(fraction)) if len(fraction) == 2 else _digits(fraction, pl_cardinal)
        words = f"{words} przecinek {spoken}"
    return f"{_signed(words, sign)} {_polish_suffix(number, decimal, unit)}" if unit else _signed(words, sign)


def _polish_suffix(number: int, decimal: Optional[str], unit: str) -> str:
    if unit == "%":
        return "procent"
    if unit in _PHRASE_UNITS:
        return _PHRASE_UNITS[unit].polish
    if unit in _UNIT_FORMS:
        return pl_noun(5 if decimal else number, _UNIT_FORMS[unit])
    if unit in _ZLOTY:
        if decimal and len(decimal) == 3:
            grosze = int(decimal[1:])
            return f"{pl_noun(number, _PLN)} {pl_cardinal(grosze)} {pl_noun(grosze, _GROSZ)}"
        return pl_noun(5 if decimal else number, _PLN)
    return _PL_SCALES_SHORT[unit]


def _english_match(match: re.Match) -> Optional[str]:
    groups = match.groupdict()
    parts = _date_parts(groups)
    if groups["d"] or groups["Y"]:
        if parts is None:
            return None
        day, month, year = parts
        return f"{_EN_MONTHS[month - 1]} {_en_ordinal(day)}, {_en_year(year)}"
    if groups["H"]:
        hour, minute = int(groups["H"]), int(groups["MI"])
        if hour > 23 or minute > 59:
            return None
        if not minute:
            return en_cardinal(hour)
        minutes = _digits(groups["MI"], en_cardinal) if minute < 10 else en_cardinal(minute)
        return f"{en_cardinal(hour)} {minutes}"
    if groups["ey"]:
        return _en_year(int(groups["ey"]))
    if groups["r1"]:
        years = len(groups["r1"]) == 4 and len(groups["r2"]) == 4
        return None if years else f"{en_cardinal(int(groups['r1']))} to {en_cardinal(int(groups['r2']))}"
    if groups["v"]:
        parts = groups["v"].split(".")
        if len(parts) == 2 and len(parts[1]) <= 2 and int(parts[0]) < 100:
            fraction = parts[1]
            spoken = en_cardinal(int(fraction)) if len(fraction) == 2 else _digits(fraction, en_cardinal)
            words = f"{en_cardinal(int(parts[0]))} point {spoken}"
        else:
            words = " point ".join(en_cardinal(int(part)) for part in parts)
        return f"{words} percent" if groups["vunit"] else words
    return _english_number(groups["sign"], groups["int"], groups["dec"], groups["unit"])


def _english_number(sign: Optional[str], integer: str, decimal: Optional[str], unit: Optional[str]) -> Optional[str]:
    parsed = _number_and_unit(sign, integer, unit)
    if parsed is None:
        return None
    number, unit = parsed
    words = en_cardinal(number)
    if decimal:
        words = f"{words} point {_digits(decimal[1:], en_cardinal)}"
    return f"{_signed(words, sign)} {_english_suffix(number, decimal, unit)}" if unit else _signed(words, sign)


def _english_suffix(number: int, decimal: Optional[str], unit: str) -> str:
    if unit == "%":
        return "percent"
    if unit in _PHRASE_UNITS:
        return _PHRASE_UNITS[unit].english
    if unit in _UNIT_FORMS:
        forms = _UNIT_FORMS[unit]
        return forms.en_many if decimal or number != 1 else forms.en_one
    if unit in _ZLOTY:
        words = f"{en_cardinal(number)} zlotys"
        return f"{words} {en_cardinal(int(decimal[1:]))} groszy" if decimal else words
    scale = _EN_SCALES_SHORT[unit]
    return scale if number == 1 else f"{scale}s"


def _money(currency: str, integer: str, decimal: Optional[str], polish: bool) -> str:
    number = _to_int(integer)
    forms = _UNIT_FORMS[currency]
    if not polish:
        words = f"{en_cardinal(number)} {forms.en_one if number == 1 else forms.en_many}"
        return f"{words} and {en_cardinal(int(decimal[1:]))} cents" if decimal else words
    words = f"{pl_cardinal(number)} {pl_noun(number, (forms.one, forms.few, forms.many))}"
    if decimal:
        cents = int(decimal[1:])
        words = f"{words} {pl_cardinal(cents)} {pl_noun(cents, _CENT)}"
    return words


def _replace(match: re.Match, polish: bool) -> Optional[str]:
    groups = match.groupdict()
    if groups["cur"]:
        return _money(_CURRENCY_SYMBOLS[groups["cur"]], groups["cint"], groups["cdec"], polish)
    return _polish_match(match) if polish else _english_match(match)


def numbers_to_words(text: str, polish: bool = True) -> str:
    return _PATTERN.sub(lambda match: _replace(match, polish) or match.group(0), text)


def number_typos(result: str, source: str, polish: bool) -> List[str]:
    known = set(_WORD.findall(source.lower()))
    fresh = set(_WORD.findall(result.lower())) - known
    if polish:
        return sorted(word for word in fresh if word not in _PL_SIMPLE and _PL_NUMBER_START.match(word))
    return sorted(word for word in fresh if word not in _EN_LOOKS_LIKE_NUMBER and _EN_NUMBER_START.match(word))
