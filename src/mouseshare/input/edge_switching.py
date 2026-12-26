import math
from dataclasses import dataclass
from enum import Enum


class Edge(Enum):
    LEFT = "left"
    RIGHT = "right"
    TOP = "top"
    BOTTOM = "bottom"


@dataclass(frozen=True)
class ScreenBounds:
    width: int
    height: int
    origin_x: int = 0
    origin_y: int = 0

    def __post_init__(self):
        dimensions = {
            "width": self.width,
            "height": self.height,
        }

        for name, value in dimensions.items():
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer.")

            if value <= 0:
                raise ValueError(f"{name} must be positive.")

        origins = {
            "origin_x": self.origin_x,
            "origin_y": self.origin_y,
        }

        for name, value in origins.items():
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer.")


class EdgeSwitching:

    def __init__(
        self,
        screen_bounds: ScreenBounds,
        threshold: int = 2,
    ):
        if not isinstance(screen_bounds, ScreenBounds):
            raise TypeError(
                "screen_bounds must be a ScreenBounds instance."
            )

        if isinstance(threshold, bool) or not isinstance(threshold, int):
            raise TypeError("threshold must be an integer.")

        if threshold < 0:
            raise ValueError("threshold cannot be negative.")

        if threshold * 2 >= min(
            screen_bounds.width,
            screen_bounds.height,
        ):
            raise ValueError(
                "threshold is too large for the screen dimensions."
            )

        self.screen_bounds = screen_bounds
        self.threshold = threshold

    def detect_edge(self, x: float, y: float) -> Edge | None:
        coordinates = {"x": x, "y": y}

        for name, value in coordinates.items():
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(
                    f"{name} must be a finite number."
                )

        local_x = x - self.screen_bounds.origin_x
        local_y = y - self.screen_bounds.origin_y

        width = self.screen_bounds.width
        height = self.screen_bounds.height

        # Only left/right edges are enabled (horizontal multi-monitor layout).
        # Be tolerant near the edge: Windows/raw-input coords can be slightly
        # outside reported bounds (DPI/scaling differences).
        tolerance = max(self.threshold + 2, 8)
        if local_x < -tolerance or local_x > width - 1 + tolerance:
            return None
        if local_y < -tolerance or local_y > height - 1 + tolerance:
            return None

        distances = {
            Edge.LEFT: local_x,
            Edge.RIGHT: width - 1 - local_x,
        }

        nearest_edge = min(
            distances,
            key=lambda edge: distances[edge],
        )

        if distances[nearest_edge] <= max(self.threshold, 2):
            return nearest_edge

        return None

    def update_screen_bounds(self, screen_bounds: ScreenBounds) -> None:
        if not isinstance(screen_bounds, ScreenBounds):
            raise TypeError(
                "screen_bounds must be a ScreenBounds instance."
            )

        if self.threshold * 2 >= min(
            screen_bounds.width,
            screen_bounds.height,
        ):
            raise ValueError(
                "threshold is too large for the screen dimensions."
            )

        self.screen_bounds = screen_bounds

    def move_inside(self, x: float, y: float) -> tuple[int, int]:
        bounds = self.screen_bounds
        inset = self.threshold + 1

        min_x = bounds.origin_x + inset
        max_x = bounds.origin_x + bounds.width - 1 - inset
        min_y = bounds.origin_y + inset
        max_y = bounds.origin_y + bounds.height - 1 - inset

        return (
            int(min(max(round(x), min_x), max_x)),
            int(min(max(round(y), min_y), max_y)),
        )
