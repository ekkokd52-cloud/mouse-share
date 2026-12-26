import pytest

from mouseshare.input.cursor_position_mapper import (
    CursorPosition,
    CursorPositionMapper,
)
from mouseshare.input.edge_switching import Edge, ScreenBounds


@pytest.fixture
def mapper():
    return CursorPositionMapper(
        ScreenBounds(1920, 1080),
        ScreenBounds(2560, 1440),
    )


@pytest.mark.parametrize(
    "source_edge,destination_edge,x,y,expected",
    [
        (Edge.RIGHT, Edge.LEFT, 1919, 539, CursorPosition(0, 719)),
        (Edge.LEFT, Edge.RIGHT, 0, 539, CursorPosition(2559, 719)),
        (Edge.TOP, Edge.BOTTOM, 959, 0, CursorPosition(1279, 1439)),
        (Edge.BOTTOM, Edge.TOP, 959, 1079, CursorPosition(1279, 0)),
    ],
)
def test_maps_all_edge_combinations(
    mapper,
    source_edge,
    destination_edge,
    x,
    y,
    expected,
):
    assert mapper.map_position(
        x,
        y,
        source_edge,
        destination_edge,
    ) == expected


def test_maps_position_at_start_of_edge():
    mapper = CursorPositionMapper(
        ScreenBounds(1920, 1080),
        ScreenBounds(2560, 1440),
    )

    result = mapper.map_position(
        1919, 0, Edge.RIGHT, Edge.LEFT
    )

    assert result == CursorPosition(0, 0)


def test_maps_position_at_end_of_edge():
    mapper = CursorPositionMapper(
        ScreenBounds(1920, 1080),
        ScreenBounds(2560, 1440),
    )

    result = mapper.map_position(
        1919, 1079, Edge.RIGHT, Edge.LEFT
    )

    assert result == CursorPosition(0, 1439)


def test_maps_between_screens_with_negative_origins():
    mapper = CursorPositionMapper(
        ScreenBounds(1920, 1080, -1920, 0),
        ScreenBounds(2560, 1440, 0, -1440),
    )

    result = mapper.map_position(
        -1, 539, Edge.RIGHT, Edge.LEFT
    )

    assert result == CursorPosition(0, -721)


def test_maps_between_screens_with_different_edge_directions():
    mapper = CursorPositionMapper(
        ScreenBounds(1920, 1080),
        ScreenBounds(2560, 1440),
    )

    result = mapper.map_position(
        1919, 539, Edge.RIGHT, Edge.TOP
    )

    assert result == CursorPosition(1278, 0)


def test_rejects_position_outside_source_screen(mapper):
    with pytest.raises(ValueError):
        mapper.map_position(
            1920, 500, Edge.RIGHT, Edge.LEFT
        )


def test_rejects_invalid_coordinates(mapper):
    with pytest.raises(ValueError):
        mapper.map_position(
            float("nan"), 500, Edge.RIGHT, Edge.LEFT
        )

    with pytest.raises(ValueError):
        mapper.map_position(
            500, True, Edge.RIGHT, Edge.LEFT
        )


def test_rejects_invalid_edges(mapper):
    with pytest.raises(TypeError):
        mapper.map_position(
            1919, 500, "right", Edge.LEFT
        )

    with pytest.raises(TypeError):
        mapper.map_position(
            1919, 500, Edge.RIGHT, "left"
        )


def test_rejects_invalid_screen_bounds():
    with pytest.raises(TypeError):
        CursorPositionMapper(None, ScreenBounds(1920, 1080))

    with pytest.raises(TypeError):
        CursorPositionMapper(
            ScreenBounds(1920, 1080),
            None,
        )


def test_supports_single_pixel_destination_dimension():
    mapper = CursorPositionMapper(
        ScreenBounds(1920, 1080),
        ScreenBounds(1, 1),
    )

    result = mapper.map_position(
        1919, 500, Edge.RIGHT, Edge.LEFT
    )

    assert result == CursorPosition(0, 0)