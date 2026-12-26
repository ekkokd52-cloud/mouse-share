import socket
import threading
from threading import Lock
from unittest.mock import Mock, patch

import pytest

from mouseshare.network.heartbeat import Heartbeat
from mouseshare.network.listener import TCPListener
from mouseshare.network.protocol import BaseMessage, MessageType
from mouseshare.network.session import ConnectionManager
from mouseshare.network.transport import TCPTransport


@pytest.fixture
def heartbeat():
    transport = Mock()

    return Heartbeat(
        transport=transport,
        source_id="device_a",
        destination_id="device_b",
    )


def test_send_ping(heartbeat):
    heartbeat.send_ping()

    sent_data = heartbeat.transport.send.call_args[0][0]
    message = BaseMessage.from_bytes(sent_data)

    assert message.message_type == MessageType.PING
    assert message.source_id == "device_a"
    assert message.destination_id == "device_b"


def test_receive_valid_pong(heartbeat):
    pong = BaseMessage(
        message_type=MessageType.PONG,
        source_id="device_b",
        destination_id="device_a",
        payload={},
    )

    heartbeat.transport.receive.return_value = pong.to_bytes()

    assert heartbeat.receive_pong() is True


def test_receive_invalid_message(heartbeat):
    ping = BaseMessage(
        message_type=MessageType.PING,
        source_id="device_b",
        destination_id="device_a",
        payload={},
    )

    heartbeat.transport.receive.return_value = ping.to_bytes()

    assert heartbeat.receive_pong() is False


def test_receive_pong_timeout(heartbeat):
    heartbeat.transport.receive.side_effect = socket.timeout

    assert heartbeat.receive_pong() is False


def test_receive_pong_wrong_source(heartbeat):
    pong = BaseMessage(
        message_type=MessageType.PONG,
        source_id="device_c",
        destination_id="device_a",
        payload={},
    )

    heartbeat.transport.receive.return_value = pong.to_bytes()

    assert heartbeat.receive_pong() is False


def test_connect_new_device():
    manager = ConnectionManager(device_id="device_a")

    response = BaseMessage(
        message_type=MessageType.HELLO,
        source_id="device_b",
        destination_id="device_a",
        payload={"device_id": "device_b"},
    )

    with patch("mouseshare.network.session.TCPTransport") as mock_transport:
        transport = mock_transport.return_value
        transport.closed = False
        transport.receive.return_value = response.to_bytes()

        result = manager.connect(
            device_id="device_b",
            host="127.0.0.1",
            port=5000,
        )

        assert result is transport
        assert manager.get_connection("device_b") is transport
        transport.connect.assert_called_once_with(
            host="127.0.0.1",
            port=5000,
        )
        transport.send.assert_called_once()

        sent_message = BaseMessage.from_bytes(
            transport.send.call_args[0][0]
        )

        assert sent_message.message_type == MessageType.HELLO
        assert sent_message.source_id == "device_a"
        assert sent_message.destination_id == "device_b"


def test_connect_existing_healthy_device():
    manager = ConnectionManager(device_id="device_a")

    transport = Mock()
    transport.closed = False

    manager.connections["device_b"] = transport

    with patch("mouseshare.network.session.TCPTransport") as mock_transport:
        result = manager.connect(
            device_id="device_b",
            host="127.0.0.1",
            port=5000,
        )

        assert result is transport
        mock_transport.assert_not_called()


def test_connect_existing_closed_device():
    manager = ConnectionManager(device_id="device_a")

    old_transport = Mock()
    old_transport.closed = True

    manager.connections["device_b"] = old_transport

    response = BaseMessage(
        message_type=MessageType.HELLO,
        source_id="device_b",
        destination_id="device_a",
        payload={"device_id": "device_b"},
    )

    with patch("mouseshare.network.session.TCPTransport") as mock_transport:
        new_transport = mock_transport.return_value
        new_transport.closed = False
        new_transport.receive.return_value = response.to_bytes()

        result = manager.connect(
            device_id="device_b",
            host="127.0.0.1",
            port=5000,
        )

        assert result is new_transport
        old_transport.close.assert_called_once()
        new_transport.connect.assert_called_once()


