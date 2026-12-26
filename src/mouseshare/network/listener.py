import errno
import socket

from .transport import TCPTransport


class TCPListener:

    START_PORT = 24800
    END_PORT = 24900
    BACKLOG = 10
    ACCEPT_POLL_INTERVAL = 0.5

    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int | None = None,
    ):
        if not isinstance(host, str):
            raise TypeError("Host must be a string.")

        if not host.strip():
            raise ValueError("Host cannot be empty.")

        if port is not None:
            if not isinstance(port, int) or isinstance(port, bool):
                raise TypeError("Port must be an integer.")

            if not self.START_PORT <= port <= self.END_PORT:
                raise ValueError("Port must be between 24800 and 24900.")

        self.host = host
        self.requested_port = port
        self.port: int | None = None
        self.socket: socket.socket | None = None
        self.closed = True

    def start(self) -> None:
        if not self.closed:
            return

        start_port = (
            self.requested_port
            if self.requested_port is not None
            else self.START_PORT
        )

        for port in range(start_port, self.END_PORT + 1):
            listener_socket = socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM,
            )

            try:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    listener_socket.setsockopt(
                        socket.SOL_SOCKET,
                        socket.SO_EXCLUSIVEADDRUSE,
                        1,
                    )
                else:
                    listener_socket.setsockopt(
                        socket.SOL_SOCKET,
                        socket.SO_REUSEADDR,
                        1,
                    )

                listener_socket.bind((self.host, port))
                listener_socket.listen(self.BACKLOG)

            except OSError as error:
                listener_socket.close()

                if (
                    error.errno == errno.EADDRINUSE
                    or getattr(error, "winerror", None) == 10048
                ):
                    continue

                raise

            listener_socket.settimeout(self.ACCEPT_POLL_INTERVAL)

            self.socket = listener_socket
            self.port = port
            self.closed = False
            return

        raise OSError(
            f"No available TCP port between {start_port} "
            f"and {self.END_PORT}."
        )

    def accept(self) -> tuple[TCPTransport, tuple[str, int]]:
        if self.closed or self.socket is None:
            raise RuntimeError("Listener is not started.")

        listener_socket = self.socket

        while True:
            try:
                connection, address = listener_socket.accept()
                break
            except socket.timeout:
                if self.closed:
                    raise ConnectionError("Listener was closed.")
            except OSError:
                if self.closed:
                    raise ConnectionError("Listener was closed.")

                raise

        try:
            transport = TCPTransport(connection=connection)
        except Exception:
            connection.close()
            raise

        return transport, address

    def close(self) -> None:
        if self.closed:
            return

        self.closed = True

        listener_socket = self.socket
        self.socket = None
        self.port = None

        if listener_socket is not None:
            listener_socket.close()