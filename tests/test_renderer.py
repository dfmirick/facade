"""
test_renderer.py
"""

from dataclasses import replace
from pathlib import Path
import time

import pygame

from facade import METALLIC_THEME, AlignmentType, BorderStyleType, DebugRenderer, Division, Element, Image, Input, Interface, JustifyType, Menu, MenuRenderer, OverflowType, RotationType, Surface, Text, TextDecorationType, TextInput, ThemeColorType, button, color_swatch, column, key_binding, normal, primary_button, progress_bar, rel, row, selector, slider, stack, text_field, toggle
from facade.elements import _BLINK_SECONDS
from sample_menus import form_menu, overlay_menu, page, title_menu

SIZE = (800, 600)
FONTS = Path(__file__).resolve().parents[1] / "examples" / "assets" / "fonts"
RED, BLUE = "#FF0000FF", "#0000FFFF"


def pixels(surf):
    return pygame.image.tobytes(surf, "RGBA")


def counting_recomposes(renderer):
    """Wrap the renderer's compose step and return a list counting its calls."""
    calls = []
    compose = renderer._compose_tree
    renderer._compose_tree = lambda menu, size, scale: calls.append(1) or compose(menu, size, scale)
    return calls


def drawn(color):
    """The pixel colour a colour field draws as under the metallic theme, which these tests use."""
    return pygame.Color(METALLIC_THEME.get_rgba(color))


def tree_of(renderer: MenuRenderer | DebugRenderer):
    """The tree ``renderer`` last composed, which exists once it has rendered."""
    tree = renderer._menu_tree
    assert tree is not None
    return tree


def hit_rect_of(interface, element):
    return next(rect for hit, _, rect in tree_of(interface.renderer).hit_rects if hit is element)


def texts_of(interface):
    """Every ``Text`` that the last frame drew, views included."""
    return [element for element, _, _ in tree_of(interface.renderer).hit_rects if isinstance(element, Text)]


def body_of(menu):
    body = menu.body
    assert isinstance(body, Division)
    return body


def unlit(menu):
    """Let the pointer lead over nothing, which lights no input."""
    menu.set_pointer_leading(True)
    return menu


def runs_of(surf, py, px_range, colors):
    """Lengths of consecutive runs of each colour along row ``py``, as (colour, length) pairs."""
    runs = []
    for px in px_range:
        color = surf.get_at((px, py))
        key = next((name for name, value in colors.items() if color == pygame.Color(value)), None)
        if runs and runs[-1][0] == key:
            runs[-1][1] += 1
        else:
            runs.append([key, 1])
    return [(key, length) for key, length in runs if key is not None]


def debugging(interface, **modes):
    """Wrap the interface's renderer in a ``DebugRenderer`` and return it."""
    debug = DebugRenderer(interface.renderer, **modes)
    interface.renderer = debug
    return debug


def count_pixels(surf, rect, color):
    target = drawn(color)
    return sum(surf.get_at((px, py)) == target for px in range(rect.left, rect.right) for py in range(rect.top, rect.bottom))


def bar_margins(surf, box, color):
    """Gaps between the inside of a border and the block of ``color`` within it, as left, right, top, bottom."""
    xs = [px for px in range(box.left, box.right) if surf.get_at((px, box.centery)) == color]
    ys = [py for py in range(box.top, box.bottom) if surf.get_at((box.centerx - 40, py)) == color]
    return min(xs) - box.left, box.right - 1 - max(xs), min(ys) - box.top, box.bottom - 1 - max(ys)


def test_261112003834_6667b906():
    # Composing a menu is not an edit.
    interface = Interface(size=SIZE)
    interface.push_stack(form_menu())
    version = Element.revision

    interface.render()

    assert Element.revision == version


def test_261112003834_cd7c113e():
    # Creating elements elsewhere keeps the cache.
    interface = Interface(size=SIZE)
    interface.push_stack(overlay_menu())
    first = interface.render()

    normal("score: 10")  # e.g. a game building its own elements each frame.

    assert interface.render() is first


def test_261112003834_3972aaf3():
    # Two interfaces keep their own caches.
    a, b = Interface(size=SIZE), Interface(size=SIZE)
    a.push_stack(overlay_menu())
    b.push_stack(title_menu())
    calls_a, calls_b = counting_recomposes(a.renderer), counting_recomposes(b.renderer)

    for _ in range(5):
        a.render()
        b.render()

    assert (len(calls_a), len(calls_b)) == (1, 1)


