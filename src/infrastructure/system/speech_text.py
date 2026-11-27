import re
from html.parser import HTMLParser
from pathlib import Path
from typing import (
    Optional,
)

TEXT_FILES = (".md", ".markdown", ".mdx", ".txt", ".rst")
_FILE_ENCODINGS = ("utf-8-sig", "cp1250", "latin-1")
_SKIPPED = {"pre", "script", "style", "svg", "noscript", "iframe", "sup"}
_CELLS = ("td", "th")
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_BLOCKS = {
    "p", "div", "section", "article", "header", "footer", "main", "aside", "nav", "blockquote", "li", "ul", "ol",
    "table", "thead", "tbody", "tr", "figure", "figcaption", "dl", "dt", "dd", "hr", "br",
}
_MARKDOWN_SIGNS = (
    r"^\s{0,3}#{1,6}\s+\S",
    r"^\s*(```|~~~)",
    r"\[[^\]\n]+\]\([^)\s]+\)",
    r"^\s*[-*+]\s+\S",
    r"\*\*[^*\n]+\*\*|__[^_\n]+__",
    r"^\s*>\s?",
    r"^\s*\|.*\|\s*$",
    r"^\s*(-{3,}|\*{3,})\s*$",
)
_INVISIBLE = "".join(chr(code) for code in (
    *range(0x200B, 0x2010), *range(0x2060, 0x2065), 0xFEFF,
    *range(0x00, 0x09), 0x0B, 0x0C, *range(0x0E, 0x20), 0x7F,
))
_PICTOGRAPHS = "".join(chr(code) for code in (
    *range(0x2190, 0x2200), *range(0x2600, 0x27C0), *range(0x2B00, 0x2C00), *range(0xFE00, 0xFE10),
    *range(0x1F000, 0x1FB00), *range(0xE0100, 0xE0200), 0x203C, 0x2049,
))
_UNSPOKEN = re.compile(f"[{_INVISIBLE}{_PICTOGRAPHS}]")
_FOOTNOTE_REF = re.compile(r"\[\^[^\]]+\]")
_FOOTNOTE_DEF = re.compile(r"^[ \t]{0,3}\[\^[^\]]+\]:[ \t].*(?:\n[ \t]+.*)*\n?", re.MULTILINE)
_TASK_MARKER = re.compile(r"^([ \t]*[-*+][ \t]+)\[[ xX]\][ \t]+", re.MULTILINE)
_STRIKE = re.compile(r"~~(?!\s)(.+?)(?<!\s)~~")
_SETTING = re.compile(r"^[{\[]?[\w.-]+[\]\"']?\s*[:=]")
_SENTENCE_END = ".!?…"
_MARKDOWN = re.compile("|".join(f"(?:{sign})" for sign in _MARKDOWN_SIGNS), re.MULTILINE)


class _SpokenText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list = []
        self._skipped = 0

    def handle_starttag(self, tag, _attrs) -> None:
        if tag in _SKIPPED:
            self._skipped += 1
        elif tag in _BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag) -> None:
        if tag in _SKIPPED:
            self._skipped = max(self._skipped - 1, 0)
        elif tag in _CELLS:
            self.parts.append(", ")
        elif tag in _HEADINGS:
            self.parts.append(".\n")
        elif tag in _BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data) -> None:
        if not self._skipped:
            self.parts.append(data.replace("\n", " "))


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
        if line:
            lines.append(line if line[-1] in _SENTENCE_END else f"{line}.")
    return "\n".join(lines)


def to_speech_text(text: str) -> str:
    text, removed = _UNSPOKEN.subn("", text.replace("\r\n", "\n"))
    if removed:
        text = re.sub(r"[ \t]{2,}", " ", text)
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
    if file.suffix.lower() not in TEXT_FILES or not file.is_file():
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
