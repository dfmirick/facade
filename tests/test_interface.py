"""
test_interface.py
"""

import pygame
import pytest

from facade import ALPHANUMERIC_REGEX, TRANSPARENT, DebugRenderer, Division, Interface, MenuRenderer, OverflowType, button, color_swatch, get_event_keys, key_binding, primary_button, row, selector, slider, text_field, toggle
from sample_menus import overlay_menu, page, selected_id, title_menu

SIZE = (800, 600)


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)


def tap(interface, k):
    """Press and let go of ``k``, as a real key press does. Return whether the press was used."""
    is_used = interface.handle_event(key(k))
    interface.handle_event(pygame.event.Event(pygame.KEYUP, key=k, mod=0, unicode="", scancode=0))
    return is_used


def click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1, clicks=1)


def release(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=1)


def motion(pos):
    return pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0))


def wheel(y):
    return pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=y, precise_x=0.0, precise_y=float(y), flipped=False)


def typed(text):
    return pygame.event.Event(pygame.TEXTINPUT, text=text)


def modded_key(k, mod):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=mod, unicode="", scancode=0)


def press_and_release(interface, pos, release_pos=None):
    interface.handle_event(click(pos))
    interface.render()
    interface.handle_event(release(pos if release_pos is None else release_pos))
    interface.render()


def hit_rects_of(interface):
    tree = interface.renderer._menu_tree
    assert tree is not None
    return tree.hit_rects


def rect_of(interface, element):
    """Window area of ``element`` in the last rendered layout."""
    return next(rect for hit, _, rect in hit_rects_of(interface) if hit is element)


def center_of(interface, element):
    return rect_of(interface, element).center


def body_of(menu):
    body = menu.body
    assert isinstance(body, Division)
    return body


def input_of(menu, element_id):
    return next(element for element in menu.get_inputs() if element.id == element_id)


@pytest.fixture
def interface():
    return Interface(size=SIZE, use_hand_cursor=False)


def test_261111232812_eff5b499(interface):
    # No menu means no surface and no events used.
    assert interface.render() is None
    assert tap(interface, pygame.K_RETURN) is False
    assert interface.handle_event(click((10, 10))) is False