def test_261112003852_a9f9daf2(monkeypatch):
    # Open input field cursor blinks on screen.
    now = [100.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    menu = form_menu()
    field = next(e for e in menu.get_inputs() if isinstance(e, TextInput))
    interface = Interface(size=SIZE)
    interface.push_stack(menu)
    menu.select_input(field.id)
    field.open()

    shown = pixels(interface.render())
    assert interface.render() is interface.render()  # Steady while the glyph is unchanged.
    now[0] += _BLINK_SECONDS
    hidden = pixels(interface.render())

    assert shown != hidden


def test_261112003907_08d86fbc():
    # Text cache is bounded while resizing.
    interface = Interface(size=SIZE)
    interface.push_stack(form_menu())
    cache = interface.renderer._text_cache
    cache.max_bytes = 4 * 1024 * 1024

    for width in range(600, 700):
        interface.resize((width, 600))
        interface.render()

    assert cache.nbytes <= cache.max_bytes


def test_261112003947_48b42455():
    # Recomposing gives identical pixels.
    interface = Interface(size=SIZE)
    interface.push_stack(title_menu())
    first = pixels(interface.render())

    Element.revision += 1  # Force a full recompose with warm caches.

    assert pixels(interface.render()) == first


def test_261112004005_7aabfa73():
    # Menu smaller than window keeps alpha.
    interface = Interface(size=SIZE)
    interface.push_stack(Menu(column(normal("hi"), size=(rel(0.5), rel(0.5)))))

    surf = interface.render()
    assert surf is not None

    assert surf.get_flags() & pygame.SRCALPHA
    assert surf.get_at((SIZE[0] - 1, SIZE[1] - 1)).a == 0


def test_261113000952_f5cfefd6():
    # Scrolling reuses the tree.
    interface = Interface(size=(800, 120))
    body = column(*(normal(f"line {i}") for i in range(20)), size=(rel(1.0), rel(1.0)), overflow=OverflowType.SCROLL)
    menu = Menu(body)
    interface.push_stack(menu)
    calls = counting_recomposes(interface.renderer)
    first = pixels(interface.render())

    menu.set_scroll_py(body, 50)
    scrolled = pixels(interface.render())

    assert scrolled != first
    assert len(calls) == 1


def test_261113000952_7c5ab7f9():
    # Element in a stack is hit where it is aligned.
    marker = normal("x")
    interface = Interface(size=SIZE)
    interface.push_stack(Menu(stack(marker, size=(rel(1.0), rel(1.0)), alignment=AlignmentType.END)))
    interface.render()

    assert hit_rect_of(interface, marker).bottomright == SIZE


def test_261113000952_42a63b53():
    # Offset moves the box.
    def placed(offset):
        go = button("GO", lambda: None, offset=offset)
        interface = Interface(size=SIZE)
        interface.push_stack(page(go))
        interface.render()
        return hit_rect_of(interface, go)

    plain, moved = placed((0.0, 0.0)), placed((10.0, 5.0))

    assert (moved.x, moved.y, moved.size) == (plain.x + 10, plain.y + 5, plain.size)


def test_261113150544_46856ca9():
    # Debug renderer with no mode returns the wrapped output.
    interface = Interface(size=SIZE)
    interface.push_stack(title_menu())
    debug = debugging(interface)

    assert interface.render() is tree_of(debug.renderer).canvas_surf


def test_261113150544_2770d620():
    # Debug modes leave the wrapped output and cache alone.
    interface = Interface(size=SIZE)
    menu = title_menu()
    interface.push_stack(menu)
    debug = debugging(interface, use_stats_overlay=True, use_hover_border=True, use_hit_rects=True)
    clean = pixels(debug.renderer.render(menu, SIZE))
    calls = counting_recomposes(debug.renderer)

    shown = interface.render()
    interface.render()

    assert pixels(tree_of(debug.renderer).canvas_surf) == clean
    assert pixels(shown) != clean
    assert len(calls) == 0


def test_261113150544_fd34f2cb():
    # Debug counts recomposes not frames.
    interface = Interface(size=SIZE)
    menu = title_menu()
    interface.push_stack(menu)
    debug = debugging(interface)

    for _ in range(3):
        interface.render()
    heading = body_of(menu).elements[0]
    assert isinstance(heading, Text)
    heading.text = "BEGIN"
    interface.render()

    assert (debug._counts["fps"], debug._counts["composes"]) == (4, 2)


def test_261113150544_68228258():
    # Tree records rects of elements that are not inputs.
    label = normal("score")
    interface = Interface(size=SIZE)
    interface.push_stack(page(label))
    interface.render()

    assert any(element is label for element, _, _ in tree_of(interface.renderer).hit_rects)


def test_261113150544_ea1b5856():
    # Hover border inverts only the pixels on its edge.
    go = button("GO", lambda: None, background_color="#204060FF")
    interface = Interface(size=SIZE)
    menu = page(go)
    interface.push_stack(menu)
    debug = debugging(interface, use_hover_border=True)
    plain = debug.renderer.render(menu, SIZE)
    rect = hit_rect_of(interface, go)
    debug._get_hovered = lambda tree: (go, rect)

    outlined = interface.render()
    assert outlined is not None

    before, after = plain.get_at(rect.topleft), outlined.get_at(rect.topleft)
    assert (after.r, after.g, after.b, after.a) == (255 - before.r, 255 - before.g, 255 - before.b, 255)
    assert outlined.get_at(rect.center) == plain.get_at(rect.center)


def test_261113150544_e496af44():
    # Hit rects outline inputs.
    interface = Interface(size=SIZE)
    interface.push_stack(title_menu())
    debug = debugging(interface, use_hit_rects=True)

    outlined = interface.render()
    assert outlined is not None

    rect = next(rect for element, _, rect in tree_of(debug.renderer).hit_rects if isinstance(element, Input))
    assert outlined.get_at(rect.topleft) == pygame.Color("#00FF80FF")


def test_261113150544_4a86d38f():
    # Debug renderer hit tests like the wrapped one.
    interface = Interface(size=SIZE)
    menu = title_menu()
    interface.push_stack(menu)
    interface.render()
    start = menu.get_inputs()[0]
    pos = hit_rect_of(interface, start).center
    debugging(interface)

    assert interface.renderer.find_input_at(menu, pos) == (start, None)


def test_261113152542_8825a4b5():
    # Progress bar fills its fraction of the segments.
    bar = progress_bar(0.5, size=(118.0, 0.0), fill_color=RED, empty_color=BLUE)
    interface = Interface(size=SIZE)
    interface.push_stack(page(bar))
    surf = interface.render()
    track = hit_rect_of(interface, bar)

    runs = runs_of(surf, track.centery, range(track.left, track.right), {"fill": RED, "empty": BLUE})

    assert [key for key, _ in runs] == ["fill"] * 5 + ["empty"] * 5
    assert len({length for _, length in runs}) == 1  # Every segment the same width.


def test_261113152542_c9682c7c():
    # The pixel font has blank rows above its capitals and spacing after each glyph, which layout must ignore.
    # Text is centred on its ink.
    start = button("START", lambda: None)
    interface = Interface(size=SIZE, renderer=MenuRenderer(replace(METALLIC_THEME, text_normal=RED)))
    interface.fonts.add_dir(str(FONTS))
    interface.push_stack(unlit(page(start)))  # An unlit label keeps the normal text colour.
    surf = interface.render()
    assert surf is not None
    box = hit_rect_of(interface, start).inflate(-2, -2)  # Inside the border.

    ink = [(px, py) for px in range(box.left, box.right) for py in range(box.top, box.bottom) if surf.get_at((px, py)) == pygame.Color(RED)]
    ink_xs, ink_ys = [px for px, _ in ink], [py for _, py in ink]

    assert min(ink_ys) - box.top == box.bottom - 1 - max(ink_ys)
    assert min(ink_xs) - box.left == box.right - 1 - max(ink_xs)


def test_261113152542_8fc3583e():
    # Selected slider outlines only its bar.
    volume = slider(0.5, (0.0, 1.0), 0.1, lambda value: None)
    interface = Interface(size=SIZE)
    interface.push_stack(page(volume))
    surf = interface.render()
    assert surf is not None
    rect = hit_rect_of(interface, volume)

    assert surf.get_at((rect.left, rect.centery)) == drawn(ThemeColorType.PRIMARY)
    assert surf.get_at((rect.right - 1, rect.centery)) == drawn(ThemeColorType.BORDER_INPUT)


def test_261113152542_275fd916():
    # Clicks on a bar reach the slider.
    volume = slider(0.5, (0.0, 1.0), 0.1, lambda value: None)
    interface = Interface(size=SIZE)
    menu = page(volume)
    interface.push_stack(menu)
    interface.render()
    rect = hit_rect_of(interface, volume)

    assert interface.renderer.find_input_at(menu, rect.center) == (volume, None)


def test_261113152542_b124fd8c():
    # Toggle fills the half for its value.
    switch = toggle(True, lambda value: None)
    interface = Interface(size=SIZE)
    interface.push_stack(unlit(page(switch)))
    surf = interface.render()
    assert surf is not None
    rect = hit_rect_of(interface, switch)
    inset = 1 + 3  # One border pixel and three of part padding come before each half.

    assert surf.get_at((rect.right - 1 - inset, rect.centery)) == drawn(ThemeColorType.FILL)
    assert surf.get_at((rect.left + inset, rect.centery)) == drawn(ThemeColorType.SURFACE_INPUT)


def test_261113152542_24e059ae():
    # Rebuilding a progress bar at another fraction redraws.
    menu = page(progress_bar(0.25))
    interface = Interface(size=SIZE)
    interface.push_stack(menu)
    first = interface.render()

    body_of(menu).elements = [progress_bar(0.75)]

    assert interface.render() is not first


def test_261113152542_71c4a28f():
    # Rendering a slider is not an edit.
    interface = Interface(size=SIZE)
    interface.push_stack(page(slider(0.5, (0.0, 1.0), 0.1, lambda value: None)))
    version = Element.revision

    interface.render()

    assert Element.revision == version


def test_261113202738_75850dfd():
    # Border without background leaves the inside clear.
    outline = Division(size=(40.0, 20.0), border_thickness=2, border_color=RED)
    interface = Interface(size=SIZE)
    interface.push_stack(page(outline))
    surf = interface.render()
    assert surf is not None
    rect = hit_rect_of(interface, outline)

    assert surf.get_at(rect.topleft) == pygame.Color(RED)
    assert surf.get_at((rect.left + 1, rect.centery)) == pygame.Color(RED)
    assert surf.get_at(rect.center) == drawn(ThemeColorType.BACKGROUND)


def test_261113211043_d198a61e():
    # Stepping a slider redraws.
    volume = slider(0.5, (0.0, 1.0), 0.1, lambda value: None)
    interface = Interface(size=SIZE)
    interface.push_stack(page(volume))
    first = interface.render()

    volume.step(1)

    assert interface.render() is not first


def test_261113211043_c077af5d():
    # Pointer lights only the arrow on its side.
    letters = selector(("A", "B", "C"), 1, lambda value: None)
    interface = Interface(size=SIZE)
    menu = page(letters)
    interface.push_stack(menu)
    keys_surf = interface.render()
    rect = hit_rect_of(interface, letters)
    left_zone = pygame.Rect(rect.left + 1, rect.top + 1, 20, rect.height - 2)
    box_right = rect.right - 6 - 40  # The selector box ends where its count box begins.
    right_zone = pygame.Rect(box_right - 21, rect.top + 1, 20, rect.height - 2)
    assert count_pixels(keys_surf, left_zone, ThemeColorType.PRIMARY) > 0  # The keys light both arrows.

    menu.set_pointer_leading(True)
    menu.set_hovered(letters, "next")
    pointer_surf = interface.render()

    assert count_pixels(pointer_surf, left_zone, ThemeColorType.PRIMARY) == 0
    assert count_pixels(pointer_surf, right_zone, ThemeColorType.PRIMARY) > 0


def test_261113211043_695a97e9():
    # Focused toggle shows the other option in the accent colour.
    switch = toggle(False, lambda value: None)
    interface = Interface(size=SIZE)
    menu = page(switch)
    interface.push_stack(menu)
    lit = interface.render()
    rect = hit_rect_of(interface, switch)
    true_half = pygame.Rect(rect.centerx, rect.top + 4, rect.width // 2 - 4, rect.height - 8)
    assert count_pixels(lit, true_half, ThemeColorType.PRIMARY) > 0

    menu.set_pointer_leading(True)  # With the pointer over nothing.
    unlit_surf = interface.render()

    assert count_pixels(unlit_surf, true_half, ThemeColorType.PRIMARY) == 0


def test_261113211043_4fc73fd2():
    # Holding the pointer down changes nothing on screen.
    go = button("GO", lambda: None)
    interface = Interface(size=SIZE)
    menu = page(go)
    interface.push_stack(menu)
    first = interface.render()

    menu.set_pressed(go)

    assert interface.render() is first


def test_261113211043_37b36716():
    # Pointer over nothing lights nothing.
    go = button("GO", lambda: None)
    interface = Interface(size=SIZE)
    interface.push_stack(unlit(page(go)))
    surf = interface.render()
    assert surf is not None

    assert surf.get_at(hit_rect_of(interface, go).topleft) == drawn(ThemeColorType.BORDER_INPUT)


def test_261113211043_a54dc13d():
    # Hover redraws only when it changes.
    letters = selector(("A", "B"), 0, lambda value: None)
    interface = Interface(size=SIZE)
    menu = page(letters)
    interface.push_stack(menu)
    menu.set_pointer_leading(True)
    menu.set_hovered(letters, "previous")
    first = interface.render()

    menu.set_hovered(letters, "previous")
    assert interface.render() is first
    menu.set_hovered(letters, "next")
    assert interface.render() is not first


def test_261113211043_05c8faca(monkeypatch):
    # Cursor in an empty field sits on the hint without moving it.
    field = text_field("", lambda value: None, hint="[ESC]")
    interface = Interface(size=SIZE)
    interface.push_stack(page(field))
    interface.render()

    def text_rect(text):
        return next(rect for element, _, rect in tree_of(interface.renderer).hit_rects if isinstance(element, Text) and element.text == text)

    closed_hint = text_rect("[ESC]")
    monkeypatch.setattr(time, "monotonic", lambda: 0.0)
    field.open()  # The cursor shows at once after opening.
    interface.render()

    assert text_rect("[ESC]").topleft == closed_hint.topleft
    assert text_rect("_").topleft == closed_hint.topleft


def test_261113212818_6ba23984():
    # Primary button bar has an even gap.
    go = primary_button("GO", lambda: None)
    interface = Interface(size=SIZE)
    interface.push_stack(unlit(page(go)))
    surf = interface.render()
    assert surf is not None
    box = hit_rect_of(interface, go).inflate(-2, -2)  # Inside the border.

    assert bar_margins(surf, box, drawn(ThemeColorType.FILL)) == (3, 3, 3, 3)
    assert surf.get_at(box.topleft) == drawn(ThemeColorType.SURFACE_INPUT)


def test_261113212818_8a85fe77():
    # Lit primary button lights its bar and border.
    go = primary_button("GO", lambda: None)
    interface = Interface(size=SIZE)
    interface.push_stack(page(go))
    surf = interface.render()
    assert surf is not None
    rect = hit_rect_of(interface, go)

    assert surf.get_at(rect.topleft) == drawn(ThemeColorType.PRIMARY)
    assert bar_margins(surf, rect.inflate(-2, -2), drawn(ThemeColorType.PRIMARY)) == (3, 3, 3, 3)


def test_261113213323_fb2d87b3():
    # Selector counts its position beside it in one input width.
    letters = selector(("A", "B", "C", "D"), 1, lambda value: None)
    field = text_field("", lambda value: None)
    interface = Interface(size=SIZE)
    interface.push_stack(page(letters, field))
    interface.render()

    def texts():
        return [element.text for element in texts_of(interface)]

    assert "2" in texts() and "/4" in texts()
    assert hit_rect_of(interface, letters).width == hit_rect_of(interface, field).width

    letters.step(1)
    interface.render()
    assert "3" in texts()


def test_261113213323_2568542c():
    # Selector counter mutes the total and marks a changed position.
    letters = selector(("A", "B", "C", "D"), 1, lambda value: None)
    interface = Interface(size=SIZE)
    interface.push_stack(page(letters))
    letters.step(1)
    interface.render()

    colors = {element.text: element.text_color for element in texts_of(interface)}
    assert colors["3"] == ThemeColorType.WARNING
    assert colors["/4"] == ThemeColorType.TEXT_MUTED


def test_261116235540_2fb9911e():
    # A scale multiplies sizes and font sizes but keeps 1px borders, and hit-tests on the scaled view reach the real input.
    go = button("GO", lambda: None)
    interface = Interface(size=SIZE)
    interface.fonts.add_dir(str(FONTS))
    menu = unlit(page(go))
    interface.push_stack(menu)
    interface.render()
    rect_1 = hit_rect_of(interface, go)

    interface.scale = 2
    surf = interface.render()
    assert surf is not None
    rect_2 = hit_rect_of(interface, go)
    assert rect_2.size == (2 * rect_1.width, 2 * rect_1.height)
    assert surf.get_at(rect_2.topleft) == drawn(ThemeColorType.BORDER_INPUT)
    assert surf.get_at((rect_2.x + 1, rect_2.y + 1)) == drawn(ThemeColorType.SURFACE_INPUT)
    assert interface.renderer.find_input_at(menu, rect_2.center) == (go, None)


def test_261116235540_3357a6eb():
    # Changing the scale recomposes once, setting the same scale does not, and composing at a scale is not an edit.
    interface = Interface(size=SIZE)
    interface.push_stack(title_menu())
    calls = counting_recomposes(interface.renderer)
    interface.render()
    version = Element.revision

    interface.scale = 2
    interface.render()
    interface.scale = 2
    interface.render()

    assert len(calls) == 2
    assert Element.revision == version


def test_261116235540_bfd93208():
    # A click at scale 2 activates the real button.
    pressed = []
    interface = Interface(size=SIZE)
    interface.scale = 2
    menu = title_menu(on_start=lambda: pressed.append(1))
    interface.push_stack(menu)
    interface.render()
    start = next(e for e in menu.get_inputs() if e.id == "start")
    center = hit_rect_of(interface, start).center

    interface.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=center, button=1))
    interface.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=center, button=1))

    assert pressed == [1]


