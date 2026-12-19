"""
renderer.py
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Hashable
from dataclasses import dataclass, field
from functools import singledispatchmethod
import math
import time
from typing import Any, NamedTuple

import pygame

from .assets import FontManager, ImageManager
from .components import get_default_view
from .elements import (
    TRANSPARENT,
    AlignmentType,
    BorderStyleType,
    Color,
    DirectionType,
    Division,
    Element,
    Image,
    Input,
    InputState,
    JustifyType,
    Measure,
    OverflowType,
    Relative,
    RotationType,
    Surface,
    Text,
    TextDecorationType,
)
from .menus import Menu
from .theme import METALLIC_THEME, Theme, ThemeColorType


_SCROLLBAR_PW = 10
_SCROLLBAR_MIN_PH = 32
_SCROLLBAR_ALPHA = 0x80

_TEXT_CACHE_BYTES = 32 * 1024 * 1024
_RECT_CACHE_BYTES = 32 * 1024 * 1024
_SHADOW_CACHE_BYTES = 16 * 1024 * 1024

_REVEAL_MARGIN_PH = 8  # Room kept around an element scrolled into view.
_ROTATION_DEGREES = {RotationType.LEFT: 90, RotationType.RIGHT: -90, RotationType.UPTURNED: 180}

_DEBUG_SAMPLE_SECONDS = 0.5
_DEBUG_PADDING = 6
_DEBUG_BORDER_THICKNESS = 2
_DEBUG_HIT_RECT_COLOR = "#00FF80FF"


# -----------------------------------------------------------------------------


class SurfaceCache:
    """A least-recently-used cache bounded by the pixel memory of its surfaces."""

    def __init__(self, max_bytes: int) -> None:
        self.max_bytes = max_bytes
        self._items: OrderedDict[Hashable, tuple[Any, int]] = OrderedDict()
        self._bytes = 0

    @property
    def nbytes(self) -> int:
        """The approximate pixel memory that the cache holds, in bytes."""
        return self._bytes

    def _get(self, key: Hashable) -> Any:
        item = self._items.get(key)
        if item is None:
            return None
        self._items.move_to_end(key)
        return item[0]

    def _has(self, key: Hashable) -> bool:
        return key in self._items

    def _put(self, key: Hashable, value: Any, surf: pygame.Surface) -> None:
        nbytes = surf.get_width() * surf.get_height() * 4
        self._drop(key)
        self._items[key] = (value, nbytes)
        self._bytes += nbytes
        while self._bytes > self.max_bytes and len(self._items) > 1:
            _, (_, evicted) = self._items.popitem(last=False)
            self._bytes -= evicted

    def _take(self, key: Hashable) -> Any:
        item = self._items.pop(key, None)
        if item is None:
            return None
        self._bytes -= item[1]
        return item[0]

    def _drop(self, key: Hashable) -> None:
        self._take(key)

    def _clear(self) -> None:
        self._items.clear()
        self._bytes = 0


class TextCache(SurfaceCache):
    """The drawn surface of each ``Text``, keyed by every field that changes how it looks."""

    def __init__(self, fonts: FontManager, max_bytes: int = _TEXT_CACHE_BYTES) -> None:
        super().__init__(max_bytes)
        self.fonts = fonts
        self._metrics_cache: dict[tuple[str, int, bool, bool, bool], tuple[int, int, int]] = {}

    def get_surf(self, text: Text, scale: int, theme: Theme) -> tuple[pygame.Surface, pygame.Rect]:
        """
        Return the drawn text and the part of it that layout uses. That part
        runs from the top of a capital down to the baseline and leaves out
        the spacing after the last glyph, so that centring it centres the ink.
        """
        font_size = text.font_size * scale
        text_color, text_background = theme.get_rgba(text.text_color), theme.get_rgba(text.text_background)
        key = (text.font_name, font_size, text.text, text_color, text_background, text.text_decorations, text.text_alpha)
        cached = self._get(key)
        if cached is not None:
            return cached

        font = self.fonts.get_font(text.font_name, font_size)
        decorations = text.text_decorations
        is_antialiased = bool(decorations & TextDecorationType.ANTIALIASED)
        font.set_bold(bool(decorations & TextDecorationType.BOLD))
        font.set_italic(bool(decorations & TextDecorationType.ITALIC))
        # Texts of one size share a font, so that lines left on from another text would move the cap height and baseline.
        font.set_underline(False)
        font.set_strikethrough(False)
        cap_top, baseline_gap, trailing_pw = self._get_metrics(text.font_name, font_size, font, is_antialiased)
        font.set_underline(bool(decorations & TextDecorationType.UNDERLINE))
        font.set_strikethrough(bool(decorations & TextDecorationType.STRIKETHROUGH))
        glyphs_surf = font.render(text.text, is_antialiased, text_color).convert_alpha()

        surf = _make_surf(glyphs_surf.get_width(), glyphs_surf.get_height())
        if text_background != TRANSPARENT:
            surf.fill(pygame.Color(text_background))
        surf.blit(glyphs_surf, (0, 0))
        surf.set_alpha(text.text_alpha)
        layout_rect = pygame.Rect(0, cap_top, max(0, surf.get_width() - trailing_pw), max(0, surf.get_height() - cap_top - baseline_gap))
        self._put(key, (surf, layout_rect), surf)
        return surf, layout_rect

    def _get_metrics(self, font_name: str, font_size: int, font: pygame.font.Font, is_antialiased: bool) -> tuple[int, int, int]:
        # Blank rows above a capital, blank rows under the baseline, and the spacing after a glyph.
        key = (font_name, font_size, font.bold, font.italic, is_antialiased)
        metrics = self._metrics_cache.get(key)
        if metrics is None:
            # A capital H has no overshoot and no descender, so that its ink marks the cap height and the baseline.
            glyph_surf = font.render("H", is_antialiased, (255, 255, 255)).convert_alpha()
            ink_rects = pygame.mask.from_surface(glyph_surf).get_bounding_rects()
            if ink_rects:
                ink_rect = ink_rects[0].unionall(ink_rects[1:])
                metrics = (ink_rect.top, glyph_surf.get_height() - ink_rect.bottom, glyph_surf.get_width() - ink_rect.right)
            else:
                metrics = (0, 0, 0)
            self._metrics_cache[key] = metrics
        return metrics


class RectCache(SurfaceCache):
    """The drawn background and border of each rect size and style."""

    def __init__(self, max_bytes: int = _RECT_CACHE_BYTES) -> None:
        super().__init__(max_bytes)

    def get_surf(self, element: Element, pw: int, ph: int, theme: Theme) -> pygame.Surface | None:
        """Return ``element``'s background and border at ``pw`` by ``ph``, or ``None`` when neither shows."""
        thickness = element.border_thickness
        border_color = _make_color(element.border_color, element.border_alpha, theme)
        background_color = _make_color(element.background_color, element.background_alpha, theme)
        is_border_shown = thickness > 0 and border_color.a > 0
        is_background_shown = background_color.a > 0 and pw > 2 * thickness and ph > 2 * thickness
        if pw <= 0 or ph <= 0 or not (is_border_shown or is_background_shown):
            return None
        key = (
            pw, ph, thickness, element.border_style,
            tuple(border_color) if is_border_shown else None,
            tuple(background_color) if is_background_shown else None,
        )
        surf = self._get(key)
        if surf is not None:
            return surf

        # Filling writes the colour as it is, so that a translucent background keeps its own alpha.
        surf = _make_surf(pw, ph)
        if is_background_shown:
            surf.fill(background_color, pygame.Rect(thickness, thickness, pw - 2 * thickness, ph - 2 * thickness))
        if is_border_shown and element.border_style is BorderStyleType.DOTTED:
            # Square dots as wide as the border sit one dot apart from the bottom right, and the sides skip the corner rows.
            step = 2 * thickness
            for px in range(pw - thickness, -1, -step):
                surf.fill(border_color, pygame.Rect(px, 0, thickness, thickness))
                surf.fill(border_color, pygame.Rect(px, ph - thickness, thickness, thickness))
            for py in range(ph - thickness - step, thickness - 1, -step):
                surf.fill(border_color, pygame.Rect(0, py, thickness, thickness))
                surf.fill(border_color, pygame.Rect(pw - thickness, py, thickness, thickness))
        elif is_border_shown:
            pygame.draw.rect(surf, border_color, surf.get_rect(), thickness)
        self._put(key, surf, surf)
        return surf


