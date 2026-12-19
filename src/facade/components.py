"""
components.py
"""

from __future__ import annotations

from dataclasses import replace
from functools import partial
import re
from typing import Any, Callable

from .elements import (
    NATIVE_FONT_SIZE,
    RGBA_REGEX,
    TRANSPARENT,
    AlignmentType,
    BorderStyleType,
    Button,
    Color,
    DirectionType,
    Division,
    Element,
    Input,
    InputState,
    JustifyType,
    KeyInput,
    OverflowType,
    Stepper,
    Text,
    TextInput,
    View,
    rel,
)
from .theme import ThemeColorType


# Every input box holds 8px capitals with 6px of padding and a 1px border on each side.
_INPUT_SIZE = (148.0, 22.0)
_INPUT_PADDING = (6.0, 6.0)
_INPUT_SHADOW_ALPHA = 0xB0
# A box that is split into parts keeps 3px between its border and each part.
_PART_PADDING = (3.0, 3.0)
_SIDE_BOX_PW = 40.0  # A number or a preview beside an input box. It fits "100%".
_SIDE_GAP_PW = 6.0
_CAP_PH = 8.0  # A capital at the native font size.
_WORD_GAP_PW = 8.0  # A space at the native font size.
_LINE_GAP_PH = 6.0
_HEADING_SIZES = {1: 4, 2: 2, 3: 1}  # Multiples of the native font size.


# Plain text or strings mixed with styled ``Text`` spans.
type Paragraph = str | list[str | Text]


# -----------------------------------------------------------------------------


def row(*elements: Element, **fields: Any) -> Division:
    """Return a ``Division`` that places ``elements`` side by side."""
    return Division(elements=list(elements), **{"direction": DirectionType.ROW, **fields})


def column(*elements: Element, **fields: Any) -> Division:
    """Return a ``Division`` that places ``elements`` one under another."""
    return Division(elements=list(elements), **{"direction": DirectionType.COLUMN, **fields})


def stack(*elements: Element, **fields: Any) -> Division:
    """Return a ``Division`` that layers ``elements`` at their offsets, the last one on top."""
    return Division(elements=list(elements), **{"direction": DirectionType.STACK, **fields})


def gap(pw: float = 0.0, ph: float = 0.0) -> Division:
    """Return an empty ``Division`` that takes up ``pw`` by ``ph`` pixels."""
    return Division(size=(pw, ph))


# -----------------------------------------------------------------------------


def normal(text: str, **fields: Any) -> Text:
    """Return ``text`` at the native font size."""
    return Text(text=text, **fields)


def title(text: str, **fields: Any) -> Text:
    """Return ``text`` as the largest heading."""
    return Text(text=text, **{"font_size": NATIVE_FONT_SIZE * 5, "text_color": ThemeColorType.HEADING, **fields})


def subtitle(text: str, **fields: Any) -> Text:
    """Return ``text`` on a filled band that sits under a title."""
    return Text(text=text, **{"text_color": ThemeColorType.SURFACE_INPUT, "text_background": ThemeColorType.FILL, **fields})


def heading(text: str, level: int = 1, **fields: Any) -> Text:
    """Return ``text`` as a heading at ``level`` 1, 2 or 3."""
    if level not in _HEADING_SIZES:
        raise ValueError(f"Invalid {level=}")
    multiple = _HEADING_SIZES[level]
    # The shadow falls one font pixel down and to the right.
    return Text(text=text, **{
        "font_size": NATIVE_FONT_SIZE * multiple,
        "text_color": ThemeColorType.HEADING,
        "shadow_color": ThemeColorType.HEADING_SHADOW,
        "shadow_offset": (float(multiple), float(multiple)),
        **fields,
    })