def test_261111232812_686248a9(interface):
    # Render returns window sized transparent surface.
    interface.push_stack(overlay_menu())

    surf = interface.render()

    assert surf.get_size() == SIZE
    assert surf.get_flags() & pygame.SRCALPHA
    assert surf.get_at((SIZE[0] // 2, SIZE[1] - 1)).a == 0xC0  # Overlay's translucent background.


def test_261111232812_dccd16f7(interface):
    # Render reuses surface until something changes.
    menu = title_menu()
    interface.push_stack(menu)

    first = interface.render()
    assert interface.render() is first

    menu.move_selection(1)
    assert interface.render() is not first


def test_261111232812_b042245f(interface):
    # Return key presses selected button.
    pressed = []
    interface.push_stack(title_menu(on_start=lambda: pressed.append("start")))
    interface.render()

    assert tap(interface, pygame.K_RETURN) is True
    assert pressed == ["start"]


def test_261111232812_e46db7f3(interface):
    # Escape closes overlay but leaves root to the game.
    title = title_menu()
    interface.push_stack(title)
    interface.push_stack(overlay_menu())
    interface.render()

    assert tap(interface, pygame.K_ESCAPE) is True
    assert interface.top_stack() is title
    assert tap(interface, pygame.K_ESCAPE) is False
    assert interface.top_stack() is title


def test_261111232812_0628aa04(interface):
    # Pop can close the last menu.
    overlay = overlay_menu()
    interface.push_stack(overlay)

    assert interface.pop_stack() is overlay
    assert interface.render() is None


def test_261113211043_9a5e1f96(interface):
    # Clicking a button presses it on release.
    pressed = []
    menu = title_menu(on_quit=lambda: pressed.append("quit"))
    interface.push_stack(menu)
    interface.render()
    position = center_of(interface, input_of(menu, "quit"))

    assert interface.handle_event(click(position)) is True
    assert pressed == []  # Nothing happens until the button is let go.
    assert interface.handle_event(release(position)) is True
    assert pressed == ["quit"]


def test_261113211043_38722331(interface):
    # Releasing off the button cancels the press.
    pressed = []
    menu = title_menu(on_quit=lambda: pressed.append("quit"))
    interface.push_stack(menu)
    interface.render()

    press_and_release(interface, center_of(interface, input_of(menu, "quit")), release_pos=(SIZE[0] - 2, SIZE[1] - 2))

    assert pressed == []
    assert menu.get_pressed() is None


def test_261113211043_1d8e23bb(interface):
    # Left and right adjust at once and return leaves a slider alone.
    received = []
    interface.push_stack(page(slider(0.0, (0.0, 1.0), 0.25, received.append)))
    interface.render()

    for k in (pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_LEFT, pygame.K_RETURN):
        assert tap(interface, k) is True

    assert received == [0.25, 0.5, 0.25]


def test_261113211043_7ed082ff(interface):
    # Left and right set a toggle and step a selector.
    switch = toggle(False, lambda value: None)
    letters = selector(("A", "B", "C"), 0, lambda value: None)
    interface.push_stack(page(switch, letters))
    interface.render()

    tap(interface, pygame.K_RIGHT)
    tap(interface, pygame.K_RIGHT)  # Already true, so nothing changes.
    tap(interface, pygame.K_DOWN)
    tap(interface, pygame.K_RIGHT)
    tap(interface, pygame.K_RETURN)
    tap(interface, pygame.K_RETURN)  # Return steps forward and wraps.

    assert switch.get_option() is True
    assert letters.value == 0


def test_261113211043_158778b0(interface):
    # Up down and tab stop at the ends.
    menu = title_menu()
    interface.push_stack(menu)
    interface.render()

    tap(interface, pygame.K_UP)
    assert selected_id(menu) == "start"
    for _ in range(5):
        tap(interface, pygame.K_DOWN)
    assert selected_id(menu) == "quit"
    tap(interface, pygame.K_TAB)
    assert selected_id(menu) == "quit"


def test_261113211043_12dacc62(interface):
    # Left and right move between buttons in a row.
    left, right = button("NO", lambda: None), button("YES", lambda: None)
    below = button("BACK", lambda: None)
    menu = page(row(left, right, gap=(6.0, 0.0)), below)
    interface.push_stack(menu)
    interface.render()

    tap(interface, pygame.K_RIGHT)
    assert menu.get_selected_input() is right
    tap(interface, pygame.K_RIGHT)  # Nothing further right, and sideways moves do not wrap.
    assert menu.get_selected_input() is right
    tap(interface, pygame.K_DOWN)
    assert menu.get_selected_input() is below


def test_261113211043_3204740c():
    # Moving focus scrolls it into view.
    interface = Interface(size=(400, 120), use_hand_cursor=False)
    buttons = [button(f"B{idx}", lambda: None) for idx in range(10)]
    menu = page(*buttons, overflow=OverflowType.SCROLL)
    interface.push_stack(menu)
    interface.render()

    for _ in range(len(buttons)):
        tap(interface, pygame.K_DOWN)  # Down to the last button, far below the window.
        interface.render()

    assert menu.get_scroll_py(body_of(menu)) > 0
    assert interface.renderer.is_element_shown(menu, buttons[-1])


def test_261113211043_5854488a(interface):
    # Pointer lights what it is over and nothing over empty space.
    menu = title_menu()
    interface.push_stack(menu)
    interface.render()
    options = input_of(menu, "options")

    assert interface.handle_event(motion(center_of(interface, options))) is True
    assert menu.get_lit_id() == options.id

    assert interface.handle_event(motion((SIZE[0] - 2, SIZE[1] - 2))) is False
    assert menu.get_lit_id() is None


def test_261113211043_6a246bef(interface):
    # Moving the pointer keeps the keys place.
    menu = title_menu()
    interface.push_stack(menu)
    interface.render()
    start, options, quit_button = (input_of(menu, element_id) for element_id in ("start", "options", "quit"))
    tap(interface, pygame.K_DOWN)  # The keys are on OPTIONS.

    interface.handle_event(motion(center_of(interface, quit_button)))
    assert menu.get_lit_id() == quit_button.id
    assert menu.get_selected_input() is options

    tap(interface, pygame.K_UP)  # The first press only shows the keys are still on OPTIONS.
    assert menu.get_selected_input() is options and menu.get_lit_id() == options.id
    tap(interface, pygame.K_UP)  # Then carries on from there, not from where the pointer was.
    assert menu.get_selected_input() is start


def test_261113211043_a13a73c8(interface):
    # Clicking a control moves the keys there.
    menu = title_menu()
    interface.push_stack(menu)
    interface.render()
    quit_button = input_of(menu, "quit")

    press_and_release(interface, center_of(interface, quit_button))

    assert menu.get_selected_input() is quit_button


def test_261113211043_6e3e4cb0(interface):
    # A bumped pointer does not take over from the keys.
    menu = title_menu()
    interface.push_stack(menu)
    interface.render()
    options = input_of(menu, "options")
    tap(interface, pygame.K_DOWN)
    tap(interface, pygame.K_DOWN)
    target = center_of(interface, options)
    menu.set_key_anchor_pos(target)  # As if the pointer sat over OPTIONS when the key was pressed.

    interface.handle_event(motion((target[0] + 3, target[1])))
    assert menu.get_lit_id() != options.id
    interface.handle_event(motion((target[0] + 20, target[1])))
    assert menu.get_lit_id() == options.id


def test_261113211043_f0ebb332(interface):
    # First key after using the pointer only shows the keys place.
    pressed = []
    menu = title_menu(on_start=lambda: pressed.append("start"))
    interface.push_stack(menu)
    interface.render()
    interface.handle_event(motion(center_of(interface, input_of(menu, "options"))))
    interface.handle_event(motion((SIZE[0] - 2, SIZE[1] - 2)))

    tap(interface, pygame.K_RETURN)
    assert pressed == [] and menu.get_lit_id() == "start"
    tap(interface, pygame.K_RETURN)
    assert pressed == ["start"]


def test_261113211043_aff243de(interface, monkeypatch):
    # Held arrow repeats after a delay until let go.
    clock = [100.0]
    monkeypatch.setattr("facade.interface.time.monotonic", lambda: clock[0])
    volume = slider(0.0, (0.0, 1.0), 0.1, lambda value: None)
    interface.push_stack(page(volume))
    interface.render()

    interface.handle_event(key(pygame.K_RIGHT))
    clock[0] += interface.repeat_delay / 2
    interface.render()
    assert volume.get_option() == 0.1  # Not yet repeating.
    for _ in range(3):
        clock[0] += interface.repeat_delay
        interface.render()
    assert volume.get_option() == 0.4
    interface.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_RIGHT, mod=0))
    clock[0] += 1.0
    interface.render()
    assert volume.get_option() == 0.4