def test_261116235540_b64dcd29():
    # A scale must be a whole number of at least 1, and an open field keeps its typed text when drawn scaled.
    interface = Interface(size=SIZE)
    for scale in (0, 1.5, True):
        try:
            interface.scale = scale  # pyright: ignore[reportAttributeAccessIssue]
        except ValueError:
            continue
        raise AssertionError(f"Invalid {scale=} was accepted")

    menu = form_menu()
    field = next(e for e in menu.get_inputs() if isinstance(e, TextInput))
    interface.scale = 2
    interface.push_stack(menu)
    field.open()
    field.insert("2")
    interface.render()

    assert any(element.text.startswith("PLAYER2") for element in texts_of(interface))
    assert [element for element, state in tree_of(interface.renderer).states if state.is_open] == [field]


def test_261116235856_247c6ccd():
    # A changed selector drew its option in the normal colour, because its box copy lost is_edited.
    letters = selector(("A", "B", "C", "D"), 1, lambda value: None)
    interface = Interface(size=SIZE)
    interface.push_stack(page(letters))
    interface.render()

    def colors():
        return {element.text: element.text_color for element in texts_of(interface)}

    assert colors()["B"] == ThemeColorType.TEXT_NORMAL
    letters.step(1)
    interface.render()
    assert colors()["C"] == ThemeColorType.WARNING


