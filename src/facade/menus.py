"""
menus.py
"""

from __future__ import annotations

import uuid

from .elements import Division, Element, Input, InputState, KeyInput, TextInput


class Menu:
    """
    One screen of a game's interface. A menu holds one body element and the
    selection, hover and scroll state that belongs to no single element.
    """

    def __init__(self, body: Element, is_scaled: bool = True) -> None:
        """
        ``body`` is usually a ``column`` or a ``stack`` that fills the window.
        With ``is_scaled`` false, the menu ignores the renderer's scale.
        """
        self.id: str = uuid.uuid4().hex[:8]
        self.body: Element = body
        self.is_scaled: bool = is_scaled
        self._selected_idx: int = 0
        # The pointer has its own hover that never moves the keys' selection.
        self._is_pointer_leading: bool = False
        self._hovered_id: str | None = None
        self._pointer_part: str | None = None
        self._pressed: tuple[str, str | None] | None = None  # Input id and part held down.
        self._key_anchor_pos: tuple[int, int] | None = None  # The pointer position at the last key press.
        self._scroll_py_by_id: dict[str, int] = {}  # Scroll of each scrolling division.
        self._inputs_cache: list[Input] = []
        self._inputs_key: int | None = None  # The ``Element.revision`` that ``_inputs_cache`` holds.

    # -------------------------------------------------------------------------

    def get_inputs(self) -> list[Input]:
        """Return every visible input under ``body``, in reading order."""
        if self._inputs_key == Element.revision:
            return self._inputs_cache

        inputs: list[Input] = []

        def _collect(element: Element) -> None:
            if not element.is_visible:
                return
            if isinstance(element, Input):
                inputs.append(element)
            elif isinstance(element, Division):
                for child in element.elements:
                    _collect(child)

        _collect(self.body)
        self._inputs_cache, self._inputs_key = inputs, Element.revision
        return inputs

    def get_selected_input(self) -> Input | None:
        """Return the input that the keys have selected."""
        inputs = self.get_inputs()
        return inputs[self._selected_idx % len(inputs)] if inputs else None

    def get_active_input(self) -> TextInput | KeyInput | None:
        """Return the input that takes every key right now: an open text input or a listening key input."""
        element = self.get_selected_input()
        if isinstance(element, TextInput) and element.is_open:
            return element
        if isinstance(element, KeyInput) and element.is_listening:
            return element
        return None

    def get_lit_id(self) -> str | None:
        """Return the id of the input that draws as selected."""
        if self._is_pointer_leading:
            return self._hovered_id
        selected = self.get_selected_input()
        return selected.id if selected is not None else None

    def get_input_state(self, element: Input) -> InputState:
        """Return the state that ``element``'s view receives in this frame."""
        is_selected = element.id == self.get_lit_id()
        part = self._pointer_part if self._is_pointer_leading and element.id == self._hovered_id else None
        if isinstance(element, TextInput):
            draft = element.get_draft()
            # A draft that differs from the value counts as an edit before it is kept.
            return InputState(
                is_selected=is_selected or element.is_open,
                part=part,
                is_edited=element.is_edited or draft != element.value,
                is_invalid=not element.is_valid(),
                is_open=element.is_open,
                draft=draft,
                glyph=element.get_cursor_glyph(),
            )
        if isinstance(element, KeyInput):
            is_shared = bool(element.value) and any(
                other is not element and isinstance(other, KeyInput) and other.value == element.value
                for other in self.get_inputs()
            )
            return InputState(
                is_selected=is_selected or element.is_listening,
                part=part,
                is_edited=element.is_edited,
                is_invalid=is_shared,
                is_listening=element.is_listening,
                is_prompt_shown=element.is_prompt_shown(),
            )
        return InputState(is_selected=is_selected, part=part, is_edited=element.is_edited)

    def get_pressed(self) -> tuple[str, str | None] | None:
        """Return the id of the input that the pointer holds down and the part of it held, if any."""
        return self._pressed

    def get_key_anchor_pos(self) -> tuple[int, int] | None:
        """Return where the pointer was at the last key press, until the pointer moves away."""
        return self._key_anchor_pos

    def get_scroll_py(self, division: Division) -> int:
        """Return how far ``division`` has scrolled, in pixels."""
        return self._scroll_py_by_id.get(division.id, 0)

    def is_pointer_leading(self) -> bool:
        """Return whether the pointer moved after the last key press, so that its hover is lit."""
        return self._is_pointer_leading

    # -------------------------------------------------------------------------

    def select_input(self, element_id: str) -> bool:
        """Select the input with ``element_id``. Return whether one was found."""
        for idx, element in enumerate(self.get_inputs()):
            if element.id == element_id:
                self._selected_idx = idx
                return True
        return False

    def move_selection(self, offset: int, is_wrapping: bool = True) -> None:
        """Move the keys' selection ``offset`` inputs on in reading order."""
        inputs = self.get_inputs()
        if not inputs:
            return
        idx = self._selected_idx % len(inputs) + offset
        self._selected_idx = idx % len(inputs) if is_wrapping else max(0, min(idx, len(inputs) - 1))

    def set_hovered(self, element: Input | None, part: str | None = None) -> None:
        """Record the input and part that the pointer is over."""
        self._hovered_id = element.id if element is not None else None
        self._pointer_part = part if element is not None else None

    def set_pointer_leading(self, is_leading: bool) -> None:
        """Record whether the pointer moved last."""
        self._is_pointer_leading = is_leading

    def set_pressed(self, element: Input | None, part: str | None = None) -> None:
        """Record the input and part that the pointer holds down, or that it holds nothing."""
        self._pressed = (element.id, part) if element is not None else None

    def set_key_anchor_pos(self, pos: tuple[int, int] | None) -> None:
        """Record where the pointer was at a key press, so that a small bump of the mouse does not take over."""
        self._key_anchor_pos = pos

    def set_scroll_py(self, division: Division, scroll_py: int) -> None:
        """Scroll ``division`` to ``scroll_py`` pixels from its top."""
        self._scroll_py_by_id[division.id] = scroll_py