def paragraph(content: Paragraph, **fields: Any) -> Division:
    """Return ``content`` as one ``Text`` for each word in a wrapping row."""
    spans = [content] if isinstance(content, str) else content
    words = [
        normal(word) if isinstance(span, str) else replace(span, text=word)
        for span in spans
        for word in (span if isinstance(span, str) else span.text).split()
    ]
    # Each line sits on the baseline that the bottom of every ``Text`` marks.
    return row(*words, **{"gap": (_WORD_GAP_PW, _LINE_GAP_PH), "alignment": AlignmentType.END, "is_wrapping": True, **fields})


def section_header(text: str, **fields: Any) -> Division:
    """Return ``text`` followed by a rule that grows to fill the rest of the row."""
    rule = Division(size=(0.0, 2.0), grow=1.0, background_color=ThemeColorType.BORDER_DISPLAY)
    return row(normal(text, text_color=ThemeColorType.HEADING), rule, **{"gap": (6.0, 0.0), "alignment": AlignmentType.CENTER, **fields})


def bullet_list(items: list[Paragraph], **fields: Any) -> Division:
    """Return a column of ``items``, each one beside a square bullet."""
    # The margin centres the bullet on the capitals of the first line.
    rows = [
        row(
            Division(size=(4.0, 4.0), margin=(0.0, (_CAP_PH - 4.0) / 2), background_color=ThemeColorType.HEADING),
            paragraph(item, grow=1.0),
            gap=(6.0, 0.0),
        )
        for item in items
    ]
    return column(*rows, **{"gap": (0.0, 8.0), "alignment": AlignmentType.STRETCH, **fields})


def credit_list(credits: list[tuple[str, str]], **fields: Any) -> Division:
    """Return a column of ``credits``, each role joined to its name by a growing dotted leader."""
    # A dotted border as thick as the leader is tall draws a single row of dots on the baseline.
    rows = [
        row(
            normal(role, text_color=ThemeColorType.TEXT_MUTED),
            Division(size=(0.0, 2.0), grow=1.0, border_thickness=2, border_color=ThemeColorType.BORDER_DISPLAY, border_style=BorderStyleType.DOTTED),
            normal(name),
            gap=(6.0, 0.0),
            alignment=AlignmentType.END,
        )
        for role, name in credits
    ]
    return column(*rows, **{"gap": (0.0, 6.0), "alignment": AlignmentType.STRETCH, **fields})


def progress_bar(fraction: float, segment_count: int = 10, *, fill_color: Color = ThemeColorType.FILL, empty_color: Color = ThemeColorType.SURFACE_DISPLAY, **fields: Any) -> Division:
    """Return a row of ``segment_count`` segments filled up to ``fraction``."""
    filled_count = round(max(0.0, min(fraction, 1.0)) * segment_count)
    segments = [
        Division(size=(0.0, _CAP_PH), grow=1.0, background_color=fill_color if idx < filled_count else empty_color)
        for idx in range(segment_count)
    ]
    return row(*segments, **{"gap": (2.0, 0.0), **fields})


# -----------------------------------------------------------------------------


def button(text: str, action: Callable[[], Any], *, font_size: int = NATIVE_FONT_SIZE, **fields: Any) -> Button:
    """Return a ``Button`` labelled ``text`` that ``button_view`` shows."""
    return Button(action=action, view=partial(button_view, text=text, font_size=font_size), **fields)


def primary_button(text: str, action: Callable[[], Any], *, font_size: int = NATIVE_FONT_SIZE, **fields: Any) -> Button:
    """Return a ``Button`` labelled ``text`` that ``primary_button_view`` shows."""
    return Button(action=action, view=partial(primary_button_view, text=text, font_size=font_size), **fields)


def toggle(value: bool, action: Callable[[bool], Any], **fields: Any) -> Stepper:
    """Return a ``Stepper`` over ``(False, True)`` that ``toggle_view`` shows."""
    return Stepper(options=(False, True), value=int(value), action=lambda idx: action(bool(idx)), view=toggle_view, **fields)