class ShadowCache(SurfaceCache):
    """The drawn shadow of each surface that casts one."""

    def __init__(self, max_bytes: int = _SHADOW_CACHE_BYTES) -> None:
        super().__init__(max_bytes)

    def get_surf(self, element: Element, source_surf: pygame.Surface, theme: Theme) -> pygame.Surface | None:
        """Return the shadow that ``source_surf`` casts, or ``None`` when ``element`` casts none."""
        shadow_color = theme.get_rgba(element.shadow_color)
        if shadow_color == TRANSPARENT or element.shadow_alpha == 0:
            return None
        # The key holds the source's id, and the value holds the source, so that a new surface at a reused id misses.
        key = (id(source_surf), shadow_color, element.shadow_alpha)
        cached = self._get(key)
        if cached is not None and cached[0] is source_surf:
            return cached[1]

        shadow_surf = pygame.mask.from_surface(source_surf).to_surface(setcolor=shadow_color, unsetcolor=(0, 0, 0, 0))
        shadow_surf.set_alpha(element.shadow_alpha)
        self._put(key, (source_surf, shadow_surf), shadow_surf)
        return shadow_surf


@dataclass(kw_only=True)
class MenuTree:
    """One menu composed at one window size and scale."""

    class Room(NamedTuple):
        """The content box that a parent offers its children. A side that the children decide is ``None``."""

        pw: int | None
        ph: int | None

    @dataclass(slots=True, kw_only=True)
    class Node:
        """One element after its view is expanded and its rect is placed."""

        element: Element
        children: list[MenuTree.Node] = field(default_factory=list)
        owner: Input | None = None  # The input whose view made this node.
        is_turned: bool = False  # A quarter turn swaps the width and the height on screen.
        natural_pw: int = 0  # Border box size before ``grow`` and stretching, upright.
        natural_ph: int = 0
        margin_pw: int = 0
        margin_ph: int = 0
        inset_pw: int = 0  # Border and padding on each side.
        inset_ph: int = 0
        pw: int = 0  # Border box size after placement, upright.
        ph: int = 0
        px: int = 0  # Margin box position in the parent's content box, on screen.
        py: int = 0
        used_pw: int = 0  # Size that the content takes up, which can exceed the content box.
        used_ph: int = 0
        content_surf: pygame.Surface | None = None
        content_rect: pygame.Rect | None = None  # The part of ``content_surf`` that layout uses.
        rect: pygame.Rect = field(default_factory=pygame.Rect)  # Border box on the canvas.
        clip_rect: pygame.Rect = field(default_factory=pygame.Rect)  # The area that the clipping ancestors leave.
        scroll_nodes: tuple[MenuTree.Node, ...] = ()  # The scroll regions that hold this node, outermost first.

        def get_outer_size(self) -> tuple[int, int]:
            """Return the margin box size after placement, as it shows on screen."""
            pw, ph = self.pw + 2 * self.margin_pw, self.ph + 2 * self.margin_ph
            return (ph, pw) if self.is_turned else (pw, ph)

        def get_natural_outer_size(self) -> tuple[int, int]:
            """Return the margin box size before ``grow`` and stretching, as it shows on screen."""
            pw, ph = self.natural_pw + 2 * self.margin_pw, self.natural_ph + 2 * self.margin_ph
            return (ph, pw) if self.is_turned else (pw, ph)

        def get_content_rect(self) -> pygame.Rect:
            """Return the content box on the canvas."""
            return pygame.Rect(
                self.rect.x + self.inset_pw,
                self.rect.y + self.inset_ph,
                max(0, self.rect.width - 2 * self.inset_pw),
                max(0, self.rect.height - 2 * self.inset_ph),
            )

        def get_max_scroll_py(self) -> int:
            """Return how far this node's content can scroll before its end shows."""
            return max(0, self.used_ph - max(0, self.ph - 2 * self.inset_ph))

    menu: Menu
    size: tuple[int, int]
    scale: int
    revision: int
    states: list[tuple[Input, InputState]] = field(default_factory=list)  # The state that each view received.

    root: Node | None = None
    node_by_element: dict[int, Node] = field(default_factory=dict)  # Keyed by ``id`` of the element.
    scroll_nodes: list[Node] = field(default_factory=list)
    surface_nodes: list[Node] = field(default_factory=list)  # Drawn again in every frame.
    hit_rects: list[tuple[Element, Input | None, pygame.Rect]] = field(default_factory=list)  # Element, owner and visible area.
    canvas_surf: pygame.Surface | None = None
    canvas_key: tuple[int, ...] | None = None  # The scroll of each region that ``canvas_surf`` shows.
    output_surf: pygame.Surface | None = None

    def is_current(self, menu: Menu, size: tuple[int, int], scale: int) -> bool:
        """Return whether this tree still shows ``menu`` at ``size`` and ``scale``, with each view in the same state."""
        return (
            menu is self.menu
            and size == self.size
            and scale == self.scale
            and Element.revision == self.revision
            and all(menu.get_input_state(element) == state for element, state in self.states)
        )

    def get_scroll_key(self) -> tuple[int, ...]:
        """Return how far each scroll region has scrolled. A change draws the canvas again."""
        return tuple(self.menu.get_scroll_py(node.element) for node in self.scroll_nodes if isinstance(node.element, Division))

    def find_at(self, canvas_pos: tuple[int, int]) -> list[tuple[Element, Input | None]]:
        """Return every element under a canvas position and its owner, deepest first."""
        return [(element, owner) for element, owner, rect in reversed(self.hit_rects) if rect.collidepoint(canvas_pos)]


