"""
interface.py
"""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Callable

import pygame

from .assets import FontManager, ImageManager
from .elements import Button, InputField, KeyBinding, Selector, Slider, Toggle
from .manager import ElementManager, MenuManager
from .menus import Menu
from .renderer import DebugRenderer, MenuRenderer
from .theme import Theme


_POINTER_DEADZONE_PW = 8  # After a key press the pointer must travel this far before it takes focus back.
_ARROW_DIRECTIONS = {pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left", pygame.K_RIGHT: "right"}
_ACTIVATE_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)
# A modifier pressed on its own is held for the key that follows, not bound.
_MODIFIER_KEYS = (
    pygame.K_LCTRL, pygame.K_RCTRL, pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LALT, pygame.K_RALT,
    pygame.K_LGUI, pygame.K_RGUI, pygame.K_MODE, pygame.K_CAPSLOCK, pygame.K_NUMLOCK,
)
# Left and right modifiers bind as one, in this order before the key.
_MODIFIER_NAMES = (("CTRL", pygame.KMOD_CTRL), ("SHIFT", pygame.KMOD_SHIFT), ("ALT", pygame.KMOD_ALT), ("META", pygame.KMOD_GUI))
_REPEAT_KEYS = (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_BACKSPACE, pygame.K_DELETE)
_DEBUG_KEYS: dict[int, Callable[[DebugRenderer], bool]] = {
    pygame.K_F3: DebugRenderer.toggle_stats_overlay,
    pygame.K_F4: DebugRenderer.toggle_hover_border,
    pygame.K_F5: DebugRenderer.toggle_hit_rects,
}


