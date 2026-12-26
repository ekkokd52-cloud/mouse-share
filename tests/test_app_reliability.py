import time
from unittest.mock import MagicMock, patch

from mouseshare.core.device_identity import DeviceIdentity
from mouseshare.input.edge_switch_controller import EdgeSwitchController
from mouseshare.input.edge_switching import (
    Edge,
    EdgeSwitching,
    ScreenBounds,
)
from mouseshare.input.topology import DeviceTopology
from mouseshare.network.discovery import Discovery
from mouseshare.network.protocol import BaseMessage, MessageType
from mouseshare.network.session import ConnectionManager


class FakeDeviceIdentity:

    def __init__(self, device_id="local-device"):
        self.device_id = device_id

    def get_device_id(self):
        return self.device_id


def wait_for(condition, timeout=3.0):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        if condition():
            return True

        time.sleep(0.01)

    return False


def test_hello_exchanges_screen_dimensions():
    manager = ConnectionManager("device_a")
    manager.set_local_screen_bounds(1920, 1080)

    response = BaseMessage(
        message_type=MessageType.HELLO,
        source_id="device_b",
        destination_id="device_a",
        payload={
            "device_id": "device_b",
            "screen_width": 1366,
            "screen_height": 768,
        },
    )

    with patch("mouseshare.network.session.TCPTransport") as mock_transport:
        transport = mock_transport.return_value
        transport.closed = False
        transport.receive.return_value = response.to_bytes()

        manager.connect("device_b", "127.0.0.1", 5000)

        sent = BaseMessage.from_bytes(transport.send.call_args[0][0])
        assert sent.payload == {
            "device_id": "device_a",
            "screen_width": 1920,
            "screen_height": 1080,
        }

    assert manager.get_peer_screen_bounds("device_b") == (1366, 768)


def test_connect_to_host_learns_peer_identity_and_bounds():
    server = ConnectionManager("device_b")
    server.set_local_screen_bounds(1440, 900)
    server.start_listener(host="127.0.0.1")

    client = ConnectionManager("device_a")
    client.set_local_screen_bounds(1920, 1080)

    try:
        remote_id = client.connect_to_host(
            "127.0.0.1",
            ports=[server.listening_port],
        )

        assert remote_id == "device_b"
        assert client.get_peer_screen_bounds("device_b") == (1440, 900)
        assert wait_for(
            lambda: server.get_connection("device_a") is not None
        )
        assert server.get_peer_screen_bounds("device_a") == (1920, 1080)

        # Supplementary HELLO with updated bounds must not drop the link.
        client._send_message(
            "device_b",
            MessageType.HELLO,
            {
                "device_id": "device_a",
                "screen_width": 2560,
                "screen_height": 1440,
            },
        )
        assert wait_for(
            lambda: server.get_peer_screen_bounds("device_a")
            == (2560, 1440)
        )
    finally:
        for manager in (client, server):
            for device_id in manager.get_connected_device_ids():
                manager.remove_connection(device_id)
            manager.stop_listener()


def test_device_identity_regenerates_when_machine_changes(monkeypatch, tmp_path):
    settings = MagicMock()
    stored = {}

    def value_get(key, default=None):
        return stored.get(key, default)

    def value_set(key, val):
        stored[key] = val

    settings.value.side_effect = value_get
    settings.setValue.side_effect = value_set

    identity = DeviceIdentity(settings=settings)
    monkeypatch.setattr(
        identity,
        "get_machine_fingerprint",
        lambda: "windows:machine-1",
    )

    first_id = identity.get_device_id()
    assert identity.get_device_id() == first_id
    assert stored[identity.MACHINE_FINGERPRINT_KEY] == "windows:machine-1"

    monkeypatch.setattr(
        identity,
        "get_machine_fingerprint",
        lambda: "windows:machine-2",
    )

    second_id = identity.get_device_id()
    assert second_id != first_id
    assert stored["device_id"] == second_id
    assert stored[identity.MACHINE_FINGERPRINT_KEY] == "windows:machine-2"


def test_discovery_chooses_interface_for_response():
    discovery = Discovery(
        device_identity=FakeDeviceIdentity(),
        device_name="Local",
        tcp_port=24800,
        screen_width=1920,
        screen_height=1080,
    )

    assert discovery._shared_prefix_length("192.168.1.10", "192.168.1.20") == 3
    assert discovery._shared_prefix_length("10.0.0.5", "192.168.1.20") == 0

    with patch.object(
        discovery,
        "_local_ipv4_addresses",
        return_value=["10.0.0.5", "192.168.1.42", "172.16.0.9"],
    ):
        assert (
            discovery._interface_ip_for_host("192.168.1.20")
            == "192.168.1.42"
        )


def test_discovery_response_prefers_matching_interface():
    import socket

    discovery = Discovery(
        device_identity=FakeDeviceIdentity(),
        device_name="Local",
        tcp_port=24800,
        screen_width=1920,
        screen_height=1080,
    )

    real_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    discovery._socket = real_socket
    response_socket = MagicMock()

    try:
        with (
            patch.object(
                discovery,
                "_local_ipv4_addresses",
                return_value=["10.0.0.5", "192.168.1.42"],
            ),
            patch.object(
                discovery,
                "_open_response_socket",
                return_value=response_socket,
            ) as open_socket,
        ):
            discovery._send_discovery_response(
                "remote-device",
                ("192.168.1.20", 24801),
            )

        open_socket.assert_called_once_with("192.168.1.42")
        response_socket.sendto.assert_called_once()
    finally:
        real_socket.close()


def test_main_window_registers_topology_from_hello_bounds():
    from PySide6.QtWidgets import QApplication

    if QApplication.instance() is None:
        QApplication([])

    from mouseshare.ui.main_window import MainWindow

    bounds = ScreenBounds(1920, 1080)
    connection_manager = ConnectionManager("device_a")
    connection_manager.set_local_screen_bounds(1920, 1080)
    connection_manager._record_peer_screen_bounds("device_b", (1366, 768))

    edge_controller = EdgeSwitchController(
        device_id="device_a",
        edge_switching=EdgeSwitching(bounds),
        topology=DeviceTopology(),
        screen_bounds=bounds,
    )

    identity = FakeDeviceIdentity("device_a")
    window = MainWindow(
        event_adapter=MagicMock(),
        clipboard_manager=MagicMock(),
        connection_manager=connection_manager,
        device_identity=identity,
        input_controller=MagicMock(),
        screen_bounds=bounds,
        edge_switch_controller=edge_controller,
    )

    try:
        transport = MagicMock()
        transport.closed = False
        connection_manager.add_connection("device_b", transport)

        assert "device_b" in window.registered_peers
        assert edge_controller.get_screen_bounds("device_b") == ScreenBounds(
            1366, 768
        )
        assert edge_controller.topology.get_connection(
            "device_a", Edge.RIGHT
        ).destination_device_id == "device_b"
        assert edge_controller.resolve_cursor_transfer(1919, 540) is not None
    finally:
        connection_manager.remove_connection("device_b")
        window.close()
