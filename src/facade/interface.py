"""
interface.py
"""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Callable

import pygame

from .assets import FontManager, ImageManager
from .elements import Button, Input, KeyInput, Stepper, TextInput
from .menus import Menu
from .renderer import DebugRenderer, MenuRenderer
from .theme import Theme


_POINTER_DEADZONE_PW = 8  # Pointer travel that takes the selection back from the keys.
_WHEEL_STEP_PH = 24  # Scroll for one notch of the wheel, before the scale.
_ARROW_DIRECTIONS = {pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left", pygame.K_RIGHT: "right"}
_ACTIVATE_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)
# A modifier alone is never bound.
_MODIFIER_KEYS = (
    pygame.K_LCTRL, pygame.K_RCTRL, pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LALT, pygame.K_RALT,
    pygame.K_LGUI, pygame.K_RGUI, pygame.K_MODE, pygame.K_CAPSLOCK, pygame.K_NUMLOCK,
)
# Left and right modifiers bind as one, in this order.
_MODIFIER_NAMES = (("CTRL", pygame.KMOD_CTRL), ("SHIFT", pygame.KMOD_SHIFT), ("ALT", pygame.KMOD_ALT), ("META", pygame.KMOD_GUI))
_REPEAT_KEYS = (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_BACKSPACE, pygame.K_DELETE)
_DEBUG_KEYS: dict[int, Callable[[DebugRenderer], bool]] = {
    pygame.K_F3: DebugRenderer.toggle_stats_overlay,
    pygame.K_F4: DebugRenderer.toggle_hover_border,
    pygame.K_F5: DebugRenderer.toggle_hit_rects,
}


# -----------------------------------------------------------------------------


