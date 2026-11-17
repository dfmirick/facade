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

from .theme import ThemeColorType


FLOAT_REGEX = r"^[+-]?(\d+(\.\d*)?|\.\d+)$"
INT_REGEX = r"^[+-]?\d+$"
LETTERS_REGEX = r"^[A-Za-z]+$"
ALPHANUMERIC_REGEX = r"^[A-Za-z0-9]+$"
RGBA_REGEX = r"^#[0-9a-fA-F]{8}$"
BOOL_REGEX = r"^[01]$"

TRANSPARENT: RGBA = "#00000000"
BLACK: RGBA = "#000000FF"
RED: RGBA = "#FF0000FF"
GREEN: RGBA = "#00FF00FF"
BLUE: RGBA = "#0000FFFF"
YELLOW: RGBA = "#FFFF00FF"
MAGENTA: RGBA = "#FF00FFFF"
CYAN: RGBA = "#00FFFFFF"
WHITE: RGBA = "#FFFFFFFF"

# The bundled pixel font draws one font pixel per screen pixel at 14px, and stays
# crisp only at whole multiples of it. Other sizes give uneven strokes.
NATIVE_FONT_SIZE: int = 14

# Every input shares one box: 8px capitals with 6px of padding and a 1px border on each side.
_CONTROL_SIZE: Measure = (148.0, 22.0)
_CONTROL_PADDING: Measure = (6.0, 6.0)
_CONTROL_SHADOW_ALPHA: int = 0xB0
# Boxes split into parts keep 3px between the border and each part, like the toggle's filled half.
_PART_PADDING: Measure = (3.0, 3.0)

_UNSET = object()  # Marks an attribute not yet assigned on an instance.

RGBA = Annotated[str, f"regex:{RGBA_REGEX}"]
Measure = Annotated[tuple[float, float], ""]
Color = RGBA | ThemeColorType  # A fixed colour, or a role the active theme decides.
# One paragraph of a TextBlock: plain text, or strings mixed with styled spans. The alias is lazy because ``Text`` comes later.
type Paragraph = str | list[str | Text]


# -----------------------------------------------------------------------------


class MeasureType(Enum):
    """"""

    ABSOLUTE = auto()
    RELATIVE = auto()


class JustifyType(Enum):
    """"""

    START = auto()
    CENTER = auto()
    END = auto()


class AlignmentType(Enum):
    """"""

    TOPLEFT = auto()
    MIDTOP = auto()
    TOPRIGHT = auto()
    MIDLEFT = auto()
    CENTER = auto()
    MIDRIGHT = auto()
    BOTTOMLEFT = auto()
    MIDBOTTOM = auto()
    BOTTOMRIGHT = auto()


class TextDecorationType(Flag):
    """"""

    NONE = 0
    ANTIALIASING = auto()
    BOLD = auto()
    ITALIC = auto()
    STRIKETHROUGH = auto()
    UNDERLINE = auto()


class OverflowType(Enum):
    """"""

    CLIP = auto()
    EXTEND = auto()
    OVERFLOW = auto()


class RotationType(Enum):
    """"""

    NONE = 0
    LEFT = auto()
    RIGHT = auto()
    UPTURNED = auto()


# -----------------------------------------------------------------------------


@dataclass(kw_only=True, repr=False)
class Element(ABC):
    """"""

    # Unique identifier for an element instance.
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    
    # Incremented whenever an element instance changes state.
    revision: ClassVar[int] = 0

    size: Measure = (0.0, 0.0)
    anchor: Measure = (0.0, 0.0)
    margin: Measure = (0.0, 0.0)
    offset: Measure = (0.0, 0.0)
    padding: Measure = (0.0, 0.0)

    size_type: MeasureType = MeasureType.ABSOLUTE
    anchor_type: MeasureType = MeasureType.ABSOLUTE
    margin_type: MeasureType = MeasureType.ABSOLUTE
    offset_type: MeasureType = MeasureType.ABSOLUTE
    padding_type: MeasureType = MeasureType.ABSOLUTE

    justify: JustifyType = JustifyType.CENTER
    alignment: AlignmentType = AlignmentType.TOPLEFT
    overflow: OverflowType = OverflowType.EXTEND
    rotation: RotationType = RotationType.NONE

    background_color: Color = WHITE
    background_alpha: int = 0xFF

    border_thickness: int = 0
    border_color: Color = TRANSPARENT
    border_alpha: int = 0xFF

    shadow_color: Color = TRANSPARENT
    shadow_alpha: int = 0x80
    shadow_scale: float = 1.0
    shadow_offset: Measure = (3.0, 3.0)
    
    shadow_offset_type: MeasureType = MeasureType.ABSOLUTE

    is_selectable: bool = True
    is_visible: bool = True
    is_fixed: bool = False

    def __repr__(self) -> str:
        # A concise representation of an element instance.
        return f"{type(self).__qualname__}(id={self.id!r})"

    def __setattr__(self, name, value):
        # Increment the class revision whenever an attribute is changed.
        current = self.__dict__.get(name, _UNSET)
        if current is not _UNSET and current is not value and current != value:
            Element.revision += 1
        object.__setattr__(self, name, value)


