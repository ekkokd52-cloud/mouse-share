
from unittest.mock import MagicMock

from mouseshare.network.discovery import (
    DiscoveredDevice,
    Discovery,
)
from mouseshare.network.protocol import BaseMessage, MessageType


class FakeDeviceIdentity:

    def get_device_id(self) -> str:
        return "local-device"


def create_discovery(
    on_device_discovered=None,
    on_device_lost=None,
) -> Discovery:

    discovery = Discovery(
        device_identity=FakeDeviceIdentity(),
        device_name="Local Computer",
        tcp_port=24800,
        on_device_discovered=on_device_discovered,
        on_device_lost=on_device_lost,
        screen_width=1920,
        screen_height=1080
    )

    discovery._socket = MagicMock()

    return discovery


def create_message(
    message_type: MessageType,
    source_id: str,
    destination_id: str,
    payload: dict,
) -> BaseMessage:

    return BaseMessage(
        message_type=message_type,
        source_id=source_id,
        destination_id=destination_id,
        payload=payload,
    )


def create_device_payload() -> dict:
    return {
        "device_name": "Remote Computer",
        "tcp_port": 24801,
        "protocol_version": 1,
        "screen_width": 1920,
        "screen_height": 1080,
    }


def test_send_discovery_request_uses_udp_broadcast():

    discovery = create_discovery()

    discovery._send_discovery_request()

    discovery._socket.sendto.assert_called_once()

    sent_data, destination = (
        discovery._socket.sendto.call_args.args
    )

    message = BaseMessage.from_bytes(sent_data)

    assert destination == (
        Discovery.BROADCAST_ADDRESS,
        Discovery.DISCOVERY_PORT,
    )

    assert message.message_type == MessageType.DISCOVERY_REQUEST
    assert message.source_id == "local-device"
    assert message.destination_id == "*"
    assert message.payload["device_name"] == "Local Computer"
    assert message.payload["tcp_port"] == 24800


def test_discovery_request_receives_direct_response():

    discovery = create_discovery()

    request = create_message(
        MessageType.DISCOVERY_REQUEST,
        "remote-device",
        "*",
        create_device_payload(),
    )

    sender_address = ("192.168.1.20", Discovery.DISCOVERY_PORT)

    discovery._handle_message(request, sender_address)

    discovery._socket.sendto.assert_called_once()

    sent_data, destination = (
        discovery._socket.sendto.call_args.args
    )

    response = BaseMessage.from_bytes(sent_data)

    assert destination == sender_address
    assert response.message_type == MessageType.DISCOVERY_RESPONSE
    assert response.source_id == "local-device"
    assert response.destination_id == "remote-device"
    assert response.payload["device_name"] == "Local Computer"


def test_discovery_response_registers_remote_device():

    discovery = create_discovery()

    response = create_message(
        MessageType.DISCOVERY_RESPONSE,
        "remote-device",
        "local-device",
        create_device_payload(),
    )

    discovery._handle_message(
        response,
        ("192.168.1.20", Discovery.DISCOVERY_PORT),
    )

    devices = discovery.get_devices()

    assert len(devices) == 1

    device = devices[0]

    assert isinstance(device, DiscoveredDevice)
    assert device.device_id == "remote-device"
    assert device.device_name == "Remote Computer"
    assert device.host == "192.168.1.20"
    assert device.port == 24801
    assert device.protocol_version == 1


def test_discovery_ignores_own_messages():

    discovery = create_discovery()

    message = create_message(
        MessageType.DISCOVERY_REQUEST,
        "local-device",
        "*",
        create_device_payload(),
    )

    discovery._handle_message(
        message,
        ("192.168.1.10", Discovery.DISCOVERY_PORT),
    )

    discovery._socket.sendto.assert_not_called()
    assert discovery.get_devices() == []


def test_discovery_ignores_response_for_another_device():

    discovery = create_discovery()

    response = create_message(
        MessageType.DISCOVERY_RESPONSE,
        "remote-device",
        "another-device",
        create_device_payload(),
    )

    discovery._handle_message(
        response,
        ("192.168.1.20", Discovery.DISCOVERY_PORT),
    )

    assert discovery.get_devices() == []


def test_discovery_ignores_invalid_device_payload():

    discovery = create_discovery()

    invalid_payload = {
        "device_name": "",
        "tcp_port": 24801,
        "protocol_version": 1,
    }

    response = create_message(
        MessageType.DISCOVERY_RESPONSE,
        "remote-device",
        "local-device",
        invalid_payload,
    )

    discovery._handle_message(
        response,
        ("192.168.1.20", Discovery.DISCOVERY_PORT),
    )

    assert discovery.get_devices() == []


def test_discovery_updates_existing_device():

    discovery = create_discovery()

    first_response = create_message(
        MessageType.DISCOVERY_RESPONSE,
        "remote-device",
        "local-device",
        create_device_payload(),
    )

    discovery._handle_message(
        first_response,
        ("192.168.1.20", Discovery.DISCOVERY_PORT),
    )

    updated_payload = {
        "device_name": "Updated Computer",
        "tcp_port": 24850,
        "protocol_version": 1,
        "screen_width": 1920,
        "screen_height": 1080,
    }

    second_response = create_message(
        MessageType.DISCOVERY_RESPONSE,
        "remote-device",
        "local-device",
        updated_payload,
    )

    discovery._handle_message(
        second_response,
        ("192.168.1.25", Discovery.DISCOVERY_PORT),
    )

    devices = discovery.get_devices()

    assert len(devices) == 1
    assert devices[0].host == "192.168.1.25"
    assert devices[0].port == 24850
    assert devices[0].device_name == "Updated Computer"


def test_discovery_removes_expired_devices():

    lost_devices = []

    discovery = create_discovery(
        on_device_lost=lost_devices.append,
    )

    response = create_message(
        MessageType.DISCOVERY_RESPONSE,
        "remote-device",
        "local-device",
        create_device_payload(),
    )

    discovery._handle_message(
        response,
        ("192.168.1.20", Discovery.DISCOVERY_PORT),
    )

    device = discovery.get_devices()[0]

    discovery._remove_expired_devices(
        device.last_seen + Discovery.DEVICE_TIMEOUT + 1
    )

    assert discovery.get_devices() == []
    assert lost_devices == [device]


def test_discovery_calls_device_discovered_callback():

    discovered_devices = []

    discovery = create_discovery(
        on_device_discovered=discovered_devices.append,
    )

    response = create_message(
        MessageType.DISCOVERY_RESPONSE,
        "remote-device",
        "local-device",
        create_device_payload(),
    )

    discovery._handle_message(
        response,
        ("192.168.1.20", Discovery.DISCOVERY_PORT),
    )

    assert len(discovered_devices) == 1
    assert discovered_devices[0].device_id == "remote-device"


def test_discovery_does_not_connect_or_pair_devices():

    discovery = create_discovery()

    response = create_message(
        MessageType.DISCOVERY_RESPONSE,
        "remote-device",
        "local-device",
        create_device_payload(),
    )

    discovery._handle_message(
        response,
        ("192.168.1.20", Discovery.DISCOVERY_PORT),
    )

    assert len(discovery.get_devices()) == 1

    assert not hasattr(discovery, "connection_manager")
    assert not hasattr(discovery, "pairing_manager")