"""
test_elements.py
"""

import time

from facade import ALPHANUMERIC_REGEX, Button, Division, Stepper, TextInput, ThemeColorType, progress_bar, selector, slider, toggle
from facade.elements import _BLINK_SECONDS


def test_261111232812_f5760838():
    # A button calls its action without arguments.
    calls = []
    button = Button(action=lambda: calls.append("pressed"))

    button.press()

    assert calls == ["pressed"]


def test_261111232812_e1bf7864():
    # A toggle steps between its two values and passes each one.
    received = []
    switch = toggle(False, received.append)

    switch.step(1)
    switch.step(-1)

    assert received == [True, False]


def test_261111232812_2bcc496a():
    # A text input commits its draft once.
    received = []
    field = TextInput(action=received.append)

    field.open()
    field.insert("ab")
    field.insert("1")
    field.erase()
    field.commit()

    assert received == ["ab"]
    assert field.value == "ab"
    assert not field.is_open


def test_261111232812_cd135070():
    # A text input rejects a draft that its pattern does not match and stays open.
    received = []
    field = TextInput(pattern=ALPHANUMERIC_REGEX, action=received.append)

    field.open()
    field.insert("a b")
    field.commit()

    assert received == []
    assert field.is_open


def test_261111232812_0e17961a():
    # Cancelling a text input drops the draft.
    field = TextInput(value="OLD")

    field.open()
    field.insert("X")
    field.cancel()

    assert field.value == "OLD"
    assert field.get_draft() == "OLD"


def test_261111232812_04f94fe4():
    # A text input does not call its action when the value is unchanged.
    received = []
    field = TextInput(value="SAME", action=received.append)

    field.open()
    field.commit()

    assert received == []


def test_261111232812_4e62e685(monkeypatch):
    # The cursor of a text input blinks on a clock.
    now = [100.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    field = TextInput()

    assert field.get_cursor_glyph() == ""  # Closed.
    field.open()
    shown = field.get_cursor_glyph()
    now[0] += _BLINK_SECONDS
    hidden = field.get_cursor_glyph()

    assert (shown, hidden) == ("_", "")


def test_261111232812_eca4639a():
    # An element's repr is short.
    assert repr(Button(id="play")) == "Button(id='play')"


def test_261113152542_8bc68536():
    # A progress bar fills its fraction of the segments, clamped to the whole bar.

    def filled(bar: Division) -> int:
        return sum(segment.background_color is ThemeColorType.FILL for segment in bar.elements)

    assert filled(progress_bar(0.5)) == 5
    assert filled(progress_bar(-1.0)) == 0
    assert filled(progress_bar(2.0)) == 10
    assert filled(progress_bar(0.5, segment_count=4)) == 2


def test_261113211043_44a4210b():
    # A slider saves every step and stops at its ends.
    received = []
    volume = slider(0.0, (0.0, 0.5), 0.25, received.append)

    volume.step(1)
    volume.step(1)
    is_moved = volume.step(1)  # Already at the maximum.
    volume.step(-1)

    assert received == [0.25, 0.5, 0.25]
    assert not is_moved
    assert volume.get_option() == 0.25 and volume.is_edited


def test_261113211043_9a4f5cf7():
    # A slider at an end does not call its action.
    received = []
    volume = slider(0.0, (0.0, 1.0), 0.1, received.append)

    volume.step(-1)

    assert received == []
    assert not volume.is_edited


def test_261113211043_b1e6e0e5():
    # A toggle acts only on a change.
    received = []
    switch = toggle(False, received.append)

    switch.step(-1)
    switch.step(1)
    switch.step(1)

    assert received == [True]


def test_261113211043_d782f4f2():
    # A selector saves every step and wraps only when it is set to.
    received = []
    choice = selector(("A", "B", "C"), 0, received.append)
    for _ in range(3):
        choice.step(1)  # Stops at the last option.
    wrapping = Stepper(options=("A", "B", "C"), value=2, is_wrapping=True, action=received.append)
    wrapping.step(1)

    assert received == [1, 2, 0]
    assert choice.get_option() == "C" and wrapping.get_option() == "A"


def test_261113211043_4f9e7339():
    # Committing an invalid draft reports it and stays open.
    field = TextInput(value="OK", pattern=ALPHANUMERIC_REGEX)

    field.open()
    field.insert("!")

    assert field.commit() is False
    assert field.is_open
