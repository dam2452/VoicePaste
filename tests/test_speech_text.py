import pytest

from src.infrastructure.system.speech_text import (
    clipboard_text,
    looks_like_markdown,
    markdown_to_text,
    read_text_file,
    to_speech_text,
)

DOCUMENT = """---
title: Weekly report
tags: [a, b]
---
# Weekly report

This is **bold**, _italic_ and a [link to docs](https://example.com/docs?a=1 "title").
A hard wrapped line
inside one paragraph.

## Lists

- first item with `TTS_NUM_STEP=16`
* second item
- [ ] todo
- [x] done

1. step one
2. step two

> A quote.

| Month | Value |
|-------|------:|
| Jan   | 100   |
| Feb   | 200   |

```python
def x():
    return "# not a heading"
```

````text
a ``` fence inside a fence
````

Inline `a<b`, a raw < sign, &amp; entity and ![chart](img.png).

---

Last ~~struck through~~ line with a note[^1]

[^1]: Note body
    continued.

<div>HTML <b>block</b><br>second line</div>
"""

EXPECTED = "\n".join([
    "Weekly report.",
    "This is bold, italic and a link to docs. A hard wrapped line inside one paragraph.",
    "Lists.",
    "first item with TTS_NUM_STEP=16. second item. todo. done.",
    "step one. step two.",
    "A quote.",
    "Month: Jan, Value: 100. Month: Feb, Value: 200.",
    "Inline a<b, a raw < sign, & entity and.",
    "Last struck through line with a note.",
    "HTML block. second line.",
])


def test_markdown_becomes_clean_sentences():
    assert markdown_to_text(DOCUMENT) == EXPECTED


@pytest.mark.parametrize("text, expected", [
    ("# Title\n\nBody", "Title.\nBody."),
    ("a * b", "a * b."),
    ("snake_case_name stays", "snake_case_name stays."),
    ("Value: <b>5</b> &amp; more", "Value: 5 & more."),
    ("Line one<br>line two", "Line one. line two."),
    ("A [text][ref] alone\n\n[ref]: https://x.y", "A text alone."),
    ("Heading #", "Heading #."),
    ("Was 5 < 6 and 7 > 3.", "Was 5 < 6 and 7 > 3."),
])
def test_markdown_edge_cases(text, expected):
    assert markdown_to_text(text) == expected


def test_front_matter_is_dropped_only_when_it_is_settings():
    assert markdown_to_text("---\ntitle: x\n---\n\nBody") == "Body."
    assert markdown_to_text("+++\ntitle = \"x\"\n+++\n\nBody") == "Body."
    assert markdown_to_text("---\n\nText between rules\n\n---\n\nmore") == "Text between rules.\nmore."


def test_only_code_is_left_with_nothing_to_say():
    assert markdown_to_text("```\nprint(1)\n```") == ""


@pytest.mark.parametrize("text", [
    "# Heading", "- item", "* item", "> quote", "**bold**", "__bold__", "[text](https://x.y)",
    "| a | b |", "---", "***", "```", "~~~", "  ## Deep heading", "Text\n\n- item\n",
])
def test_markdown_is_recognised(text):
    assert looks_like_markdown(text) is True


@pytest.mark.parametrize("text", [
    "Zwykły tekst.\nDruga linia TTS_NUM_STEP=16 a<b c&d [1] 2.5",
    "1. first\n2. second",
    "Wartość 2 * 3 = 6 i 4*5",
    "an_email@example.com",
    "Cena: 5 < 6 i 7 > 3",
    "",
])
def test_plain_text_is_not_taken_for_markdown(text):
    assert looks_like_markdown(text) is False


def test_plain_text_passes_through_untouched():
    text = "First line.\nSecond   line: a<b & d [1]\n\n\n\nLast line.  "

    assert to_speech_text(text) == "First line.\nSecond   line: a<b & d [1]\n\nLast line."


def test_invisible_characters_are_removed_from_plain_text():
    text = "Word" + chr(0x200B) + "word" + chr(0x200E) + " next" + chr(0xFEFF) + chr(7) + "end" + chr(0)

    assert to_speech_text(text) == "Wordword nextend"


