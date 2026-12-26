import math
from dataclasses import dataclass

from mouseshare.input.edge_switching import Edge, ScreenBounds


@dataclass(frozen=True)
class CursorPosition:
    x: int
    y: int


class CursorPositionMapper:

    def __init__(
        self,
        source_bounds: ScreenBounds,
        destination_bounds: ScreenBounds,
    ):
        if not isinstance(source_bounds, ScreenBounds):
            raise TypeError(
                "source_bounds must be a ScreenBounds instance."
            )

        if not isinstance(destination_bounds, ScreenBounds):
            raise TypeError(
                "destination_bounds must be a ScreenBounds instance."
            )

        self.source_bounds = source_bounds
        self.destination_bounds = destination_bounds

    @staticmethod
    def _validate_coordinate(value: float, name: str) -> None:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"{name} must be a finite number.")

    @staticmethod
    def _get_edge_position(
        x: float,
        y: float,
        edge: Edge,
        bounds: ScreenBounds,
    ) -> float:
        if edge in (Edge.LEFT, Edge.RIGHT):
            return (y - bounds.origin_y) / (bounds.height - 1) if bounds.height > 1 else 0.0

        return (x - bounds.origin_x) / (bounds.width - 1) if bounds.width > 1 else 0.0

    @staticmethod
    def _get_destination_position(
        relative_position: float,
        edge: Edge,
        bounds: ScreenBounds,
    ) -> CursorPosition:
        if edge in (Edge.LEFT, Edge.RIGHT):
            y = bounds.origin_y + round(
                relative_position * (bounds.height - 1)
            )

            if edge == Edge.LEFT:
                x = bounds.origin_x
            else:
                x = bounds.origin_x + bounds.width - 1

        else:
            x = bounds.origin_x + round(
                relative_position * (bounds.width - 1)
            )

            if edge == Edge.TOP:
                y = bounds.origin_y
            else:
                y = bounds.origin_y + bounds.height - 1

        return CursorPosition(x=x, y=y)

    def map_position(
        self,
        x: float,
        y: float,
        source_edge: Edge,
        destination_edge: Edge,
    ) -> CursorPosition:
        self._validate_coordinate(x, "x")
        self._validate_coordinate(y, "y")

        if not isinstance(source_edge, Edge):
            raise TypeError("source_edge must be an Edge instance.")

        if not isinstance(destination_edge, Edge):
            raise TypeError("destination_edge must be an Edge instance.")

        source = self.source_bounds

        if not (
            source.origin_x <= x < source.origin_x + source.width
            and source.origin_y <= y < source.origin_y + source.height
        ):
            raise ValueError(
                "Cursor position is outside the source screen."
            )

        relative_position = self._get_edge_position(
            x,
            y,
            source_edge,
            source,
        )

        relative_position = max(0.0, min(1.0, relative_position))

        return self._get_destination_position(
            relative_position,
            destination_edge,
            self.destination_bounds,
        )