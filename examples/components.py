"""
components.py
"""

from typing import Any, Callable

from facade import (
    NATIVE_FONT_SIZE,
    AlignmentType,
    Button,
    Division,
    Element,
    JustifyType,
    ThemeColorType,
    button,
    column,
    normal,
    primary_button,
    row,
    section_header,
)


TITLE_COLUMN_PW = 296.0  # The title screen's column width.
COLUMN_PW = 290.0  # A settings row: label, gap and editor.
PANEL_SHADOW_PH = 3.0

_PANEL_PADDING_PW = 16.0


def title_button(text: str, action: Callable[[], Any]) -> Button:
    """Return a button as wide as the title column."""
    # Twice the native size keeps the pixel font crisp.
    return button(text, action, font_size=NATIVE_FONT_SIZE * 2, size=(TITLE_COLUMN_PW, 44.0))


def title_primary_button(text: str, action: Callable[[], Any]) -> Button:
    """Return a primary button as wide as the title column."""
    return primary_button(text, action, font_size=NATIVE_FONT_SIZE * 2, size=(TITLE_COLUMN_PW, 44.0))


def panel(*elements: Element, title: str | None = None) -> Division:
    """Return a read-only column for one settings section."""
    header = [section_header(title, size=(COLUMN_PW, 0.0))] if title else []
    return column(
        *header,
        *elements,
        size=(COLUMN_PW + 2 * (_PANEL_PADDING_PW + 1), 0.0),
        padding=(_PANEL_PADDING_PW, _PANEL_PADDING_PW),
        gap=(0.0, 8.0),
        background_color=ThemeColorType.SURFACE_INPUT,
        border_thickness=1,
        border_color=ThemeColorType.BORDER_DISPLAY,
        shadow_color=ThemeColorType.SHADOW,
        shadow_alpha=0xB0,
        shadow_offset=(PANEL_SHADOW_PH, PANEL_SHADOW_PH),
    )


def setting_label(text: str) -> Division:
    """Return a setting's name, drawn like a panel and wider than the editor beside it."""
    # Only inputs cast a shadow.
    return row(
        normal(text),
        size=(136.0, 22.0),
        padding=(6.0, 6.0),
        alignment=AlignmentType.CENTER,
        background_color=ThemeColorType.SURFACE_DISPLAY,
        border_thickness=1,
        border_color=ThemeColorType.BORDER_DISPLAY,
    )


def setting_row(label: str, editor: Element) -> Division:
    """Return a setting's label and the editor that changes it, side by side."""
    return row(setting_label(label), editor, gap=(6.0, 0.0), justify=JustifyType.START, alignment=AlignmentType.CENTER)
