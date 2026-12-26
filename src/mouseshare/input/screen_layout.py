from dataclasses import dataclass, replace

from mouseshare.input.edge_switching import Edge


@dataclass(frozen=True)
class ScreenPlacement:
    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        values = {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
        }

        for name, value in values.items():
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer.")

        if self.width <= 0 or self.height <= 0:
            raise ValueError("Screen dimensions must be positive.")

    @property
    def left(self) -> int:
        return self.x

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def top(self) -> int:
        return self.y

    @property
    def bottom(self) -> int:
        return self.y + self.height


class ScreenLayout:

    def __init__(self):
        self._screens: dict[str, ScreenPlacement] = {}
        self._pending_screens: dict[str, tuple[int, int]] = {}
        self._primary_device_id: str | None = None

    @staticmethod
    def _normalize_id(device_id: str) -> str:
        if not isinstance(device_id, str):
            raise TypeError("Device ID must be a string.")

        device_id = device_id.strip()

        if not device_id:
            raise ValueError("Device ID cannot be empty.")

        return device_id

    @staticmethod
    def _validate_dimensions(width: int, height: int) -> None:
        dimensions = {
            "width": width,
            "height": height,
        }

        for name, value in dimensions.items():
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer.")

            if value <= 0:
                raise ValueError(f"{name} must be positive.")

    @staticmethod
    def _validate_no_overlap(
        device_id: str,
        placement: ScreenPlacement,
        screens: dict[str, ScreenPlacement],
    ) -> None:
        for other_id, other in screens.items():
            if other_id == device_id:
                continue

            horizontal_overlap = (
                min(placement.right, other.right)
                - max(placement.left, other.left)
            )

            vertical_overlap = (
                min(placement.bottom, other.bottom)
                - max(placement.top, other.top)
            )

            if horizontal_overlap > 0 and vertical_overlap > 0:
                raise ValueError(
                    f"Screen {device_id} overlaps with {other_id}."
                )

    def set_primary_device(
        self,
        device_id: str,
        width: int,
        height: int,
    ) -> None:
        device_id = self._normalize_id(device_id)
        self._validate_dimensions(width, height)

        if self._primary_device_id is not None:
            raise ValueError(
                "The primary device has already been selected."
            )

        if device_id in self._screens or device_id in self._pending_screens:
            raise ValueError(
                "The device is already registered."
            )

        placement = ScreenPlacement(
            x=0,
            y=0,
            width=width,
            height=height,
        )

        self.register_screen(device_id, placement)
        self._primary_device_id = device_id

    def get_primary_device_id(self) -> str | None:
        return self._primary_device_id

    def register_device(
        self,
        device_id: str,
        width: int,
        height: int,
    ) -> None:
        device_id = self._normalize_id(device_id)
        self._validate_dimensions(width, height)

        if device_id == self._primary_device_id:
            raise ValueError(
                "The primary device is already registered."
            )

        if device_id in self._screens:
            self.update_screen_dimensions(
                device_id,
                width,
                height,
            )
            return

        self._pending_screens[device_id] = (width, height)

    def register_screen(
        self,
        device_id: str,
        placement: ScreenPlacement,
    ) -> None:
        device_id = self._normalize_id(device_id)

        if not isinstance(placement, ScreenPlacement):
            raise TypeError(
                "placement must be a ScreenPlacement."
            )

        if device_id == self._primary_device_id:
            current = self._screens.get(device_id)

            if current is not None:
                if (
                    placement.width != current.width
                    or placement.height != current.height
                ):
                    raise ValueError(
                        "Primary device dimensions must be "
                        "updated using update_screen_dimensions()."
                    )

            if placement.x != 0 or placement.y != 0:
                raise ValueError(
                    "The primary device must remain at (0, 0)."
                )

        self._validate_no_overlap(
            device_id,
            placement,
            self._screens,
        )

        self._screens[device_id] = placement
        self._pending_screens.pop(device_id, None)

    def unregister_screen(self, device_id: str) -> None:
        device_id = self._normalize_id(device_id)

        self._screens.pop(device_id, None)
        self._pending_screens.pop(device_id, None)

        if device_id == self._primary_device_id:
            self._primary_device_id = None

    def set_screen_position(
        self,
        device_id: str,
        x: int,
        y: int,
    ) -> None:
        device_id = self._normalize_id(device_id)

        if device_id == self._primary_device_id:
            raise ValueError(
                "The primary device cannot be moved."
            )

        current = self._screens.get(device_id)

        if current is not None:
            new_placement = replace(
                current,
                x=x,
                y=y,
            )

        elif device_id in self._pending_screens:
            width, height = self._pending_screens[device_id]

            new_placement = ScreenPlacement(
                x=x,
                y=y,
                width=width,
                height=height,
            )

        else:
            raise KeyError(f"Unknown device: {device_id}")

        self.register_screen(device_id, new_placement)

    def update_screen_dimensions(
        self,
        device_id: str,
        width: int,
        height: int,
    ) -> None:
        device_id = self._normalize_id(device_id)
        self._validate_dimensions(width, height)

        current = self._screens.get(device_id)

        if current is not None:
            new_placement = replace(
                current,
                width=width,
                height=height,
            )

            self._validate_no_overlap(
                device_id,
                new_placement,
                self._screens,
            )

            self._screens[device_id] = new_placement
            return

        if device_id in self._pending_screens:
            self._pending_screens[device_id] = (width, height)
            return

        raise KeyError(f"Unknown device: {device_id}")

    def get_screen(
        self,
        device_id: str,
    ) -> ScreenPlacement | None:
        device_id = self._normalize_id(device_id)
        return self._screens.get(device_id)

    def get_screen_dimensions(
        self,
        device_id: str,
    ) -> tuple[int, int] | None:
        device_id = self._normalize_id(device_id)

        placement = self._screens.get(device_id)

        if placement is not None:
            return placement.width, placement.height

        return self._pending_screens.get(device_id)

    def get_device_ids(self) -> tuple[str, ...]:
        device_ids = set(self._screens)
        device_ids.update(self._pending_screens)

        return tuple(sorted(device_ids))

    def get_positioned_device_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._screens))

    def get_adjacent_screens(
        self,
        device_id: str,
    ) -> list[tuple[str, Edge, str, Edge]]:
        device_id = self._normalize_id(device_id)

        source = self._screens.get(device_id)

        if source is None:
            return []

        connections = []

        for other_id, other in self._screens.items():
            if other_id == device_id:
                continue

            vertical_overlap = (
                min(source.bottom, other.bottom)
                - max(source.top, other.top)
            )

            horizontal_overlap = (
                min(source.right, other.right)
                - max(source.left, other.left)
            )

            if source.right == other.left and vertical_overlap > 0:
                connections.append(
                    (device_id, Edge.RIGHT, other_id, Edge.LEFT)
                )

            if source.left == other.right and vertical_overlap > 0:
                connections.append(
                    (device_id, Edge.LEFT, other_id, Edge.RIGHT)
                )

            if source.bottom == other.top and horizontal_overlap > 0:
                connections.append(
                    (device_id, Edge.BOTTOM, other_id, Edge.TOP)
                )

            if source.top == other.bottom and horizontal_overlap > 0:
                connections.append(
                    (device_id, Edge.TOP, other_id, Edge.BOTTOM)
                )

        return connections

    def all_connections(
        self,
    ) -> list[tuple[str, Edge, str, Edge]]:
        connections = []

        for device_id in sorted(self._screens):
            for connection in self.get_adjacent_screens(device_id):
                source_id, _, destination_id, _ = connection

                if source_id < destination_id:
                    connections.append(connection)

        return connections