import re
from html.parser import HTMLParser
from pathlib import Path
from typing import (
    Optional,
)

_TEXT_FILES = (".md", ".markdown", ".mdx", ".txt", ".rst")
_FILE_ENCODINGS = ("utf-8-sig", "cp1250", "latin-1")
_SKIPPED = {"pre", "script", "style", "svg", "noscript", "iframe", "sup"}
_CELLS = ("td", "th")
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_LISTS = {"ul", "ol"}
_BLOCKS = {
    "p", "div", "section", "article", "header", "footer", "main", "aside", "nav", "blockquote", "table",
    "figure", "figcaption", "dl", "dt", "dd", "hr",
}
_MARKDOWN_SIGNS = (
    r"^\s{0,3}#{1,6}\s+\S",
    r"^\s*(```|~~~)",
    r"\[[^\]\n]+\]\([^)\s]+\)",
    r"^\s*[-*+]\s+\S",
    r"\*\*[^*\n]+\*\*|__[^_\n]+__",
    r"^\s*>\s?",
    r"</?(?:br|b|i|p|div|span|li|ul|ol|strong|em|table|tr|td|h[1-6])\b[^<>]*>",
    r"^\s*\|.*\|\s*$",
    r"^\s*(-{3,}|\*{3,})\s*$",
)
_INVISIBLE = "".join(chr(code) for code in (
    *range(0x200B, 0x2010), *range(0x2060, 0x2065), 0xFEFF,
    *range(0x00, 0x09), 0x0B, 0x0C, *range(0x0E, 0x20), 0x7F,
))
_PICTOGRAPHS = "".join(chr(code) for code in (
    *range(0x2190, 0x2200), *range(0x2600, 0x27C0), *range(0x2B00, 0x2C00), *range(0xFE00, 0xFE10),
    *range(0x1F000, 0x1FC00), *range(0xE0100, 0xE0200), 0x00A9, 0x00AE, 0x2022, 0x203C, 0x2049, 0x2122,
    *range(0x2300, 0x2400), *range(0x2500, 0x2600),
))
_UNSPOKEN = re.compile(f"[{_INVISIBLE}{_PICTOGRAPHS}]")
_BULLET = re.compile(r"^([ \t]*)[" + "".join(chr(code) for code in (0x2022, 0x2023, 0x25AA, 0x25CF, 0x25CB, 0x25E6, 0xB7)) + r"][ \t]+", re.MULTILINE)
_FOOTNOTE_REF = re.compile(r"\[\^[^\]]+\]")
_FOOTNOTE_DEF = re.compile(r"^[ \t]{0,3}\[\^[^\]]+\]:[ \t].*(?:\n[ \t]+.*)*\n?", re.MULTILINE)
_TASK_MARKER = re.compile(r"^([ \t]*[-*+][ \t]+)\[[ xX]\][ \t]+", re.MULTILINE)
_STRIKE = re.compile(r"~~(?!\s)(.+?)(?<!\s)~~")
_SETTING = re.compile(r"^[{\[]?[\w.-]+[\]\"']?\s*[:=]")
_COMPLETE = re.compile(r"[.!?…;:][\"'”’)]*$")
_MARKDOWN = re.compile("|".join(f"(?:{sign})" for sign in _MARKDOWN_SIGNS), re.MULTILINE)