def selector(options: tuple[str, ...], value: int, action: Callable[[int], Any], **fields: Any) -> Stepper:
    """Return a ``Stepper`` over ``options`` that ``selector_view`` shows."""
    return Stepper(options=options, value=value, action=action, view=partial(selector_view, options=options), **fields)


def slider(value: float, value_range: tuple[float, float], step: float, action: Callable[[float], Any], **fields: Any) -> Stepper:
    """Return a ``Stepper`` over ``value_range`` in steps of ``step`` that ``slider_view`` shows."""
    if step <= 0:
        raise ValueError(f"Invalid {step=}")
    low, high = value_range
    step_count = round((high - low) / step)
    # Rounding drops the error that repeated addition of ``step`` builds up.
    options = tuple(round(low + idx * step, 10) for idx in range(step_count + 1))
    value_idx = max(0, min(round((value - low) / step), step_count))
    return Stepper(options=options, value=value_idx, action=lambda idx: action(options[idx]), view=partial(slider_view, options=options), is_cycling=False, **fields)


def text_field(value: str, action: Callable[[str], Any], pattern: str | None = None, hint: str = "", **fields: Any) -> TextInput:
    """Return a ``TextInput`` over text that matches ``pattern`` that ``text_field_view`` shows."""
    return TextInput(value=value, pattern=pattern, action=action, view=partial(text_field_view, hint=hint), **fields)


def color_swatch(value: str, action: Callable[[str], Any], **fields: Any) -> TextInput:
    """Return a ``TextInput`` over ``#RRGGBBAA`` colours that ``color_swatch_view`` shows."""
    return TextInput(value=value, pattern=RGBA_REGEX, action=action, view=color_swatch_view, **fields)


def key_binding(value: tuple[str, ...], action: Callable[[tuple[str, ...]], Any], **fields: Any) -> KeyInput:
    """Return a ``KeyInput`` over key combinations that ``key_binding_view`` shows."""
    return KeyInput(value=value, action=action, view=key_binding_view, **fields)


# -----------------------------------------------------------------------------


def button_view(value: Any, state: InputState, *, text: str = "", font_size: int = NATIVE_FONT_SIZE, **fields: Any) -> Element:
    """Show a button as its label inside a bordered rect."""
    label = normal(text, font_size=font_size, text_color=ThemeColorType.PRIMARY if state.is_selected else ThemeColorType.TEXT_NORMAL)
    return _make_input_box(label, is_selected=state.is_selected, **fields)


def primary_button_view(value: Any, state: InputState, *, text: str = "", font_size: int = NATIVE_FONT_SIZE, **fields: Any) -> Element:
    """Show a button for the main action on a screen as its label over a filled bar."""
    label = normal(text, font_size=font_size, text_color=ThemeColorType.SURFACE_INPUT)
    bar_color = ThemeColorType.PRIMARY if state.is_selected else ThemeColorType.FILL
    bar = row(label, grow=1.0, justify=JustifyType.CENTER, alignment=AlignmentType.CENTER, background_color=bar_color)
    return _make_input_box(bar, is_selected=state.is_selected, **{"padding": _PART_PADDING, "alignment": AlignmentType.STRETCH, **fields})


def toggle_view(value: Any, state: InputState, **fields: Any) -> Element:
    """Show a toggle as two halves with the chosen half filled."""
    fill_color = ThemeColorType.WARNING if state.is_edited else ThemeColorType.FILL
    off_color = ThemeColorType.PRIMARY if state.is_selected else ThemeColorType.TEXT_MUTED
    halves = [
        row(
            normal(text, text_color=ThemeColorType.SURFACE_INPUT if idx == value else off_color),
            size=(rel(0.5), 0.0),
            justify=JustifyType.CENTER,
            alignment=AlignmentType.CENTER,
            background_color=fill_color if idx == value else TRANSPARENT,
        )
        for idx, text in enumerate(("FALSE", "TRUE"))
    ]
    return _make_input_box(*halves, is_selected=state.is_selected, **{"padding": _PART_PADDING, "alignment": AlignmentType.STRETCH, **fields})