def test_261116235911_c325db5f():
    # A menu with is_scaled off is drawn at its own sizes, and changing the scale does not recompose it.
    interface = Interface(size=SIZE)
    menu = title_menu(is_scaled=False)
    interface.push_stack(menu)
    interface.render()
    start = menu.get_inputs()[0]
    rect_1 = hit_rect_of(interface, start)
    calls = counting_recomposes(interface.renderer)

    interface.scale = 3
    interface.render()

    assert hit_rect_of(interface, start) == rect_1
    assert calls == []


def test_261117000945_981f1b3b():
    # Key bindings that share keys both draw in the conflict colour, and rebinding one clears it from both.
    first = key_binding(("SPACE",), lambda value: None)
    second = key_binding(("SPACE",), lambda value: None)
    third = key_binding(("W",), lambda value: None)
    interface = Interface(size=SIZE)
    interface.push_stack(page(first, second, third))
    interface.render()
    chip_colors = (ThemeColorType.FILL, ThemeColorType.DANGER, ThemeColorType.WARNING)

    def chip_fills():
        return {
            owner.id: element.background_color
            for element, owner, _ in tree_of(interface.renderer).hit_rects
            if isinstance(element, Division) and owner is not None and element.background_color in chip_colors
        }

    fills = chip_fills()
    assert fills[first.id] == fills[second.id] == ThemeColorType.DANGER and fills[third.id] == ThemeColorType.FILL
    second.bind(("E",))
    interface.render()
    fills = chip_fills()
    assert fills[first.id] == ThemeColorType.FILL and fills[second.id] == ThemeColorType.WARNING


