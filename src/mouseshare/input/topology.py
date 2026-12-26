from dataclasses import dataclass

from mouseshare.input.edge_switching import Edge


@dataclass(frozen=True)
class DeviceConnection:
    source_device_id: str
    edge: Edge
    destination_device_id: str
    destination_edge: Edge


class DeviceTopology:

    def __init__(self):
        self._connections: dict[
            str,
            dict[Edge, DeviceConnection],
        ] = {}

    @staticmethod
    def _validate_device_id(device_id: str, name: str) -> None:
        if not isinstance(device_id, str):
            raise TypeError(f"{name} must be a string.")

        if not device_id.strip():
            raise ValueError(f"{name} cannot be empty.")

    @staticmethod
    def _get_opposite_edge(edge: Edge) -> Edge:
        opposite_edges = {
            Edge.LEFT: Edge.RIGHT,
            Edge.RIGHT: Edge.LEFT,
            Edge.TOP: Edge.BOTTOM,
            Edge.BOTTOM: Edge.TOP,
        }
        return opposite_edges[edge]

    def connect(
        self,
        source_device_id: str,
        edge: Edge,
        destination_device_id: str,
        destination_edge: Edge | None = None,
    ) -> None:
        self._validate_device_id(source_device_id, "source_device_id")
        self._validate_device_id(
            destination_device_id,
            "destination_device_id",
        )

        if not isinstance(edge, Edge):
            raise TypeError("edge must be an Edge instance.")

        if source_device_id == destination_device_id:
            raise ValueError("A device cannot connect to itself.")

        if destination_edge is None:
            destination_edge = self._get_opposite_edge(edge)
        elif not isinstance(destination_edge, Edge):
            raise TypeError("destination_edge must be an Edge instance.")

        device_connections = self._connections.setdefault(
            source_device_id,
            {},
        )

        existing = device_connections.get(edge)

        if existing is not None:
            if (
                existing.destination_device_id == destination_device_id
                and existing.destination_edge == destination_edge
            ):
                return

            raise ValueError(
                f"Edge {edge.value} of device "
                f"{source_device_id!r} is already connected."
            )

        device_connections[edge] = DeviceConnection(
            source_device_id=source_device_id,
            edge=edge,
            destination_device_id=destination_device_id,
            destination_edge=destination_edge,
        )

    def get_destination(
        self,
        source_device_id: str,
        edge: Edge,
    ) -> str | None:
        connection = self.get_connection(source_device_id, edge)

        if connection is None:
            return None

        return connection.destination_device_id

    def get_connection(
        self,
        source_device_id: str,
        edge: Edge,
    ) -> DeviceConnection | None:
        self._validate_device_id(source_device_id, "source_device_id")

        if not isinstance(edge, Edge):
            raise TypeError("edge must be an Edge instance.")

        return self._connections.get(source_device_id, {}).get(edge)

    def disconnect(
        self,
        source_device_id: str,
        edge: Edge,
    ) -> bool:
        self._validate_device_id(source_device_id, "source_device_id")

        if not isinstance(edge, Edge):
            raise TypeError("edge must be an Edge instance.")

        device_connections = self._connections.get(source_device_id)

        if device_connections is None or edge not in device_connections:
            return False

        del device_connections[edge]

        if not device_connections:
            del self._connections[source_device_id]

        return True

    def get_connections(
        self,
        source_device_id: str,
    ) -> dict[Edge, DeviceConnection]:
        self._validate_device_id(source_device_id, "source_device_id")

        return self._connections.get(source_device_id, {}).copy()

    def get_devices(self) -> frozenset[str]:
        devices = set(self._connections)

        for connections in self._connections.values():
            for connection in connections.values():
                devices.add(connection.destination_device_id)

        return frozenset(devices)