import pytest

from mouseshare.input.edge_switch_controller import EdgeSwitchController
from mouseshare.input.edge_switching import (
    Edge,
    EdgeSwitching,
    ScreenBounds,
)
from mouseshare.input.topology import DeviceTopology


@pytest.fixture
def controller():
    bounds = ScreenBounds(1920, 1080)
    edge_switching = EdgeSwitching(bounds)

    topology = DeviceTopology()
    topology.connect("device-a", Edge.RIGHT, "device-b")

    return EdgeSwitchController(
        "device-a",
        edge_switching,
        topology,
        bounds,
    )


def test_resolves_destination_when_cursor_reaches_connected_edge(controller):
    result = controller.resolve_destination(1919, 500)

    assert result is not None
    assert result.destination_device_id == "device-b"
    assert result.destination_edge == Edge.LEFT


def test_returns_none_when_cursor_is_not_at_an_edge(controller):
    assert controller.resolve_destination(900, 500) is None


def test_returns_none_when_edge_has_no_connection(controller):
    assert controller.resolve_destination(0, 500) is None


def test_resolves_custom_destination_edge():
    bounds = ScreenBounds(1920, 1080)
    edge_switching = EdgeSwitching(bounds)

    topology = DeviceTopology()
    topology.connect(
        "device-a",
        Edge.RIGHT,
        "device-b",
        Edge.TOP,
    )

    controller = EdgeSwitchController(
        "device-a",
        edge_switching,
        topology,
        bounds,
    )

    result = controller.resolve_destination(1919, 500)

    assert result is not None
    assert result.destination_edge == Edge.TOP


def test_rejects_invalid_device_id():
    bounds = ScreenBounds(1920, 1080)
    edge_switching = EdgeSwitching(bounds)
    topology = DeviceTopology()

    with pytest.raises(ValueError):
        EdgeSwitchController(
            "",
            edge_switching,
            topology,
            bounds,
        )


def test_rejects_invalid_edge_switching():
    with pytest.raises(TypeError):
        EdgeSwitchController("device-a", None, DeviceTopology())


def test_rejects_invalid_topology():
    bounds = ScreenBounds(1920, 1080)
    edge_switching = EdgeSwitching(bounds)

    with pytest.raises(TypeError):
        EdgeSwitchController("device-a", edge_switching, None)

def test_registers_remote_screen(controller):
    bounds = ScreenBounds(2560, 1440)

    controller.register_screen("device-b", bounds)

    assert controller.get_screen_bounds("device-b") == bounds


def test_gets_registered_screen_bounds(controller):
    bounds = ScreenBounds(2560, 1440)
    controller.register_screen("device-b", bounds)

    result = controller.get_screen_bounds("device-b")

    assert result == bounds


def test_returns_none_for_unknown_device(controller):
    assert controller.get_screen_bounds("unknown-device") is None


def test_rejects_duplicate_device_registration(controller):
    bounds = ScreenBounds(2560, 1440)

    controller.register_screen("device-b", bounds)

    with pytest.raises(ValueError):
        controller.register_screen("device-b", bounds)


def test_rejects_local_device_registration(controller):
    bounds = ScreenBounds(1920, 1080)

    with pytest.raises(ValueError):
        controller.register_screen("device-a", bounds)

def test_resolves_cursor_transfer(controller):
    destination_bounds = ScreenBounds(2560, 1440)
    controller.register_screen("device-b", destination_bounds)

    result = controller.resolve_cursor_transfer(1919, 540)

    assert result is not None
    assert result.connection.destination_device_id == "device-b"
    assert result.position.x == 0
    assert result.position.y == 720


def test_returns_none_when_cursor_is_not_at_connected_edge(controller):
    result = controller.resolve_cursor_transfer(500, 500)

    assert result is None


def test_rejects_unregistered_destination_screen(controller):
    with pytest.raises(ValueError, match="Destination screen is not registered"):
        controller.resolve_cursor_transfer(1919, 540)