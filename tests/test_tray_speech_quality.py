from src.infrastructure.ui.tray_icon import TrayIcon

QUALITIES = ("low", "high")


def _quality_items(tray):
    speech = next(item for item in tray._menu() if str(item.text) == "Speech")
    quality = next(item for item in speech.submenu if str(item.text) == "Speech quality")
    return list(quality.submenu)


def test_quality_menu_marks_the_current_quality_and_switches_it():
    state = {"quality": "high", "picked": []}
    tray = TrayIcon(
        on_quit=lambda: None, qualities=QUALITIES, get_quality=lambda: state["quality"],
        on_set_quality=lambda value: state.update(quality=value, picked=[value]),
    )

    items = _quality_items(tray)
    assert [str(item.text) for item in items] == ["Low", "High"]
    assert [item.checked for item in items] == [False, True]

    items[0](None)

    assert state == {"quality": "low", "picked": ["low"]}
    assert [item.checked for item in items] == [True, False]


def test_quality_menu_is_hidden_for_backends_without_speed_control():
    tray = TrayIcon(on_quit=lambda: None)

    speech = next(item for item in tray._menu() if str(item.text) == "Speech")

    assert all(str(item.text) != "Speech quality" for item in speech.submenu)