def test_261113211043_d52b7d66(interface, monkeypatch):
    # Held character and backspace repeat while typing.
    clock = [100.0]
    monkeypatch.setattr("facade.interface.time.monotonic", lambda: clock[0])
    field = text_field("AB", lambda value: None)
    interface.push_stack(page(field))
    interface.render()
    tap(interface, pygame.K_RETURN)

    interface.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_x, mod=0, unicode="x", scancode=0))
    interface.handle_event(typed("x"))
    interface.handle_event(typed("x"))  # The system's own repeat is ignored. The interface times repeats.
    clock[0] += interface.repeat_delay
    interface.render()
    assert field.get_draft() == "ABxx"
    interface.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_x, mod=0))

    interface.handle_event(key(pygame.K_BACKSPACE))
    for _ in range(2):
        clock[0] += interface.repeat_delay
        interface.render()
    assert field.get_draft() == "A"


def test_261113211043_4cd10c53(interface):
    # Clicking anywhere on a toggle flips it.
    switch = toggle(False, lambda value: None)
    interface.push_stack(page(switch))
    interface.render()
    rect = rect_of(interface, switch)

    press_and_release(interface, (rect.left + 10, rect.centery))  # On the half that is already filled.
    assert switch.get_option() is True
    press_and_release(interface, (rect.right - 10, rect.centery))
    assert switch.get_option() is False


