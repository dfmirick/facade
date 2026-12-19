"""
render_states.py
"""

import argparse
import os
from pathlib import Path
import sys
from typing import Any, Callable

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from facade import (
    METALLIC_THEME,
    InputState,
    Menu,
    MenuRenderer,
    Theme,
    button_view,
    color_swatch_view,
    key_binding_view,
    primary_button_view,
    row,
    selector_view,
    slider_view,
    text_field_view,
    toggle_view,
)

sys.path.insert(0, str(Path(__file__).parent.parent / "examples"))
from main import THEME as FELT_THEME  # noqa: E402


THEMES = {"felt": FELT_THEME, "metallic": METALLIC_THEME}

_DIFFICULTIES = ("EASY", "NORMAL", "HARD", "NIGHTMARE")
_VOLUMES = tuple(round(idx * 0.1, 10) for idx in range(11))
_IDLE = InputState()
_FOCUSED = InputState(is_selected=True)
_CHANGED = InputState(is_edited=True)


# Each element names its view, then the value and state of each column. A missing state leaves its cell empty.
# A value that is a function of the theme is drawn with that theme's colours.
type View = Callable[..., Any]
type Cell = tuple[Any | Callable[[Theme], Any], InputState]

ELEMENTS: dict[str, tuple[View, dict[str, Cell]]] = {
    "button": (
        lambda value, state: button_view(value, state, text="START"),
        {"idle": (None, _IDLE), "focused": (None, _FOCUSED)},
    ),
    "primary-button": (
        lambda value, state: primary_button_view(value, state, text="START"),
        {"idle": (None, _IDLE), "focused": (None, _FOCUSED)},
    ),
    "toggle": (
        toggle_view,
        {"idle": (0, _IDLE), "focused": (0, _FOCUSED), "changed": (1, _CHANGED)},
    ),
    "selector": (
        lambda value, state: selector_view(value, state, options=_DIFFICULTIES),
        {"idle": (1, _IDLE), "focused": (1, _FOCUSED), "changed": (3, _CHANGED)},
    ),
    "slider": (
        lambda value, state: slider_view(value, state, options=_VOLUMES),
        {"idle": (6, _IDLE), "focused": (6, _FOCUSED), "changed": (4, _CHANGED)},
    ),
    "text-field": (
        text_field_view,
        {"idle": ("PLAYER", _IDLE), "focused": ("PLAYER", _FOCUSED), "changed": ("PLAYER2", _CHANGED)},
    ),
    "color-swatch": (
        color_swatch_view,
        {
            "idle": (lambda theme: theme.primary, _IDLE),
            "focused": (lambda theme: theme.primary, _FOCUSED),
            # Half alpha shows the checkerboard through the preview.
            "changed": (lambda theme: theme.info[:7] + "80", _CHANGED),
        },
    ),
    "key-binding": (
        key_binding_view,
        {"idle": (("SPACE",), _IDLE), "focused": (("SPACE",), _FOCUSED), "changed": (("CTRL", "J"), _CHANGED)},
    ),
}


def parse_args() -> argparse.Namespace:
    """Parse the arguments."""
    parser = argparse.ArgumentParser(description="Draw each element of the site's states table with Facade.")
    parser.add_argument("--scale", type=int, default=2, help="How many screen pixels each element pixel takes.")
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "states", help="The folder that each theme's images go in.")

    args = parser.parse_args()
    check_args(args)
    return args


def check_args(args: argparse.Namespace) -> None:
    """Check the arguments."""
    if args.scale < 1:
        raise SystemExit(f"Invalid {args.scale=}")


# -----------------------------------------------------------------------------


def render_cell(renderer: MenuRenderer, view: View, value: Any, state: InputState) -> pygame.Surface:
    """Return the view of ``value`` in ``state``, cropped to what it draws."""
    if callable(value):
        value = value(renderer.theme)
    # A margin keeps the shadow inside the output.
    menu = Menu(row(view(value, state), padding=(4.0, 4.0)))
    output_surf = renderer.render(menu, (400 * renderer.scale, 60 * renderer.scale))
    return output_surf.subsurface(output_surf.get_bounding_rect()).copy()


def main() -> int:
    """Draw every cell of the states table in every theme."""
    args = parse_args()

    # Set up a hidden window, which the renderer needs.
    pygame.init()
    pygame.display.set_mode((1, 1))
    fonts_dir = Path(__file__).parent.parent / "examples" / "assets" / "fonts"

    # Draw each cell of each theme.
    for theme_name, theme in THEMES.items():
        renderer = MenuRenderer(theme, scale=args.scale)
        renderer.fonts.add_dir(str(fonts_dir))
        theme_dir = args.out / theme_name
        theme_dir.mkdir(parents=True, exist_ok=True)
        for element_name, (view, cells) in ELEMENTS.items():
            for state_name, (value, state) in cells.items():
                path = theme_dir / f"{element_name}-{state_name}.png"
                pygame.image.save(render_cell(renderer, view, value, state), str(path))
                print(path.relative_to(args.out))

    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