def test_261117000945_5569de88():
    # Listening redraws a key binding as its prompt, and a colour swatch's typed text and cursor are drawn from the real input.
    binding = key_binding(("SPACE",), lambda value: None)
    swatch = color_swatch("#FFFFFFFF", lambda value: None)
    field = text_field("", lambda value: None)
    interface = Interface(size=SIZE)
    interface.push_stack(page(binding, swatch, field))
    interface.render()

    def texts():
        return [element.text for element in texts_of(interface)]

    assert "SPACE" in texts()
    binding.listen()
    swatch.open()
    swatch.insert("0")
    interface.render()
    assert "PRESS KEYS" in texts() and "SPACE" not in texts()
    assert any(text.startswith("#FFFFFFFF0") for text in texts())
    assert [element for element, state in tree_of(interface.renderer).states if state.is_open] == [swatch]
    assert hit_rect_of(interface, swatch).width == hit_rect_of(interface, field).width


def test_261117001344_72b0b060():
    # A listening key binding's prompt is normal text that flashes, redrawing only when it turns on or off, even at scale 2.
    binding = key_binding(("SPACE",), lambda value: None)
    interface = Interface(size=SIZE)
    interface.scale = 2
    interface.push_stack(page(binding))
    calls = counting_recomposes(interface.renderer)
    binding.listen()

    def prompt():
        return next(element for element in texts_of(interface) if element.text == "PRESS KEYS")

    interface.render()
    interface.render()
    assert len(calls) == 1
    assert prompt().text_color == ThemeColorType.TEXT_NORMAL and prompt().text_alpha == 0xFF

    # Half a period later the prompt is hidden, which needs one recompose.
    binding._blink_time -= _BLINK_SECONDS
    interface.render()
    interface.render()
    assert len(calls) == 2 and prompt().text_alpha == 0
    assert [element for element, state in tree_of(interface.renderer).states if state.is_listening] == [binding]

    binding.bind(("W",))
    interface.render()
    assert not any(state.is_listening for _, state in tree_of(interface.renderer).states)


