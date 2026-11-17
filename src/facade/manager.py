"""
manager.py
"""

from collections.abc import Iterator
from typing import cast

import pygame

from .elements import (
    BulletList,
    Button,
    ColorSwatch,
    CreditList,
    Division,
    Element,
    Fill,
    Gap,
    HeadingOneText,
    HeadingThreeText,
    HeadingTwoText,
    HorizontalDivision,
    Image,
    InputField,
    InteractiveElement,
    KeyBinding,
    NormalText,
    PrimaryButton,
    ProgressBar,
    SectionHeader,
    Selector,
    Slider,
    SubtitleText,
    Text,
    TextBlock,
    TitleText,
    Toggle,
    VerticalDivision,
)
from .menus import Menu


_BUILTIN_ELEMENT_TYPES: tuple[type[Element], ...] = (
    Division,
    HorizontalDivision,
    VerticalDivision,
    Gap,
    Fill,
    Text,
    NormalText,
    TitleText,
    SubtitleText,
    HeadingOneText,
    HeadingTwoText,
    HeadingThreeText,
    Image,
    TextBlock,
    BulletList,
    CreditList,
    SectionHeader,
    ProgressBar,
    InteractiveElement,
    Button,
    PrimaryButton,
    Toggle,
    Slider,
    Selector,
    KeyBinding,
    InputField,
    ColorSwatch,
)


class MenuManager:
    """Manages a push/pop stack of Menu objects."""

    def __init__(self) -> None:
        self._menus: dict[type[Menu], Menu] = {}
        self._stack: list[Menu] = []

    # -------------------------------------------------------------------------

    def add(self, menu: Menu) -> None:
        """"""
        self._menus[type(menu)] = menu

    def drop(self, menu_type: type[Menu]) -> None:
        """"""
        self._menus.pop(menu_type)

    def clear(self) -> None:
        """"""
        self._menus.clear()

    # -------------------------------------------------------------------------

    def get[T: Menu](self, menu_type: type[T]) -> T | None:
        """"""
        return cast("T | None", self._menus.get(menu_type))

    def has(self, menu_type: type[Menu]) -> bool:
        """"""
        return menu_type in self._menus

    def __iter__(self) -> Iterator[Menu]:
        """"""
        return iter(self._menus.values())

    # -------------------------------------------------------------------------

    def push_stack(self, menu_type: type[Menu]) -> None:
        """Push a menu onto the stack by its type."""
        menu = self._menus.get(menu_type)
        if menu is not None:
            self._stack.append(menu)

    def pop_stack(self, keep_root: bool = True) -> Menu | None:
        """Pop the top menu from the stack.

        With ``keep_root`` (the default) the bottom menu is never popped, so
        Escape cannot close e.g. the title screen. Pass ``keep_root=False``
        to allow emptying the stack.
        """
        if len(self._stack) > (1 if keep_root else 0):
            return self._stack.pop()
        return None

    def clear_stack(self) -> None:
        """Remove all menus from the stack."""
        self._stack.clear()

    # -------------------------------------------------------------------------

    def top_stack(self) -> Menu | None:
        """Returns the first (top) item in the stack"""
        if len(self._stack) >= 1:
            return self._stack[-1]
        return None

    def in_stack(self, menu_type: type[Menu]) -> bool:
        """Returns whether a menu of type `menu_type` is in the stack"""
        return any(type(menu) is menu_type for menu in self._stack)

    def depth_stack(self) -> int:
        """Returns the size of the stack"""
        return len(self._stack)

    def get_stack(self) -> Iterator[Menu]:
        return iter(self._stack)


class ElementManager:
    """Keeps the registry of element types that menus can be built from."""

    def __init__(self) -> None:
        self._elements: set[type[Element]] = set(_BUILTIN_ELEMENT_TYPES)

    # -------------------------------------------------------------------------

    def add(self, element_type: type[Element]) -> None:
        """"""
        self._elements.add(element_type)

    def drop(self, element_type: type[Element]) -> None:
        """"""
        self._elements.remove(element_type)

    def clear(self) -> None:
        """"""
        self._elements.clear()

    # -------------------------------------------------------------------------

    def has(self, element_type: type[Element]) -> bool:
        """"""
        return element_type in self._elements

    def __iter__(self) -> Iterator[type[Element]]:
        """"""
        return iter(self._elements)
