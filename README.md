# Facade

Facade is a menu and UI overlay toolkit for pygame-ce games. Each menu is described as a list of elements (text, buttons, toggles, sliders, selectors and input fields). Facade lays out these elements, handles mouse and keyboard input, and renders them onto a single surface that can be blit over a game.

| Element | Idle | Focused | Changed |
|---|---|---|---|
| Button | <img src="https://dfmirick.com/facade/states/felt/button-idle.png" width="151" alt="Button, idle"> | <img src="https://dfmirick.com/facade/states/felt/button-focused.png" width="151" alt="Button, focused"> |  |
| Primary button | <img src="https://dfmirick.com/facade/states/felt/primary-button-idle.png" width="151" alt="Primary button, idle"> | <img src="https://dfmirick.com/facade/states/felt/primary-button-focused.png" width="151" alt="Primary button, focused"> |  |
| Toggle | <img src="https://dfmirick.com/facade/states/felt/toggle-idle.png" width="151" alt="Toggle, idle"> | <img src="https://dfmirick.com/facade/states/felt/toggle-focused.png" width="151" alt="Toggle, focused"> | <img src="https://dfmirick.com/facade/states/felt/toggle-changed.png" width="151" alt="Toggle, changed"> |
| Selector | <img src="https://dfmirick.com/facade/states/felt/selector-idle.png" width="151" alt="Selector, idle"> | <img src="https://dfmirick.com/facade/states/felt/selector-focused.png" width="151" alt="Selector, focused"> | <img src="https://dfmirick.com/facade/states/felt/selector-changed.png" width="151" alt="Selector, changed"> |
| Slider | <img src="https://dfmirick.com/facade/states/felt/slider-idle.png" width="151" alt="Slider, idle"> | <img src="https://dfmirick.com/facade/states/felt/slider-focused.png" width="151" alt="Slider, focused"> | <img src="https://dfmirick.com/facade/states/felt/slider-changed.png" width="151" alt="Slider, changed"> |
| Text field | <img src="https://dfmirick.com/facade/states/felt/text-field-idle.png" width="151" alt="Text field, idle"> | <img src="https://dfmirick.com/facade/states/felt/text-field-focused.png" width="151" alt="Text field, focused"> | <img src="https://dfmirick.com/facade/states/felt/text-field-changed.png" width="151" alt="Text field, changed"> |
| Colour swatch | <img src="https://dfmirick.com/facade/states/felt/color-swatch-idle.png" width="151" alt="Colour swatch, idle"> | <img src="https://dfmirick.com/facade/states/felt/color-swatch-focused.png" width="151" alt="Colour swatch, focused"> | <img src="https://dfmirick.com/facade/states/felt/color-swatch-changed.png" width="151" alt="Colour swatch, changed"> |
| Key binding | <img src="https://dfmirick.com/facade/states/felt/key-binding-idle.png" width="151" alt="Key binding, idle"> | <img src="https://dfmirick.com/facade/states/felt/key-binding-focused.png" width="151" alt="Key binding, focused"> | <img src="https://dfmirick.com/facade/states/felt/key-binding-changed.png" width="151" alt="Key binding, changed"> |

## Setup

Facade needs Python 3.14 or later. Installing it also installs pygame-ce.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Use

A menu is a `Menu` subclass that fills `root_elements` in `__post_init__`. An `Interface` holds a stack of open menus: `push` opens one, `pop` closes the top one, `handle_event` passes it pygame's input, and `render` returns the menus drawn on a window-sized surface (or `None` when no menu is open). The example below opens a pause menu with one button that closes it.

```python
import pygame
from facade import Button, Interface, Menu


class Pause(Menu):
    def __post_init__(self):
        self.root_elements = [Button(label=Button.ButtonText(text="RESUME"), action=interface.pop)]
        super().__post_init__()


pygame.init()
screen = pygame.display.set_mode((800, 600))
interface = Interface(size=screen.get_size())
interface.fonts.add_dir("examples/assets/fonts")
interface.push(Pause())

while interface.is_open:
    for event in pygame.event.get():
        interface.handle_event(event)
    screen.fill("black")
    if (gui := interface.render()) is not None:
        screen.blit(gui, (0, 0))
    pygame.display.flip()
```

For an albeit simple full game with title, settings, about and pause menus, please run the included demo:

```bash
python examples/demo.py
```

![The demo's title screen over a bouncing ball](docs/title_screen.png)

## Acknowledgments

Facade started as a menu system for *Mountain of Tiles*.

The included demo uses the [Edit Undo](http://www.aenigmafonts.com/) font by Brian Kent. Theme colours come from the [Open Color](https://yeun.github.io/open-color/) palette.

Built with the help of [Claude Code](https://code.claude.com).

Version 0.2.0