class Interface:
    """
    A stack of menus drawn as one window-sized overlay.

    The GUI surface returned by ``render`` is the size of the window and is
    blitted at ``(0, 0)``, so mouse positions in events are used as-is. When
    no menu is open, ``render`` returns ``None`` and ``handle_event`` returns
    ``False`` for every event, leaving input to the game.
    """

    def __init__(self, size: tuple[int, int], renderer: MenuRenderer | DebugRenderer | None = None, use_hand_cursor: bool = True, repeat_delay: float = 0.4, repeat_interval: float = 0.05) -> None:
        """
        ``size`` is the window size in pixels. With ``use_hand_cursor`` the system
        cursor shows a hand over a selectable element, a text beam over an
        input field, and an arrow everywhere else. A held arrow key, Backspace,
        Delete or typed character repeats after ``repeat_delay`` seconds, then
        every ``repeat_interval`` seconds; repeats are applied in ``render``.
        ``renderer`` draws the menus and holds the theme, fonts and images. It
        defaults to a ``MenuRenderer`` with the default theme.
        """
        self.size: tuple[int, int] = (int(size[0]), int(size[1]))
        self.use_hand_cursor: bool = use_hand_cursor
        self.repeat_delay: float = repeat_delay
        self.repeat_interval: float = repeat_interval
        self._held_key: HeldKey | None = None
        self.menus: MenuManager = MenuManager()
        self.elements: ElementManager = ElementManager()
        self.renderer: MenuRenderer | DebugRenderer = renderer if renderer is not None else MenuRenderer()

        self._event_handlers: dict[int, Callable[[Menu, pygame.event.Event], bool]] = {
            pygame.MOUSEMOTION: lambda menu, event: handle_mousemotion(menu, self.renderer, event, use_hand_cursor=self.use_hand_cursor),
            pygame.MOUSEBUTTONDOWN: lambda menu, event: handle_mousebuttondown(menu, self.renderer, event),
            pygame.MOUSEBUTTONUP: lambda menu, event: handle_mousebuttonup(menu, self.renderer, event),
            pygame.MOUSEWHEEL: lambda menu, event: handle_mousewheel(menu, self.renderer, event),
            pygame.KEYDOWN: lambda menu, event: handle_keydown(menu, self.renderer, event, manager=self.menus),
            pygame.TEXTINPUT: lambda menu, event: handle_textinput(menu, self.renderer, event),
        }

    # -------------------------------------------------------------------------

    @property
    def fonts(self) -> FontManager:
        """Font registry used for ``Text.font_name`` lookups."""
        return self.renderer.fonts

    @property
    def images(self) -> ImageManager:
        """Image registry used for ``Image.image_path`` lookups."""
        return self.renderer.images

    @property
    def theme(self) -> Theme:
        """The colours menus are drawn in. Setting a different theme redraws the open menu with it."""
        return self.renderer.theme

    @theme.setter
    def theme(self, theme: Theme) -> None:
        self.renderer.theme = theme

    @property
    def scale(self) -> int:
        """How many times larger menus are drawn than their elements say. Setting a different scale redraws the open menu at it."""
        return self.renderer.scale

    @scale.setter
    def scale(self, scale: int) -> None:
        self.renderer.scale = scale

    # -------------------------------------------------------------------------

    def add(self, menu: Menu) -> None:
        """Register ``menu`` so it can later be pushed by its type."""
        self.menus.add(menu)

    def push_stack(self, menu: Menu | type[Menu]) -> None:
        """
        Open a menu on top of the stack. Pass a menu instance (registered
        automatically) or the type of a menu registered with ``add``.
        """
        if isinstance(menu, Menu):
            self.menus.add(menu)
            menu = type(menu)
        if not self.menus.has(menu):
            raise KeyError(f"Invalid {menu=}")
        self.menus.push_stack(menu)

    def pop_stack(self) -> Menu | None:
        """Close the top menu and return it, or ``None`` if none is open."""
        return self.menus.pop_stack(keep_root=False)

    def clear_stack(self) -> None:
        """Close every open menu."""
        self.menus.clear_stack()

    def top_stack(self) -> Menu | None:
        """The menu currently shown, or ``None``."""
        return self.menus.top_stack()

    @property
    def is_showing(self) -> bool:
        """Whether any menu is shown."""
        return self.menus.top_stack() is not None

    # -------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """
        Apply ``event`` to the top menu. Returns ``True`` if the GUI used the
        event, in which case the game should ignore it. With a
        ``DebugRenderer``, F3 toggles the stats overlay, F4 the hover border
        and F5 the hit rectangles, even while a field is being typed into. A
        ``VIDEORESIZE`` resizes the GUI surface and is passed on to the game.
        """
        if event.type == pygame.VIDEORESIZE:
            self.resize(event.size)
            return False
        if event.type in (pygame.KEYUP, pygame.WINDOWFOCUSLOST):
            return self._release_key(event)
        menu = self.menus.top_stack()
        handler = self._event_handlers.get(event.type)
        if menu is None or handler is None:
            return False
        if event.type == pygame.KEYDOWN and event.key in _DEBUG_KEYS and isinstance(self.renderer, DebugRenderer):
            _DEBUG_KEYS[event.key](self.renderer)
            return True

        held = self._held_key
        if event.type == pygame.KEYDOWN:
            if held is not None and held.key == event.key:
                return True  # A repeat from pygame itself, when the game turned those on. The interface times its own.
            text = event.unicode if _get_typing_field(menu) is not None and event.unicode and event.unicode.isprintable() else ""
            # A press that a key binding takes is bound once. Repeating it would then move the focus.
            is_listening = _get_listening_binding(menu) is not None
            is_used = handler(menu, event)
            is_repeating = is_used and not is_listening and (event.key in _REPEAT_KEYS or bool(text))
            self._held_key = HeldKey(event.key, event.mod, text, time.monotonic() + self.repeat_delay) if is_repeating else None
            return is_used
        if event.type == pygame.TEXTINPUT and held is not None and held.text and event.text == held.text:
            # The system repeats text on its own schedule too. Only the first press's text is used.
            if held.is_text_seen:
                return True
            held.is_text_seen = True
        return handler(menu, event)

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
        # One repeat per frame at most, so a slow frame never fires a burst.
        held.next_time = max(held.next_time + self.repeat_interval, now)
        if held.text:
            if not _get_typing_field(menu) is not None:
                self._held_key = None
                return
            handle_textinput(menu, self.renderer, pygame.event.Event(pygame.TEXTINPUT, text=held.text))
        else:
            event = pygame.event.Event(pygame.KEYDOWN, key=held.key, mod=held.mod, unicode="", scancode=0)
            handle_keydown(menu, self.renderer, event, manager=self.menus)

    def resize(self, size: tuple[int, int]) -> None:
        """Set the GUI surface size, e.g. after the window is resized."""
        self.size = (int(size[0]), int(size[1]))

    def render(self) -> pygame.Surface | None:
        """
        Return the GUI surface for the top menu, or ``None`` when no menu is
        open. A menu that paints the whole window opaquely comes back without
        per-pixel alpha, so blitting it is a plain copy; otherwise the surface
        is ``SRCALPHA`` and transparent outside the menu. The same surface is
        returned while nothing visible has changed.
        """
        menu = self.menus.top_stack()
        if menu is None:
            return None
        self._repeat_held_key(menu)
        menu = self.menus.top_stack()  # A repeated key can close the menu.
        if menu is None:
            return None
        return self.renderer.render(menu, self.size)


# -----------------------------------------------------------------------------


@dataclass
class HeldKey:
    key: int
    mod: int
    text: str  # The character it types while a field is open, or "" for a key that is replayed as a key press.
    next_time: float  # When it next repeats, on the time.monotonic clock.
    is_text_seen: bool = False  # Whether the system's text event for the first press has arrived.


def handle_mousemotion(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event, use_hand_cursor: bool = True) -> bool:
    """
    Light the selectable element under the pointer, or nothing over empty
    space. The keys' place is kept for when they are used again. Ignored until
    the pointer has moved a few pixels since the last key press, so a bumped
    mouse cannot take over from the keys.
    """
    if event.type != pygame.MOUSEMOTION:
        raise ValueError(f"Invalid {event.type=}")

    anchor = menu._key_anchor_pos
    if anchor is not None:
        if abs(event.pos[0] - anchor[0]) < _POINTER_DEADZONE_PW and abs(event.pos[1] - anchor[1]) < _POINTER_DEADZONE_PW:
            return False
        menu._key_anchor_pos = None

    element = renderer.find_selectable_at(menu, event.pos)
    busy_element = _get_typing_field(menu) or _get_listening_binding(menu)
    if use_hand_cursor:
        is_text = isinstance(element, InputField)
        _set_system_cursor(pygame.SYSTEM_CURSOR_IBEAM if is_text else pygame.SYSTEM_CURSOR_HAND if element is not None else pygame.SYSTEM_CURSOR_ARROW)

    menu.set_pointer_leading(True)
    if busy_element is not None and element is not busy_element:
        # While typing or listening, only that element is lit wherever the pointer wanders.
        menu.set_hovered(None)
        return element is not None
    menu.set_hovered(element, renderer.get_part_at(menu, element, event.pos) if element is not None else "")
    return element is not None


def handle_mousebuttondown(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event) -> bool:
    """Focus the clicked element and hold down the part under the pointer; it acts on release."""
    if event.type != pygame.MOUSEBUTTONDOWN:
        raise ValueError(f"Invalid {event.type=}")
    if getattr(event, "button", 1) != 1:
        return False

    menu._key_anchor_pos = None
    element = renderer.find_selectable_at(menu, event.pos)
    typing_field = _get_typing_field(menu)
    if typing_field is not None and element is not typing_field:
        _finish_typing(typing_field)
    listening_binding = _get_listening_binding(menu)
    if listening_binding is not None and element is not listening_binding:
        listening_binding.cancel()
    if element is None:
        return False

    # Clicking a control is choosing it, so the keys carry on from there.
    menu.select_element_by_id(element.id)
    menu.set_pointer_leading(True)
    part = renderer.get_part_at(menu, element, event.pos)
    menu.set_hovered(element, part)
    if element is typing_field:
        return True
    menu.set_pressed_part(element, part)
    return True


def handle_mousebuttonup(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event) -> bool:
    """Act on the held part if the pointer is still over it; releasing anywhere else cancels the press."""
    if event.type != pygame.MOUSEBUTTONUP:
        raise ValueError(f"Invalid {event.type=}")
    if getattr(event, "button", 1) != 1:
        return False

    pressed = menu._pressed
    menu.set_pressed_part(None)
    if pressed is None:
        return False
    element = renderer.find_selectable_at(menu, event.pos)
    if element is None or element.id != pressed[0]:
        return True
    part = renderer.get_part_at(menu, element, event.pos)
    if part == pressed[1]:
        _activate_part(menu, renderer, element, part, event.pos)
    return True


def handle_mousewheel(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event) -> bool:
    """Scroll the menu. The wheel never changes a value."""
    if event.type != pygame.MOUSEWHEEL:
        raise ValueError(f"Invalid {event.type=}")

    # TODO: Correct Implementation in MenuRenderer.
    menu._scroll += -event.y * 2.0
    return True


def handle_keydown(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event, manager: MenuManager | None = None) -> bool:
    """
    Up and Down move focus to the nearest element above or below, stopping at
    the ends. Left and Right adjust the focused element, or move focus sideways
    when it has nothing to adjust. Return activates it, Tab steps through
    elements in reading order and Escape goes back a menu. While a field is
    being typed into, the keys edit it instead, and while a key binding is
    listening, the next key press is bound.
    """
    if event.type != pygame.KEYDOWN:
        raise ValueError(f"Invalid {event.type=}")

    key = event.key
    listening_binding = _get_listening_binding(menu)
    if listening_binding is not None:
        # Every key goes to the binding, so arrows and Return can be bound too. Escape stops listening.
        if key == pygame.K_ESCAPE:
            listening_binding.cancel()
        elif key not in _MODIFIER_KEYS:
            listening_binding.bind(get_event_keys(event))
        return True
    typing_field = _get_typing_field(menu)
    if typing_field is not None:
        if _handle_typing_key(typing_field, event):
            if not typing_field.is_open:
                # Closing a field from the keyboard leaves nothing lit, however it was opened, until the pointer
                # moves or a key shows where the keys are again.
                menu.set_pointer_leading(True)
                menu.set_hovered(None)
            return True
        _finish_typing(typing_field)

    # The keys take over from where they left off, and the pointer must move a little before it can take over again.
    element = menu.get_selected_element()
    # The keys' place is hidden while the pointer leads, unless a field is being typed into, and is lost
    # from sight when the menu has been scrolled away from it.
    is_out_of_view = element is not None and not renderer.is_element_in_view(menu, element)
    was_hidden = (menu._is_pointer_leading and typing_field is None) or is_out_of_view
    menu.set_pointer_leading(False)
    menu._key_anchor_pos = pygame.mouse.get_pos()

    if key == pygame.K_ESCAPE:
        return manager is not None and manager.pop_stack() is not None
    if was_hidden and key in (*_ARROW_DIRECTIONS, pygame.K_TAB, *_ACTIVATE_KEYS):
        # The first press only finds where the keys are, scrolling up or down to it, so nothing moves or acts unseen.
        if element is not None:
            renderer.reveal_element(menu, element)
        return True
    if key in (pygame.K_UP, pygame.K_DOWN):
        _move_focus(menu, renderer, _ARROW_DIRECTIONS[key], is_wrapping=False)
        return True
    if key == pygame.K_TAB:
        menu.move_selected_by(-1 if event.mod & pygame.KMOD_SHIFT else 1, is_wrapping=False)
        selected = menu.get_selected_element()
        if selected is not None:
            renderer.reveal_element(menu, selected)
        return True
    if key in (pygame.K_LEFT, pygame.K_RIGHT):
        step = 1 if key == pygame.K_RIGHT else -1
        if not _adjust(element, step):
            _move_focus(menu, renderer, _ARROW_DIRECTIONS[key], is_wrapping=False)
        return True
    if key in _ACTIVATE_KEYS:
        _activate(element)
        return True
    return False


def handle_textinput(menu: Menu, renderer: MenuRenderer | DebugRenderer, event: pygame.event.Event) -> bool:
    """Type into the focused field, if one is open."""
    if event.type != pygame.TEXTINPUT:
        raise ValueError(f"Invalid {event.type=}")

    field = _get_typing_field(menu)
    if field is None:
        return False
    field.append(event.text)
    return True


# -----------------------------------------------------------------------------


def get_event_keys(event: pygame.event.Event) -> tuple[str, ...]:
    """
    The keys of a key press as a ``KeyBinding`` stores them, such as
    ``("CTRL", "S")``: the held modifiers in a fixed order, then the key's
    name. A modifier pressed on its own gives ``()``.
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


