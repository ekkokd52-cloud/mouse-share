from __future__ import annotations

import logging
from collections.abc import Callable
from threading import Event, Lock, RLock, Thread, Timer, current_thread
from typing import TYPE_CHECKING
from uuid import uuid4

from ..core.events import BaseEvent
from ..core.interfaces.network import NetworkTransport
from .event_codec import event_to_payload, payload_to_event
from .listener import TCPListener
from .protocol import BaseMessage, MessageType
from .transport import TCPTransport

if TYPE_CHECKING:
    from ..clipboard.manager import ClipboardManager
    from .file_transfer.manager import FileTransferManager


logger = logging.getLogger(__name__)


class ConnectionManager:

    CURSOR_TRANSFER_TIMEOUT = 5.0
    MAX_COMPLETED_TRANSFERS = 256

    def __init__(
        self,
        device_id: str,
        is_cursor_owner: bool = True,
    ):
        if not isinstance(device_id, str):
            raise TypeError("Device ID must be a string.")

        if not device_id.strip():
            raise ValueError("Device ID cannot be empty.")

        if not isinstance(is_cursor_owner, bool):
            raise TypeError("is_cursor_owner must be a boolean.")

        self.device_id = device_id
        self.connections: dict[str, NetworkTransport] = {}
        self.listener: TCPListener | None = None

        self.file_transfer_manager: FileTransferManager | None = None
        self.clipboard_manager: ClipboardManager | None = None

        self._receive_threads: dict[str, Thread] = {}
        self._send_locks: dict[str, Lock] = {}
        self._accept_thread: Thread | None = None
        self._connections_lock = RLock()

        self.event_handler: Callable[[BaseEvent], None] | None = None
        self.cursor_transfer_handler: Callable[
            [str, int, int], None
        ] | None = None
        self.cursor_ownership_handler: Callable[[bool], None] | None = None
        self.connection_change_handler: Callable[[], None] | None = None

        self._cursor_transfer_lock = RLock()
        self._ownership_transition_lock = Lock()
        self._pending_cursor_transfers: dict[str, dict] = {}
        self._incoming_cursor_transfers: dict[str, dict] = {}
        self._completed_cursor_transfers: dict[str, str] = {}
        self._is_cursor_owner = is_cursor_owner

        self._local_screen_bounds: tuple[int, int] | None = None
        self._peer_screen_bounds: dict[str, tuple[int, int]] = {}

        self._stopping = Event()

    def set_local_screen_bounds(
        self,
        width: int,
        height: int,
    ) -> None:
        if (
            isinstance(width, bool)
            or not isinstance(width, int)
            or width <= 0
            or isinstance(height, bool)
            or not isinstance(height, int)
            or height <= 0
        ):
            raise ValueError("Screen dimensions must be positive integers.")

        self._local_screen_bounds = (width, height)

    def get_peer_screen_bounds(
        self,
        device_id: str,
    ) -> tuple[int, int] | None:
        with self._connections_lock:
            return self._peer_screen_bounds.get(device_id)

    def _hello_payload(self, device_id: str) -> dict:
        payload = {"device_id": device_id}

        if self._local_screen_bounds is not None:
            payload["screen_width"] = self._local_screen_bounds[0]
            payload["screen_height"] = self._local_screen_bounds[1]

        return payload

    @staticmethod
    def _parse_hello_payload(
        payload: dict,
        expected_device_id: str | None = None,
    ) -> tuple[str, tuple[int, int] | None]:
        if not isinstance(payload, dict):
            raise TypeError("Invalid HELLO payload.")

        allowed_fields = {
            "device_id",
            "screen_width",
            "screen_height",
        }

        if not set(payload).issubset(allowed_fields):
            raise ValueError("Invalid HELLO payload.")

        remote_id = payload.get("device_id")

        if (
            not isinstance(remote_id, str)
            or not remote_id.strip()
        ):
            raise ValueError("Invalid remote device ID.")

        if expected_device_id is not None and remote_id != expected_device_id:
            raise ValueError("Unexpected device identity.")

        screen_width = payload.get("screen_width")
        screen_height = payload.get("screen_height")

        if screen_width is None and screen_height is None:
            return remote_id, None

        if (
            isinstance(screen_width, bool)
            or not isinstance(screen_width, int)
            or screen_width <= 0
            or isinstance(screen_height, bool)
            or not isinstance(screen_height, int)
            or screen_height <= 0
        ):
            raise ValueError("Invalid HELLO screen dimensions.")

        return remote_id, (screen_width, screen_height)

    def _record_peer_screen_bounds(
        self,
        device_id: str,
        bounds: tuple[int, int] | None,
    ) -> None:
        if bounds is None:
            return

        with self._connections_lock:
            self._peer_screen_bounds[device_id] = bounds

    def set_file_transfer_manager(
        self,
        manager: FileTransferManager,
    ) -> None:
        if not callable(getattr(manager, "handle_message", None)):
            raise TypeError(
                "Manager must provide a handle_message method."
            )

        self.file_transfer_manager = manager

    def set_clipboard_manager(
        self,
        manager: ClipboardManager,
    ) -> None:
        if not callable(getattr(manager, "handle_message", None)):
            raise TypeError(
                "Manager must provide a handle_message method."
            )

        self.clipboard_manager = manager

    def start_listener(
        self,
        host: str = "0.0.0.0",
        port: int | None = None,
    ) -> None:
        if self.listener is not None and not self.listener.closed:
            return

        self._stopping.clear()
        listener = TCPListener(host=host, port=port)

        try:
            listener.start()
        except OSError:
            listener.close()
            raise

        self.listener = listener

        self._accept_thread = Thread(
            target=self._accept_loop,
            name="MouseShare-Accept",
            daemon=True,
        )
        self._accept_thread.start()

    def stop_listener(self) -> None:
        listener = self.listener
        self.listener = None
        self._stopping.set()

        if listener is not None:
            listener.close()

        accept_thread = self._accept_thread
        self._accept_thread = None

        if (
            accept_thread is not None
            and accept_thread is not current_thread()
        ):
            accept_thread.join(timeout=5)

    @property
    def listening_port(self) -> int | None:
        if self.listener is None or self.listener.closed:
            return None

        return self.listener.port

    def _accept_loop(self) -> None:
        while not self._stopping.is_set():
            listener = self.listener

            if listener is None or listener.closed:
                break

            try:
                transport, _ = listener.accept()
            except (OSError, ConnectionError, RuntimeError):
                if self.listener is not listener or listener.closed:
                    break

                logger.exception("Listener accept failed.")
                break

            Thread(
                target=self._handle_incoming_connection,
                args=(transport,),
                name="MouseShare-Incoming",
                daemon=True,
            ).start()

    def _handle_incoming_connection(
        self,
        transport: TCPTransport,
    ) -> None:
        try:
            message = BaseMessage.from_bytes(
                transport.receive(
                    timeout=TCPTransport.RECEIVE_TIMEOUT
                )
            )

            if message.message_type != MessageType.HELLO:
                raise ValueError("Expected HELLO message.")

            if message.destination_id not in (self.device_id, "*"):
                raise ValueError("Invalid HELLO destination.")

            remote_device_id, screen_bounds = self._parse_hello_payload(
                message.payload
            )

            if remote_device_id != message.source_id:
                raise ValueError("HELLO identity mismatch.")

            if remote_device_id == self.device_id:
                raise ValueError("Cannot connect to this device.")

            self._record_peer_screen_bounds(
                remote_device_id,
                screen_bounds,
            )

            response = BaseMessage(
                message_type=MessageType.HELLO,
                source_id=self.device_id,
                destination_id=remote_device_id,
                payload=self._hello_payload(self.device_id),
            )

            transport.send(response.to_bytes())

            self.add_connection(
                device_id=remote_device_id,
                connection=transport,
            )

        except Exception:
            transport.close()
            logger.exception("Incoming connection handshake failed.")

    def connect(
        self,
        device_id: str,
        host: str,
        port: int,
    ) -> NetworkTransport:
        self._validate_device_id(device_id)

        if device_id == self.device_id:
            raise ValueError("Cannot connect to this device.")

        existing_connection = self.get_connection(device_id)

        if existing_connection is not None:
            if getattr(existing_connection, "closed", False) is not True:
                return existing_connection

            self.remove_connection(device_id)

        transport = TCPTransport()

        try:
            transport.connect(host=host, port=port)

            hello_message = BaseMessage(
                message_type=MessageType.HELLO,
                source_id=self.device_id,
                destination_id=device_id,
                payload=self._hello_payload(self.device_id),
            )

            transport.send(hello_message.to_bytes())

            response = BaseMessage.from_bytes(
                transport.receive(
                    timeout=TCPTransport.RECEIVE_TIMEOUT
                )
            )

            if response.message_type != MessageType.HELLO:
                raise ConnectionError("Invalid handshake response.")

            if response.source_id != device_id:
                raise ConnectionError("Unexpected device identity.")

            if response.destination_id != self.device_id:
                raise ConnectionError("Invalid handshake destination.")

            _, screen_bounds = self._parse_hello_payload(
                response.payload,
                expected_device_id=device_id,
            )

            self._record_peer_screen_bounds(
                device_id,
                screen_bounds,
            )

            self.add_connection(
                device_id=device_id,
                connection=transport,
            )

        except Exception:
            transport.close()
            raise

        return transport

    def connect_to_host(
        self,
        host: str,
        ports=None,
        connect_timeout: float = 0.25,
    ) -> str:
        """Connect directly to a host without UDP discovery.

        Scans the listener port range, learns the remote device ID from its
        HELLO reply, and registers the connection. Used as a reliable fallback
        when broadcast discovery is blocked (e.g. Windows Firewall/VPN).
        """
        if not isinstance(host, str) or not host.strip():
            raise ValueError("Host cannot be empty.")

        from .listener import TCPListener

        if ports is None:
            ports = range(
                TCPListener.START_PORT,
                TCPListener.END_PORT + 1,
            )

        last_error: Exception | None = None

        for port in ports:
            transport = TCPTransport()

            try:
                transport.socket.settimeout(connect_timeout)
                transport.connect(host=host, port=port)

                probe = BaseMessage(
                    message_type=MessageType.HELLO,
                    source_id=self.device_id,
                    destination_id="*",
                    payload=self._hello_payload(self.device_id),
                )
                transport.send(probe.to_bytes())

                response = BaseMessage.from_bytes(
                    transport.receive(
                        timeout=TCPTransport.RECEIVE_TIMEOUT
                    )
                )

                if response.message_type != MessageType.HELLO:
                    raise ConnectionError("Invalid handshake response.")

                remote_id, screen_bounds = self._parse_hello_payload(
                    response.payload
                )

                if remote_id == self.device_id:
                    raise ValueError("Cannot connect to this device.")

                if response.source_id != remote_id:
                    raise ConnectionError("HELLO identity mismatch.")

                self._record_peer_screen_bounds(
                    remote_id,
                    screen_bounds,
                )

                # Send the addressed HELLO so the peer also learns our
                # screen bounds and confirms the connection.
                transport.send(
                    BaseMessage(
                        message_type=MessageType.HELLO,
                        source_id=self.device_id,
                        destination_id=remote_id,
                        payload=self._hello_payload(self.device_id),
                    ).to_bytes()
                )

                self.add_connection(remote_id, transport)
                return remote_id

            except Exception as error:  # noqa: BLE001
                transport.close()
                last_error = error
                continue

        raise ConnectionError(
            f"Could not connect to {host}: "
            f"no MouseShare listener responded."
        ) from last_error

    @staticmethod
    def _validate_device_id(device_id: str) -> None:
        if not isinstance(device_id, str):
            raise TypeError("Device ID must be a string.")

        if not device_id.strip():
            raise ValueError("Device ID cannot be empty.")

    def add_connection(
        self,
        device_id: str,
        connection: NetworkTransport,
    ) -> None:
        self._validate_device_id(device_id)

        if device_id == self.device_id:
            raise ValueError("Cannot connect to this device.")

        required_methods = ("send", "receive", "close")

        if not all(
            callable(getattr(connection, method, None))
            for method in required_methods
        ):
            raise TypeError(
                "Connection must provide send, receive and close methods."
            )

        old_connection = None

        with self._connections_lock:
            old_connection = self.connections.get(device_id)

            if old_connection is connection:
                return

            self.connections[device_id] = connection
            self._send_locks[device_id] = Lock()

            receive_thread = Thread(
                target=self._receive_loop,
                args=(device_id, connection),
                name=f"MouseShare-Receive-{device_id}",
                daemon=True,
            )

            self._receive_threads[device_id] = receive_thread

        if old_connection is not None:
            old_connection.close()
            self._cancel_transfers_for_device(device_id)

        receive_thread.start()

        # Deterministic initial cursor owner for 2-device sharing:
        # lower device ID owns cursor, the other forwards input.
        # This prevents both peers staying owner (no forwarding/injection).
        should_own = None
        with self._cursor_transfer_lock:
            has_active_transfer = bool(
                self._pending_cursor_transfers or self._incoming_cursor_transfers
            )
        with self._connections_lock:
            peer_ids = sorted(
                peer_id for peer_id in self.connections if peer_id != self.device_id
            )
        if peer_ids and not has_active_transfer:
            active_peer = peer_ids[0]
            should_own = self.device_id < active_peer

        if should_own is not None and self.is_cursor_owner != should_own:
            self._set_cursor_ownership(should_own)

        self._notify_connection_change()

    def get_connected_device_ids(self) -> tuple[str, ...]:
        with self._connections_lock:
            return tuple(self.connections)

    def get_connection(
        self,
        device_id: str,
    ) -> NetworkTransport | None:
        with self._connections_lock:
            return self.connections.get(device_id)

    def remove_connection(self, device_id: str) -> None:
        with self._connections_lock:
            connection = self.connections.pop(device_id, None)
            self._receive_threads.pop(device_id, None)
            self._send_locks.pop(device_id, None)
            self._peer_screen_bounds.pop(device_id, None)

        self._cancel_transfers_for_device(device_id)

        if connection is not None:
            connection.close()

            with self._connections_lock:
                has_connections = bool(self.connections)

            if not has_connections:
                self._set_cursor_ownership(True)

            self._notify_connection_change()

    def _receive_loop(
        self,
        device_id: str,
        connection: NetworkTransport,
    ) -> None:
        try:
            while self.get_connection(device_id) is connection:
                received_data = connection.receive()
                message = BaseMessage.from_bytes(received_data)

                if message.source_id != device_id:
                    raise ValueError(
                        "Message source does not match connected device."
                    )

                self.handle_message(message)

        except Exception:
            if self.get_connection(device_id) is connection:
                logger.exception(
                    "Connection receive loop failed for device %s.",
                    device_id,
                )
                self.remove_connection(device_id)

    def handle_message(self, message: BaseMessage) -> None:
        if not isinstance(message, BaseMessage):
            raise TypeError("Message must be a BaseMessage instance.")

        if message.destination_id != self.device_id:
            raise ValueError("Message is not addressed to this device.")

        if self.get_connection(message.source_id) is None:
            raise ValueError("Message source is not connected.")

        if message.message_type == MessageType.HELLO:
            _, screen_bounds = self._parse_hello_payload(
                message.payload,
                expected_device_id=message.source_id,
            )
            self._record_peer_screen_bounds(
                message.source_id,
                screen_bounds,
            )

        elif message.message_type == MessageType.PING:
            self._send_message(
                message.source_id,
                MessageType.PONG,
                {},
            )

        elif message.message_type == MessageType.PONG:
            return

        elif message.message_type == MessageType.CLIPBOARD_UPDATE:
            if self.clipboard_manager is not None:
                self.clipboard_manager.handle_message(message)

        elif message.message_type in {
            MessageType.FILE_START,
            MessageType.FILE_CHUNK,
            MessageType.FILE_END,
            MessageType.FILE_CANCEL,
        }:
            if self.file_transfer_manager is None:
                raise RuntimeError(
                    "File transfer manager has not been configured."
                )

            self.file_transfer_manager.handle_message(message)

        elif message.message_type in {
            MessageType.CURSOR_TRANSFER_REQUEST,
            MessageType.CURSOR_TRANSFER_ACCEPT,
            MessageType.CURSOR_TRANSFER_REJECT,
            MessageType.CURSOR_TRANSFER_COMMIT,
            MessageType.CURSOR_TRANSFER_COMMIT_ACK,
            MessageType.CURSOR_TRANSFER_FINALIZE,
            MessageType.CURSOR_TRANSFER_FINALIZE_ACK,
            MessageType.CURSOR_TRANSFER_CANCEL,
        }:
            try:
                self._handle_cursor_transfer_message(message)
            except (ValueError, TypeError):
                logger.exception(
                    "Invalid cursor transfer message from %s.",
                    message.source_id,
                )
            except Exception:
                logger.exception(
                    "Cursor transfer operation failed for %s.",
                    message.source_id,
                )

        elif message.message_type == MessageType.EVENT:
            if self.event_handler is not None:
                event = payload_to_event(message.payload)
                logger.debug("Received remote event: %s", event)
                self.event_handler(event)

        else:
            raise ValueError("Unsupported message type.")

    def _handle_cursor_transfer_message(
        self,
        message: BaseMessage,
    ) -> None:
        handlers = {
            MessageType.CURSOR_TRANSFER_REQUEST:
                self._handle_cursor_transfer_request,
            MessageType.CURSOR_TRANSFER_ACCEPT:
                self._handle_cursor_transfer_accept,
            MessageType.CURSOR_TRANSFER_REJECT:
                self._handle_cursor_transfer_reject,
            MessageType.CURSOR_TRANSFER_COMMIT:
                self._handle_cursor_transfer_commit,
            MessageType.CURSOR_TRANSFER_COMMIT_ACK:
                self._handle_cursor_transfer_commit_ack,
            MessageType.CURSOR_TRANSFER_FINALIZE:
                self._handle_cursor_transfer_finalize,
            MessageType.CURSOR_TRANSFER_FINALIZE_ACK:
                self._handle_cursor_transfer_finalize_ack,
            MessageType.CURSOR_TRANSFER_CANCEL:
                self._handle_cursor_transfer_cancel,
        }

        handler = handlers.get(message.message_type)

        if handler is None:
            raise ValueError("Unsupported cursor transfer message.")

        handler(message)

    @staticmethod
    def _validate_cursor_transfer_payload(
        payload: dict,
        expected_fields: set[str],
    ) -> None:
        if not isinstance(payload, dict):
            raise TypeError(
                "Cursor transfer payload must be a dictionary."
            )

        if set(payload) != expected_fields:
            raise ValueError("Invalid cursor transfer payload.")

        transfer_id = payload.get("transfer_id")

        if (
            not isinstance(transfer_id, str)
            or not transfer_id.strip()
        ):
            raise ValueError("Invalid transfer ID.")

        if "x" in expected_fields:
            x = payload["x"]
            y = payload["y"]

            if (
                isinstance(x, bool)
                or not isinstance(x, int)
                or isinstance(y, bool)
                or not isinstance(y, int)
            ):
                raise TypeError(
                    "Cursor coordinates must be integers."
                )

    def _send_message(
        self,
        destination_id: str,
        message_type: MessageType,
        payload: dict,
    ) -> None:
        with self._connections_lock:
            connection = self.connections.get(destination_id)
            send_lock = self._send_locks.get(destination_id)

        if connection is None or send_lock is None:
            raise ConnectionError("Device is not connected.")

        message = BaseMessage(
            message_type=message_type,
            source_id=self.device_id,
            destination_id=destination_id,
            payload=payload,
        )

        with send_lock:
            if self.get_connection(destination_id) is not connection:
                raise ConnectionError("Device connection has changed.")

            connection.send(message.to_bytes())

    @property
    def is_cursor_owner(self) -> bool:
        with self._cursor_transfer_lock:
            return self._is_cursor_owner

    def _set_cursor_ownership(self, is_owner: bool) -> None:
        if not isinstance(is_owner, bool):
            raise TypeError("is_owner must be a boolean.")

        with self._ownership_transition_lock:
            with self._cursor_transfer_lock:
                if self._is_cursor_owner == is_owner:
                    return

                # Update broadcast state before notifying the input
                # controller, so events captured immediately after the
                # ownership switch are never dropped by broadcast_event.
                self._is_cursor_owner = is_owner

            handler = self.cursor_ownership_handler

        if handler is not None:
            handler(is_owner)

    def request_cursor_transfer(
        self,
        destination_id: str,
        x: int,
        y: int,
    ) -> str:
        self._validate_device_id(destination_id)

        if destination_id == self.device_id:
            raise ValueError("Cannot transfer cursor to this device.")

        if isinstance(x, bool) or not isinstance(x, int):
            raise TypeError("x must be an integer.")

        if isinstance(y, bool) or not isinstance(y, int):
            raise TypeError("y must be an integer.")

        if not self.is_cursor_owner:
            raise RuntimeError(
                "This device does not own the cursor."
            )

        if self.get_connection(destination_id) is None:
            raise ConnectionError("Device is not connected.")

        transfer_id = str(uuid4())

        timer = Timer(
            self.CURSOR_TRANSFER_TIMEOUT,
            self._expire_outgoing_transfer,
            args=(transfer_id,),
        )
        timer.daemon = True

        with self._cursor_transfer_lock:
            if not self._is_cursor_owner:
                raise RuntimeError(
                    "Cursor ownership changed during transfer request."
                )

            if self._pending_cursor_transfers:
                raise RuntimeError(
                    "A cursor transfer is already pending."
                )

            self._pending_cursor_transfers[transfer_id] = {
                "destination_id": destination_id,
                "x": x,
                "y": y,
                "state": "requested",
                "timer": timer,
            }

            timer.start()

        try:
            self._send_message(
                destination_id,
                MessageType.CURSOR_TRANSFER_REQUEST,
                {
                    "transfer_id": transfer_id,
                    "x": x,
                    "y": y,
                },
            )
        except Exception:
            self._remove_outgoing_transfer(transfer_id)
            raise

        return transfer_id


    def _handle_cursor_transfer_request(
        self,
        message: BaseMessage,
    ) -> None:
        self._validate_cursor_transfer_payload(
            message.payload,
            {"transfer_id", "x", "y"},
        )

        transfer_id = message.payload["transfer_id"]

        with self._cursor_transfer_lock:
            existing = self._incoming_cursor_transfers.get(transfer_id)

            if existing is not None:
                if existing["source_id"] != message.source_id:
                    raise ValueError("Transfer ID source mismatch.")

                accepted = existing["state"] in {
                    "accepted",
                    "committing",
                    "committed",
                }

            elif self._incoming_cursor_transfers:
                accepted = False

            else:
                timer = Timer(
                    self.CURSOR_TRANSFER_TIMEOUT,
                    self._expire_incoming_transfer,
                    args=(transfer_id,),
                )
                timer.daemon = True

                self._incoming_cursor_transfers[transfer_id] = {
                    "source_id": message.source_id,
                    "x": message.payload["x"],
                    "y": message.payload["y"],
                    "state": "accepted",
                    "timer": timer,
                }

                timer.start()
                accepted = True

        self._send_message(
            message.source_id,
            (
                MessageType.CURSOR_TRANSFER_ACCEPT
                if accepted
                else MessageType.CURSOR_TRANSFER_REJECT
            ),
            {"transfer_id": transfer_id},
        )

    def _handle_cursor_transfer_accept(
        self,
        message: BaseMessage,
    ) -> None:
        self._validate_cursor_transfer_payload(
            message.payload,
            {"transfer_id"},
        )

        transfer_id = message.payload["transfer_id"]

        with self._cursor_transfer_lock:
            transfer = self._pending_cursor_transfers.get(transfer_id)

            if (
                transfer is None
                or transfer["destination_id"] != message.source_id
            ):
                raise ValueError(
                    "Unexpected cursor transfer acceptance."
                )

            if transfer["state"] == "committing":
                resend_commit = True
            elif transfer["state"] == "requested":
                transfer["state"] = "committing"
                resend_commit = True
            else:
                raise ValueError(
                    "Cursor transfer is not awaiting acceptance."
                )

        if resend_commit:
            self._send_message(
                message.source_id,
                MessageType.CURSOR_TRANSFER_COMMIT,
                {"transfer_id": transfer_id},
            )

    def _handle_cursor_transfer_reject(
        self,
        message: BaseMessage,
    ) -> None:
        self._validate_cursor_transfer_payload(
            message.payload,
            {"transfer_id"},
        )

        transfer_id = message.payload["transfer_id"]

        with self._cursor_transfer_lock:
            transfer = self._pending_cursor_transfers.get(transfer_id)

            if (
                transfer is None
                or transfer["destination_id"] != message.source_id
                or transfer["state"] != "requested"
            ):
                raise ValueError(
                    "Unexpected cursor transfer rejection."
                )

        self._remove_outgoing_transfer(transfer_id)

    def _handle_cursor_transfer_commit(
        self,
        message: BaseMessage,
    ) -> None:
        self._validate_cursor_transfer_payload(
            message.payload,
            {"transfer_id"},
        )

        transfer_id = message.payload["transfer_id"]

        with self._cursor_transfer_lock:
            transfer = self._incoming_cursor_transfers.get(transfer_id)

            if (
                transfer is None
                or transfer["source_id"] != message.source_id
            ):
                raise ValueError(
                    "Unexpected cursor transfer commit."
                )

            if transfer["state"] == "committed":
                resend_ack = True
            elif transfer["state"] == "accepted":
                transfer["state"] = "committing"
                transfer["timer"].cancel()
                resend_ack = False
            elif transfer["state"] == "committing":
                return
            else:
                raise ValueError("Invalid cursor transfer state.")

            x = transfer["x"]
            y = transfer["y"]

        if resend_ack:
            self._send_message(
                message.source_id,
                MessageType.CURSOR_TRANSFER_COMMIT_ACK,
                {"transfer_id": transfer_id},
            )
            return

        try:
            handler = self.cursor_transfer_handler

            if handler is None:
                raise RuntimeError(
                    "Cursor transfer handler is not configured."
                )

            handler(message.source_id, x, y)

            with self._cursor_transfer_lock:
                current = self._incoming_cursor_transfers.get(
                    transfer_id
                )

                if current is not transfer:
                    raise RuntimeError(
                        "Cursor transfer was cancelled during commit."
                    )

                transfer["state"] = "committed"

            self._send_message(
                message.source_id,
                MessageType.CURSOR_TRANSFER_COMMIT_ACK,
                {"transfer_id": transfer_id},
            )

        except Exception:
            logger.exception(
                "Failed to prepare incoming cursor transfer."
            )

            with self._cursor_transfer_lock:
                current = self._incoming_cursor_transfers.pop(
                    transfer_id,
                    None,
                )

                if current is not None:
                    current["timer"].cancel()

            try:
                self._send_message(
                    message.source_id,
                    MessageType.CURSOR_TRANSFER_CANCEL,
                    {"transfer_id": transfer_id},
                )
            except Exception:
                logger.exception(
                    "Failed to cancel cursor transfer."
                )


    def _handle_cursor_transfer_commit_ack(
        self,
        message: BaseMessage,
    ) -> None:
        self._validate_cursor_transfer_payload(
            message.payload,
            {"transfer_id"},
        )

        transfer_id = message.payload["transfer_id"]

        with self._cursor_transfer_lock:
            transfer = self._pending_cursor_transfers.get(transfer_id)

            if (
                transfer is None
                or transfer["destination_id"] != message.source_id
            ):
                raise ValueError(
                    "Unexpected cursor transfer acknowledgment."
                )

            if transfer["state"] == "finalizing":
                return

            if transfer["state"] != "committing":
                raise ValueError(
                    "Cursor transfer is not awaiting commit acknowledgment."
                )

            transfer["state"] = "finalizing"

        try:
            self._send_message(
                message.source_id,
                MessageType.CURSOR_TRANSFER_FINALIZE,
                {"transfer_id": transfer_id},
            )
        except Exception:
            logger.exception(
                "Failed to finalize cursor transfer."
            )
            raise

    def _handle_cursor_transfer_finalize(
        self,
        message: BaseMessage,
    ) -> None:
        self._validate_cursor_transfer_payload(
            message.payload,
            {"transfer_id"},
        )

        transfer_id = message.payload["transfer_id"]

        with self._cursor_transfer_lock:
            completed_source = self._completed_cursor_transfers.get(
                transfer_id
            )

            if completed_source is not None:
                if completed_source != message.source_id:
                    raise ValueError("Transfer source mismatch.")

                already_completed = True
                transfer = None
            else:
                already_completed = False
                transfer = self._incoming_cursor_transfers.get(
                    transfer_id
                )

                if (
                    transfer is None
                    or transfer["source_id"] != message.source_id
                    or transfer["state"] != "committed"
                ):
                    raise ValueError(
                        "Unexpected cursor transfer finalization."
                    )

        if already_completed:
            self._send_message(
                message.source_id,
                MessageType.CURSOR_TRANSFER_FINALIZE_ACK,
                {"transfer_id": transfer_id},
            )
            return

        self._set_cursor_ownership(True)

        with self._cursor_transfer_lock:
            current = self._incoming_cursor_transfers.get(transfer_id)

            if current is transfer:
                self._incoming_cursor_transfers.pop(
                    transfer_id,
                    None,
                )
                transfer["timer"].cancel()

            self._completed_cursor_transfers[transfer_id] = (
                message.source_id
            )

            while (
                len(self._completed_cursor_transfers)
                > self.MAX_COMPLETED_TRANSFERS
            ):
                oldest_id = next(iter(self._completed_cursor_transfers))
                self._completed_cursor_transfers.pop(oldest_id)

        self._send_message(
            message.source_id,
            MessageType.CURSOR_TRANSFER_FINALIZE_ACK,
            {"transfer_id": transfer_id},
        )


    def _handle_cursor_transfer_finalize_ack(
        self,
        message: BaseMessage,
    ) -> None:
        self._validate_cursor_transfer_payload(
            message.payload,
            {"transfer_id"},
        )

        transfer_id = message.payload["transfer_id"]

        with self._cursor_transfer_lock:
            transfer = self._pending_cursor_transfers.get(transfer_id)

            if (
                transfer is None
                or transfer["destination_id"] != message.source_id
                or transfer["state"] != "finalizing"
            ):
                raise ValueError(
                    "Unexpected cursor transfer finalization acknowledgment."
                )

        self._set_cursor_ownership(False)
        self._remove_outgoing_transfer(transfer_id)

    def _handle_cursor_transfer_cancel(
        self,
        message: BaseMessage,
    ) -> None:
        self._validate_cursor_transfer_payload(
            message.payload,
            {"transfer_id"},
        )

        transfer_id = message.payload["transfer_id"]

        with self._cursor_transfer_lock:
            incoming = self._incoming_cursor_transfers.get(
                transfer_id
            )

            if (
                incoming is not None
                and incoming["source_id"] == message.source_id
                and incoming["state"] in {"accepted", "committing"}
            ):
                incoming["timer"].cancel()
                self._incoming_cursor_transfers.pop(
                    transfer_id,
                    None,
                )

            outgoing = self._pending_cursor_transfers.get(
                transfer_id
            )

            if (
                outgoing is not None
                and outgoing["destination_id"] == message.source_id
                and outgoing["state"] in {"requested", "committing"}
            ):
                outgoing["timer"].cancel()
                self._pending_cursor_transfers.pop(
                    transfer_id,
                    None,
                )

    def _remove_outgoing_transfer(
        self,
        transfer_id: str,
    ) -> None:
        with self._cursor_transfer_lock:
            transfer = self._pending_cursor_transfers.pop(
                transfer_id,
                None,
            )

            if transfer is not None:
                transfer["timer"].cancel()

    def _expire_outgoing_transfer(
        self,
        transfer_id: str,
    ) -> None:
        with self._cursor_transfer_lock:
            transfer = self._pending_cursor_transfers.get(
                transfer_id
            )

            if transfer is None:
                return

            if transfer["state"] == "finalizing":
                logger.error(
                    "Cursor transfer %s timed out during finalization. "
                    "Ownership requires recovery.",
                    transfer_id,
                )
                return

            self._pending_cursor_transfers.pop(
                transfer_id,
                None,
            )

        try:
            self._send_message(
                transfer["destination_id"],
                MessageType.CURSOR_TRANSFER_CANCEL,
                {"transfer_id": transfer_id},
            )
        except Exception:  # noqa: BLE001
            logger.warning(
                "Could not notify destination about expired transfer %s.",
                transfer_id,
            )

    def _expire_incoming_transfer(
        self,
        transfer_id: str,
    ) -> None:
        with self._cursor_transfer_lock:
            transfer = self._incoming_cursor_transfers.get(
                transfer_id
            )

            if transfer is None:
                return

            if transfer["state"] in {"committing", "committed"}:
                logger.error(
                    "Incoming cursor transfer %s is awaiting recovery.",
                    transfer_id,
                )
                return

            self._incoming_cursor_transfers.pop(
                transfer_id,
                None,
            )

        try:
            self._send_message(
                transfer["source_id"],
                MessageType.CURSOR_TRANSFER_CANCEL,
                {"transfer_id": transfer_id},
            )
        except Exception:  # noqa: BLE001
            logger.warning(
                "Could not notify source about expired transfer %s.",
                transfer_id,
            )

    def _cancel_transfers_for_device(
        self,
        device_id: str,
    ) -> None:
        with self._cursor_transfer_lock:
            outgoing_ids = [
                transfer_id
                for transfer_id, transfer
                in self._pending_cursor_transfers.items()
                if transfer["destination_id"] == device_id
            ]

            incoming_ids = [
                transfer_id
                for transfer_id, transfer
                in self._incoming_cursor_transfers.items()
                if transfer["source_id"] == device_id
            ]

            for transfer_id in outgoing_ids:
                transfer = self._pending_cursor_transfers.pop(
                    transfer_id
                )
                transfer["timer"].cancel()

                if transfer["state"] == "finalizing":
                    logger.critical(
                        "Connection lost during cursor transfer "
                        "finalization. Cursor ownership is unresolved."
                    )

            for transfer_id in incoming_ids:
                transfer = self._incoming_cursor_transfers.pop(
                    transfer_id
                )
                transfer["timer"].cancel()

                if transfer["state"] in {"committing", "committed"}:
                    logger.critical(
                        "Connection lost during incoming cursor transfer. "
                        "Cursor ownership is unresolved."
                    )

    def send_event(
        self,
        destination_id: str,
        payload: dict,
    ) -> None:
        self._send_message(
            destination_id,
            MessageType.EVENT,
            payload,
        )

    def send_cursor_transfer(
        self,
        destination_id: str,
        x: int,
        y: int,
    ) -> str:
        return self.request_cursor_transfer(
            destination_id,
            x,
            y,
        )

    def broadcast_event(self, event: BaseEvent) -> None:
        if not isinstance(event, BaseEvent):
            raise TypeError("event must be a BaseEvent instance.")

        if self.is_cursor_owner:
            logger.debug(
                "Not broadcasting event while cursor owner: %s",
                event,
            )
            return

        payload = event_to_payload(event)

        with self._connections_lock:
            device_ids = list(self.connections)

        for device_id in device_ids:
            try:
                self.send_event(device_id, payload)
            except (OSError, ConnectionError):
                logger.exception(
                    "Failed to send event to device %s.",
                    device_id,
                )

    def set_event_handler(
        self,
        handler: Callable[[BaseEvent], None] | None,
    ) -> None:
        if handler is not None and not callable(handler):
            raise TypeError("Event handler must be callable.")

        self.event_handler = handler

    def set_connection_change_handler(
        self,
        handler: Callable[[], None] | None,
    ) -> None:
        if handler is not None and not callable(handler):
            raise TypeError("Handler must be callable.")

        self.connection_change_handler = handler

    def set_cursor_transfer_handler(
        self,
        handler: Callable[[str, int, int], None] | None,
    ) -> None:
        if handler is not None and not callable(handler):
            raise TypeError("Handler must be callable.")

        self.cursor_transfer_handler = handler

    def set_cursor_ownership_handler(
        self,
        handler: Callable[[bool], None] | None,
    ) -> None:
        if handler is not None and not callable(handler):
            raise TypeError("Handler must be callable.")

        self.cursor_ownership_handler = handler

        if handler is not None:
            handler(self.is_cursor_owner)

    def _notify_connection_change(self) -> None:
        if self.connection_change_handler is not None:
            try:
                self.connection_change_handler()
            except Exception:
                logger.exception(
                    "Connection change callback failed."
                )