"""
sample_menus.py
"""

from typing import Any, Callable

from facade import AlignmentType, Element, Menu, ThemeColorType, button, column, paragraph, rel, text_field, title

_PARAGRAPH = " ".join(["The quick brown fox jumps over the lazy dog."] * 12)


def selected_id(menu: Menu) -> str | None:
    """Return the id of the input that ``menu`` has selected."""
    element = menu.get_selected_input()
    return element.id if element is not None else None


def page(*elements: Element, is_scaled: bool = True, **fields: Any) -> Menu:
    """Return a menu whose body fills the window with the theme's background, as a full screen does."""
    return Menu(column(*elements, **{"size": (rel(1.0), rel(1.0)), "background_color": ThemeColorType.BACKGROUND, **fields}), is_scaled=is_scaled)


def title_menu(on_start: Callable[[], Any] = lambda: None, on_quit: Callable[[], Any] = lambda: None, is_scaled: bool = True) -> Menu:
    """Return an opaque full-window menu with a few buttons, as a start screen has."""
    return page(
        title("Title"),
        button("START", on_start, id="start"),
        button("OPTIONS", lambda: None, id="options"),
        button("QUIT", on_quit, id="quit"),
        is_scaled=is_scaled,
    )


def overlay_menu() -> Menu:
    """Return a translucent menu that leaves the game in sight, as a pause screen does."""
    return page(button("RESUME", lambda: None, id="resume"), button("EXIT", lambda: None, id="exit"), alignment=AlignmentType.CENTER, background_alpha=0xC0)


def form_menu() -> Menu:
    """Return a menu with wrapped text and a text field, for the cursor and the text cache."""
    return page(
        paragraph(_PARAGRAPH, size=(rel(1.0), 0.0)),
        text_field("PLAYER", lambda value: None, id="field"),
        button("RETURN", lambda: None, id="return"),
    )
