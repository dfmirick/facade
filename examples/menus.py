"""
menus.py
"""

from enum import Enum
import re
from typing import Any, Callable

from facade import (
    ALPHANUMERIC_REGEX,
    FLOAT_REGEX,
    INT_REGEX,
    NATIVE_FONT_SIZE,
    RGBA_REGEX,
    AlignmentType,
    Element,
    JustifyType,
    Menu,
    OverflowType,
    Text,
    TextDecorationType,
    ThemeColorType,
    bullet_list,
    button,
    color_swatch,
    column,
    credit_list,
    gap,
    heading,
    key_binding,
    normal,
    paragraph,
    primary_button,
    rel,
    section_header,
    selector,
    slider,
    text_field,
    title,
    toggle,
)

from components import COLUMN_PW, PANEL_SHADOW_PH, TITLE_COLUMN_PW, panel, setting_row, title_button, title_primary_button


# One line each at the title column's width.
_DEMO_NOTES = (
    "MENUS RENDERED FROM AN ELEMENT TREE",
    "OPTIMIZED RERENDERS FROM CONTENT CHANGES",
    "CUSTOMIZABLE THEME WITH COLOR ROLES",
    "DEBUG FUNCTIONALITY",
)

_SECTION_GAP_PH = 12.0  # Between sections, shadows included.


def start_menu(on_start: Callable[[], Any], on_settings: Callable[[], Any], on_about: Callable[[], Any], on_quit: Callable[[], Any]) -> Menu:
    """Return the start menu. One column of buttons sits centred over the table."""
    title_size = NATIVE_FONT_SIZE * 4
    # One font pixel of shadow per 14px of type.
    shadow_pw = title_size / NATIVE_FONT_SIZE
    body = column(
        title("FACADE", font_size=title_size, shadow_color=ThemeColorType.HEADING_SHADOW, shadow_offset=(shadow_pw, shadow_pw)),
        gap(ph=6.0),
        normal("AN EXAMPLE OF THE FACADE LIBRARY", text_color=ThemeColorType.TEXT_MUTED),
        gap(ph=22.0),
        title_primary_button("PLAY", on_start),
        title_button("SETTINGS", on_settings),
        title_button("ABOUT", on_about),
        title_button("QUIT", on_quit),
        gap(ph=18.0),
        section_header("INSIDE FACADE", size=(TITLE_COLUMN_PW, 0.0)),
        bullet_list(list(_DEMO_NOTES), size=(TITLE_COLUMN_PW, 0.0)),
        size=(rel(1.0), rel(1.0)),
        padding=(16.0, 16.0),
        gap=(0.0, 8.0),
        justify=JustifyType.CENTER,
        alignment=AlignmentType.CENTER,
        background_color=ThemeColorType.BACKGROUND,
        background_alpha=0xA0,  # The table shows through.
    )
    # The title screen is built at its own sizes.
    return Menu(body, is_scaled=False)


def pause_menu(on_resume: Callable[[], Any], on_restart: Callable[[], Any], on_exit: Callable[[], Any]) -> Menu:
    """
    Return the pause menu. A small bordered panel sits in the middle of the
    window, and the exit sits apart at the bottom under a header that names it.
    """
    title_size = NATIVE_FONT_SIZE * 2
    shadow_pw = title_size / NATIVE_FONT_SIZE
    pause_panel = column(
        title("PAUSED", font_size=title_size, shadow_color=ThemeColorType.HEADING_SHADOW, shadow_offset=(shadow_pw, shadow_pw)),
        gap(ph=6.0),
        button("RESUME", on_resume),
        button("RESTART", on_restart),
        gap(ph=6.0),
        section_header("TO TITLE", size=(148.0, 0.0)),  # As wide as the buttons.
        primary_button("EXIT", on_exit),
        padding=(18.0, 18.0),
        gap=(0.0, 8.0),
        alignment=AlignmentType.CENTER,
        background_color=ThemeColorType.BACKGROUND,
        background_alpha=0xE0,
        border_thickness=1,
        border_color=ThemeColorType.BORDER_DISPLAY,
    )
    body = column(
        pause_panel,
        size=(rel(1.0), rel(1.0)),
        justify=JustifyType.CENTER,
        alignment=AlignmentType.CENTER,
        background_color=ThemeColorType.BACKGROUND,
        background_alpha=0x60,  # Dims the table a little.
    )
    return Menu(body)