class Interface:
    """
    A stack of menus drawn as one window-sized overlay. The game blits what
    ``render`` returns at ``(0, 0)``. With no menu open, ``render`` returns
    ``None`` and ``handle_event`` returns ``False``.
    """

    def __init__(self, size: tuple[int, int], renderer: MenuRenderer | DebugRenderer | None = None, use_hand_cursor: bool = True, repeat_delay: float = 0.4, repeat_interval: float = 0.05) -> None:
        """
        ``size`` is the window size in pixels. ``renderer`` holds the theme,
        fonts and images. A held key repeats after ``repeat_delay`` seconds.
        It then repeats every ``repeat_interval`` seconds.
        """
        self.size: tuple[int, int] = (int(size[0]), int(size[1]))
        self.renderer: MenuRenderer | DebugRenderer = renderer if renderer is not None else MenuRenderer()
        self.use_hand_cursor: bool = use_hand_cursor
        self.repeat_delay: float = repeat_delay
        self.repeat_interval: float = repeat_interval
        self._stack: list[Menu] = []
        self._held_key: HeldKey | None = None

    # -------------------------------------------------------------------------

    @property
    def fonts(self) -> FontManager:
        """The font registry that ``Text.font_name`` names a font in."""
        return self.renderer.fonts

    @property
    def images(self) -> ImageManager:
        """The image registry that ``Image.image_name`` names a picture in."""
        return self.renderer.images

    @property
    def theme(self) -> Theme:
        """The colours that menus are drawn in."""
        return self.renderer.theme

    @theme.setter
    def theme(self, theme: Theme) -> None:
        self.renderer.theme = theme

    @property
    def scale(self) -> int:
        """How many times larger menus are drawn than their elements say."""
        return self.renderer.scale

    @scale.setter
    def scale(self, scale: int) -> None:
        self.renderer.scale = scale

    @property
    def is_showing(self) -> bool:
        """Whether a menu is on screen."""
        return bool(self._stack)

    # -------------------------------------------------------------------------

    def push_stack(self, menu: Menu) -> None:
        """Open ``menu`` on top of the stack."""
        self._stack.append(menu)

    def pop_stack(self, is_keeping_root: bool = False) -> Menu | None:
        """Close the top menu and return it. With ``is_keeping_root``, the bottom menu stays open."""
        if not self._stack or (is_keeping_root and len(self._stack) == 1):
            return None
        return self._stack.pop()

    def clear_stack(self) -> None:
        """Close every menu."""
        self._stack.clear()

    def top_stack(self) -> Menu | None:
        """Return the menu on top of the stack."""
        return self._stack[-1] if self._stack else None

    def depth_stack(self) -> int:
        """Return how many menus are open."""
        return len(self._stack)

    # -------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """
        Apply ``event`` to the top menu. Return whether the menu used it. An
        Escape that the menu does not use closes the top menu, unless it is
        the only one. A ``VIDEORESIZE`` resizes the output and returns false.
        """
        if event.type == pygame.VIDEORESIZE:
            self.resize(event.size)
            return False
        if event.type in (pygame.KEYUP, pygame.WINDOWFOCUSLOST):
            return self._release_key(event)
        menu = self.top_stack()
        if menu is None:
            return False
        if event.type == pygame.KEYDOWN and event.key in _DEBUG_KEYS and isinstance(self.renderer, DebugRenderer):
            _DEBUG_KEYS[event.key](self.renderer)
            return True

        held = self._held_key
        if event.type == pygame.KEYDOWN:
            # The interface times its own repeats, so that a repeat that pygame sends is used up here.
            if held is not None and held.key == event.key:
                return True
            active = menu.get_active_input()
            text = event.unicode if isinstance(active, TextInput) and event.unicode and event.unicode.isprintable() else ""
            is_used = handle_keydown(menu, self.renderer, event)
            if not is_used and event.key == pygame.K_ESCAPE:
                is_used = self.pop_stack(is_keeping_root=True) is not None
            # A key that a key input takes is bound once, since a repeat would then move the selection.
            is_repeating = is_used and not isinstance(active, KeyInput) and (event.key in _REPEAT_KEYS or bool(text))
            self._held_key = HeldKey(event.key, event.mod, text, time.monotonic() + self.repeat_delay) if is_repeating else None
            return is_used
        if event.type == pygame.TEXTINPUT:
            # The system repeats text on a schedule of its own, so that only the first press's text is used.
            if held is not None and held.text and event.text == held.text:
                if held.is_text_seen:
                    return True
                held.is_text_seen = True
            return handle_textinput(menu, self.renderer, event)
        if event.type == pygame.MOUSEMOTION:
            return handle_mousemotion(menu, self.renderer, event, self.use_hand_cursor)
        if event.type == pygame.MOUSEBUTTONDOWN:
            return handle_mousebuttondown(menu, self.renderer, event)
        if event.type == pygame.MOUSEBUTTONUP:
            return handle_mousebuttonup(menu, self.renderer, event)
        if event.type == pygame.MOUSEWHEEL:
            return handle_mousewheel(menu, self.renderer, event)
        return False

    def resize(self, size: tuple[int, int]) -> None:
        """Change the size of the surface that ``render`` returns to the new window size."""
        self.size = (int(size[0]), int(size[1]))

    def render(self) -> pygame.Surface | None:
        """Return the top menu drawn at the window size."""
        menu = self.top_stack()
        if menu is not None:
            self._repeat_held_key(menu)
        # A repeated key can close the menu.
        menu = self.top_stack()
        return self.renderer.render(menu, self.size) if menu is not None else None

    # -------------------------------------------------------------------------

    def _release_key(self, event: pygame.event.Event) -> bool:
        held = self._held_key
        if held is None or (event.type == pygame.KEYUP and event.key != held.key):
            return False
        self._held_key = None
        return event.type == pygame.KEYUP

    def _repeat_held_key(self, menu: Menu) -> None:
        held = self._held_key
        now = time.monotonic()
        if held is None or now < held.next_time:
            return
        # One repeat per frame at most, so that a slow frame never fires a burst.
        held.next_time = max(held.next_time + self.repeat_interval, now)
        if not held.text:
            handle_keydown(menu, self.renderer, pygame.event.Event(pygame.KEYDOWN, key=held.key, mod=held.mod, unicode="", scancode=0))
        elif isinstance(menu.get_active_input(), TextInput):
            handle_textinput(menu, self.renderer, pygame.event.Event(pygame.TEXTINPUT, text=held.text))
        else:
            self._held_key = None


@dataclass
class HeldKey:
    """A key that the player holds down."""

    key: int
    mod: int
    text: str  # The character typed. Empty for a repeated key press.
    next_time: float  # On the ``time.monotonic`` clock.
    is_text_seen: bool = False  # The first press's text event has arrived.


# -----------------------------------------------------------------------------


def handle_mousemotion(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event, use_hand_cursor: bool = True) -> bool:
    """Light the input under the pointer and set the system cursor to match it."""
    if event.type != pygame.MOUSEMOTION:
        raise ValueError(f"Invalid {event.type=}")
    # A small bump of the mouse after a key press does not take the selection from the keys.
    anchor_pos = menu.get_key_anchor_pos()
    if anchor_pos is not None:
        if abs(event.pos[0] - anchor_pos[0]) < _POINTER_DEADZONE_PW and abs(event.pos[1] - anchor_pos[1]) < _POINTER_DEADZONE_PW:
            return False
        menu.set_key_anchor_pos(None)

    element, part = renderer.find_input_at(menu, event.pos) or (None, None)
    if use_hand_cursor:
        cursor = pygame.SYSTEM_CURSOR_IBEAM if isinstance(element, TextInput) else pygame.SYSTEM_CURSOR_HAND if element is not None else pygame.SYSTEM_CURSOR_ARROW
        _set_system_cursor(cursor)
    menu.set_pointer_leading(True)
    # While an input takes every key, only that input is lit, wherever the pointer goes.
    active = menu.get_active_input()
    menu.set_hovered(None if active is not None and element is not active else element, part)
    return element is not None


def handle_mousebuttondown(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event) -> bool:
    """Hold down the input and part under the pointer."""
    if event.type != pygame.MOUSEBUTTONDOWN:
        raise ValueError(f"Invalid {event.type=}")
    if getattr(event, "button", 1) != 1:
        return False
    menu.set_key_anchor_pos(None)
    element, part = renderer.find_input_at(menu, event.pos) or (None, None)
    active = menu.get_active_input()
    if active is not None and element is not active:
        _leave_input(active)
    if element is None:
        return False

    # A click chooses the input, so that the keys carry on from there.
    menu.select_input(element.id)
    menu.set_pointer_leading(True)
    menu.set_hovered(element, part)
    if element is not active:
        menu.set_pressed(element, part)
    return True


def handle_mousebuttonup(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event) -> bool:
    """Activate the held input if the pointer is still over the same part."""
    if event.type != pygame.MOUSEBUTTONUP:
        raise ValueError(f"Invalid {event.type=}")
    if getattr(event, "button", 1) != 1:
        return False
    pressed = menu.get_pressed()
    menu.set_pressed(None)
    if pressed is None:
        return False
    # A release anywhere else cancels the press.
    element, part = renderer.find_input_at(menu, event.pos) or (None, None)
    if element is not None and (element.id, part) == pressed:
        _activate(element, part)
    return True


def handle_mousewheel(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event) -> bool:
    """Scroll the innermost scroll region under the pointer."""
    if event.type != pygame.MOUSEWHEEL:
        raise ValueError(f"Invalid {event.type=}")
    # The wheel only scrolls, and never changes a value.
    step_ph = _WHEEL_STEP_PH * (renderer.scale if menu.is_scaled else 1)
    return renderer.scroll_at(menu, pygame.mouse.get_pos(), -round(event.y * step_ph))


def handle_keydown(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event) -> bool:
    """Apply a key press to the selection or to the active input."""
    if event.type != pygame.KEYDOWN:
        raise ValueError(f"Invalid {event.type=}")
    key = event.key
    active = menu.get_active_input()
    if isinstance(active, KeyInput):
        # Every key goes to the key input, so that arrows and Return can be bound too. Escape stops listening.
        if key == pygame.K_ESCAPE:
            active.cancel()
        elif key not in _MODIFIER_KEYS:
            active.bind(get_event_keys(event))
        return True
    if isinstance(active, TextInput):
        if key in (pygame.K_UP, pygame.K_DOWN, pygame.K_TAB):
            _leave_input(active)
        else:
            # An invalid draft stays open after Return, so that the player can fix it.
            if key in _ACTIVATE_KEYS:
                active.commit()
            elif key == pygame.K_ESCAPE:
                active.cancel()
            elif key == pygame.K_BACKSPACE:
                active.erase()
            # A text input that the keys close leaves nothing lit until the pointer moves or a key finds the selection.
            if not active.is_open:
                menu.set_pointer_leading(True)
                menu.set_hovered(None)
            # Characters arrive as ``TEXTINPUT`` events, so that their key presses are used up here.
            return True
    if key == pygame.K_ESCAPE:
        return False

    # The selection is hidden while the pointer leads, and lost from sight once a scroll moves it away.
    selected = menu.get_selected_input()
    is_hidden = (menu.is_pointer_leading() and active is None) or (selected is not None and not renderer.is_element_shown(menu, selected))
    menu.set_pointer_leading(False)
    menu.set_key_anchor_pos(pygame.mouse.get_pos())
    if is_hidden and key in (*_ARROW_DIRECTIONS, pygame.K_TAB, *_ACTIVATE_KEYS):
        # The first press only finds the selection, so that nothing moves or acts unseen.
        if selected is not None:
            renderer.reveal_element(menu, selected)
        return True
    if key in (pygame.K_UP, pygame.K_DOWN):
        _move_selection(menu, renderer, _ARROW_DIRECTIONS[key], is_wrapping=False)
        return True
    if key == pygame.K_TAB:
        menu.move_selection(-1 if event.mod & pygame.KMOD_SHIFT else 1, is_wrapping=False)
        selected = menu.get_selected_input()
        if selected is not None:
            renderer.reveal_element(menu, selected)
        return True
    if key in (pygame.K_LEFT, pygame.K_RIGHT):
        # Left and Right step a stepper, and move the selection sideways from any other input.
        if isinstance(selected, Stepper):
            selected.step(1 if key == pygame.K_RIGHT else -1)
        else:
            _move_selection(menu, renderer, _ARROW_DIRECTIONS[key], is_wrapping=False)
        return True
    if key in _ACTIVATE_KEYS:
        if selected is not None:
            _activate(selected, None)
        return True
    return False


def handle_textinput(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event) -> bool:
    """Type the event's text into the open text input, if there is one."""
    if event.type != pygame.TEXTINPUT:
        raise ValueError(f"Invalid {event.type=}")
    active = menu.get_active_input()
    if not isinstance(active, TextInput):
        return False
    active.insert(event.text)
    return True