def test_261218230309_a1f8f2a3():
    # An underline stayed on the font that texts of one size share, and moved the cap height and baseline measured for the next style.
    def bold_rect(interface):
        bold = normal("HELLO", text_decorations=TextDecorationType.BOLD)
        interface.push_stack(page(bold))
        interface.render()
        return hit_rect_of(interface, bold)

    fresh = Interface(size=SIZE)
    fresh.fonts.add_dir(str(FONTS))
    underlined_first = Interface(size=SIZE)
    underlined_first.fonts.add_dir(str(FONTS))
    underlined_first.push_stack(page(normal("HELLO", text_decorations=TextDecorationType.UNDERLINE)))
    underlined_first.render()

    assert bold_rect(underlined_first) == bold_rect(fresh)


def test_261218230309_3f797168():
    # A dotted border ended in a doubled dot, because its dots were counted from the start and met at the end.
    leader = Division(size=(41.0, 2.0), border_thickness=2, border_color=RED, border_style=BorderStyleType.DOTTED)
    interface = Interface(size=SIZE)
    interface.push_stack(page(leader))
    surf = interface.render()
    assert surf is not None
    rect = hit_rect_of(interface, leader)

    runs = runs_of(surf, rect.top, range(rect.left, rect.right), {"dot": RED})

    assert runs and all(length == 2 for _, length in runs)
    assert surf.get_at((rect.right - 1, rect.top)) == pygame.Color(RED)  # The last dot meets the end that the name sits at.