def test_261113211043_62b9b659(interface):
    # Clicking a slider side steps it and the number does nothing.
    volume = slider(0.5, (0.0, 1.0), 0.1, lambda value: None)
    interface.push_stack(page(volume))
    interface.render()
    rect = rect_of(interface, volume)

    press_and_release(interface, (rect.left + 10, rect.centery))
    assert volume.get_option() == 0.4
    press_and_release(interface, (rect.right - 10, rect.centery))  # The number box.
    assert volume.get_option() == 0.4


def test_261113211043_9b0b1dd0(interface):
    # The wheel scrolls and never changes a value.
    volume = slider(0.5, (0.0, 1.0), 0.1, lambda value: None)
    interface.push_stack(page(volume))
    interface.render()
    interface.handle_event(motion(center_of(interface, volume)))

    interface.handle_event(wheel(1))

    assert volume.get_option() == 0.5


def test_261113211043_12ad64ea(interface):
    # Clicking a field starts typing at the end and down saves it.
    field = text_field("PLAYER", lambda value: None)
    below = button("OK", lambda: None)
    menu = page(field, below)
    interface.push_stack(menu)
    interface.render()

    press_and_release(interface, center_of(interface, field))
    assert field.is_open
    interface.handle_event(typed("x"))
    tap(interface, pygame.K_DOWN)

    assert field.value == "PLAYERx" and not field.is_open
    assert menu.get_selected_input() is below


def test_261113211043_b0b40056(interface):
    # Clicking elsewhere while typing cancels invalid text.
    field = text_field("PLAYER", lambda value: None, pattern=ALPHANUMERIC_REGEX)
    interface.push_stack(page(field))
    interface.render()
    tap(interface, pygame.K_RETURN)
    interface.handle_event(typed("!"))

    interface.handle_event(click((SIZE[0] - 2, SIZE[1] - 2)))

    assert not field.is_open and field.value == "PLAYER"


def test_261113211043_01f16e3f():
    # A key scrolls back to the keys place before moving.
    interface = Interface(size=(400, 120), use_hand_cursor=False)
    buttons = [button(f"B{idx}", lambda: None) for idx in range(10)]
    menu = page(*buttons, overflow=OverflowType.SCROLL)
    interface.push_stack(menu)
    interface.render()
    menu.set_scroll_py(body_of(menu), 200)  # Scrolled down with the wheel, past the first button.
    interface.render()
    assert not interface.renderer.is_element_shown(menu, buttons[0])

    tap(interface, pygame.K_DOWN)
    interface.render()

    assert menu.get_selected_input() is buttons[0]  # Found, not moved.
    assert interface.renderer.is_element_shown(menu, buttons[0])


def test_261113212818_49ba69cd(interface):
    # Return key presses a primary button.
    pressed = []
    interface.push_stack(page(primary_button("START", lambda: pressed.append("start"))))
    interface.render()

    assert interface.handle_event(key(pygame.K_RETURN)) is True
    assert pressed == ["start"]


def test_261113213323_d6e7d786(interface):
    # Clicking a selector side steps it and the counter does nothing.
    letters = selector(("A", "B", "C"), 1, lambda value: None)
    interface.push_stack(page(letters))
    interface.render()
    rect = rect_of(interface, letters)

    press_and_release(interface, (rect.right - 10, rect.centery))  # The counter box.
    assert letters.value == 1
    press_and_release(interface, (rect.left + 10, rect.centery))
    assert letters.value == 0