def _get_typing_field(menu: Menu) -> InputField | None:
    element = menu.get_selected_element()
    return element if isinstance(element, InputField) and element.is_open else None


def _get_listening_binding(menu: Menu) -> KeyBinding | None:
    element = menu.get_selected_element()
    return element if isinstance(element, KeyBinding) and element.is_listening else None


def _finish_typing(field: InputField) -> None:
    # Leaving a field saves what was typed if it is valid and throws it away if not, so nothing is left open.
    if not field.close():
        field.cancel()


def _move_focus(menu: Menu, renderer: MenuRenderer | DebugRenderer, direction: str, is_wrapping: bool) -> bool:
    element = menu.get_selected_element()
    if element is None:
        return False
    neighbour = renderer.find_neighbour(menu, element, direction, is_wrapping)
    if neighbour is None:
        # Before the first render there is no layout, so fall back to reading order.
        if renderer.get_element_rect(menu, element) is not None:
            return False
        menu.move_selected_by(1 if direction in ("down", "right") else -1, is_wrapping)
    else:
        menu.select_element_by_id(neighbour.id)
    selected = menu.get_selected_element()
    if selected is not None:
        renderer.reveal_element(menu, selected)
    return True


def _adjust(element: object, step: int) -> bool:
    # Left and Right change a value at once. Controls without one let the arrows move focus instead.
    if isinstance(element, Toggle):
        element.set_value(step > 0)
        return True
    if isinstance(element, Selector):
        element.next() if step > 0 else element.previous()
        return True
    if isinstance(element, Slider):
        element.increment() if step > 0 else element.decrement()
        return True
    return False


