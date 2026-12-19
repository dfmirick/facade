"""
elements.py
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass, field
from enum import Enum, Flag, auto
import re
import time
from typing import Annotated, Any, Callable, ClassVar
import uuid

import pygame

from .theme import ThemeColorType


FLOAT_REGEX = r"^[+-]?(\d+(\.\d*)?|\.\d+)$"
INT_REGEX = r"^[+-]?\d+$"
LETTERS_REGEX = r"^[A-Za-z]+$"
ALPHANUMERIC_REGEX = r"^[A-Za-z0-9]+$"
RGBA_REGEX = r"^#[0-9a-fA-F]{8}$"

TRANSPARENT: RGBA = "#00000000"

# The pixel font stays crisp only at multiples of 14px.
NATIVE_FONT_SIZE: int = 14

_UNSET = object()  # Marks an attribute not yet assigned.
_BLINK_SECONDS = 0.5  # How long the cursor and the key prompt show, and then hide.


# -----------------------------------------------------------------------------


class DirectionType(Enum):
    """The way that a ``Division`` places its children. CSS calls this ``flex-direction``."""

    ROW = auto()
    COLUMN = auto()
    STACK = auto()  # Children overlap, placed by the alignment and then their offsets, later ones on top.


class JustifyType(Enum):
    """Where a ``Division`` puts its children along its direction. CSS calls this ``justify-content``."""

    START = auto()
    CENTER = auto()
    END = auto()
    SPACE_BETWEEN = auto()


class AlignmentType(Enum):
    """Where a ``Division`` puts its children across its direction. CSS calls this ``align-items``."""

    START = auto()
    CENTER = auto()
    END = auto()
    STRETCH = auto()


class OverflowType(Enum):
    """What a ``Division`` does with children that do not fit in its rect. CSS calls this ``overflow``."""

    VISIBLE = auto()
    CLIP = auto()
    SCROLL = auto()  # Clips, and scrolls up and down.


class BorderStyleType(Enum):
    """How a rect draws its border. CSS calls this ``border-style``."""

    SOLID = auto()
    DOTTED = auto()


class RotationType(Enum):
    """A quarter turn that the renderer applies to an element after layout."""

    NONE = auto()
    LEFT = auto()
    RIGHT = auto()
    UPTURNED = auto()


class TextDecorationType(Flag):
    """The decorations that a ``Text`` draws, combined with ``|``."""

    NONE = 0
    BOLD = auto()
    ITALIC = auto()
    UNDERLINE = auto()
    STRIKETHROUGH = auto()
    ANTIALIASED = auto()


RGBA = Annotated[str, f"regex:{RGBA_REGEX}"]
Color = RGBA | ThemeColorType  # A fixed colour or a theme role.
# Pixels or a ``Relative`` fraction of the parent's rect.
Measure = tuple[float, float]
# Turns an input's value and state into elements.
type View = Callable[[Any, InputState], Element]


# -----------------------------------------------------------------------------


class Relative(float):
    """A fraction of the parent's rect."""


@dataclass(frozen=True, kw_only=True)
class InputState:
    """
    Everything that a view needs besides the value. The renderer builds one
    for each input when it composes. A change of state recomposes the menu.
    """

    is_selected: bool = False  # Lit by the keys or the pointer, or taking every key.
    part: str | None = None  # The part under the pointer.
    is_edited: bool = False
    is_invalid: bool = False  # A draft that ``pattern`` rejects, or keys that another input holds.
    is_open: bool = False
    is_listening: bool = False
    draft: str = ""
    glyph: str = ""  # The cursor in this frame.
    is_prompt_shown: bool = False  # The flashing key prompt in this frame.


@dataclass(kw_only=True, repr=False)
class Element(ABC):
    """
    The base of the eight elements that the renderer draws. Every element is
    a rect with a size, margin, padding, background, border and shadow.
    """

    # Every real change raises this count and recomposes the menu.
    revision: ClassVar[int] = 0

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    size: Measure = (0.0, 0.0)  # Zero takes the content's size.
    margin: Measure = (0.0, 0.0)
    padding: Measure = (0.0, 0.0)
    offset: Measure = (0.0, 0.0)  # A position in a stack or a nudge.
    grow: float = 0.0  # Its share of the room that its line has left over, or lacks.
    rotation: RotationType = RotationType.NONE

    background_color: Color = TRANSPARENT
    background_alpha: int = 0xFF
    border_thickness: int = 0
    border_color: Color = TRANSPARENT
    border_alpha: int = 0xFF
    border_style: BorderStyleType = BorderStyleType.SOLID
    shadow_color: Color = TRANSPARENT
    shadow_alpha: int = 0x80
    shadow_offset: Measure = (3.0, 3.0)

    part: str | None = None  # Inside a view, names the part that takes clicks here.
    is_visible: bool = True

    def __repr__(self) -> str:
        return f"{type(self).__qualname__}(id={self.id!r})"

    def __setattr__(self, name: str, value: Any) -> None:
        current = self.__dict__.get(name, _UNSET)
        if current is not _UNSET and current is not value and current != value:
            Element.revision += 1
        object.__setattr__(self, name, value)


@dataclass(kw_only=True, repr=False)
class Division(Element):
    """A rect that lays out its children in a row, a column or a stack."""

    elements: list[Element] = field(default_factory=list)
    direction: DirectionType = DirectionType.COLUMN
    gap: Measure = (0.0, 0.0)
    justify: JustifyType = JustifyType.START
    alignment: AlignmentType = AlignmentType.START
    overflow: OverflowType = OverflowType.VISIBLE
    is_wrapping: bool = False  # As CSS ``flex-wrap``.


