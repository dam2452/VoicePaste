from pathlib import Path

import pytest

from src.infrastructure.system.voice_library import VoiceLibrary


class FakeNotifier:
    def __init__(self):
        self.states = []

    def update_status(self, state):
        self.states.append(state)


def _write_prompt(path: str) -> None:
    Path(path).write_bytes(b"prompt")


def test_add_list_select_delete(tmp_path):
    library = VoiceLibrary(str(tmp_path / "voices"))

    library.add("Lektor", "reference text", _write_prompt)

    assert [voice.name for voice in library.list()] == ["Lektor"]
    assert (tmp_path / "voices" / "Lektor.pt").is_file()
    assert library.get("Lektor").ref_text == "reference text"

    library.select("Lektor")
    assert library.selected() == "Lektor"

    library.delete("Lektor")

    assert library.list() == []
    assert library.selected() is None
    assert not (tmp_path / "voices" / "Lektor.pt").exists()


def test_survives_restart(tmp_path):
    first = VoiceLibrary(str(tmp_path / "voices"))
    first.add("Moje imie", "text", _write_prompt)
    first.select("Moje imie")

    second = VoiceLibrary(str(tmp_path / "voices"))

    assert second.names() == ["Moje imie"]
    assert second.selected() == "Moje imie"
    assert second.path(second.get("Moje imie")) == str(tmp_path / "voices" / "Moje imie.pt")


def test_drops_prompts_deleted_on_disk(tmp_path):
    library = VoiceLibrary(str(tmp_path / "voices"))
    library.add("Gone", "text", _write_prompt)
    (tmp_path / "voices" / "Gone.pt").unlink()

    assert library.names() == []


def test_selecting_unknown_voice_clears_selection(tmp_path):
    library = VoiceLibrary(str(tmp_path / "voices"))
    library.add("Real", "t", _write_prompt)

    library.select("Nope")

    assert library.selected() is None


def test_duplicate_and_empty_names_are_rejected(tmp_path):
    library = VoiceLibrary(str(tmp_path / "voices"))
    library.add("Lektor", "t", _write_prompt)

    with pytest.raises(ValueError, match="already exists"):
        library.add("Lektor", "t", _write_prompt)
    with pytest.raises(ValueError, match="cannot be empty"):
        library.add("   ", "t", _write_prompt)


def test_deleting_selected_voice_clears_selection(tmp_path):
    library = VoiceLibrary(str(tmp_path / "voices"))
    library.add("V", "t", _write_prompt)
    library.select("V")

    library.delete("V")

    assert library.selected() is None


def test_listing_is_stable_across_runs(tmp_path):
    library = VoiceLibrary(str(tmp_path / "voices"))
    library.add("B", "t", _write_prompt)
    library.add("A", "t", _write_prompt)

    assert VoiceLibrary(str(tmp_path / "voices")).names() == ["B", "A"]


def test_name_differing_only_by_case_is_a_duplicate(tmp_path):
    library = VoiceLibrary(str(tmp_path / "voices"))
    library.add("Lektor", "t", _write_prompt)

    with pytest.raises(ValueError, match="already exists"):
        library.add("lektor", "t", _write_prompt)


def test_polish_letters_and_unsafe_characters_in_names(tmp_path):
    library = VoiceLibrary(str(tmp_path / "voices"))

    library.add("  Robert Makłowicz:*?  ", "t", _write_prompt)

    assert library.names() == ["Robert Makłowicz___"]