# -----------------------------------------------------------------------------


@dataclass(kw_only=True, repr=False)
class Division(Element):
    """"""

    elements: list[Element] = field(default_factory=lambda: [])
    gap: Measure = (4.0, 4.0)  # Spacing between internal elements.
    gap_measure: MeasureType = MeasureType.ABSOLUTE
    background_color: Color = TRANSPARENT
    shadow_color: Color = TRANSPARENT
    is_selectable: bool = False  # Containers are not directly selectable.


@dataclass(kw_only=True, repr=False)
class HorizontalDivision(Division):
    """"""


@dataclass(kw_only=True, repr=False)
class VerticalDivision(Division):
    """"""


@dataclass(kw_only=True, repr=False)
class Gap(Element):
    """"""

    background_color: Color = TRANSPARENT
    is_selectable: bool = False


@dataclass(kw_only=True, repr=False)
class Fill(Element):
    """"""

    pass


# -----------------------------------------------------------------------------


@dataclass(kw_only=True, repr=False)
class Text(Element):
    """"""
    """"""

    text: str = ""
    text_color: Color = ThemeColorType.TEXT_NORMAL
    text_background: Color = TRANSPARENT  # Highlight color.
    text_alpha: int = 0xFF
    text_decorations: TextDecorationType = TextDecorationType.NONE
    font_name: str = "editundo.ttf"
    font_size: int = NATIVE_FONT_SIZE
    background_color: Color = TRANSPARENT
    is_selectable: bool = False  # Static labels are not selectable.
    is_wrappable: bool = False


@dataclass(kw_only=True, repr=False)
class NormalText(Text):
    """"""

    font_size: int = NATIVE_FONT_SIZE
    text_color: Color = ThemeColorType.TEXT_NORMAL
    # Plain weight: pygame's synthetic bold thickens the pixel font's strokes.
    text_decorations: TextDecorationType = TextDecorationType.NONE


@dataclass(kw_only=True, repr=False)
class TitleText(Text):
    """"""

    font_size: int = NATIVE_FONT_SIZE * 5
    text_color: Color = ThemeColorType.HEADING
    text_decorations: TextDecorationType = TextDecorationType.NONE


@dataclass(kw_only=True, repr=False)
class SubtitleText(Text):
    """"""

    font_size: int = NATIVE_FONT_SIZE
    text_color: Color = ThemeColorType.SURFACE_INPUT
    text_background: Color = ThemeColorType.FILL
    text_decorations: TextDecorationType = TextDecorationType.NONE


@dataclass(kw_only=True, repr=False)
class HeadingOneText(Text):
    """"""

    font_name: str = "editundo.ttf"
    font_size: int = NATIVE_FONT_SIZE * 4
    text_color: Color = ThemeColorType.HEADING
    shadow_color: Color = ThemeColorType.HEADING_SHADOW
    shadow_offset: Measure = (4.0, 4.0)  # One font pixel at this size.
    text_decorations: TextDecorationType = TextDecorationType.NONE


@dataclass(kw_only=True, repr=False)
class HeadingTwoText(Text):
    """"""

    font_name: str = "editundo.ttf"
    font_size: int = NATIVE_FONT_SIZE * 2
    text_color: Color = ThemeColorType.HEADING
    shadow_color: Color = ThemeColorType.HEADING_SHADOW
    shadow_offset: Measure = (2.0, 2.0)
    text_decorations: TextDecorationType = TextDecorationType.NONE