@dataclass(kw_only=True, repr=False)
class Text(Element):
    """One run of text in one style, on one line."""

    text: str = ""
    text_color: Color = ThemeColorType.TEXT_NORMAL
    text_alpha: int = 0xFF
    text_background: Color = TRANSPARENT
    text_decorations: TextDecorationType = TextDecorationType.NONE
    font_name: str = "editundo.ttf"
    font_size: int = NATIVE_FONT_SIZE


@dataclass(kw_only=True, repr=False)
class Image(Element):
    """A picture that ``Interface.images`` holds under ``image_name``."""

    image_name: str


@dataclass(kw_only=True, repr=False)
class Surface(Element):
    """
    A rect whose content the game draws. The renderer calls ``make_surf`` with
    the rect's pixel width and height in every frame. A minimap is one example.
    """

    make_surf: Callable[[int, int], pygame.Surface]


@dataclass(kw_only=True, repr=False)
class Input(Element):
    """
    The base of the four inputs, which hold a value and take events. An input
    shows through its ``view``, and an input with no ``view`` takes its default
    view from ``components.get_default_view`` when the renderer composes.
    """

    view: View | None = None
    is_edited: bool = field(default=False, init=False)


@dataclass(kw_only=True, repr=False)
class Button(Input):
    """An input that calls ``action`` when it is pressed."""

    action: Callable[[], Any] = field(default=lambda: None)

    def press(self) -> None:
        """Call ``action``."""
        self.action()


@dataclass(kw_only=True, repr=False)
class Stepper(Input):
    """
    An input that holds one of ``options`` and steps back and forth through
    them. A toggle, a selector and a slider are steppers with different views.
    """

    options: tuple[Any, ...] = ()
    value: int = 0  # An index into ``options``.
    action: Callable[[int], Any] = field(default=lambda value: None)
    is_wrapping: bool = False  # Stepping past the end returns to the start.
    is_cycling: bool = True  # Return, or a click away from the arrows, moves on and wraps to the first option.

    def get_option(self) -> Any:
        """Return the chosen option."""
        return self.options[self.value]

    def step(self, offset: int) -> bool:
        """Move the choice by ``offset`` and call ``action`` with the new index. Return whether it moved."""
        if not self.options:
            return False
        value = self.value + offset
        if self.is_wrapping:
            value %= len(self.options)
        else:
            value = max(0, min(value, len(self.options) - 1))
        if value == self.value:
            return False
        self.value = value
        self.is_edited = True
        self.action(value)
        return True


@dataclass(kw_only=True, repr=False)
class TextInput(Input):
    """An input that takes typed text that matches ``pattern``."""

    value: str = ""
    pattern: str | None = None
    action: Callable[[str], Any] = field(default=lambda value: None)
    is_open: bool = field(default=False, init=False)  # Taking keys right now.
    _draft: str = field(default="", init=False)
    _blink_time: float = field(default=0.0, init=False)  # The cursor shows first after this time.

    def open(self) -> None:
        """Start taking keys, with the value as the draft."""
        self.is_open = True
        self._draft = self.value
        self._blink_time = time.monotonic()

    def insert(self, text: str) -> None:
        """Add ``text`` at the end of the draft."""
        if self.is_open:
            self._draft += text
            self._blink_time = time.monotonic()

    def erase(self) -> None:
        """Remove the last character of the draft."""
        if self.is_open:
            self._draft = self._draft[:-1]
            self._blink_time = time.monotonic()

    def commit(self) -> bool:
        """Keep a valid draft and call ``action``. Return whether it was kept."""
        if not self.is_open:
            return True
        if not self.is_valid():
            return False
        self.is_open = False
        if self._draft != self.value:
            self.value = self._draft
            self.is_edited = True
            self.action(self.value)
        return True

    def cancel(self) -> None:
        """Drop the draft and stop taking keys."""
        self.is_open = False
        self._draft = ""

    def is_valid(self) -> bool:
        """Return whether the draft matches ``pattern``."""
        return self.pattern is None or re.fullmatch(self.pattern, self.get_draft()) is not None

    def get_draft(self) -> str:
        """Return the text being typed, or the value while closed."""
        return self._draft if self.is_open else self.value

    def get_cursor_glyph(self) -> str:
        """Return the cursor as it shows in this frame."""
        if not self.is_open:
            return ""
        return "" if int((time.monotonic() - self._blink_time) / _BLINK_SECONDS) % 2 else "_"


@dataclass(kw_only=True, repr=False)
class KeyInput(Input):
    """An input that listens for a key combination and keeps it, such as ``("CTRL", "S")``."""

    value: tuple[str, ...] = ()
    action: Callable[[tuple[str, ...]], Any] = field(default=lambda value: None)
    is_listening: bool = field(default=False, init=False)
    _blink_time: float = field(default=0.0, init=False)  # The prompt shows first after this time.

    def listen(self) -> None:
        """Start listening for the next key combination."""
        self.is_listening = True
        self._blink_time = time.monotonic()

    def bind(self, keys: tuple[str, ...]) -> bool:
        """Keep ``keys`` and call ``action``. Return whether the binding changed."""
        self.is_listening = False
        if keys == self.value:
            return False
        self.value = keys
        self.is_edited = True
        self.action(keys)
        return True

    def cancel(self) -> None:
        """Stop listening and keep the old binding."""
        self.is_listening = False

    def is_prompt_shown(self) -> bool:
        """Return whether the flashing prompt shows in this frame."""
        if not self.is_listening:
            return False
        return int((time.monotonic() - self._blink_time) / _BLINK_SECONDS) % 2 == 0


# -----------------------------------------------------------------------------


def rel(fraction: float) -> Relative:
    """Return ``fraction`` of the parent's rect as a ``Measure`` value."""
    return Relative(fraction)