def selector_view(value: Any, state: InputState, *, options: tuple[str, ...] = (), **fields: Any) -> Element:
    """Show a selector as the chosen option between a ``"previous"`` part and a ``"next"`` part."""
    option_color = ThemeColorType.WARNING if state.is_edited else ThemeColorType.TEXT_NORMAL
    option = row(normal(str(options[value]) if options else "", text_color=option_color), grow=1.0, justify=JustifyType.CENTER)
    box = _make_input_box(
        _make_arrow("<", "previous", value <= 0, state),
        option,
        _make_arrow(">", "next", value >= len(options) - 1, state),
        is_selected=state.is_selected,
        size=(_INPUT_SIZE[0] - _SIDE_GAP_PW - _SIDE_BOX_PW, _INPUT_SIZE[1]),
        padding=_PART_PADDING,
        gap=(2.0, 0.0),
    )
    # One font pixel between the two texts spaces them like one word.
    count = _make_input_box(
        normal(str(value + 1), text_color=option_color),
        normal(f"/{len(options)}", text_color=ThemeColorType.TEXT_MUTED),
        is_selected=False,
        size=(_SIDE_BOX_PW, _INPUT_SIZE[1]),
        padding=_PART_PADDING,
        gap=(1.0, 0.0),
        part="count",
    )
    return row(box, count, **{"gap": (_SIDE_GAP_PW, 0.0), **fields})


def slider_view(value: Any, state: InputState, *, options: tuple[float, ...] = (), **fields: Any) -> Element:
    """Show a slider as a ``progress_bar`` between a ``"previous"`` part and a ``"next"`` part."""
    fraction = value / (len(options) - 1) if len(options) > 1 else 0.0
    bar = progress_bar(fraction, fill_color=ThemeColorType.WARNING if state.is_edited else ThemeColorType.FILL, grow=1.0)
    box = _make_input_box(
        _make_arrow("<", "previous", value <= 0, state),
        bar,
        _make_arrow(">", "next", value >= len(options) - 1, state),
        is_selected=state.is_selected,
        size=(_INPUT_SIZE[0] - _SIDE_GAP_PW - _SIDE_BOX_PW, _INPUT_SIZE[1]),
        padding=_PART_PADDING,
        gap=(2.0, 0.0),
    )
    number_color = ThemeColorType.WARNING if state.is_edited else ThemeColorType.TEXT_NORMAL
    number = _make_input_box(normal(f"{fraction:.0%}", text_color=number_color), is_selected=False, size=(_SIDE_BOX_PW, _INPUT_SIZE[1]), padding=_PART_PADDING, part="number")
    return row(box, number, **{"gap": (_SIDE_GAP_PW, 0.0), **fields})


def text_field_view(value: Any, state: InputState, *, hint: str = "", **fields: Any) -> Element:
    """Show a text field as its draft and its cursor glyph."""
    draft = state.draft if state.is_open else value
    draft_color = ThemeColorType.DANGER if state.is_invalid else ThemeColorType.WARNING if state.is_edited else ThemeColorType.TEXT_NORMAL
    if draft or not hint:
        shown: Element = normal(draft + state.glyph, text_color=draft_color)
    else:
        # The cursor sits over the start of the hint, so that the hint never moves.
        shown = stack(normal(hint, text_color=ThemeColorType.TEXT_MUTED), normal(state.glyph, text_color=draft_color))
    prompt = normal(">", text_color=ThemeColorType.TEXT_MUTED)
    return _make_input_box(prompt, shown, is_selected=state.is_selected, **{"gap": (6.0, 0.0), "justify": JustifyType.START, **fields})


