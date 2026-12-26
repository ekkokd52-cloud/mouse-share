from dataclasses import dataclass
from threading import RLock

from mouseshare.input.cursor_position_mapper import (
    CursorPosition,
    CursorPositionMapper,
)
from mouseshare.input.edge_switching import EdgeSwitching, ScreenBounds
from mouseshare.input.topology import (
    DeviceConnection,
    DeviceTopology,
)


@dataclass(frozen=True)
class CursorTransferTarget:
    connection: DeviceConnection
    position: CursorPosition


class EdgeSwitchController:

    def __init__(
        self,
        device_id: str,
        edge_switching: EdgeSwitching,
        topology: DeviceTopology,
        screen_bounds: ScreenBounds,
    ):
        if not isinstance(device_id, str):
            raise TypeError("device_id must be a string.")

        if not device_id.strip():
            raise ValueError("device_id cannot be empty.")

        if not isinstance(edge_switching, EdgeSwitching):
            raise TypeError(
                "edge_switching must be an EdgeSwitching instance."
            )

        if not isinstance(topology, DeviceTopology):
            raise TypeError(
                "topology must be a DeviceTopology instance."
            )

        if not isinstance(screen_bounds, ScreenBounds):
            raise TypeError(
                "screen_bounds must be a ScreenBounds instance."
            )

        self.device_id = device_id
        self.edge_switching = edge_switching
        self.topology = topology

        self._lock = RLock()
        self._screen_bounds: dict[str, ScreenBounds] = {
            device_id: screen_bounds
        }

    @property
    def screen_bounds(self) -> ScreenBounds:
        with self._lock:
            return self._screen_bounds[self.device_id]

    def update_screen_bounds(
        self,
        screen_bounds: ScreenBounds,
    ) -> None:
        if not isinstance(screen_bounds, ScreenBounds):
            raise TypeError(
                "screen_bounds must be a ScreenBounds instance."
            )

        with self._lock:
            self.edge_switching.update_screen_bounds(screen_bounds)
            self._screen_bounds[self.device_id] = screen_bounds

    def register_screen(
        self,
        device_id: str,
        screen_bounds: ScreenBounds,
    ) -> None:
        self._validate_device_id(device_id)

        if not isinstance(screen_bounds, ScreenBounds):
            raise TypeError(
                "screen_bounds must be a ScreenBounds instance."
            )

        if device_id == self.device_id:
            raise ValueError(
                "The local device screen is already registered."
            )

        with self._lock:
            if device_id in self._screen_bounds:
                raise ValueError("This device is already registered.")

            self._screen_bounds[device_id] = screen_bounds

    def unregister_screen(self, device_id: str) -> None:
        self._validate_device_id(device_id)

        if device_id == self.device_id:
            raise ValueError(
                "The local device screen cannot be unregistered."
            )

        with self._lock:
            if device_id not in self._screen_bounds:
                raise ValueError("This device is not registered.")

            del self._screen_bounds[device_id]

    def get_screen_bounds(
        self,
        device_id: str,
    ) -> ScreenBounds | None:
        self._validate_device_id(device_id)

        with self._lock:
            return self._screen_bounds.get(device_id)

    @staticmethod
    def _validate_device_id(device_id: str) -> None:
        if not isinstance(device_id, str):
            raise TypeError("device_id must be a string.")

        if not device_id.strip():
            raise ValueError("device_id cannot be empty.")

    @staticmethod
    def _validate_coordinates(x: float, y: float) -> None:
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            raise TypeError("x must be a number.")

        if isinstance(y, bool) or not isinstance(y, (int, float)):
            raise TypeError("y must be a number.")

    def resolve_destination(
        self,
        x: float,
        y: float,
    ) -> DeviceConnection | None:
        self._validate_coordinates(x, y)

        edge = self.edge_switching.detect_edge(x, y)

        if edge is None:
            return None

        with self._lock:
            return self.topology.get_connection(
                self.device_id,
                edge,
            )

    def resolve_cursor_transfer(
        self,
        x: float,
        y: float,
    ) -> CursorTransferTarget | None:
        self._validate_coordinates(x, y)

        with self._lock:
            edge = self.edge_switching.detect_edge(x, y)

            if edge is None:
                return None

            connection = self.topology.get_connection(
                self.device_id,
                edge,
            )

            if connection is None:
                return None

            destination_bounds = self._screen_bounds.get(
                connection.destination_device_id
            )

            if destination_bounds is None:
                raise ValueError(
                    "Destination screen is not registered."
                )

            mapper = CursorPositionMapper(
                self._screen_bounds[self.device_id],
                destination_bounds,
            )

            destination_position = mapper.map_position(
                x,
                y,
                connection.edge,
                connection.destination_edge,
            )

            return CursorTransferTarget(
                connection=connection,
                position=destination_position,
            )

    def get_entry_position(
        self,
        x: float,
        y: float,
    ) -> tuple[int, int]:
        self._validate_coordinates(x, y)

        with self._lock:
            return self.edge_switching.move_inside(x, y)