def settings_menu(settings: Any, sections: dict[str, list[str]], on_return: Callable[[], Any]) -> Menu:
    """
    Return the settings menu. It edits each UPPERCASE attribute of ``settings``
    in place. Each panel takes its title and its names from ``sections``.
    """

    def _pick_pattern(value: object) -> tuple[str, Callable[[str], object]]:
        if isinstance(value, int):
            return INT_REGEX, int
        if isinstance(value, float):
            return FLOAT_REGEX, float
        return ALPHANUMERIC_REGEX, str

    def _make_editor(name: str, value: Any) -> Element:
        def _apply(converted: Any) -> None:
            setattr(settings, name, converted)

        if isinstance(value, Enum):
            members = tuple(type(value))
            return selector(tuple(member.name for member in members), members.index(value), lambda idx: _apply(members[idx]))
        if isinstance(value, tuple):
            return key_binding(value, _apply)
        if isinstance(value, str) and re.fullmatch(RGBA_REGEX, value):
            return color_swatch(value.upper(), lambda text: _apply(text.upper()))
        if isinstance(value, bool):
            return toggle(value, _apply)
        if isinstance(value, float) and 0.0 <= value <= 1.0:
            return slider(value, (0.0, 1.0), 0.1, _apply)
        pattern, convert = _pick_pattern(value)
        # The pattern guarantees that ``convert`` succeeds.
        return text_field(str(value).upper(), lambda text: _apply(convert(text)), pattern=pattern, hint="[ESC]")

    # Values without an editor, such as ``SECTIONS``, are skipped.
    rows = {
        name: setting_row(name.replace("_", " "), _make_editor(name, value))
        for name, value in vars(settings).items()
        if name.isupper() and isinstance(value, (bool, int, float, str, Enum, tuple))
    }
    groups: list[tuple[str | None, list[str]]] = [(header, [name for name in names if name in rows]) for header, names in sections.items()]
    placed = {name for _, names in groups for name in names}
    leftover = [name for name in rows if name not in placed]
    if leftover:
        groups.append(("Other" if groups else None, leftover))

    page_heading = heading("Settings", level=2, text_decorations=TextDecorationType.UNDERLINE)
    # Each gap includes the shadow above it.
    elements: list[Element] = [page_heading, gap(ph=_SECTION_GAP_PH + page_heading.shadow_offset[1])]
    for header, names in groups:
        if names:
            elements += [panel(*(rows[name] for name in names), title=header), gap(ph=_SECTION_GAP_PH + PANEL_SHADOW_PH)]
    elements.append(button("RETURN", on_return))

    body = column(
        *elements,
        size=(rel(1.0), rel(1.0)),
        padding=(16.0, 16.0),
        justify=JustifyType.CENTER,
        alignment=AlignmentType.CENTER,
        overflow=OverflowType.SCROLL,  # Taller than a small window.
        background_color=ThemeColorType.BACKGROUND,
    )
    return Menu(body)


def about_menu(on_return: Callable[[], Any]) -> Menu:
    """Return the about menu. A centred heading, one panel for each section and a centred button sit evenly spaced."""

    def _emphasis(text: str) -> Text:
        return normal(text, text_color=ThemeColorType.HEADING)

    # Paragraphs sit one blank line apart.
    intro = column(
        paragraph("This demo is a ball bouncing around the window, with every menu drawn over it by facade, a menu library for pygame.", size=(COLUMN_PW, 0.0)),
        paragraph(
            [
                "Open", _emphasis("Settings"), "to change the game's values while it runs, or press", _emphasis("Esc"), "during play to pause.",
                normal("The ball stops while a menu is open.", text_color=ThemeColorType.TEXT_MUTED),
            ],
            size=(COLUMN_PW, 0.0),
        ),
        gap=(0.0, 14.0),
    )
    controls = bullet_list(
        [
            ["Move with the", _emphasis("arrow keys"), "or the mouse."],
            ["Press", _emphasis("Return"), "to choose, or to edit a value and then keep it."],
            ["Press", _emphasis("Left"), "and", _emphasis("Right"), "to change a value."],
            ["Press", _emphasis("Esc"), "to go back."],
            ["Press", _emphasis("F3"), "to", _emphasis("F5"), "for debug overlays."],
        ],
        size=(COLUMN_PW, 0.0),
    )
    credits = credit_list([("Font", "Brian Kent"), ("Menus", "facade"), ("Engine", "pygame-ce")], size=(COLUMN_PW, 0.0))

    page_heading = heading("About", level=2, text_decorations=TextDecorationType.UNDERLINE)
    after_panel_ph = _SECTION_GAP_PH + PANEL_SHADOW_PH
    body = column(
        page_heading,
        gap(ph=_SECTION_GAP_PH + page_heading.shadow_offset[1]),
        panel(intro),
        gap(ph=after_panel_ph),
        panel(controls, title="Controls"),
        gap(ph=after_panel_ph),
        panel(credits, title="Credits"),
        gap(ph=after_panel_ph),
        button("RETURN", on_return),
        size=(rel(1.0), rel(1.0)),
        padding=(16.0, 16.0),
        justify=JustifyType.CENTER,
        alignment=AlignmentType.CENTER,
        overflow=OverflowType.SCROLL,
        background_color=ThemeColorType.BACKGROUND,
    )
    return Menu(body)