def color_swatch_view(value: Any, state: InputState, **fields: Any) -> Element:
    """Show a colour swatch as its text beside a preview over a checkerboard of small rects."""
    draft = state.draft if state.is_open else value
    preview_color = draft if re.fullmatch(RGBA_REGEX, draft) else value
    checker_colors = (ThemeColorType.SURFACE_DISPLAY, ThemeColorType.BORDER_DISPLAY)
    checker = column(*(
        row(*(Division(size=(4.0, 4.0), background_color=checker_colors[(cell_x + cell_y) % 2]) for cell_x in range(4)))
        for cell_y in range(4)
    ))
    # The preview is blended over the checkerboard, so that a translucent colour shows the squares through it.
    preview = stack(checker, Division(size=(rel(1.0), rel(1.0)), background_color=preview_color), size=(rel(1.0), rel(1.0)), overflow=OverflowType.CLIP)
    swatch = _make_input_box(preview, is_selected=False, size=(_INPUT_SIZE[1], _INPUT_SIZE[1]), padding=_PART_PADDING)
    field = text_field_view(value, state, size=(_INPUT_SIZE[0] - _SIDE_GAP_PW - _INPUT_SIZE[1], _INPUT_SIZE[1]))
    return row(swatch, field, **{"gap": (_SIDE_GAP_PW, 0.0), **fields})


def key_binding_view(value: Any, state: InputState, **fields: Any) -> Element:
    """Show a key binding as one chip for each key."""
    fill_color = ThemeColorType.DANGER if state.is_invalid else ThemeColorType.WARNING if state.is_edited else ThemeColorType.FILL
    if state.is_listening:
        # The prompt hides as clear text rather than leaving the row, so that the box keeps its size as it flashes.
        parts: list[Element] = [normal("PRESS KEYS", text_alpha=0xFF if state.is_prompt_shown else 0)]
    elif not value:
        parts = [normal("NONE", text_color=ThemeColorType.TEXT_DISABLED)]
    else:
        joiner_color = ThemeColorType.TEXT_NORMAL if fill_color is ThemeColorType.FILL else fill_color
        parts = []
        for idx, key in enumerate(value):
            if idx:
                parts.append(normal("+", text_color=joiner_color))
            parts.append(row(normal(key, text_color=ThemeColorType.SURFACE_INPUT), padding=(4.0, 3.0), background_color=fill_color))
    return _make_input_box(*parts, is_selected=state.is_selected, **{"padding": _PART_PADDING, "gap": (3.0, 0.0), **fields})


def get_default_view(element: Input) -> View:
    """Return the view that the renderer uses for ``element`` when ``element.view`` is ``None``."""
    if isinstance(element, Button):
        return button_view
    if isinstance(element, Stepper):
        return partial(selector_view, options=tuple(str(option) for option in element.options))
    if isinstance(element, TextInput):
        return text_field_view
    if isinstance(element, KeyInput):
        return key_binding_view
    raise ValueError(f"Invalid {element=}")


# -----------------------------------------------------------------------------


def _make_input_box(*elements: Element, is_selected: bool, **fields: Any) -> Division:
    # Every view draws its input in this box, with a border that lights while the input is selected.
    return row(*elements, **{
        "size": _INPUT_SIZE,
        "padding": _INPUT_PADDING,
        "justify": JustifyType.CENTER,
        "alignment": AlignmentType.CENTER,
        "background_color": ThemeColorType.SURFACE_INPUT,
        "border_thickness": 1,
        "border_color": ThemeColorType.PRIMARY if is_selected else ThemeColorType.BORDER_INPUT,
        "shadow_color": ThemeColorType.SHADOW,
        "shadow_alpha": _INPUT_SHADOW_ALPHA,
        **fields,
    })


def _make_arrow(glyph: str, part: str, is_disabled: bool, state: InputState) -> Division:
    # Under the pointer only the arrow on its side lights, and with the keys both do.
    if is_disabled:
        color = ThemeColorType.TEXT_DISABLED
    elif state.is_selected and state.part in (None, part):
        color = ThemeColorType.PRIMARY
    else:
        color = ThemeColorType.TEXT_NORMAL
    return row(normal(glyph, text_color=color), padding=_PART_PADDING, part=part)