def _activate(element: object) -> None:
    if isinstance(element, (Button, Toggle)):
        element()
    elif isinstance(element, Selector):
        element.next(is_wrapping=True)
    elif isinstance(element, KeyBinding):
        element.listen()
    elif isinstance(element, InputField):
        element.open()


def _activate_part(menu: Menu, renderer: MenuRenderer | DebugRenderer, element: object, part: str, pos: tuple[int, int]) -> None:
    if isinstance(element, Button):
        element()
    elif isinstance(element, Toggle):
        element()
    elif isinstance(element, (Selector, Slider)) and part in ("left", "right"):
        _adjust(element, 1 if part == "right" else -1)
    elif isinstance(element, KeyBinding):
        element.listen()
    elif isinstance(element, InputField):
        element.open()


def _handle_typing_key(field: InputField, event: pygame.event.Event) -> bool:
    # Keys that edit the field. Anything else saves or cancels it and is then handled as navigation.
    key = event.key
    if key in _ACTIVATE_KEYS:
        field.close()  # An invalid buffer stays open so it can be fixed.
    elif key == pygame.K_ESCAPE:
        field.cancel()
    elif key == pygame.K_BACKSPACE:
        field.truncate()
    elif key in (pygame.K_UP, pygame.K_DOWN, pygame.K_TAB):
        return False
    return True  # Character keys arrive as text input. Their key presses are still the menu's.