def test_261218230309_12a57097():
    # Growing children share the free room to the pixel, and shrink together when their row is too narrow.
    growing = [Division(size=(0.0, 10.0), grow=1.0) for _ in range(3)]
    shrinking = [Division(size=(80.0, 10.0), grow=1.0) for _ in range(2)]
    interface = Interface(size=SIZE)
    interface.push_stack(page(row(*growing, size=(100.0, 10.0)), row(*shrinking, size=(100.0, 10.0))))
    interface.render()

    growing_pws = [hit_rect_of(interface, child).width for child in growing]
    assert sum(growing_pws) == 100 and max(growing_pws) - min(growing_pws) <= 1
    assert [hit_rect_of(interface, child).width for child in shrinking] == [50, 50]


def test_261218230309_7a36bee0():
    # Children larger than their column start at its start, so that centring never pushes their start out of view.
    blocks = [Division(size=(150.0, 30.0)) for _ in range(6)]
    interface = Interface(size=(100, 120))
    interface.push_stack(Menu(column(*blocks, size=(rel(1.0), rel(1.0)), justify=JustifyType.CENTER, alignment=AlignmentType.CENTER)))
    interface.render()

    assert hit_rect_of(interface, blocks[0]).topleft == (0, 0)


def test_261218230309_20271006():
    # An input sized larger than its view stretches the view's root to fill it.
    go = button("GO", lambda: None, size=(200.0, 40.0))
    interface = Interface(size=SIZE)
    interface.push_stack(page(go))
    interface.render()

    # Pre-order puts the view's root first among the rects that the input owns.
    view_rect = next(rect for _, owner, rect in tree_of(interface.renderer).hit_rects if owner is go)
    assert view_rect == hit_rect_of(interface, go) and view_rect.size == (200, 40)