class _SpokenText(HTMLParser):

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list = []
        self.__skipped = 0
        self.__depth = 0
        self.__tail = ""
        self.__cell: Optional[list] = None
        self._row: list = []
        self.__header: list = []

    def __emit(self, text: str) -> None:
        self.parts.append(text)
        self.__tail = (self.__tail + text)[-3:]

    def __close_sentence(self) -> None:
        if not self.__tail.strip() or self.__tail.endswith("\n"):
            return
        self.__emit(" " if _COMPLETE.search(self.__tail.rstrip()) else ". ")

    def __close_block(self) -> None:
        if self.__tail.strip():
            self.__emit("\n")

    def __close_row(self) -> None:
        row, self._row = self._row, []
        if not row:
            return
        if not self.__header and all(header for header, _text in row):
            self.__header = [text for _header, text in row]
            return
        cells = [text for _header, text in row]
        if self.__header and len(cells) == len(self.__header):
            self.__emit(", ".join(f"{name}: {value}" for name, value in zip(self.__header, cells)))
        else:
            self.__emit(", ".join(cells))
        self.__close_sentence()

    # dead-code: keep - HTMLParser framework hook, called by the parser during feed()
    def handle_starttag(self, tag, _attrs) -> None:
        if tag in _SKIPPED:
            self.__skipped += 1
        elif tag in _CELLS:
            self.__cell = [tag == "th", []]
        elif tag in _LISTS:
            self.__depth += 1
        elif tag == "br":
            if self.__cell is not None:
                self.__cell[1].append(" ")
            else:
                self.__close_sentence()
        elif tag in _BLOCKS:
            self.__emit("\n")

    # dead-code: keep - HTMLParser framework hook, called by the parser during feed()
    def handle_endtag(self, tag) -> None:
        if tag in _SKIPPED:
            self.__skipped = max(self.__skipped - 1, 0)
        elif tag in _CELLS:
            self._row.append((tag == "th", "".join(self.__cell[1]).strip()))
            self.__cell = None
        elif tag in _HEADINGS:
            self.__emit(".\n")
        elif tag == "tr":
            self.__close_row()
        elif tag == "li":
            self.__close_sentence()
        elif tag == "table":
            self.__close_block()
        elif tag in _LISTS:
            self.__depth -= 1
            if self.__depth == 0:
                self.__close_block()
        elif tag in _BLOCKS:
            self.__emit("\n")

    # dead-code: keep - HTMLParser framework hook, called by the parser during feed()
    def handle_data(self, data) -> None:
        if self.__skipped:
            return
        text = data.replace("\n", " ")
        if self.__cell is not None:
            self.__cell[1].append(text)
        else:
            self.__emit(text)


def looks_like_markdown(text: str) -> bool:
    return _MARKDOWN.search(text) is not None


def markdown_to_text(text: str) -> str:
    import markdown  # pylint: disable=import-outside-toplevel

    body = _TASK_MARKER.sub(r"\1", _FOOTNOTE_DEF.sub("", _strip_front_matter(text)))
    body = _STRIKE.sub(r"\1", _FOOTNOTE_REF.sub("", body))
    parser = _SpokenText()
    parser.feed(markdown.markdown(body, extensions=["tables", "fenced_code", "sane_lists"]))
    lines = []
    for line in "".join(parser.parts).split("\n"):
        line = _UNSPOKEN.sub("", re.sub(r"\s+", " ", line).replace("`", "")).strip().rstrip(", ").rstrip(",")
        line = re.sub(r"\s+([,;:.!?])$", r"\1", line)
        if line and re.search(r"\w", line):
            lines.append(line if _COMPLETE.search(line) else f"{line}.")
    return "\n".join(lines)


def to_speech_text(text: str) -> str:
    text = _BULLET.sub(r"\1- ", text.replace("\r\n", "\n"))
    text, removed = _UNSPOKEN.subn("", text)
    if removed:
        text = re.sub(r"(?m)^ ", "", re.sub(r"[ \t]+", " ", text))
    if looks_like_markdown(text):
        return markdown_to_text(text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _strip_front_matter(text: str) -> str:
    lines = text.split("\n")
    fence = lines[0].strip() if lines else ""
    if fence not in ("---", "+++"):
        return text
    closing = next((index for index in range(1, len(lines)) if lines[index].strip() == fence), None)
    if closing is None:
        return text
    settings = [line.strip() for line in lines[1:closing] if line.strip() and not line.startswith((" ", "\t"))]
    if settings and all(_SETTING.match(line) for line in settings):
        return "\n".join(lines[closing + 1:])
    return text


def read_text_file(path: str) -> Optional[str]:
    file = Path(path)
    if file.suffix.lower() not in _TEXT_FILES or not file.is_file():
        return None
    for encoding in _FILE_ENCODINGS:
        try:
            return file.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return None


def clipboard_text(clipboard) -> str:
    paths = clipboard.read_file_paths()
    if len(paths) == 1:
        text = read_text_file(paths[0])
        if text is not None:
            return text
    return clipboard.read_text()
