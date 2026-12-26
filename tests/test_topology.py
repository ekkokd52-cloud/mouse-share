import pytest

from mouseshare.input.edge_switching import Edge
from mouseshare.input.topology import (
    DeviceConnection,
    DeviceTopology,
)


@pytest.fixture
def topology():
    return DeviceTopology()


def test_connect_and_get_destination(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")

    assert topology.get_destination("device-a", Edge.RIGHT) == "device-b"


def test_different_edges_can_have_different_destinations(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")
    topology.connect("device-a", Edge.LEFT, "device-c")

    assert topology.get_destination("device-a", Edge.RIGHT) == "device-b"
    assert topology.get_destination("device-a", Edge.LEFT) == "device-c"


def test_connections_are_independent(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")

    assert topology.get_destination("device-b", Edge.LEFT) is None


def test_same_connection_can_be_registered_again(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")
    topology.connect("device-a", Edge.RIGHT, "device-b")

    assert topology.get_destination("device-a", Edge.RIGHT) == "device-b"


def test_rejects_conflicting_connection(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")

    with pytest.raises(ValueError):
        topology.connect("device-a", Edge.RIGHT, "device-c")


def test_rejects_connection_to_itself(topology):
    with pytest.raises(ValueError):
        topology.connect("device-a", Edge.RIGHT, "device-a")


@pytest.mark.parametrize("device_id", ["", "   "])
def test_rejects_empty_device_ids(topology, device_id):
    with pytest.raises(ValueError):
        topology.connect(device_id, Edge.RIGHT, "device-b")

    with pytest.raises(ValueError):
        topology.connect("device-a", Edge.RIGHT, device_id)


def test_rejects_invalid_device_id_type(topology):
    with pytest.raises(TypeError):
        topology.connect(123, Edge.RIGHT, "device-b")

    with pytest.raises(TypeError):
        topology.connect("device-a", Edge.RIGHT, 123)


def test_rejects_invalid_edge(topology):
    with pytest.raises(TypeError):
        topology.connect("device-a", "right", "device-b")


def test_disconnect_removes_connection(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")

    assert topology.disconnect("device-a", Edge.RIGHT) is True
    assert topology.get_destination("device-a", Edge.RIGHT) is None


def test_disconnect_returns_false_when_connection_does_not_exist(topology):
    assert topology.disconnect("device-a", Edge.RIGHT) is False


def test_disconnect_preserves_other_edges(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")
    topology.connect("device-a", Edge.LEFT, "device-c")

    topology.disconnect("device-a", Edge.RIGHT)

    assert topology.get_destination("device-a", Edge.RIGHT) is None
    assert topology.get_destination("device-a", Edge.LEFT) == "device-c"


def test_get_connections_returns_copy(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")

    connections = topology.get_connections("device-a")
    connections.clear()

    assert topology.get_destination("device-a", Edge.RIGHT) == "device-b"


def test_get_connections_returns_device_connections(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")

    connections = topology.get_connections("device-a")


    assert connections[Edge.RIGHT] == DeviceConnection(
        "device-a",
        Edge.RIGHT,
        "device-b",
        Edge.LEFT,
    )



def test_get_devices_includes_all_connected_devices(topology):
    topology.connect("device-a", Edge.RIGHT, "device-b")
    topology.connect("device-a", Edge.LEFT, "device-c")
    topology.connect("device-b", Edge.RIGHT, "device-d")

    assert topology.get_devices() == frozenset({
        "device-a",
        "device-b",
        "device-c",
        "device-d",
    })


def test_get_devices_returns_empty_set_for_empty_topology(topology):
    assert topology.get_devices() == frozenset()


def test_custom_destination_edge(topology):
    topology.connect(
        "device-a",
        Edge.RIGHT,
        "device-b",
        Edge.TOP,
    )

    connection = topology.get_connection("device-a", Edge.RIGHT)

    assert connection is not None
    assert connection.destination_edge == Edge.TOP


def test_rejects_invalid_destination_edge(topology):
    with pytest.raises(TypeError):
        topology.connect(
            "device-a",
            Edge.RIGHT,
            "device-b",
            "top",
        )
