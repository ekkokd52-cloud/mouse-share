import socket
import struct
from threading import Lock

from ..core.interfaces.network import NetworkTransport


class TCPTransport(NetworkTransport):

    MAX_MESSAGE_SIZE = 1024 * 1024
    RECEIVE_TIMEOUT = 5

    def __init__(self, connection: socket.socket | None = None):
        if connection is not None and not isinstance(connection, socket.socket):
            raise TypeError("Connection must be a socket instance.")

        if connection is None:
            self.socket = socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM,
            )
        else:
            self.socket = connection

        self.closed = False
        self._send_lock = Lock()

    def connect(self, host: str, port: int) -> None:
        if self.closed:
            raise ConnectionError("Socket is closed.")

        if not isinstance(host, str):
            raise TypeError("Host must be a string.")

        if not host.strip():
            raise ValueError("Host cannot be empty.")

        if not isinstance(port, int) or isinstance(port, bool):
            raise TypeError("Port must be an integer.")

        if not 1 <= port <= 65535:
            raise ValueError("Port must be between 1 and 65535.")

        try:
            self.socket.connect((host, port))
        except OSError:
            self.close()
            raise

    def send(self, data: bytes) -> None:
        if not isinstance(data, bytes):
            raise TypeError("Data must be bytes.")

        if not data:
            raise ValueError("Data cannot be empty.")

        if len(data) > self.MAX_MESSAGE_SIZE:
            raise ValueError("Message is too large.")

        length_prefix = struct.pack("!I", len(data))
        frame = length_prefix + data

        try:
            with self._send_lock:
                if self.closed:
                    raise ConnectionError("Socket is closed.")

                self.socket.sendall(frame)

        except OSError:
            self.close()
            raise

    def receive(self, timeout: float | None = None) -> bytes:
        if self.closed:
            raise ConnectionError("Socket is closed.")

        if timeout is not None:
            if (
                not isinstance(timeout, (int, float))
                or isinstance(timeout, bool)
            ):
                raise TypeError("Timeout must be a number or None.")

            if timeout <= 0:
                raise ValueError("Timeout must be positive.")

        try:
            self.socket.settimeout(timeout)

            length_data = self._receive_exactly(4)
            length = struct.unpack("!I", length_data)[0]

            if length == 0 or length > self.MAX_MESSAGE_SIZE:
                raise ValueError("Invalid message size.")

            return self._receive_exactly(length)

        except (OSError, ConnectionError, ValueError):
            self.close()
            raise

    def close(self) -> None:
        with self._send_lock:
            if self.closed:
                return

            self.closed = True

            try:
                self.socket.close()
            except OSError:
                pass

    def _receive_exactly(self, expected_length: int) -> bytes:
        if not isinstance(expected_length, int) or isinstance(expected_length, bool):
            raise TypeError("Expected length must be an integer.")

        if expected_length <= 0:
            raise ValueError("Expected length must be positive.")

        received_data = bytearray()

        while len(received_data) < expected_length:
            chunk = self.socket.recv(
                expected_length - len(received_data)
            )

            if not chunk:
                raise ConnectionError("Connection closed by peer.")

            received_data.extend(chunk)

        return bytes(received_data)