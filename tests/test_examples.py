"""
test_examples.py
"""

from enum import Enum
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))

from menus import settings_menu, start_menu  # noqa: E402

from facade import Button, Division, Input, KeyInput, Stepper, Text, TextInput  # noqa: E402


class Difficulty(Enum):
    EASY = "EASY"
    HARD = "HARD"


def settings_of(settings, sections=None):
    return settings_menu(settings, sections or {}, lambda: None)


def panels_of(menu):
    """Each panel of a settings menu as (section title or None, its label-and-editor rows)."""
    body = menu.body
    assert isinstance(body, Division)
    panels = []
    for element in body.elements:
        if not isinstance(element, Division) or not element.elements:
            continue
        # A section header is the one row in a panel that starts with its text.
        header, *rows = element.elements
        if isinstance(header, Division) and isinstance(header.elements[0], Text):
            panels.append((header.elements[0].text, rows))
        else:
            panels.append((None, element.elements))
    return panels


def editors_of(menu):
    return [editor for _, rows in panels_of(menu) for editor in (row.elements[1] for row in rows)]


def label_of(row):
    label = row.elements[0].elements[0]
    assert isinstance(label, Text)
    return label.text


def view_name_of(editor):
    """The name of the view that shows ``editor``, which tells a toggle, a selector and a slider apart."""
    assert isinstance(editor, Input) and editor.view is not None
    return getattr(editor.view, "func", editor.view).__name__


def test_261111232812_56c4521b():
    # Settings builds an editor per uppercase attribute.
    settings = SimpleNamespace(VOLUME=0.5, SPEED=2.5, LIVES=3, NAME="PLAYER", MUTED=False, DIFFICULTY=Difficulty.EASY, lowercase=1)

    editors = editors_of(settings_of(settings))

    assert [view_name_of(e) for e in editors] == ["slider_view", "text_field_view", "text_field_view", "text_field_view", "toggle_view", "selector_view"]


def test_261111232812_fee7ca1f():
    # Settings writes edits back.
    settings = SimpleNamespace(NAME="PLAYER", DIFFICULTY=Difficulty.EASY)
    name_field, difficulty, _ = settings_of(settings).get_inputs()
    assert isinstance(name_field, TextInput) and isinstance(difficulty, Stepper)

    name_field.open()
    name_field.insert("2")
    name_field.commit()
    difficulty.step(1)

    assert settings.NAME == "PLAYER2"
    assert settings.DIFFICULTY is Difficulty.HARD


def test_261112223905_3e5747fb():
    # Start selects its first button.
    started = []
    menu = start_menu(lambda: started.append(1), lambda: None, lambda: None, lambda: None)

    selected = menu.get_selected_input()
    assert isinstance(selected, Button)
    selected.press()

    assert started == [1]


def test_261113152542_da4acce3():
    # Settings slider writes edits back.
    settings = SimpleNamespace(VOLUME=0.5)
    volume, _ = settings_of(settings).get_inputs()
    assert isinstance(volume, Stepper)

    volume.step(1)

    assert settings.VOLUME == 0.6


def test_261113205941_fada16d9():
    # Settings without sections share one untitled panel.
    menu = settings_of(SimpleNamespace(A=1, B=2))

    assert [(title, len(rows)) for title, rows in panels_of(menu)] == [(None, 2)]


def test_261113205941_b198f055():
    # Settings sections panel their names in order and the rest last.
    settings = SimpleNamespace(A=1, B=2, C=3, D=4)

    menu = settings_of(settings, {"Second": ["C", "A"], "First": ["B"], "Empty": ["MISSING"]})
    panels = [(title, [label_of(row) for row in rows]) for title, rows in panels_of(menu)]

    assert panels == [("Second", ["C", "A"]), ("First", ["B"]), ("Other", ["D"])]


def test_261116225126_e2724a86():
    # Settings gave an uppercase constant with no editor, such as the sections dict, a broken input field.
    settings = SimpleNamespace(VOLUME=0.5, SECTIONS={"Audio": ["VOLUME"]})

    menu = settings_of(settings, settings.SECTIONS)

    assert [(title, [label_of(row) for row in rows]) for title, rows in panels_of(menu)] == [("Audio", ["VOLUME"])]


def test_261117000945_2c7e9a14():
    # Settings edits key tuples with a binding and colours with a swatch.
    settings = SimpleNamespace(DIFFICULTY=Difficulty.EASY, JUMP=("SPACE",), TINT="#ff6b6bff")
    editors = editors_of(settings_of(settings))
    assert [view_name_of(e) for e in editors] == ["selector_view", "key_binding_view", "color_swatch_view"]

    binding = editors[1]
    assert isinstance(binding, KeyInput)
    binding.bind(("CTRL", "J"))
    assert settings.JUMP == ("CTRL", "J")