@dataclass(kw_only=True, repr=False)
class HeadingThreeText(Text):
    """"""

    font_name: str = "editundo.ttf"
    font_size: int = NATIVE_FONT_SIZE
    text_color: Color = ThemeColorType.HEADING
    shadow_color: Color = ThemeColorType.HEADING_SHADOW
    shadow_offset: Measure = (1.0, 1.0)
    text_decorations: TextDecorationType = TextDecorationType.NONE


@dataclass(kw_only=True, repr=False)
class Image(Element):
    """"""

    image_path: str  # Path to the sprite image file.
    alignment: AlignmentType = AlignmentType.BOTTOMRIGHT
    is_fixed: bool = True
    background_color: Color = TRANSPARENT
    is_selectable: bool = False  # Images are not selectable.


@dataclass(kw_only=True, repr=False)
class TextBlock(Element):
    """"""

    @dataclass(kw_only=True, repr=False)
    class BodyText(NormalText):
        """"""

    @dataclass(kw_only=True, repr=False)
    class EmphasisText(NormalText):
        """"""

        text_color: Color = ThemeColorType.HEADING

    @dataclass(kw_only=True, repr=False)
    class AsideText(NormalText):
        """"""

        text_color: Color = ThemeColorType.TEXT_MUTED

    paragraphs: list[Paragraph] = field(default_factory=list)
    body_text: Text = field(default_factory=BodyText)
    line_gap_ph: int = 6  # From the baseline of one line to the capitals of the next.
    paragraph_gap_ph: int = 14
    background_color: Color = TRANSPARENT
    is_selectable: bool = False


@dataclass(kw_only=True, repr=False)
class BulletList(TextBlock):
    """"""

    paragraph_gap_ph: int = 8
    bullet_color: Color = ThemeColorType.HEADING
    bullet_pw: int = 4
    bullet_gap_pw: int = 6  # Between the bullet and the item's text.


@dataclass(kw_only=True, repr=False)
class CreditList(Element):
    """"""

    @dataclass(kw_only=True, repr=False)
    class RoleText(NormalText):
        """"""

        text_color: Color = ThemeColorType.TEXT_MUTED

    @dataclass(kw_only=True, repr=False)
    class NameText(NormalText):
        """"""

    credits: list[tuple[str, str]] = field(default_factory=list)  # (role, name) pairs.
    role_text: Text = field(default_factory=RoleText)
    name_text: Text = field(default_factory=NameText)
    leader_color: Color = ThemeColorType.BORDER_DISPLAY
    dot_pw: int = 2  # Each dot is square.
    dot_gap_pw: int = 2
    leader_gap_pw: int = 6  # Kept clear between the leader and the text on either side.
    row_gap_ph: int = 6
    background_color: Color = TRANSPARENT
    is_selectable: bool = False


@dataclass(kw_only=True, repr=False)
class SectionHeader(Element):
    """"""

    @dataclass(kw_only=True, repr=False)
    class HeaderText(NormalText):
        """"""

        text_color: Color = ThemeColorType.HEADING

    label: Text = field(default_factory=HeaderText)
    rule_color: Color = ThemeColorType.BORDER_DISPLAY
    rule_ph: int = 2
    rule_gap_pw: int = 6  # Between the label and the rule.
    background_color: Color = TRANSPARENT
    is_selectable: bool = False


@dataclass(kw_only=True, repr=False)
class ColorPatch(Element):
    """"""

    color: RGBA
    cell_pw: int  # Each checkerboard square is this wide and tall.
    cell_colors: tuple[Color, Color]

    background_color: Color = TRANSPARENT
    is_selectable: bool = False


@dataclass(kw_only=True, repr=False)
class SegmentStrip(Element):
    """"""

    count: int
    filled: int
    segment_pw: int
    segment_ph: int
    gap_pw: int
    fill_color: Color
    empty_color: Color

    background_color: Color = TRANSPARENT
    is_selectable: bool = False