def test_261113213323_4ad884aa(interface):
    # Finishing typing with enter unlights the field until the pointer moves.
    field = text_field("PLAYER", lambda value: None)
    menu = page(field)
    interface.push_stack(menu)
    interface.render()
    position = center_of(interface, field)

    interface.handle_event(motion(position))
    press_and_release(interface, position)
    interface.handle_event(typed("x"))
    tap(interface, pygame.K_RETURN)

    assert not field.is_open and menu.get_lit_id() is None
    interface.handle_event(motion((position[0] + 1, position[1])))
    assert menu.get_lit_id() == field.id


def test_261113213323_075062ae(interface):
    # Finishing typing opened by the keys also unlights the field.
    field = text_field("PLAYER", lambda value: None)
    below = button("OK", lambda: None)
    menu = page(field, below)
    interface.push_stack(menu)
    interface.render()

    tap(interface, pygame.K_RETURN)
    interface.handle_event(typed("x"))
    tap(interface, pygame.K_RETURN)
    assert not field.is_open and menu.get_lit_id() is None

    tap(interface, pygame.K_DOWN)  # The first press only shows the keys are still on the field.
    assert menu.get_lit_id() == field.id
    tap(interface, pygame.K_DOWN)
    assert menu.get_selected_input() is below


def test_261116230922_384b3959(interface):
    # F3 to F5 toggle a debug renderer's overlays, even while typing, and are left to the game otherwise.
    field = text_field("PLAYER", lambda value: None)
    interface.push_stack(page(field))
    interface.render()
    assert tap(interface, pygame.K_F3) is False

    debug = DebugRenderer(MenuRenderer())
    interface.renderer = debug
    tap(interface, pygame.K_RETURN)
    assert field.is_open
    assert tap(interface, pygame.K_F3) and tap(interface, pygame.K_F4) and tap(interface, pygame.K_F5)
    assert debug.use_stats_overlay and debug.use_hover_border and debug.use_hit_rects
    assert field.is_open

    interface.clear_stack()
    assert tap(interface, pygame.K_F3) is False and debug.use_stats_overlay


def test_261116231626_377c2382():
    # A renderer passed to the constructor is used as-is, with its theme.
    debug = DebugRenderer(MenuRenderer())
    interface = Interface(size=(400, 120), renderer=debug, use_hand_cursor=False)
    assert interface.renderer is debug
    assert interface.theme is debug.theme
    interface.push_stack(page(button("GO", lambda: None)))
    assert interface.render() is not None
    assert tap(interface, pygame.K_F3) and debug.use_stats_overlay


def test_261117000945_2fb097ee(interface):
    # A key binding listens on Return and binds the next key with its held modifiers, ignoring a lone modifier.
    bound = []
    binding = key_binding(("SPACE",), bound.append)
    interface.push_stack(page(binding))
    interface.render()

    tap(interface, pygame.K_RETURN)
    assert binding.is_listening
    assert interface.handle_event(modded_key(pygame.K_LCTRL, pygame.KMOD_LCTRL))
    assert binding.is_listening
    assert interface.handle_event(modded_key(pygame.K_s, pygame.KMOD_LCTRL))
    assert not binding.is_listening and binding.value == ("CTRL", "S") and binding.is_edited and bound == [("CTRL", "S")]


def test_261117000945_0e3ea307(interface):
    # Escape stops a key binding listening without changing it or closing the menu, and arrows can be bound.
    binding = key_binding(("SPACE",), lambda value: None)
    menu = page(binding, button("OK", lambda: None))
    interface.push_stack(menu)
    interface.render()

    tap(interface, pygame.K_RETURN)
    assert tap(interface, pygame.K_ESCAPE)
    assert not binding.is_listening and binding.value == ("SPACE",) and not binding.is_edited
    assert interface.is_showing

    tap(interface, pygame.K_RETURN)
    tap(interface, pygame.K_DOWN)
    assert binding.value == ("DOWN",)
    assert menu.get_selected_input() is binding