def get_event_keys(event: pygame.event.Event) -> tuple[str, ...]:
    """
    Return the keys of a key press as a ``KeyInput`` keeps them, such as
    ``("CTRL", "S")``. A modifier pressed on its own gives ``()``.
    """
    if event.type != pygame.KEYDOWN:
        raise ValueError(f"Invalid {event.type=}")
    if event.key in _MODIFIER_KEYS:
        return ()
    modifiers = tuple(name for name, mask in _MODIFIER_NAMES if event.mod & mask)
    return (*modifiers, pygame.key.name(event.key).upper())


def _set_system_cursor(cursor: int) -> None:
    # A platform without system cursors is not an error.
    try:
        pygame.mouse.set_cursor(cursor)
    except pygame.error:
        pass


def _activate(element: Input, part: str | None) -> None:
    if isinstance(element, Button):
        element.press()
    elif isinstance(element, Stepper):
        # Any other part, such as a selector's count, only shows the value.
        if part == "previous":
            element.step(-1)
        elif part == "next":
            element.step(1)
        elif part is None and element.is_cycling and not element.step(1):
            element.step(-element.value)
    elif isinstance(element, TextInput):
        element.open()
    elif isinstance(element, KeyInput):
        element.listen()


def _move_selection(menu: Menu, renderer: MenuRenderer | DebugRenderer, direction: str, is_wrapping: bool) -> bool:
    selected = menu.get_selected_input()
    if selected is None:
        return False
    neighbour = renderer.find_neighbour(menu, selected, direction, is_wrapping)
    if neighbour is not None:
        menu.select_input(neighbour.id)
    elif renderer.get_element_rect(menu, selected) is None:
        # Before the first render there is no layout, so that the selection moves in reading order instead.
        menu.move_selection(1 if direction in ("down", "right") else -1, is_wrapping)
    else:
        return False
    selected = menu.get_selected_input()
    if selected is not None:
        renderer.reveal_element(menu, selected)
    return True


def _leave_input(element: TextInput | KeyInput) -> None:
    # A text input keeps a valid draft and drops an invalid one, so that nothing stays open.
    if isinstance(element, KeyInput):
        element.cancel()
    elif not element.commit():
        element.cancel()