@dataclass(kw_only=True, repr=False)
class ProgressBar(Element):
    """"""

    @dataclass(kw_only=True, repr=False)
    class NumberText(NormalText):
        """"""

    value: float = 0.0  # Current value. Values outside the range are clamped when drawn.
    range: tuple[float, float] = (0.0, 1.0)  # Values drawn as an empty and a full bar.
    segments: int = 10  # The segments share whatever width the bar box has.
    segment_gap_pw: int = 2
    segment_ph: int = 8  # The height of a capital at the native font size.
    fill_color: Color = ThemeColorType.FILL
    empty_color: Color = ThemeColorType.SURFACE_INPUT
    number_text: Text = field(default_factory=NumberText)
    value_format: str = "{fraction:.0%}"  # str.format pattern given ``value`` and ``fraction``.
    number_pw: int = 40  # Fits "100%".
    box_gap_pw: int = 6  # Between the bar box and the number box.
    use_number: bool = True
    size: Measure = _CONTROL_SIZE
    padding: Measure = _CONTROL_PADDING
    alignment: AlignmentType = AlignmentType.CENTER
    background_color: Color = ThemeColorType.SURFACE_DISPLAY
    border_color: Color = ThemeColorType.BORDER_DISPLAY
    border_thickness: int = 1
    shadow_color: Color = TRANSPARENT  # Display boxes sit flat. Only inputs cast a shadow.
    shadow_alpha: int = _CONTROL_SHADOW_ALPHA
    is_selectable: bool = False

    def get_fraction(self, value: float | None = None) -> float:
        """"""
        value = self.value if value is None else value
        low, high = self.range
        if high == low:
            return 0.0
        return min(1.0, max(0.0, (value - low) / (high - low)))

    def get_number(self, value: float | None = None) -> str:
        """"""
        value = self.value if value is None else value
        return self.value_format.format(value=value, fraction=self.get_fraction(value))


# -----------------------------------------------------------------------------


@dataclass(kw_only=True, repr=False)
class InteractiveElement(Element):
    """"""

    value: Any = ""
    action: Callable[..., Any] = field(default=lambda v: True)

    is_called: bool = False

    def __call__(self) -> bool:
        self.is_called = True
        return self.action(self.value)


@dataclass(kw_only=True, repr=False)
class Button(InteractiveElement):
    """"""

    @dataclass(kw_only=True, repr=False)
    class ButtonText(NormalText):
        """"""

    label: Text = field(default_factory=ButtonText)
    action: Callable[[], Any] = field(default=lambda: None)

    size: Measure = _CONTROL_SIZE
    padding: Measure = _CONTROL_PADDING
    alignment: AlignmentType = AlignmentType.CENTER
    background_color: Color = ThemeColorType.SURFACE_INPUT
    border_color: Color = ThemeColorType.BORDER_INPUT
    border_thickness: int = 1
    shadow_color: Color = ThemeColorType.SHADOW
    shadow_alpha: int = _CONTROL_SHADOW_ALPHA
    selected_border_color: Color = ThemeColorType.PRIMARY
    selected_text_color: Color = ThemeColorType.PRIMARY

    def __call__(self) -> Any:
        """"""
        self.is_called = True
        return self.action()


@dataclass(kw_only=True, repr=False)
class PrimaryButton(Button):
    """"""

    @dataclass(kw_only=True, repr=False)
    class PrimaryButtonText(NormalText):
        """"""

        text_color: Color = ThemeColorType.SURFACE_INPUT

    label: Text = field(default_factory=PrimaryButtonText)
    padding: Measure = (3.0, 3.0)  # Gap around the bar, the same on every side.
    fill_color: Color = ThemeColorType.FILL
    selected_fill_color: Color = ThemeColorType.PRIMARY
    selected_text_color: Color = ThemeColorType.SURFACE_INPUT  # Still cut out when the bar is lit.


@dataclass(kw_only=True, repr=False)
class Toggle(InteractiveElement):
    """"""

    @dataclass(kw_only=True, repr=False)
    class ToggleText(NormalText):
        """"""

        text_color: Color = ThemeColorType.TEXT_MUTED

    value: bool = False
    action: Callable[[Any], bool] = field(default=lambda v: True)
    label: Toggle.ToggleText = field(default_factory=ToggleText)
    false_text: str = "FALSE"
    true_text: str = "TRUE"
    size: Measure = _CONTROL_SIZE
    padding: Measure = _PART_PADDING
    alignment: AlignmentType = AlignmentType.CENTER
    background_color: Color = ThemeColorType.SURFACE_INPUT
    border_color: Color = ThemeColorType.BORDER_INPUT
    border_thickness: int = 1
    shadow_color: Color = ThemeColorType.SHADOW
    shadow_alpha: int = _CONTROL_SHADOW_ALPHA
    fill_color: Color = ThemeColorType.FILL
    edited_fill_color: Color = ThemeColorType.WARNING
    filled_text_color: Color = ThemeColorType.SURFACE_INPUT
    selected_border_color: Color = ThemeColorType.PRIMARY
    selected_text_color: Color = ThemeColorType.PRIMARY  # The option it would switch to, while focused.

    def __call__(self) -> bool:
        """"""
        self.value = not self.value
        self.is_called = True
        return self.action(self.value)

    def set_value(self, value: bool) -> bool:
        """"""
        if value == self.value:
            return False
        return self()