def test_261218230309_ea3ba829():
    # A turned input is hit where it shows, and its parts turn with it.
    letters = selector(("A", "B", "C"), 1, lambda value: None, rotation=RotationType.RIGHT)
    interface = Interface(size=SIZE)
    menu = page(letters)
    interface.push_stack(menu)
    interface.render()
    rect = hit_rect_of(interface, letters)

    assert rect.size == (22, 148)
    # A quarter turn to the right puts the upright left end at the top.
    assert interface.renderer.find_input_at(menu, (rect.centerx, rect.top + 10)) == (letters, "previous")
    assert interface.renderer.find_input_at(menu, (rect.centerx, rect.bottom - 10)) == (letters, "count")


def test_261218230309_9f58e5f1():
    # A Surface draws again in every frame without a recompose, and never into the cached canvas.
    calls = []

    def make_surf(pw, ph):
        calls.append((pw, ph))
        surf = pygame.Surface((pw, ph), pygame.SRCALPHA)
        surf.fill(RED if len(calls) % 2 else BLUE)
        return surf

    minimap = Surface(size=(40.0, 30.0), make_surf=make_surf)
    interface = Interface(size=SIZE)
    interface.push_stack(page(minimap))
    recomposes = counting_recomposes(interface.renderer)

    first = interface.render()
    rect = hit_rect_of(interface, minimap)
    assert first is not None and first.get_at(rect.center) == pygame.Color(RED)
    second = interface.render()
    assert second is not None and second.get_at(rect.center) == pygame.Color(BLUE)

    canvas_surf = tree_of(interface.renderer).canvas_surf
    assert calls == [(40, 30), (40, 30)] and len(recomposes) == 1
    assert canvas_surf is not None and canvas_surf.get_at(rect.center) == drawn(ThemeColorType.BACKGROUND)


def test_261218230309_5dca6eb9():
    # A scroll past the end is clamped and written back, so that scrolling back up moves at once.
    body = column(*(normal(f"line {i}") for i in range(40)), size=(rel(1.0), rel(1.0)), overflow=OverflowType.SCROLL)
    menu = Menu(body)
    interface = Interface(size=(800, 120))
    interface.push_stack(menu)
    interface.render()

    menu.set_scroll_py(body, 10_000)
    interface.render()
    max_scroll_py = tree_of(interface.renderer).node_by_element[id(body)].get_max_scroll_py()
    assert 0 < menu.get_scroll_py(body) == max_scroll_py

    assert interface.renderer.scroll_at(menu, (10, 10), -24)
    assert menu.get_scroll_py(body) == max_scroll_py - 24


def test_261218230309_41b40165():
    # A scroll region at its end passes the scroll on to the region that holds it.
    inner = column(*(normal(f"inner {i}") for i in range(10)), size=(200.0, 60.0), overflow=OverflowType.SCROLL)
    outer = column(inner, *(normal(f"outer {i}") for i in range(40)), size=(rel(1.0), rel(1.0)), overflow=OverflowType.SCROLL)
    menu = Menu(outer)
    interface = Interface(size=(400, 120))
    interface.push_stack(menu)
    interface.render()
    pos = hit_rect_of(interface, inner).center

    assert interface.renderer.scroll_at(menu, pos, 1000)
    assert menu.get_scroll_py(inner) > 0 and menu.get_scroll_py(outer) == 0
    interface.render()
    assert interface.renderer.scroll_at(menu, pos, 24)
    assert menu.get_scroll_py(outer) == 24


def test_261218230309_c12eff11():
    # An image that the registry does not hold draws as a placeholder at the scale, rather than failing.
    picture = Image(image_name="missing.png")
    interface = Interface(size=SIZE)
    interface.scale = 2
    interface.push_stack(page(picture))
    surf = interface.render()
    assert surf is not None
    rect = hit_rect_of(interface, picture)

    assert rect.size == (64, 64)
    assert surf.get_at(rect.center) == pygame.Color(255, 0, 255)
