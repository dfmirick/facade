"""
main.py
"""

import argparse
from pathlib import Path
from typing import NamedTuple

import pygame

import settings  # Edited live by the Settings menu.
from facade import DebugRenderer, Interface, Menu, MenuRenderer, Theme, get_event_keys
from menus import about_menu, pause_menu, settings_menu, start_menu


THEME = Theme(
    background="#0D231AFF",
    surface_input="#123024FF",
    surface_display="#345645FF",
    border_input="#DBDBC0FF",
    border_display="#627B67FF",
    text_normal="#FFF9DBFF",
    text_muted="#80937DFF",
    fill="#FFF9DBFF",
    heading="#FFD43BFF",  # Yellow 4.
    shadow="#060F0CFF",
    primary="#FFD43BFF",  # Yellow 4.
    warning="#FFD43BFF",  # Yellow 4.
    danger="#FF6B6BFF",  # Red 5.
    success="#8CE99AFF",  # Green 3.
    info="#66D9E8FF",  # Cyan 3.
)


def parse_args() -> argparse.Namespace:
    """Parse the arguments."""
    parser = argparse.ArgumentParser(description="Run a small game with facade menus over it.")
    parser.add_argument("--size", type=int, nargs=2, default=(800, 600), metavar=("PW", "PH"), help="")

    args = parser.parse_args()
    check_args(args)
    return args


def check_args(args: argparse.Namespace) -> None:
    """Check the arguments."""
    if min(args.size) < 1:
        raise SystemExit(f"Invalid {args.size=}")


# -----------------------------------------------------------------------------


class GameMenus(NamedTuple):
    """The menus of this game."""

    start: Menu
    pause: Menu
    settings: Menu
    about: Menu


# -----------------------------------------------------------------------------


def init_facade() -> Interface:
    """Build the interface with this game's theme, fonts and images."""
    renderer = DebugRenderer(MenuRenderer(THEME, scale=settings.GUI_SCALE.value))
    interface = Interface(size=pygame.display.get_window_size(), renderer=renderer)

    interface.fonts.add_dir(str(Path(__file__).parent / "assets" / "fonts"))
    interface.images.add_dir(str(Path(__file__).parent / "assets" / "images"))
    return interface


def init_menus(interface: Interface) -> GameMenus:
    """Build this game's menus with callbacks that move between them on ``interface``."""

    # The callbacks run after every menu is built.
    def _on_about():
        interface.push_stack(about)

    def _on_exit():
        interface.clear_stack()
        interface.push_stack(start)

    def _on_quit():
        pygame.event.post(pygame.event.Event(pygame.QUIT))

    def _on_restart():
        interface.pop_stack()

    def _on_resume():
        interface.pop_stack()

    def _on_return():
        interface.pop_stack()

    def _on_settings():
        interface.push_stack(settings_page)

    def _on_start():
        interface.clear_stack()

    settings_page = settings_menu(settings, settings.SECTIONS, on_return=_on_return)
    about = about_menu(on_return=_on_return)
    pause = pause_menu(on_resume=_on_resume, on_restart=_on_restart, on_exit=_on_exit)
    start = start_menu(on_start=_on_start, on_settings=_on_settings, on_about=_on_about, on_quit=_on_quit)

    return GameMenus(start=start, pause=pause, settings=settings_page, about=about)


def main() -> int:
    args = parse_args()

    # Open the window.
    pygame.init()
    screen = pygame.display.set_mode(args.size, pygame.RESIZABLE)
    pygame.display.set_caption("facade demo")
    clock = pygame.time.Clock()

    running = True
    ball = pygame.Vector2(400, 300)
    velocity = pygame.Vector2(240, 180)

    # Build the interface and its menus.
    interface = init_facade()
    menus = init_menus(interface)
    interface.push_stack(menus.start)

    # Run the game.
    while running:
        dt = clock.tick(settings.FPS) / 1000

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif interface.handle_event(event):
                continue
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if not interface.is_showing:
                    interface.push_stack(menus.pause)
                elif interface.top_stack() is menus.pause:
                    interface.pop_stack()
            elif event.type == pygame.KEYDOWN and not interface.is_showing:
                # The Controls section rebinds these.
                keys = get_event_keys(event)
                if keys == settings.SPEED_UP:
                    velocity *= 1.25
                elif keys == settings.SLOW_DOWN:
                    velocity *= 0.8
                elif keys == settings.RESET_BALL:
                    ball = pygame.Vector2(screen.get_size()) / 2

        if not interface.is_showing or interface.top_stack() is menus.start:
            ball += velocity * dt
            width, height = screen.get_size()
            if ball.x < 20 or ball.x > width - 20:
                velocity.x = abs(velocity.x) if ball.x < 20 else -abs(velocity.x)
            if ball.y < 20 or ball.y > height - 20:
                velocity.y = abs(velocity.y) if ball.y < 20 else -abs(velocity.y)

        screen.fill(settings.TABLE_COLOR)
        pygame.draw.circle(screen, settings.BALL_COLOR, ball, 20)

        # Setting the same scale again is free.
        interface.scale = settings.GUI_SCALE.value
        if (output_surf := interface.render()) is not None:
            screen.blit(output_surf, (0, 0))

        pygame.display.flip()

    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
