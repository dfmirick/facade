"""
test_menus.py
"""

from facade import Interface
from sample_menus import overlay_menu, selected_id, title_menu


def test_261111232812_863427a4():
    # Selection moves between inputs and stops at the ends.
    menu = title_menu()

    assert selected_id(menu) == "start"
    menu.move_selection(-1, is_wrapping=False)
    assert selected_id(menu) == "start"
    menu.move_selection(1, is_wrapping=False)
    assert selected_id(menu) == "options"
    for _ in range(10):
        menu.move_selection(1, is_wrapping=False)
    assert selected_id(menu) == "quit"


def test_261111232812_c3f63cec():
    # The stack keeps its root only when asked.
    interface = Interface(size=(100, 100))
    title, overlay = title_menu(), overlay_menu()
    interface.push_stack(title)
    interface.push_stack(overlay)

    assert interface.depth_stack() == 2
    assert interface.pop_stack(is_keeping_root=True) is overlay
    assert interface.pop_stack(is_keeping_root=True) is None
    assert interface.pop_stack() is title
    assert interface.top_stack() is None and interface.depth_stack() == 0


def test_261113211043_7eff7b42():
    # Moving the selection wraps in reading order.
    menu = title_menu()

    menu.move_selection(-1)
    assert selected_id(menu) == "quit"
    menu.move_selection(1)
    assert selected_id(menu) == "start"