@dataclass(kw_only=True, repr=False)
class Slider(InteractiveElement, ProgressBar):
    """"""

    value: float = 0.0
    range: tuple[float, float] = (0, 1)
    step: float = 0.1
    left_arrow: Text = field(default_factory=lambda: Selector.LeftShiftArrow())
    right_arrow: Text = field(default_factory=lambda: Selector.RightShiftArrow())
    gap: Measure = (2.0, 0.0)  # Between each arrow's pressable area and the segments.
    action: Callable[[Any], bool] = field(default=lambda v: True)
    empty_color: Color = ThemeColorType.SURFACE_DISPLAY

    # InteractiveElement restores Element's defaults over ProgressBar's, so the box is declared again.
    size: Measure = _CONTROL_SIZE
    padding: Measure = _PART_PADDING
    alignment: AlignmentType = AlignmentType.CENTER
    background_color: Color = ThemeColorType.SURFACE_INPUT
    border_color: Color = ThemeColorType.BORDER_INPUT
    border_thickness: int = 1
    shadow_color: Color = ThemeColorType.SHADOW
    shadow_alpha: int = _CONTROL_SHADOW_ALPHA
    selected_border_color: Color = ThemeColorType.PRIMARY
    selected_arrow_color: Color = ThemeColorType.PRIMARY
    disabled_arrow_color: Color = ThemeColorType.TEXT_DISABLED
    altered_color: Color = ThemeColorType.WARNING  # Segments and number once the value has been changed.
    is_selectable: bool = True
    is_edited: bool = field(default=False, init=False, repr=False)

    def increment(self) -> bool:
        """"""
        return self._set_value(min(self.range[1], round(self.value + self.step, 10)))

    def decrement(self) -> bool:
        """"""
        return self._set_value(max(self.range[0], round(self.value - self.step, 10)))

    def _set_value(self, value: float) -> bool:
        if value == self.value:
            return False
        self.value = value
        self.is_edited = True
        self.is_called = True
        self.action(self.value)
        return True


@dataclass(kw_only=True, repr=False)
class Selector(InteractiveElement):
    """"""

    @dataclass(kw_only=True, repr=False)
    class LeftShiftArrow(NormalText):
        text: str = "<"

    @dataclass(kw_only=True, repr=False)
    class RightShiftArrow(NormalText):
        text: str = ">"

    @dataclass(kw_only=True, repr=False)
    class SelectionText(NormalText):
        text: str = "[SELECTION]"

    @dataclass(kw_only=True, repr=False)
    class NumberText(NormalText):
        pass

    @dataclass(kw_only=True, repr=False)
    class CountText(NormalText):
        text_color: Color = ThemeColorType.TEXT_MUTED

    action: Callable[[Any], bool] = field(default=lambda v: True)
    alignment: AlignmentType = AlignmentType.CENTER
    altered_selection_color: Color = ThemeColorType.WARNING
    background_color: Color = ThemeColorType.SURFACE_INPUT
    border_color: Color = ThemeColorType.BORDER_INPUT
    border_thickness: int = 1
    box_gap_pw: int = 6
    count_format: str = "/{count}"
    count_text: Text = field(default_factory=CountText)
    disabled_arrow_color: Color = ThemeColorType.TEXT_DISABLED
    gap: Measure = (2.0, 0.0)
    is_edited: bool = field(default=False, init=False, repr=False)
    left_arrow: LeftShiftArrow = field(default_factory=LeftShiftArrow)
    number_format: str = "{position}"
    number_pw: int = 40
    number_text: Text = field(default_factory=NumberText)
    padding: Measure = _PART_PADDING
    right_arrow: RightShiftArrow = field(default_factory=RightShiftArrow)
    selected_arrow_color: Color = ThemeColorType.PRIMARY
    selected_border_color: Color = ThemeColorType.PRIMARY
    selection_text: SelectionText = field(default_factory=SelectionText)
    selections: tuple[str, ...] = ("",)
    shadow_alpha: int = _CONTROL_SHADOW_ALPHA
    shadow_color: Color = ThemeColorType.SHADOW
    size: Measure = _CONTROL_SIZE
    use_number: bool = True
    value: int = 0

    def get_number(self) -> tuple[str, str]:
        """"""
        number = self.number_format.format(position=self.value + 1)
        count = self.count_format.format(count=len(self.selections))
        return number, count

    def get_selection(self) -> str:
        return self.selections[self.value]

    def next(self, is_wrapping: bool = False) -> bool:
        last = len(self.selections) - 1
        index = 0 if is_wrapping and self.value >= last else min(self.value + 1, last)
        return self._set_index(index)

    def previous(self) -> bool:
        index = max(self.value - 1, 0)
        return self._set_index(index)

    def _set_index(self, index: int) -> bool:
        if index == self.value:
            return False
        self.value = index
        self.is_edited = True
        self.is_called = True
        self.action(self.value)
        return True


