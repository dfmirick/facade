"""
test_text_elements.py
"""

from dataclasses import replace
from pathlib import Path

import pygame

from facade import METALLIC_THEME, AlignmentType, Element, Interface, MenuRenderer, Text, bullet_list, credit_list, normal, paragraph, section_header
from sample_menus import page

SIZE = (800, 600)
FONTS = Path(__file__).resolve().parents[1] / "examples" / "assets" / "fonts"
RED, BLUE, GREEN, YELLOW = "#FF0000FF", "#0000FFFF", "#00FF00FF", "#FFFF00FF"
# Each text role draws in a colour of its own, so that each part's ink can be found.
THEME = replace(METALLIC_THEME, text_normal=RED, text_muted=BLUE, border_display=GREEN, heading=YELLOW)


def rendered(element):
    """Render ``element`` alone and return the interface, the output surf and the element's rect."""
    interface = Interface(size=SIZE, renderer=MenuRenderer(THEME))
    interface.fonts.add_dir(str(FONTS))
    menu = page(element, alignment=AlignmentType.START)
    interface.push_stack(menu)
    surf = interface.render()
    rect = interface.renderer.get_element_rect(menu, element)
    assert surf is not None and rect is not None
    return interface, surf, rect


def ink(surf, rect, color):
    """Every pixel of ``color`` inside ``rect``."""
    target = pygame.Color(color)
    return [(px, py) for px in range(rect.left, rect.right) for py in range(rect.top, rect.bottom) if surf.get_at((px, py)) == target]


def bands(values):
    """Consecutive runs in sorted ``values``, as (first, last) pairs."""
    runs = []
    for value in sorted(set(values)):
        if runs and value == runs[-1][1] + 1:
            runs[-1][1] = value
        else:
            runs.append([value, value])
    return [tuple(run) for run in runs]


def test_261113202742_01dc8a89():
    # A paragraph wraps inside its width with a gap of 6px between lines.
    block = paragraph("ONE TWO THREE FOUR FIVE SIX SEVEN", size=(120.0, 0.0))
    _, surf, rect = rendered(block)
    pixels = ink(surf, rect, RED)
    lines = bands(py for _, py in pixels)

    assert len(lines) >= 3
    assert max(px for px, _ in pixels) < rect.left + 120
    assert all(last - first + 1 == 8 for first, last in lines)  # Capital height at the native size.
    assert all(lines[idx + 1][0] - lines[idx][1] - 1 == 6 for idx in range(len(lines) - 1))


def test_261113202742_40fdf0ae():
    # Spans keep their colours and the spacing of plain text.
    _, mixed_surf, mixed_rect = rendered(paragraph(["AB", normal("CD", text_color=BLUE)]))
    _, plain_surf, plain_rect = rendered(paragraph("AB CD"))

    red = [px - mixed_rect.left for px, _ in ink(mixed_surf, mixed_rect, RED)]
    blue = [px - mixed_rect.left for px, _ in ink(mixed_surf, mixed_rect, BLUE)]
    plain_columns = sorted({px - plain_rect.left for px, _ in ink(plain_surf, plain_rect, RED)})

    assert red and blue
    assert sorted(set(red)) + sorted(set(blue)) == plain_columns  # Same pixels as the one-colour line, split by colour.


def test_261113202742_d59980b2():
    # A bullet is centred on the first line of its item.
    _, surf, rect = rendered(bullet_list(["FIRST ITEM", "SECOND"]))
    (line_top, line_bottom), *_ = bands(py for _, py in ink(surf, rect, RED))
    (bullet_top, bullet_bottom), *_ = bands(py for _, py in ink(surf, rect, YELLOW))

    assert bullet_top - line_top == line_bottom - bullet_bottom


def test_261113202742_6e469507():
    # The wrapped lines of a bullet item indent under its text.
    _, surf, rect = rendered(bullet_list(["ONE TWO THREE FOUR FIVE"], size=(110.0, 0.0)))
    pixels = ink(surf, rect, RED)
    lines = bands(py for _, py in pixels)
    starts = [min(px for px, py in pixels if first <= py <= last) for first, last in lines]

    assert len(lines) >= 2
    assert len(set(starts)) == 1


def test_261113202742_cb72d9d4():
    # A credit's name ends at the edge, and its leader ends one gap before the name and sits on the baseline.
    _, surf, rect = rendered(credit_list([("ART", "SOMEONE")], size=(200.0, 0.0)))
    name = ink(surf, rect, RED)
    leader = ink(surf, rect, GREEN)

    assert ink(surf, rect, BLUE)  # The role.
    assert max(px for px, _ in name) == rect.left + 199
    assert max(py for _, py in leader) == max(py for _, py in name)
    assert max(px for px, _ in leader) == min(px for px, _ in name) - 6 - 1


def test_261113202742_7c06eaed():
    # A section header's rule reaches the edge, centred on the label.
    _, surf, rect = rendered(section_header("CREDITS", size=(200.0, 0.0)))
    label = ink(surf, rect, YELLOW)
    rule = ink(surf, rect, GREEN)
    label_top, label_bottom = min(py for _, py in label), max(py for _, py in label)
    rule_top, rule_bottom = min(py for _, py in rule), max(py for _, py in rule)

    assert max(px for px, _ in rule) == rect.left + 199
    assert min(px for px, _ in rule) == max(px for px, _ in label) + 6 + 1
    assert rule_top - label_top == label_bottom - rule_bottom


def test_261113202742_c247afbd():
    # Rendering the text components is not an edit.
    interface = Interface(size=SIZE)
    interface.push_stack(page(
        paragraph(["ONE", normal("TWO", text_color=YELLOW)]),
        bullet_list(["ITEM"]),
        credit_list([("ROLE", "NAME")]),
        section_header("HEADER"),
    ))
    version = Element.revision

    interface.render()

    assert Element.revision == version


def test_261113202742_628902b5():
    # Assigning a word new text redraws.
    block = paragraph("BEFORE")
    interface = Interface(size=SIZE)
    interface.push_stack(page(block))
    first = interface.render()

    word = block.elements[0]
    assert isinstance(word, Text)
    word.text = "AFTER"

    assert interface.render() is not first
