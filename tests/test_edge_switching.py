import pytest

from mouseshare.input.edge_switching import (
    Edge,
    EdgeSwitching,
    ScreenBounds,
)


@pytest.fixture
def edge_switching():
    return EdgeSwitching(
        ScreenBounds(1920, 1080),
        threshold=2,
    )


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [
        (0, 500, Edge.LEFT),
        (1, 500, Edge.LEFT),
        (2, 500, Edge.LEFT),
        (1919, 500, Edge.RIGHT),
        (1918, 500, Edge.RIGHT),
        (1917, 500, Edge.RIGHT),
        (900, 0, Edge.TOP),
        (900, 1, Edge.TOP),
        (900, 2, Edge.TOP),
        (900, 1079, Edge.BOTTOM),
        (900, 1078, Edge.BOTTOM),
        (900, 1077, Edge.BOTTOM),
    ],
)
def test_detects_all_edges(
    edge_switching,
    x,
    y,
    expected,
):
    assert edge_switching.detect_edge(x, y) == expected


@pytest.mark.parametrize(
    ("x", "y"),
    [
        (900, 500),
        (100, 100),
        (960, 540),
        (500, 300),
    ],
)
def test_returns_none_for_inner_positions(
    edge_switching,
    x,
    y,
):
    assert edge_switching.detect_edge(x, y) is None


def test_corner_selects_nearest_edge(edge_switching):
    assert edge_switching.detect_edge(0, 0) == Edge.LEFT


def test_corner_with_equal_distances_uses_edge_order(
    edge_switching,
):
    assert edge_switching.detect_edge(1919, 0) == Edge.RIGHT


def test_threshold_zero():
    detector = EdgeSwitching(
        ScreenBounds(1920, 1080),
        threshold=0,
    )

    assert detector.detect_edge(0, 500) == Edge.LEFT
    assert detector.detect_edge(1, 500) is None


def test_rejects_invalid_screen_bounds():
    with pytest.raises(ValueError):
        ScreenBounds(0, 1080)

    with pytest.raises(ValueError):
        ScreenBounds(1920, -1)

    with pytest.raises(TypeError):
        ScreenBounds(True, 1080)


def test_rejects_invalid_threshold():
    bounds = ScreenBounds(1920, 1080)

    with pytest.raises(ValueError):
        EdgeSwitching(bounds, threshold=-1)

    with pytest.raises(TypeError):
        EdgeSwitching(bounds, threshold=2.5)

    with pytest.raises(ValueError):
        EdgeSwitching(bounds, threshold=540)


def test_rejects_invalid_screen_bounds_type():
    with pytest.raises(TypeError):
        EdgeSwitching((1920, 1080))


@pytest.mark.parametrize(
    ("x", "y"),
    [
        (-1, 500),
        (1920, 500),
        (500, -1),
        (500, 1080),
    ],
)
def test_returns_none_for_out_of_bounds_positions(
    edge_switching,
    x,
    y,
):
    assert edge_switching.detect_edge(x, y) is None


@pytest.mark.parametrize(
    ("x", "y"),
    [
        (float("nan"), 500),
        (float("inf"), 500),
        (500, float("-inf")),
        (True, 500),
        (500, "invalid"),
    ],
)
def test_rejects_invalid_coordinates(
    edge_switching,
    x,
    y,
):
    with pytest.raises(ValueError):
        edge_switching.detect_edge(x, y)


def test_detects_edges_with_negative_origin():
    bounds = ScreenBounds(
        width=1920,
        height=1080,
        origin_x=-1920,
        origin_y=0,
    )
    edge_switching = EdgeSwitching(bounds)

    assert edge_switching.detect_edge(-1920, 500) == Edge.LEFT
    assert edge_switching.detect_edge(-1, 500) == Edge.RIGHT


def test_detects_edges_with_positive_origin():
    bounds = ScreenBounds(
        width=1920,
        height=1080,
        origin_x=1920,
        origin_y=100,
    )
    edge_switching = EdgeSwitching(bounds)

    assert edge_switching.detect_edge(1920, 500) == Edge.LEFT
    assert edge_switching.detect_edge(3839, 500) == Edge.RIGHT


def test_returns_none_for_position_outside_offset_screen():
    bounds = ScreenBounds(
        width=1920,
        height=1080,
        origin_x=-1920,
        origin_y=0,
    )
    edge_switching = EdgeSwitching(bounds)

    assert edge_switching.detect_edge(0, 500) is None
    assert edge_switching.detect_edge(-1921, 500) is None


def test_rejects_invalid_screen_origins():
    with pytest.raises(TypeError):
        ScreenBounds(1920, 1080, origin_x=True)

    with pytest.raises(TypeError):
        ScreenBounds(1920, 1080, origin_y=1.5)


def test_move_inside_pulls_edge_position_away_from_threshold():
    edge_switching = EdgeSwitching(ScreenBounds(1920, 1080), threshold=2)

    assert edge_switching.move_inside(0, 540) == (3, 540)
    assert edge_switching.move_inside(1919, 540) == (1916, 540)
    assert edge_switching.move_inside(960, 0) == (960, 3)
    assert edge_switching.move_inside(960, 1079) == (960, 1076)
    assert edge_switching.detect_edge(*edge_switching.move_inside(0, 540)) is None


def test_move_inside_respects_screen_origin():
    edge_switching = EdgeSwitching(
        ScreenBounds(100, 100, origin_x=50, origin_y=20),
        threshold=2,
    )

    assert edge_switching.move_inside(50, 70) == (53, 70)