@dataclass(kw_only=True, repr=False)
class KeyBinding(InteractiveElement):
    """"""

    @dataclass(kw_only=True, repr=False)
    class KeyText(NormalText):
        text_color: Color = ThemeColorType.SURFACE_INPUT

    @dataclass(kw_only=True, repr=False)
    class JoinerText(NormalText):
        text: str = "+"

    @dataclass(kw_only=True, repr=False)
    class ListeningText(NormalText):
        text: str = "PRESS KEYS"

    @dataclass(kw_only=True, repr=False)
    class UnboundText(NormalText):
        text: str = "NONE"
        text_color: Color = ThemeColorType.TEXT_DISABLED

    value: tuple[str, ...] = ()
    action: Callable[[Any], bool] = field(default=lambda v: True)
    key_text: Text = field(default_factory=KeyText)
    joiner_text: Text = field(default_factory=JoinerText)
    listening_text: Text = field(default_factory=ListeningText)
    unbound_text: Text = field(default_factory=UnboundText)
    chip_padding: Measure = (4.0, 3.0)  # Around each key's name, inside its chip.
    chip_gap: Measure = (3.0, 0.0)  # Between a chip and the joiner.
    size: Measure = _CONTROL_SIZE
    padding: Measure = _PART_PADDING
    alignment: AlignmentType = AlignmentType.CENTER
    background_color: Color = ThemeColorType.SURFACE_INPUT
    border_color: Color = ThemeColorType.BORDER_INPUT
    border_thickness: int = 1
    shadow_color: Color = ThemeColorType.SHADOW
    shadow_alpha: int = _CONTROL_SHADOW_ALPHA
    fill_color: Color = ThemeColorType.FILL
    edited_fill_color: Color = ThemeColorType.WARNING
    conflict_fill_color: Color = ThemeColorType.DANGER
    selected_border_color: Color = ThemeColorType.PRIMARY
    is_edited: bool = field(default=False, init=False, repr=False)
    is_listening: bool = field(default=False, init=False, repr=False)

    _prompt_period: ClassVar[float] = 0.5  # Seconds the prompt is shown, then hidden, while listening.
    _listen_epoch: float = field(default=0.0, init=False, repr=False)  # Time listening started, so the prompt starts shown.

    def listen(self) -> None:
        """"""
        self.is_listening = True
        self._listen_epoch = time.monotonic()

    def is_prompt_shown(self) -> bool:
        """"""
        if not self.is_listening:
            return False
        return int((time.monotonic() - self._listen_epoch) / self._prompt_period) % 2 == 0

    def cancel(self) -> None:
        """"""
        self.is_listening = False

    def bind(self, keys: tuple[str, ...]) -> bool:
        """"""
        self.is_listening = False
        if keys == self.value:
            return False
        self.value = keys
        self.is_edited = True
        self.is_called = True
        self.action(self.value)
        return True


