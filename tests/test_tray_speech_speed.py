from src.infrastructure.ui.tray_icon import TrayIcon

SPEEDS = ("0.8", "1.0", "1.5")


def _speed_items(tray):
    speech = next(item for item in tray._menu() if str(item.text) == "Speech")
    speed = next(item for item in speech.submenu if str(item.text) == "Speech speed")
    return list(speed.submenu)


def test_speed_menu_marks_the_current_speed_and_switches_it():
    state = {"speed": "1.0", "picked": []}
    tray = TrayIcon(
        on_quit=lambda: None, speeds=SPEEDS, get_speed=lambda: state["speed"],
        on_set_speed=lambda value: state.update(speed=value, picked=[value]),
    )

    items = _speed_items(tray)
    assert [str(item.text) for item in items] == ["0.8x", "1.0x", "1.5x"]
    assert [item.checked for item in items] == [False, True, False]

    items[2](None)

    assert state == {"speed": "1.5", "picked": ["1.5"]}
    assert [item.checked for item in items] == [False, False, True]


def test_speed_menu_is_hidden_for_backends_without_speed_control():
    tray = TrayIcon(on_quit=lambda: None)

    speech = next(item for item in tray._menu() if str(item.text) == "Speech")

    assert all(str(item.text) != "Speech speed" for item in speech.submenu)