def test_261117000945_9faf69b3(interface):
    # A held arrow that a key binding takes is bound once and never repeats into a focus move.
    binding = key_binding((), lambda value: None)
    interface.repeat_delay = 0.0
    interface.repeat_interval = 0.0
    menu = page(binding, button("OK", lambda: None))
    interface.push_stack(menu)
    interface.render()

    tap(interface, pygame.K_RETURN)
    interface.handle_event(key(pygame.K_DOWN))
    for _ in range(3):
        interface.render()
    assert binding.value == ("DOWN",)
    assert menu.get_selected_input() is binding


def test_261117000945_57358eda(interface):
    # Clicking elsewhere stops a key binding listening.
    binding = key_binding(("SPACE",), lambda value: None)
    other = button("OK", lambda: None)
    interface.push_stack(page(binding, other))
    interface.render()

    press_and_release(interface, center_of(interface, binding))
    assert binding.is_listening
    interface.handle_event(click(center_of(interface, other)))
    assert not binding.is_listening and binding.value == ("SPACE",)


def test_261117000945_478e3c3d():
    # Key presses read as modifiers in a fixed order and then the key, and a lone modifier reads as nothing.
    assert get_event_keys(modded_key(pygame.K_s, pygame.KMOD_RSHIFT | pygame.KMOD_LCTRL)) == ("CTRL", "SHIFT", "S")
    assert get_event_keys(key(pygame.K_SPACE)) == ("SPACE",)
    assert get_event_keys(modded_key(pygame.K_LALT, pygame.KMOD_LALT)) == ()


def test_261117000945_48bdcf8e(interface):
    # A colour swatch commits a valid colour, keeps the old one for an invalid entry, and opens when its swatch is clicked.
    saved = []
    swatch = color_swatch("#FF6B6BFF", saved.append)
    interface.push_stack(page(swatch))
    interface.render()

    def preview_color():
        # The preview is the one rect in the view with a fixed colour.
        interface.render()
        return next(
            element.background_color
            for element, owner, _ in hit_rects_of(interface)
            if owner is swatch and isinstance(element, Division) and isinstance(element.background_color, str) and element.background_color != TRANSPARENT
        )

    rect = rect_of(interface, swatch)
    press_and_release(interface, (rect.x + 4, rect.centery))
    assert swatch.is_open
    for _ in range(9):
        tap(interface, pygame.K_BACKSPACE)
    interface.handle_event(typed("#00"))
    assert preview_color() == "#FF6B6BFF"
    tap(interface, pygame.K_RETURN)
    assert swatch.is_open  # Invalid, so it stays open to be fixed.

    interface.handle_event(typed("ff0080"))
    assert preview_color() == "#00ff0080"
    tap(interface, pygame.K_RETURN)
    assert not swatch.is_open and swatch.value == "#00ff0080" and saved == ["#00ff0080"]


def test_261117000945_b5cfdfa6():
    # At scale 2 a click on a selector's next arrow stepped back, because the count box was measured unscaled.
    letters = selector(("A", "B", "C"), 1, lambda value: None)
    interface = Interface(size=SIZE, use_hand_cursor=False)
    interface.scale = 2
    menu = page(letters)
    interface.push_stack(menu)
    interface.render()

    rect = rect_of(interface, letters)
    box_pw = rect.width - (6 + 40) * 2
    # The point lies inside the next arrow, past the box's 1px border and 6px of scaled padding.
    position = (rect.x + box_pw - 12, rect.centery)
    assert interface.renderer.find_input_at(menu, position) == (letters, "next")
    press_and_release(interface, position)
    assert letters.value == 2


def test_261117143012_9c4e27a1():
    # A window resize had to be passed to ``Interface.resize`` by hand, and was missed while no menu was open.
    interface = Interface(size=SIZE)
    assert not interface.handle_event(pygame.event.Event(pygame.VIDEORESIZE, size=(640, 360), w=640, h=360))
    assert interface.size == (640, 360)