@dataclass(kw_only=True, repr=False)
class InputField(InteractiveElement):
    """"""

    @dataclass(kw_only=True, repr=False)
    class InputPromptText(NormalText):
        """"""

        text: str = ">"
        text_color: Color = ThemeColorType.TEXT_MUTED

    @dataclass(kw_only=True, repr=False)
    class InputHintText(NormalText):
        """"""

        text: str = "[RETURN]"
        text_color: Color = ThemeColorType.TEXT_MUTED

    @dataclass(kw_only=True, repr=False)
    class InputValueText(NormalText):
        """"""

    prompt: Text = field(default_factory=InputPromptText)
    hint: Text = field(default_factory=InputHintText)
    value: Text = field(default_factory=InputValueText)  # Current committed text value.
    action: Callable[[Any], bool] = field(default=lambda v: True)  # Function called with new value when committed.
    validator: Callable[[str], bool] = field(default=lambda s: bool(re.fullmatch(ALPHANUMERIC_REGEX, s)))
    gap: Measure = (6.0, 0.0)  # Between the prompt and the value.
    size: Measure = _CONTROL_SIZE
    padding: Measure = _CONTROL_PADDING
    alignment: AlignmentType = AlignmentType.MIDLEFT
    background_color: Color = ThemeColorType.SURFACE_INPUT
    border_color: Color = ThemeColorType.BORDER_INPUT
    border_thickness: int = 1
    shadow_color: Color = ThemeColorType.SHADOW
    shadow_alpha: int = _CONTROL_SHADOW_ALPHA
    selected_border_color: Color = ThemeColorType.PRIMARY
    invalid_text_color: Color = ThemeColorType.DANGER
    edited_text_color: Color = ThemeColorType.WARNING
    is_edited: bool = field(default=False, init=False, repr=False)
    is_open: bool = field(default=False, init=False, repr=False)

    _open_buffer: str = field(default="", init=False, repr=False)  # Internal buffer for text being edited.
    _cursor_glyphs: ClassVar[tuple[str, ...]] = ("_", "")  # Cursor glyphs cycled while editing.
    _cursor_period: ClassVar[float] = 0.5  # Seconds each cursor glyph is shown.
    _cursor_epoch: float = field(default=0.0, init=False, repr=False)  # Time the blink cycle last restarted.

    def authenticate(self) -> bool:
        """"""
        return self.validator(self.get_field())

    def get_field(self) -> str:
        """"""
        return self._open_buffer if self.is_open else self.value.text

    def get_cursor_glyph(self) -> str:
        """"""
        if not self.is_open:
            return ""
        elapsed = time.monotonic() - self._cursor_epoch
        return self._cursor_glyphs[int(elapsed / self._cursor_period) % len(self._cursor_glyphs)]

    def _restart_cursor(self) -> None:
        self._cursor_epoch = time.monotonic()

    def is_altered(self) -> bool:
        """"""
        if self.is_open and not self.is_edited:
            return self._open_buffer != self.value.text
        else:
            return self.is_edited

    # -------------------------------------------------------------------------

    def open(self) -> None:
        """"""
        self.is_open = True
        self._open_buffer = self.value.text
        self._restart_cursor()

    def append(self, character: str) -> None:
        """"""
        if self.is_open:
            self._open_buffer += character.upper()
        self._restart_cursor()

    def truncate(self) -> None:
        """"""
        if self.is_open and self._open_buffer:
            self._open_buffer = self._open_buffer[:-1]
        self._restart_cursor()

    def cancel(self) -> None:
        """"""
        self.is_open = False
        self._open_buffer = ""

    def close(self) -> bool:
        """"""
        if not self.is_open:
            return True
        if not self.authenticate():
            return False
        if self.is_altered():
            self.is_edited = True
            self.value.text = self._open_buffer
            self.is_called = True
            self.action(self.value.text)  # Call action once, with the new text.
        self.is_open = False
        return True


@dataclass(kw_only=True, repr=False)
class ColorSwatch(InputField):
    """"""

    validator: Callable[[str], bool] = field(default=lambda s: bool(re.fullmatch(RGBA_REGEX, s)))
    swatch_pw: int = 22  # Square, as tall as an input.
    swatch_gap_pw: int = 6  # Between the swatch box and the field.
    swatch_padding: Measure = _PART_PADDING
    checker_pw: int = 4  # Each checkerboard square is this wide and tall.
    checker_colors: tuple[Color, Color] = (ThemeColorType.SURFACE_DISPLAY, ThemeColorType.BORDER_DISPLAY)
    use_swatch: bool = True

    def get_color(self) -> RGBA:
        """"""
        for candidate in (self.get_field(), self.value.text):
            if re.fullmatch(RGBA_REGEX, candidate):
                return candidate
        return TRANSPARENT