def test_remove_connection():
    manager = ConnectionManager(device_id="device_a")

    transport = Mock()
    manager.connections["device_b"] = transport

    manager.remove_connection("device_b")

    transport.close.assert_called_once()
    assert manager.get_connection("device_b") is None


def test_handle_ping_message():
    manager = ConnectionManager(device_id="device_a")
    transport = Mock()

    manager.connections["device_b"] = transport
    manager._send_locks["device_b"] = Lock()

    ping_message = BaseMessage(
        message_type=MessageType.PING,
        source_id="device_b",
        destination_id="device_a",
        payload={},
    )

    manager.handle_message(ping_message)

    sent_data = transport.send.call_args[0][0]
    response = BaseMessage.from_bytes(sent_data)

    assert response.message_type == MessageType.PONG
    assert response.source_id == "device_a"
    assert response.destination_id == "device_b"


def test_handle_pong_message():
    manager = ConnectionManager(device_id="device_a")
    transport = Mock()

    manager.connections["device_b"] = transport

    pong_message = BaseMessage(
        message_type=MessageType.PONG,
        source_id="device_b",
        destination_id="device_a",
        payload={},
    )

    manager.handle_message(pong_message)

    transport.send.assert_not_called()


def test_connect_failure():
    manager = ConnectionManager(device_id="device_a")

    with patch("mouseshare.network.session.TCPTransport") as mock_transport:
        transport = mock_transport.return_value
        transport.connect.side_effect = OSError("Connection failed")

        with pytest.raises(OSError):
            manager.connect(
                device_id="device_b",
                host="127.0.0.1",
                port=5000,
            )

        transport.close.assert_called_once()
        assert manager.get_connection("device_b") is None


def test_handle_ping_from_unknown_device():
    manager = ConnectionManager(device_id="device_a")

    ping_message = BaseMessage(
        message_type=MessageType.PING,
        source_id="unknown_device",
        destination_id="device_a",
        payload={},
    )

    with pytest.raises(ValueError, match="Message source is not connected."):
        manager.handle_message(ping_message)

    assert manager.get_connection("unknown_device") is None



def test_start_listener():
    manager = ConnectionManager(device_id="device_a")

    with patch("mouseshare.network.session.TCPListener") as mock_listener:
        listener = mock_listener.return_value
        listener.closed = False

        def stop_accepting():
            listener.closed = True
            raise OSError("Listener stopped.")

        listener.accept.side_effect = stop_accepting

        manager.start_listener()

        manager._accept_thread.join(timeout=2)

        mock_listener.assert_called_once_with(
            host="0.0.0.0",
            port=None,
        )
        listener.start.assert_called_once()
        assert manager.listener is listener
        assert not manager._accept_thread.is_alive()

        manager.stop_listener()


def test_stop_listener():
    manager = ConnectionManager(device_id="device_a")

    listener = Mock()
    listener.closed = False
    manager.listener = listener

    manager.stop_listener()

    listener.close.assert_called_once()
    assert manager.listener is None


def test_tcp_listener_accept_and_exchange_data():
    listener = TCPListener(host="127.0.0.1")
    listener.start()

    port = listener.socket.getsockname()[1]
    received_data = []
    thread_errors = []

    def accept_connection():
        try:
            transport, _ = listener.accept()
            received_data.append(transport.receive())
            transport.send(b"message received")
            transport.close()
        except Exception as error: # noqa: BLE001
            thread_errors.append(error)

    server_thread = threading.Thread(target=accept_connection)
    server_thread.start()

    client = TCPTransport()

    try:
        client.connect(host="127.0.0.1", port=port)
        client.send(b"hello from client")

        response = client.receive()

        assert response == b"message received"

        server_thread.join(timeout=5)

        assert not server_thread.is_alive()
        assert not thread_errors
        assert received_data == [b"hello from client"]

    finally:
        client.close()
        listener.close()
        server_thread.join(timeout=5)