class MenuRenderer:
    """
    A renderer that draws a menu onto a window-sized surface. It reuses its
    ``MenuTree`` until ``MenuTree.is_current`` fails, and composes another.
    """

    def __init__(self, theme: Theme = METALLIC_THEME, scale: int = 1) -> None:
        self.fonts: FontManager = FontManager()
        self.images: ImageManager = ImageManager()
        self._theme: Theme = theme
        self._scale: int = 1
        self.scale = scale
        self._text_cache: TextCache = TextCache(self.fonts)
        self._rect_cache: RectCache = RectCache()
        self._shadow_cache: ShadowCache = ShadowCache()
        self._menu_tree: MenuTree | None = None

    # -------------------------------------------------------------------------

    @property
    def theme(self) -> Theme:
        """The colours that menus are drawn in. Setting a different theme recomposes the open menu."""
        return self._theme

    @theme.setter
    def theme(self, theme: Theme) -> None:
        # The caches key on the drawn colours, so that only the tree goes out of date.
        if theme != self._theme:
            self._theme = theme
            self._menu_tree = None

    @property
    def scale(self) -> int:
        """How many times larger menus are drawn than their elements say. Setting a different scale recomposes the open menu."""
        return self._scale

    @scale.setter
    def scale(self, scale: int) -> None:
        if isinstance(scale, bool) or not isinstance(scale, int) or scale < 1:
            raise ValueError(f"Invalid {scale=}")
        self._scale = scale

    # -------------------------------------------------------------------------

    def render(self, menu: Menu, size: tuple[int, int]) -> pygame.Surface:
        """Return ``menu`` drawn on a surface of ``size``, recomposing only if something changed."""
        scale = self._scale if menu.is_scaled else 1
        tree = self._menu_tree
        if tree is None or not tree.is_current(menu, size, scale):
            tree = self._menu_tree = self._compose_tree(menu, size, scale)
        if tree.canvas_surf is None or tree.canvas_key != tree.get_scroll_key():
            self._render_canvas(tree)
        return self._present_output(tree)

    # -------------------------------------------------------------------------

    def find_elements_at(self, menu: Menu, pos: tuple[int, int]) -> list[Element]:
        """Return every element under a window position, deepest first."""
        tree = self._get_tree(menu)
        return [element for element, _ in tree.find_at(pos)] if tree is not None else []

    def find_input_at(self, menu: Menu, pos: tuple[int, int]) -> tuple[Input, str | None] | None:
        """Return the input under a window position and the part of it there, if any."""
        tree = self._get_tree(menu)
        if tree is None:
            return None
        part, part_owner = None, None
        for element, owner in tree.find_at(pos):
            if isinstance(element, Input):
                return element, part if part_owner is element else None
            if element.part is not None and part is None:
                part, part_owner = element.part, owner
        return None

    def find_neighbour(self, menu: Menu, element: Input, direction: str, is_wrapping: bool) -> Input | None:
        """
        Return the nearest input to ``element`` in ``direction``, which is one
        of ``"up"``, ``"down"``, ``"left"`` and ``"right"``, by drawn position.
        With ``is_wrapping``, a move off one end continues from the far side.
        """
        tree = self._get_tree(menu)
        node = tree.node_by_element.get(id(element)) if tree is not None else None
        if tree is None or node is None:
            return None
        current = node.rect
        rects = [
            (other, tree.node_by_element[id(other)].rect)
            for other in menu.get_inputs()
            if other is not element and id(other) in tree.node_by_element
        ]
        is_vertical = direction in ("up", "down")
        sign = 1 if direction in ("down", "right") else -1

        def _along(rect: pygame.Rect) -> int:
            return (rect.centery - current.centery) if is_vertical else (rect.centerx - current.centerx)

        def _across(rect: pygame.Rect) -> int:
            return abs(rect.centerx - current.centerx) if is_vertical else abs(rect.centery - current.centery)

        def _is_in_line(rect: pygame.Rect) -> bool:
            # The rect shares the row for a sideways move, or the column for a move up or down.
            if is_vertical:
                return rect.left < current.right and rect.right > current.left
            return rect.top < current.bottom and rect.bottom > current.top

        # Inputs in line win over nearer ones off to the side, so that a row of buttons is crossed before the move goes down.
        ahead = [(other, rect) for other, rect in rects if _along(rect) * sign > 0]
        if ahead:
            return min(ahead, key=lambda item: (not _is_in_line(item[1]), abs(_along(item[1])), _across(item[1])))[0]
        behind = [(other, rect) for other, rect in rects if _along(rect) * sign < 0]
        if not is_wrapping or not behind:
            return None
        return min(behind, key=lambda item: (not _is_in_line(item[1]), _along(item[1]) * sign, _across(item[1])))[0]

    def get_element_rect(self, menu: Menu, element: Element) -> pygame.Rect | None:
        """Return the window area that ``element`` was last drawn in."""
        tree = self._get_tree(menu)
        node = tree.node_by_element.get(id(element)) if tree is not None else None
        return node.rect.copy() if node is not None else None

    def is_element_shown(self, menu: Menu, element: Element) -> bool:
        """Return whether all of ``element`` shows inside its scroll regions and the window."""
        tree = self._get_tree(menu)
        node = tree.node_by_element.get(id(element)) if tree is not None else None
        return node is None or node.clip_rect.contains(node.rect)

    def reveal_element(self, menu: Menu, element: Element) -> None:
        """Scroll each region that holds ``element`` the least that shows ``element`` with a margin around it."""
        tree = self._get_tree(menu)
        node = tree.node_by_element.get(id(element)) if tree is not None else None
        if node is None:
            return
        top_py, bottom_py = node.rect.top - _REVEAL_MARGIN_PH, node.rect.bottom + _REVEAL_MARGIN_PH
        # The innermost region scrolls first, and each outer region then sees where the element moved to.
        for scroll_node in reversed(node.scroll_nodes):
            division = scroll_node.element
            if not isinstance(division, Division):
                continue
            area = scroll_node.rect.inflate(-2 * division.border_thickness, -2 * division.border_thickness)
            if top_py < area.top:
                delta_py = top_py - area.top
            elif bottom_py > area.bottom:
                delta_py = min(bottom_py - area.bottom, top_py - area.top)
            else:
                continue
            scroll_py = menu.get_scroll_py(division)
            new_py = max(0, min(scroll_py + delta_py, scroll_node.get_max_scroll_py()))
            menu.set_scroll_py(division, new_py)
            top_py, bottom_py = top_py - (new_py - scroll_py), bottom_py - (new_py - scroll_py)

    def scroll_at(self, menu: Menu, pos: tuple[int, int], delta_py: int) -> bool:
        """Scroll the innermost region under a window position that can move by ``delta_py``. Return whether one moved."""
        tree = self._get_tree(menu)
        if tree is None:
            return False
        # Pre-order puts each region before the regions inside it, so that the reversed list starts with the innermost.
        for node in reversed(tree.scroll_nodes):
            division = node.element
            if not isinstance(division, Division) or not node.rect.clip(node.clip_rect).collidepoint(pos):
                continue
            scroll_py = menu.get_scroll_py(division)
            new_py = max(0, min(scroll_py + delta_py, node.get_max_scroll_py()))
            if new_py != scroll_py:
                menu.set_scroll_py(division, new_py)
                return True
        return False

    # -------------------------------------------------------------------------

    def _get_tree(self, menu: Menu) -> MenuTree | None:
        # Queries answer for the menu that was drawn last, once its canvas exists.
        tree = self._menu_tree
        return tree if tree is not None and tree.menu is menu and tree.canvas_surf is not None else None

    def _compose_tree(self, menu: Menu, size: tuple[int, int], scale: int) -> MenuTree:
        tree = MenuTree(menu=menu, size=size, scale=scale, revision=Element.revision)
        room = MenuTree.Room(*size)
        root = self._expand_node(menu.body, tree, None)
        self._measure_node(root, tree)
        self._place_node(root, room, tree)
        root.px, root.py = _resolve_measure(menu.body.offset, room, scale)
        tree.root = root
        return tree

    def _expand_node(self, element: Element, tree: MenuTree, owner: Input | None) -> MenuTree.Node:
        # Later steps see only what each input's view returns.
        node = MenuTree.Node(element=element, owner=owner, is_turned=element.rotation in (RotationType.LEFT, RotationType.RIGHT))
        tree.node_by_element.setdefault(id(element), node)
        if isinstance(element, Input):
            state = tree.menu.get_input_state(element)
            tree.states.append((element, state))
            view = element.view if element.view is not None else get_default_view(element)
            view_root = view(getattr(element, "value", None), state)
            if view_root.is_visible:
                node.children.append(self._expand_node(view_root, tree, element))
        elif isinstance(element, Division):
            if element.overflow is OverflowType.SCROLL:
                tree.scroll_nodes.append(node)
            node.children = [self._expand_node(child, tree, owner) for child in element.elements if child.is_visible]
        elif isinstance(element, Surface):
            tree.surface_nodes.append(node)
        return node

    def _measure_node(self, node: MenuTree.Node, tree: MenuTree) -> None:
        # A ``Relative`` value counts as zero here, since no room is known until placement.
        for child in node.children:
            self._measure_node(child, tree)
        element, room = node.element, MenuTree.Room(None, None)
        node.margin_pw, node.margin_ph = _resolve_measure(element.margin, room, tree.scale)
        padding_pw, padding_ph = _resolve_measure(element.padding, room, tree.scale)
        node.inset_pw, node.inset_ph = element.border_thickness + padding_pw, element.border_thickness + padding_ph
        node.used_pw, node.used_ph = self._measure_content(element, node, tree)
        size_pw, size_ph = _resolve_measure(element.size, room, tree.scale)
        node.natural_pw = size_pw or node.used_pw + 2 * node.inset_pw
        node.natural_ph = size_ph or node.used_ph + 2 * node.inset_ph

    @singledispatchmethod
    def _measure_content(self, element: Element, node: MenuTree.Node, tree: MenuTree) -> tuple[int, int]:
        return 0, 0

    @_measure_content.register
    def _(self, element: Division, node: MenuTree.Node, tree: MenuTree) -> tuple[int, int]:
        if not node.children:
            return 0, 0
        gap_pw, gap_ph = _resolve_measure(element.gap, MenuTree.Room(None, None), tree.scale)
        sizes = [child.get_natural_outer_size() for child in node.children]
        gaps = len(sizes) - 1
        if element.direction is DirectionType.ROW:
            # A wrapping row measures as one line.
            return sum(pw for pw, _ in sizes) + gap_pw * gaps, max(ph for _, ph in sizes)
        if element.direction is DirectionType.COLUMN:
            return max(pw for pw, _ in sizes), sum(ph for _, ph in sizes) + gap_ph * gaps
        # A stack holds each child at its offset.
        offsets = [_resolve_measure(child.element.offset, MenuTree.Room(None, None), tree.scale) for child in node.children]
        return (
            max(pw + max(0, offset_px) for (pw, _), (offset_px, _) in zip(sizes, offsets)),
            max(ph + max(0, offset_py) for (_, ph), (_, offset_py) in zip(sizes, offsets)),
        )

    @_measure_content.register
    def _(self, element: Text, node: MenuTree.Node, tree: MenuTree) -> tuple[int, int]:
        node.content_surf, node.content_rect = self._text_cache.get_surf(element, tree.scale, self._theme)
        return node.content_rect.size

    @_measure_content.register
    def _(self, element: Image, node: MenuTree.Node, tree: MenuTree) -> tuple[int, int]:
        image_surf = self.images.get_image(element.image_name) or self.images.get_placeholder()
        node.content_surf = image_surf
        return image_surf.get_width() * tree.scale, image_surf.get_height() * tree.scale

    @_measure_content.register
    def _(self, element: Input, node: MenuTree.Node, tree: MenuTree) -> tuple[int, int]:
        return node.children[0].get_natural_outer_size() if node.children else (0, 0)

    def _place_node(self, node: MenuTree.Node, room: MenuTree.Room, tree: MenuTree, forced: tuple[int | None, int | None] = (None, None)) -> None:
        # ``forced`` is a margin box size that the parent's ``grow`` or stretching chose.
        element = node.element
        if node.is_turned:
            room, forced = MenuTree.Room(room.ph, room.pw), (forced[1], forced[0])
        node.margin_pw, node.margin_ph = _resolve_measure(element.margin, room, tree.scale)
        padding_pw, padding_ph = _resolve_measure(element.padding, room, tree.scale)
        node.inset_pw, node.inset_ph = element.border_thickness + padding_pw, element.border_thickness + padding_ph
        size_pw, size_ph = _resolve_measure(element.size, room, tree.scale)

        if forced[0] is not None:
            node.pw = forced[0] - 2 * node.margin_pw
        elif size_pw:
            node.pw = size_pw
        elif isinstance(element, Division) and room.pw is not None:
            # An auto width fits the content, as far as the room allows.
            node.pw = min(node.natural_pw, room.pw - 2 * node.margin_pw)
        else:
            node.pw = node.natural_pw
        node.pw = max(0, node.pw)
        known_ph = forced[1] - 2 * node.margin_ph if forced[1] is not None else size_ph or None

        content_ph = max(0, known_ph - 2 * node.inset_ph) if known_ph is not None else None
        self._place_content(element, node, MenuTree.Room(max(0, node.pw - 2 * node.inset_pw), content_ph), tree)
        node.ph = max(0, known_ph if known_ph is not None else node.used_ph + 2 * node.inset_ph)

    @singledispatchmethod
    def _place_content(self, element: Element, node: MenuTree.Node, room: MenuTree.Room, tree: MenuTree) -> None:
        # A leaf keeps the content size that measuring gave it.
        pass

    @_place_content.register
    def _(self, element: Division, node: MenuTree.Node, room: MenuTree.Room, tree: MenuTree) -> None:
        if element.direction is DirectionType.ROW:
            self._place_row(element, node, room, tree)
        elif element.direction is DirectionType.COLUMN:
            self._place_column(element, node, room, tree)
        else:
            self._place_stack(element, node, room, tree)

    @_place_content.register
    def _(self, element: Input, node: MenuTree.Node, room: MenuTree.Room, tree: MenuTree) -> None:
        # The view's root always fills the input's content box.
        if not node.children:
            return
        view_node = node.children[0]
        self._place_node(view_node, room, tree, (room.pw, room.ph))
        view_node.px, view_node.py = 0, 0
        node.used_pw, node.used_ph = view_node.get_outer_size()

    def _place_row(self, division: Division, node: MenuTree.Node, room: MenuTree.Room, tree: MenuTree) -> None:
        gap_pw, gap_ph = _resolve_measure(division.gap, room, tree.scale)
        for child in node.children:
            self._place_node(child, room, tree)

        # Lines break where the next child would pass the room.
        lines: list[list[MenuTree.Node]] = []
        line_pw = 0
        for child in node.children:
            child_pw = child.get_outer_size()[0]
            if not lines or (division.is_wrapping and room.pw is not None and line_pw + gap_pw + child_pw > room.pw):
                lines.append([])
                line_pw = -gap_pw
            lines[-1].append(child)
            line_pw += gap_pw + child_pw

        node.used_pw, line_py = 0, 0
        for line in lines:
            gaps_pw = gap_pw * (len(line) - 1)
            free_pw = room.pw - sum(child.get_outer_size()[0] for child in line) - gaps_pw if room.pw is not None else 0
            growing = [child for child in line if child.element.grow > 0]
            if free_pw and growing:
                for child, share_pw in zip(growing, _share(free_pw, [child.element.grow for child in growing])):
                    self._place_node(child, room, tree, (max(0, child.get_outer_size()[0] + share_pw), None))
                free_pw = room.pw - sum(child.get_outer_size()[0] for child in line) - gaps_pw if room.pw is not None else 0

            # A single line fills a known height.
            line_ph = room.ph if len(lines) == 1 and room.ph is not None else max(child.get_outer_size()[1] for child in line)
            if division.alignment is AlignmentType.STRETCH:
                for child in line:
                    child_pw, child_ph = child.get_outer_size()
                    if child_ph != line_ph and _is_auto(child, 1):
                        self._place_node(child, room, tree, (child_pw, line_ph))

            px, extras_pw = _justify(division.justify, max(0, free_pw), len(line))
            for child, extra_pw in zip(line, extras_pw):
                child_pw, child_ph = child.get_outer_size()
                offset_px, offset_py = _resolve_measure(child.element.offset, room, tree.scale)
                child.px = px + offset_px
                child.py = line_py + _align(division.alignment, line_ph, child_ph) + offset_py
                px += child_pw + gap_pw + extra_pw
            node.used_pw = max(node.used_pw, sum(child.get_outer_size()[0] for child in line) + gaps_pw)
            line_py += line_ph + gap_ph
        node.used_ph = max(0, line_py - gap_ph)

    def _place_column(self, division: Division, node: MenuTree.Node, room: MenuTree.Room, tree: MenuTree) -> None:
        gap_pw, gap_ph = _resolve_measure(division.gap, room, tree.scale)
        is_stretching = division.alignment is AlignmentType.STRETCH
        for child in node.children:
            self._place_node(child, room, tree, (room.pw if is_stretching and _is_auto(child, 0) else None, None))

        gaps_ph = gap_ph * max(0, len(node.children) - 1)
        free_ph = room.ph - sum(child.get_outer_size()[1] for child in node.children) - gaps_ph if room.ph is not None else 0
        growing = [child for child in node.children if child.element.grow > 0]
        if free_ph and growing:
            for child, share_ph in zip(growing, _share(free_ph, [child.element.grow for child in growing])):
                child_pw, child_ph = child.get_outer_size()
                self._place_node(child, room, tree, (child_pw, max(0, child_ph + share_ph)))
            free_ph = room.ph - sum(child.get_outer_size()[1] for child in node.children) - gaps_ph if room.ph is not None else 0

        node.used_pw = max((child.get_outer_size()[0] for child in node.children), default=0)
        node.used_ph = sum(child.get_outer_size()[1] for child in node.children) + gaps_ph
        area_pw = room.pw if room.pw is not None else node.used_pw
        py, extras_ph = _justify(division.justify, max(0, free_ph), len(node.children))
        for child, extra_ph in zip(node.children, extras_ph):
            child_pw, child_ph = child.get_outer_size()
            offset_px, offset_py = _resolve_measure(child.element.offset, room, tree.scale)
            child.px = _align(division.alignment, area_pw, child_pw) + offset_px
            child.py = py + offset_py
            py += child_ph + gap_ph + extra_ph

    def _place_stack(self, division: Division, node: MenuTree.Node, room: MenuTree.Room, tree: MenuTree) -> None:
        is_stretching = division.alignment is AlignmentType.STRETCH
        for child in node.children:
            forced_pw = room.pw if is_stretching and _is_auto(child, 0) else None
            forced_ph = room.ph if is_stretching and _is_auto(child, 1) else None
            self._place_node(child, room, tree, (forced_pw, forced_ph))

        offsets = [_resolve_measure(child.element.offset, room, tree.scale) for child in node.children]
        sizes = [child.get_outer_size() for child in node.children]
        node.used_pw = max((pw + max(0, offset_px) for (pw, _), (offset_px, _) in zip(sizes, offsets)), default=0)
        node.used_ph = max((ph + max(0, offset_py) for (_, ph), (_, offset_py) in zip(sizes, offsets)), default=0)
        area_pw = room.pw if room.pw is not None else node.used_pw
        area_ph = room.ph if room.ph is not None else node.used_ph
        for child, (child_pw, child_ph), (offset_px, offset_py) in zip(node.children, sizes, offsets):
            child.px = _align(division.alignment, area_pw, child_pw) + offset_px
            child.py = _align(division.alignment, area_ph, child_ph) + offset_py

    def _render_canvas(self, tree: MenuTree) -> None:
        canvas_surf = _make_surf(*tree.size)
        tree.hit_rects = []
        if tree.root is not None:
            self._render_node(tree.root, tree, canvas_surf, (0, 0), canvas_surf.get_rect(), ())
        canvas_surf.set_clip(None)
        tree.canvas_surf = canvas_surf
        tree.canvas_key = tree.get_scroll_key()

    def _render_node(self, node: MenuTree.Node, tree: MenuTree, target_surf: pygame.Surface, origin: tuple[int, int], clip_rect: pygame.Rect, scroll_nodes: tuple[MenuTree.Node, ...]) -> None:
        px, py = origin[0] + node.px, origin[1] + node.py
        rotation = node.element.rotation
        if rotation is RotationType.NONE:
            self._render_upright(node, tree, target_surf, (px, py), clip_rect, scroll_nodes)
            return

        # A turned node draws upright on a surface of its own, which then turns with every rect inside it.
        upright_pw, upright_ph = node.pw + 2 * node.margin_pw, node.ph + 2 * node.margin_ph
        upright_surf = _make_surf(upright_pw, upright_ph)
        first_idx = len(tree.hit_rects)
        self._render_upright(node, tree, upright_surf, (0, 0), upright_surf.get_rect(), scroll_nodes)
        target_surf.set_clip(clip_rect)
        target_surf.blit(pygame.transform.rotate(upright_surf, _ROTATION_DEGREES[rotation]), (px, py))

        def _turn(rect: pygame.Rect) -> pygame.Rect:
            if rotation is RotationType.LEFT:
                turned = pygame.Rect(rect.y, upright_pw - rect.right, rect.height, rect.width)
            elif rotation is RotationType.RIGHT:
                turned = pygame.Rect(upright_ph - rect.bottom, rect.x, rect.height, rect.width)
            else:
                turned = pygame.Rect(upright_pw - rect.right, upright_ph - rect.bottom, rect.width, rect.height)
            return turned.move(px, py)

        def _turn_node(turned_node: MenuTree.Node) -> None:
            turned_node.rect = _turn(turned_node.rect)
            turned_node.clip_rect = _turn(turned_node.clip_rect).clip(clip_rect)
            for child in turned_node.children:
                _turn_node(child)

        _turn_node(node)
        tree.hit_rects[first_idx:] = [(element, owner, _turn(rect).clip(clip_rect)) for element, owner, rect in tree.hit_rects[first_idx:]]

    def _render_upright(self, node: MenuTree.Node, tree: MenuTree, target_surf: pygame.Surface, pos: tuple[int, int], clip_rect: pygame.Rect, scroll_nodes: tuple[MenuTree.Node, ...]) -> None:
        element = node.element
        node.rect = pygame.Rect(pos[0] + node.margin_pw, pos[1] + node.margin_ph, node.pw, node.ph)
        node.clip_rect, node.scroll_nodes = clip_rect, scroll_nodes
        tree.hit_rects.append((element, node.owner, node.rect.clip(clip_rect)))
        content_rect = node.get_content_rect()

        target_surf.set_clip(clip_rect)
        rect_surf = self._rect_cache.get_surf(element, node.pw, node.ph, self._theme)
        if rect_surf is not None:
            self._render_surf(element, rect_surf, node.rect.topleft, target_surf, tree)
        if isinstance(element, Text) and node.content_surf is not None and node.content_rect is not None:
            text_pos = (content_rect.x - node.content_rect.x, content_rect.y - node.content_rect.y)
            self._render_surf(element, node.content_surf, text_pos, target_surf, tree)
        elif isinstance(element, Image) and node.content_surf is not None and content_rect.width and content_rect.height:
            self._render_surf(element, pygame.transform.scale(node.content_surf, content_rect.size), content_rect.topleft, target_surf, tree)

        if not isinstance(element, Division):
            for child in node.children:
                self._render_node(child, tree, target_surf, content_rect.topleft, clip_rect, scroll_nodes)
            return
        # Clipping keeps children inside the padding box.
        if element.overflow is not OverflowType.VISIBLE:
            thickness = element.border_thickness
            padding_rect = pygame.Rect(node.rect.x + thickness, node.rect.y + thickness, max(0, node.pw - 2 * thickness), max(0, node.ph - 2 * thickness))
            clip_rect = padding_rect.clip(clip_rect)
        scroll_py = 0
        if element.overflow is OverflowType.SCROLL:
            scroll_py = max(0, min(tree.menu.get_scroll_py(element), node.get_max_scroll_py()))
            tree.menu.set_scroll_py(element, scroll_py)
            scroll_nodes = (*scroll_nodes, node)
        for child in node.children:
            self._render_node(child, tree, target_surf, (content_rect.x, content_rect.y - scroll_py), clip_rect, scroll_nodes)
        if element.overflow is OverflowType.SCROLL and node.get_max_scroll_py():
            self._render_scrollbar(node, tree, target_surf, clip_rect, scroll_py)

    def _render_surf(self, element: Element, surf: pygame.Surface, pos: tuple[int, int], target_surf: pygame.Surface, tree: MenuTree) -> None:
        shadow_surf = self._shadow_cache.get_surf(element, surf, self._theme)
        if shadow_surf is not None:
            shadow_px, shadow_py = _resolve_measure(element.shadow_offset, MenuTree.Room(*surf.get_size()), tree.scale)
            target_surf.blit(shadow_surf, (pos[0] + shadow_px, pos[1] + shadow_py))
        target_surf.blit(surf, pos)

    def _render_scrollbar(self, node: MenuTree.Node, tree: MenuTree, target_surf: pygame.Surface, clip_rect: pygame.Rect, scroll_py: int) -> None:
        # ``clip_rect`` is the visible padding box, and the bar runs down its right edge.
        track_ph = clip_rect.height
        if track_ph <= 0:
            return
        # The thumb is to the track as the visible part is to everything that can scroll past.
        max_scroll_py = node.get_max_scroll_py()
        thumb_ph = min(track_ph, max(_SCROLLBAR_MIN_PH, track_ph * track_ph // (track_ph + max_scroll_py)))
        thumb_rect = pygame.Rect(0, (track_ph - thumb_ph) * scroll_py // max_scroll_py, _SCROLLBAR_PW, thumb_ph)

        # Drawing writes without blending, so that the bar draws on a strip of its own that then blends over the canvas.
        strip_surf = _make_surf(_SCROLLBAR_PW, track_ph)
        strip_surf.fill(_make_color(ThemeColorType.SURFACE_INPUT, _SCROLLBAR_ALPHA, self._theme))
        strip_surf.fill(_make_color(ThemeColorType.SURFACE_DISPLAY, _SCROLLBAR_ALPHA, self._theme), thumb_rect)
        pygame.draw.rect(strip_surf, _make_color(ThemeColorType.BORDER_DISPLAY, _SCROLLBAR_ALPHA, self._theme), thumb_rect, 1)
        target_surf.set_clip(clip_rect)
        target_surf.blit(strip_surf, (clip_rect.right - _SCROLLBAR_PW, clip_rect.y))

    def _present_output(self, tree: MenuTree) -> pygame.Surface:
        canvas_surf = tree.canvas_surf
        if canvas_surf is None:
            raise ValueError(f"Invalid {canvas_surf=}")
        if not tree.surface_nodes:
            return canvas_surf

        # Each ``Surface`` draws over a copy of the cached canvas in every frame, so that nothing draws on top of it.
        if tree.output_surf is None:
            tree.output_surf = _make_surf(*canvas_surf.get_size())
        output_surf = tree.output_surf
        # MAX against a cleared surface copies the canvas exactly, where a normal blit would blend its translucent pixels.
        output_surf.fill((0, 0, 0, 0))
        output_surf.blit(canvas_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MAX)
        for node in tree.surface_nodes:
            element = node.element
            content_rect = node.get_content_rect()
            visible_rect = content_rect.clip(node.clip_rect)
            if not isinstance(element, Surface) or not visible_rect.width or not visible_rect.height:
                continue
            output_surf.set_clip(visible_rect)
            output_surf.blit(element.make_surf(content_rect.width, content_rect.height), content_rect.topleft)
        output_surf.set_clip(None)
        return output_surf


class DebugRenderer:
    """
    A ``MenuRenderer`` with overlays for frame statistics, the hovered rect
    and every hit area. The overlays draw on a copy of the wrapped output.
    """

    def __init__(self, renderer: MenuRenderer, use_stats_overlay: bool = False, use_hover_border: bool = False, use_hit_rects: bool = False) -> None:
        self.renderer: MenuRenderer = renderer
        self.use_stats_overlay: bool = use_stats_overlay
        self.use_hover_border: bool = use_hover_border
        self.use_hit_rects: bool = use_hit_rects
        self._last_tree: MenuTree | None = None
        self._last_canvas_surf: pygame.Surface | None = None
        self._sample_time = time.perf_counter()
        self._counts = {"fps": 0, "composes": 0, "canvases": 0}
        self._rates = {"fps": 0.0, "composes": 0.0, "canvases": 0.0}
        self._font: pygame.font.Font | None = None
        self._overlay_surf: pygame.Surface | None = None
        self._overlay_key: tuple[tuple[str, str], ...] | None = None

    def __getattr__(self, name: str) -> Any:
        # Everything else passes through to the wrapped renderer.
        return getattr(self.renderer, name)

    # -------------------------------------------------------------------------

    @property
    def theme(self) -> Theme:
        """The theme of the wrapped renderer."""
        return self.renderer.theme

    @theme.setter
    def theme(self, theme: Theme) -> None:
        self.renderer.theme = theme

    @property
    def scale(self) -> int:
        """The scale of the wrapped renderer."""
        return self.renderer.scale

    @scale.setter
    def scale(self, scale: int) -> None:
        self.renderer.scale = scale

    # -------------------------------------------------------------------------

    def toggle_stats_overlay(self) -> bool:
        """Switch the statistics overlay. Return whether it now shows."""
        self.use_stats_overlay = not self.use_stats_overlay
        return self.use_stats_overlay

    def toggle_hover_border(self) -> bool:
        """Switch the border around the hovered rect. Return whether it now shows."""
        self.use_hover_border = not self.use_hover_border
        return self.use_hover_border

    def toggle_hit_rects(self) -> bool:
        """Switch the outlines of every hit area. Return whether they now show."""
        self.use_hit_rects = not self.use_hit_rects
        return self.use_hit_rects

    def render(self, menu: Menu, size: tuple[int, int]) -> pygame.Surface:
        """Return ``menu`` drawn with the overlays that are switched on."""
        output_surf = self.renderer.render(menu, size)
        self._count_frame()
        if not (self.use_stats_overlay or self.use_hover_border or self.use_hit_rects):
            return output_surf
        # The wrapped renderer returns the same surface while nothing changes, so that drawing on it would leak into later frames.
        output_surf = output_surf.copy()
        tree = self.renderer._get_tree(menu)
        if tree is not None and self.use_hit_rects:
            self._render_hit_rects(output_surf, tree)
        if tree is not None and self.use_hover_border:
            self._render_hover_border(output_surf, tree)
        if self.use_stats_overlay:
            self._render_stats_overlay(output_surf, menu, tree)
        return output_surf

    # -------------------------------------------------------------------------

    def _count_frame(self) -> None:
        tree = self.renderer._menu_tree
        canvas_surf = tree.canvas_surf if tree is not None else None
        self._counts["fps"] += 1
        if tree is not self._last_tree:
            self._counts["composes"] += 1
            self._last_tree = tree
        if canvas_surf is not self._last_canvas_surf:
            self._counts["canvases"] += 1
            self._last_canvas_surf = canvas_surf
        now = time.perf_counter()
        elapsed = now - self._sample_time
        if elapsed >= _DEBUG_SAMPLE_SECONDS:
            self._rates = {name: count / elapsed for name, count in self._counts.items()}
            self._counts = dict.fromkeys(self._counts, 0)
            self._sample_time = now

    def _get_hovered(self, tree: MenuTree) -> tuple[Element, pygame.Rect] | None:
        if not pygame.mouse.get_focused():
            return None
        pos = pygame.mouse.get_pos()
        return next(((element, rect) for element, _, rect in reversed(tree.hit_rects) if rect.collidepoint(pos)), None)

    def _render_hit_rects(self, output_surf: pygame.Surface, tree: MenuTree) -> None:
        for element, _, rect in tree.hit_rects:
            if isinstance(element, Input) or element.part is not None:
                pygame.draw.rect(output_surf, _DEBUG_HIT_RECT_COLOR, rect, 1)

    def _render_hover_border(self, output_surf: pygame.Surface, tree: MenuTree) -> None:
        hovered = self._get_hovered(tree)
        if hovered is None:
            return
        rect = hovered[1].clip(output_surf.get_rect())
        if not rect.width or not rect.height:
            return
        # White minus the pixels gives their inverse, made opaque so that it also shows over a clear output.
        inverted_surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        inverted_surf.fill("#FFFFFFFF")
        inverted_surf.blit(output_surf.subsurface(rect), (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        thickness = min(_DEBUG_BORDER_THICKNESS, rect.width, rect.height)
        strips = (
            pygame.Rect(0, 0, rect.width, thickness),
            pygame.Rect(0, rect.height - thickness, rect.width, thickness),
            pygame.Rect(0, 0, thickness, rect.height),
            pygame.Rect(rect.width - thickness, 0, thickness, rect.height),
        )
        for strip in strips:
            output_surf.blit(inverted_surf, (rect.x + strip.x, rect.y + strip.y), strip)

    def _render_stats_overlay(self, output_surf: pygame.Surface, menu: Menu, tree: MenuTree | None) -> None:
        mb = 1024 * 1024
        hovered = self._get_hovered(tree) if tree is not None else None
        hit_rects = tree.hit_rects if tree is not None else []
        rows = (
            ("FPS", f"{self._rates['fps']:.0f}"),
            ("menu", menu.id),
            ("elements", f"{len(hit_rects)} ({sum(isinstance(element, Input) for element, _, _ in hit_rects)} inputs)"),
            ("composes/s", f"{self._rates['composes']:.1f}"),
            ("canvases/s", f"{self._rates['canvases']:.1f}"),
            ("text cache", f"{self.renderer._text_cache.nbytes / mb:.1f} MB"),
            ("rect cache", f"{self.renderer._rect_cache.nbytes / mb:.1f} MB"),
            ("shadow cache", f"{self.renderer._shadow_cache.nbytes / mb:.1f} MB"),
            ("hover", f"{hovered[0]!r} {hovered[1].width}x{hovered[1].height} at ({hovered[1].x}, {hovered[1].y})" if hovered is not None else "-"),
        )
        if self._overlay_surf is None or rows != self._overlay_key:
            self._overlay_surf, self._overlay_key = self._make_overlay_surf(rows), rows
        output_surf.blit(self._overlay_surf, (_DEBUG_PADDING, _DEBUG_PADDING))

    def _make_overlay_surf(self, rows: tuple[tuple[str, str], ...]) -> pygame.Surface:
        if self._font is None:
            self._font = pygame.font.Font(None, 18)
        label_surfs = [self._font.render(label, True, "#A0A8B8") for label, _ in rows]
        value_surfs = [self._font.render(value, True, "#F0F0F0") for _, value in rows]
        # The default font is not monospaced, so that the values take a column of their own.
        value_px = 3 * _DEBUG_PADDING + max(surf.get_width() for surf in label_surfs)
        line_ph = self._font.get_linesize()
        overlay_surf = pygame.Surface((value_px + max(surf.get_width() for surf in value_surfs) + _DEBUG_PADDING, line_ph * len(rows) + 2 * _DEBUG_PADDING), pygame.SRCALPHA)
        overlay_surf.fill("#000000C0")
        for idx, (label_surf, value_surf) in enumerate(zip(label_surfs, value_surfs)):
            overlay_surf.blit(label_surf, (_DEBUG_PADDING, _DEBUG_PADDING + idx * line_ph))
            overlay_surf.blit(value_surf, (value_px, _DEBUG_PADDING + idx * line_ph))
        return overlay_surf


# -----------------------------------------------------------------------------


def _resolve_measure(measure: Measure, room: MenuTree.Room, scale: int) -> tuple[int, int]:
    # Zero stands for a size that the content decides, and for a ``Relative`` value with no room to be a fraction of.

    def _resolve(value: float, room_p: int | None) -> int:
        if isinstance(value, Relative):
            # Rounding first drops the float error that would floor ``rel(0.3) * 10`` to 2.
            return 0 if room_p is None else math.floor(round(value * room_p, 6))
        return round(value * scale)

    return _resolve(measure[0], room.pw), _resolve(measure[1], room.ph)


def _is_auto(node: MenuTree.Node, axis: int) -> bool:
    # A turned node shows its own height as its width.
    return node.element.size[axis ^ node.is_turned] == 0


def _share(amount: int, weights: list[float]) -> list[int]:
    # Rounding the running total, rather than each share, makes the shares add up to ``amount``.
    total, running, given = sum(weights), 0.0, 0
    shares = []
    for weight in weights:
        running += weight
        target = round(amount * running / total)
        shares.append(target - given)
        given = target
    return shares


def _justify(justify: JustifyType, free_p: int, count: int) -> tuple[int, list[int]]:
    # Return where the first child starts and the extra room after each child.
    if justify is JustifyType.SPACE_BETWEEN and count > 1:
        return 0, [*_share(free_p, [1.0] * (count - 1)), 0]
    start_p = {JustifyType.CENTER: free_p // 2, JustifyType.END: free_p}.get(justify, 0)
    return start_p, [0] * count


def _align(alignment: AlignmentType, area_p: int, size_p: int) -> int:
    # A child larger than the area starts at its start, so that its start stays in view.
    free_p = max(0, area_p - size_p)
    return {AlignmentType.CENTER: free_p // 2, AlignmentType.END: free_p}.get(alignment, 0)


def _make_color(color: Color, alpha: int, theme: Theme) -> pygame.Color:
    rgba = pygame.Color(theme.get_rgba(color))
    rgba.a = rgba.a * alpha // 255
    return rgba


def _make_surf(pw: int, ph: int) -> pygame.Surface:
    surf = pygame.Surface((max(0, pw), max(0, ph)), pygame.SRCALPHA)
    if pygame.display.get_surface() is not None:
        surf = surf.convert_alpha()
    return surf
