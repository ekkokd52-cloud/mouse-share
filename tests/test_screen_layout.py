import pytest

from mouseshare.input.edge_switching import Edge
from mouseshare.input.screen_layout import ScreenLayout, ScreenPlacement


def make_layout():
    layout = ScreenLayout()

    layout.register_screen("A", ScreenPlacement(0, 0, 1920, 1080))
    layout.register_screen("B", ScreenPlacement(1920, 0, 1920, 1080))
    layout.register_screen("C", ScreenPlacement(0, 1080, 1920, 1080))
    layout.register_screen("D", ScreenPlacement(1920, 1080, 1920, 1080))

    return layout


def test_2x2_layout():
    layout = make_layout()

    assert set(layout.get_adjacent_screens("A")) == {
        ("A", Edge.RIGHT, "B", Edge.LEFT),
        ("A", Edge.BOTTOM, "C", Edge.TOP),
    }


def test_three_screens_in_a_row():
    layout = ScreenLayout()

    layout.register_screen("A", ScreenPlacement(0, 0, 100, 100))
    layout.register_screen("B", ScreenPlacement(100, 0, 100, 100))
    layout.register_screen("C", ScreenPlacement(200, 0, 100, 100))

    assert set(layout.get_adjacent_screens("B")) == {
        ("B", Edge.LEFT, "A", Edge.RIGHT),
        ("B", Edge.RIGHT, "C", Edge.LEFT),
    }


def test_partial_edge_overlap():
    layout = ScreenLayout()

    layout.register_screen("A", ScreenPlacement(0, 0, 200, 200))
    layout.register_screen("B", ScreenPlacement(200, 50, 100, 100))

    assert layout.get_adjacent_screens("A") == [
        ("A", Edge.RIGHT, "B", Edge.LEFT)
    ]


def test_corner_touch_is_not_neighbor():
    layout = ScreenLayout()

    layout.register_screen("A", ScreenPlacement(0, 0, 100, 100))
    layout.register_screen("B", ScreenPlacement(100, 100, 100, 100))

    assert layout.get_adjacent_screens("A") == []


def test_overlapping_screens_are_rejected():
    layout = ScreenLayout()

    layout.register_screen("A", ScreenPlacement(0, 0, 100, 100))

    with pytest.raises(ValueError):
        layout.register_screen("B", ScreenPlacement(50, 50, 100, 100))


def test_move_screen():
    layout = ScreenLayout()

    layout.register_screen("A", ScreenPlacement(0, 0, 100, 100))
    layout.register_screen("B", ScreenPlacement(100, 0, 100, 100))

    layout.set_screen_position("B", 0, 100)

    assert layout.get_adjacent_screens("A") == [
        ("A", Edge.BOTTOM, "B", Edge.TOP)
    ]


def test_all_connections_unique():
    layout = make_layout()

    assert len(layout.all_connections()) == 4


def test_invalid_dimensions():
    with pytest.raises(ValueError):
        ScreenPlacement(0, 0, 0, 100)

    with pytest.raises(TypeError):
        ScreenPlacement(0, 0, True, 100)


def test_unknown_device():
    layout = ScreenLayout()

    with pytest.raises(KeyError):
        layout.set_screen_position("UNKNOWN", 100, 100)