def test_emoji_and_symbols_have_no_spoken_form():
    text = "🎤 Aplikacja ✅ gotowa → 100% ‼️\n\n# 🚀 Tytuł\n\nZnak ± i ° oraz € 5 zostają."

    expected = "Aplikacja gotowa 100%.\nTytuł.\nZnak ± i ° oraz € 5 zostają."

    assert to_speech_text(text) == expected


def test_plain_text_emoji_are_removed_too():
    assert to_speech_text("Great job 👍 done") == "Great job done"


@pytest.mark.parametrize("text", ["🩷", "‼", "™", "©", "®", "\U0001fae0", "⌨", "⌘", "⏎"])
def test_every_symbol_class_is_removed(text):
    assert to_speech_text(f" przed {text} po") == "przed po"


def test_labels_ending_with_a_colon_get_no_period():
    text = "## ⌨ Skróty\n\n**Windows:**\n\nNVIDIA GPU\n\n**Linux:**\n\nffmpeg"

    assert markdown_to_text(text) == "Skróty.\nWindows:\nNVIDIA GPU.\nLinux:\nffmpeg."


@pytest.mark.parametrize("bullet", ["•", "‣", "▪", "·", "◦", "●"])
def test_bullet_lists_become_sentences_read_in_one_breath(bullet):
    text = f"{bullet} pierwszy punkt\n{bullet} drugi punkt\n{bullet} trzeci punkt"

    assert to_speech_text(text) == "pierwszy punkt. drugi punkt. trzeci punkt."


def test_list_items_and_table_rows_never_end_up_as_short_lines():
    text = "# Tytuł\n\n- jeden\n- dwa\n\n1. trzy\n\n| Kolumna | Wartość |\n|---|---|\n| A | 1 |\n\nPo liście."

    rendered = to_speech_text(text)

    assert rendered == "Tytuł.\njeden. dwa.\ntrzy.\nKolumna: A, Wartość: 1.\nPo liście."
    assert all(len(line) > 3 for line in rendered.split("\n"))


def test_nested_and_empty_list_items():
    assert to_speech_text("- owoc\n  - jabłko\n  - gruszka\n- \n- warzywo") == (
        "owoc. jabłko. gruszka. warzywo."
    )
    assert to_speech_text("- **Gotowe.**\n- [x] zrobione") == "Gotowe. zrobione."


def test_line_ending_with_a_closing_quote_gets_no_extra_period():
    text = '# Tytuł\n\nHe said "stop."\n\n(item three)\n\n„Koniec.”'

    assert markdown_to_text(text) == 'Tytuł.\nHe said "stop."\n(item three).\n„Koniec.”'


def test_windows_line_endings_and_markdown():
    assert to_speech_text("# Title\r\n\r\nBody **text**\r\n") == "Title.\nBody text."


class FakeClipboard:
    def __init__(self, text="", paths=None):
        self.text = text
        self.paths = paths or []

    def read_text(self):
        return self.text

    def read_file_paths(self):
        return list(self.paths)


def test_markdown_file_in_clipboard_is_read(tmp_path):
    (tmp_path / "notes.md").write_text("# Heading\n\nBody", encoding="utf-8-sig")

    assert clipboard_text(FakeClipboard("ignored", [str(tmp_path / "notes.md")])) == "# Heading\n\nBody"
    assert to_speech_text(clipboard_text(FakeClipboard(paths=[str(tmp_path / "notes.md")]))) == "Heading.\nBody."


def test_windows_1250_text_file(tmp_path):
    (tmp_path / "old.txt").write_bytes("Zażółć gęślą".encode("cp1250"))

    assert read_text_file(str(tmp_path / "old.txt")) == "Zażółć gęślą"


def test_other_files_and_multiple_paths_fall_back_to_text(tmp_path):
    (tmp_path / "song.mp3").write_bytes(b"x")
    (tmp_path / "a.md").write_text("A", encoding="utf-8")
    (tmp_path / "b.md").write_text("B", encoding="utf-8")

    assert clipboard_text(FakeClipboard("clip text", [str(tmp_path / "song.mp3")])) == "clip text"
    assert clipboard_text(FakeClipboard("clip text", [str(tmp_path / "a.md"), str(tmp_path / "b.md")])) == "clip text"
    assert read_text_file(str(tmp_path / "missing.md")) is None
