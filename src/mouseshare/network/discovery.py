import logging
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from threading import current_thread

from .protocol import BaseMessage, MessageType

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DiscoveredDevice:
    device_id: str
    device_name: str
    host: str
    port: int
    protocol_version: int
    last_seen: float
    screen_width: int
    screen_height: int


class Discovery:

    DISCOVERY_PORT = 24801
    BROADCAST_ADDRESS = "255.255.255.255"

    PROTOCOL_VERSION = 1

    BROADCAST_INTERVAL = 5.0
    SOCKET_TIMEOUT = 0.5
    DEVICE_TIMEOUT = 10.0

    MAX_MESSAGE_SIZE = 65535
    MAX_DEVICE_NAME_LENGTH = 128
    MAX_DEVICE_ID_LENGTH = 128

    def __init__(
        self,
        device_identity,
        device_name: str,
        tcp_port: int,
        screen_width: int,
        screen_height: int,
        on_device_discovered: (
            Callable[[DiscoveredDevice], None] | None
        ) = None,
        on_device_lost: (
            Callable[[DiscoveredDevice], None] | None
        ) = None,
    ):
        if not isinstance(device_name, str) or not device_name.strip():
            raise ValueError("Device name cannot be empty.")

        if len(device_name) > self.MAX_DEVICE_NAME_LENGTH:
            raise ValueError("Device name is too long.")

        if (
            not isinstance(tcp_port, int)
            or isinstance(tcp_port, bool)
            or not 1 <= tcp_port <= 65535
        ):
            raise ValueError("Invalid TCP port.")

        self.device_id = device_identity.get_device_id()
        self.device_name = device_name.strip()
        self.tcp_port = tcp_port

        self.screen_width = screen_width
        self.screen_height = screen_height

        if (
            not isinstance(self.device_id, str)
            or not self.device_id
            or len(self.device_id) > self.MAX_DEVICE_ID_LENGTH
        ):
            raise ValueError("Invalid device ID.")

        self.on_device_discovered = on_device_discovered
        self.on_device_lost = on_device_lost

        self._discovered_devices: dict[str, DiscoveredDevice] = {}
        self._devices_lock = threading.Lock()

        self._socket: socket.socket | None = None
        self._thread: threading.Thread | None = None

        self._stop_event = threading.Event()

    @property
    def discovered_devices(self) -> dict[str, DiscoveredDevice]:
        with self._devices_lock:
            return dict(self._discovered_devices)

    def get_devices(self) -> list[DiscoveredDevice]:
        with self._devices_lock:
            return list(self._discovered_devices.values())

    def start(self) -> None:
        if self._thread is not None:
            if self._thread.is_alive():
                return

            self.stop()

        discovery_socket = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM,
        )

        try:
            discovery_socket.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_REUSEADDR,
                1,
            )

            discovery_socket.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_BROADCAST,
                1,
            )

            discovery_socket.bind(
                ("0.0.0.0", self.DISCOVERY_PORT)
            )

            discovery_socket.settimeout(self.SOCKET_TIMEOUT)

        except OSError:
            discovery_socket.close()
            raise

        self._socket = discovery_socket
        self._stop_event.clear()

        self._thread = threading.Thread(
            target=self._listen,
            name="MouseShare-Discovery",
            daemon=True,
        )

        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

        discovery_socket = self._socket
        self._socket = None

        if discovery_socket is not None:
            discovery_socket.close()

        thread = self._thread

        if (
            thread is not None
            and thread.is_alive()
            and thread is not current_thread()
        ):
            thread.join(timeout=2)

        self._thread = None

    def _listen(self) -> None:
        next_broadcast = 0.0

        try:
            while not self._stop_event.is_set():

                current_time = time.monotonic()

                if current_time >= next_broadcast:
                    self._send_discovery_request()

                    next_broadcast = (
                        current_time + self.BROADCAST_INTERVAL
                    )

                self._remove_expired_devices(current_time)

                discovery_socket = self._socket

                if discovery_socket is None:
                    break

                try:
                    data, address = discovery_socket.recvfrom(
                        self.MAX_MESSAGE_SIZE
                    )

                except TimeoutError:
                    continue

                except OSError:
                    if not self._stop_event.is_set():
                        logger.exception(
                            "Discovery socket receive failed."
                        )
                    break

                try:
                    message = BaseMessage.from_bytes(data)

                except (ValueError, TypeError, UnicodeDecodeError):
                    logger.debug("Ignoring invalid discovery message.")
                    continue

                try:
                    self._handle_message(message, address)

                except (ValueError, TypeError):
                    logger.debug("Ignoring malformed discovery message.")
                    continue

        finally:
            if self._stop_event.is_set():
                discovery_socket = self._socket

                if discovery_socket is not None:
                    discovery_socket.close()
                    self._socket = None

    def _local_ipv4_addresses(self) -> list[str]:
        """Enumerate local IPv4 addresses so broadcasts leave every NIC.

        On Windows with VPN/virtual adapters, sending only from an unbound
        socket to 255.255.255.255 uses the default route and can miss the LAN
        interface where the other computer is attached.
        """
        addresses: set[str] = set()

        try:
            infos = socket.getaddrinfo(
                socket.gethostname(),
                None,
                socket.AF_INET,
            )
        except OSError:
            infos = []

        for info in infos:
            address = info[4][0]
            if address and not address.startswith("127."):
                addresses.add(address)

        try:
            _, _, host_ips = socket.gethostbyname_ex(socket.gethostname())
        except OSError:
            host_ips = []

        for address in host_ips:
            if address and not address.startswith("127."):
                addresses.add(address)

        if hasattr(socket, "if_nameindex"):
            try:
                import fcntl
                import struct
            except ImportError:
                fcntl = None
                struct = None

            if fcntl is not None and struct is not None:
                try:
                    for _, interface_name in socket.if_nameindex():
                        try:
                            with socket.socket(
                                socket.AF_INET,
                                socket.SOCK_DGRAM,
                            ) as probe:
                                ip_bytes = fcntl.ioctl(
                                    probe.fileno(),
                                    0x8915,  # SIOCGIFADDR
                                    struct.pack(
                                        "16s",
                                        interface_name.encode("utf-8")[:15],
                                    ),
                                )
                                address = socket.inet_ntoa(ip_bytes[20:24])

                            if address and not address.startswith("127."):
                                addresses.add(address)
                        except (OSError, ValueError):
                            continue
                except OSError:
                    pass

        return sorted(addresses)

    def _broadcast_to_interfaces(self, data: bytes) -> None:
        if not isinstance(self._socket, socket.socket):
            return

        destination = (
            self.BROADCAST_ADDRESS,
            self.DISCOVERY_PORT,
        )

        for local_ip in self._local_ipv4_addresses():
            interface_socket = socket.socket(
                socket.AF_INET,
                socket.SOCK_DGRAM,
            )

            try:
                interface_socket.setsockopt(
                    socket.SOL_SOCKET,
                    socket.SO_BROADCAST,
                    1,
                )
                interface_socket.bind((local_ip, 0))
                interface_socket.sendto(data, destination)
            except OSError:
                logger.debug(
                    "Could not broadcast from interface %s.",
                    local_ip,
                )
            finally:
                interface_socket.close()

    def _send_discovery_request(self) -> None:
        message = BaseMessage(
            message_type=MessageType.DISCOVERY_REQUEST,
            source_id=self.device_id,
            destination_id="*",
            payload={
                "device_name": self.device_name,
                "tcp_port": self.tcp_port,
                "protocol_version": self.PROTOCOL_VERSION,
                "screen_width": self.screen_width,
                "screen_height": self.screen_height,
            },
        )

        data = message.to_bytes()

        self._send_message(
            message,
            (
                self.BROADCAST_ADDRESS,
                self.DISCOVERY_PORT,
            ),
        )

        self._broadcast_to_interfaces(data)

    @staticmethod
    def _shared_prefix_length(first: str, second: str) -> int:
        first_parts = first.split(".")
        second_parts = second.split(".")

        if len(first_parts) != 4 or len(second_parts) != 4:
            return 0

        shared = 0

        for left, right in zip(first_parts, second_parts):
            if not (left.isdigit() and right.isdigit()):
                break

            if left != right:
                break

            shared += 1

        return shared

    def _interface_ip_for_host(self, host: str) -> str | None:
        """Choose the local NIC that can reach the requesting peer."""
        candidates = self._local_ipv4_addresses()

        if not candidates:
            return None

        return max(
            candidates,
            key=lambda ip: (
                self._shared_prefix_length(ip, host),
                ip != host,
            ),
        )

    @staticmethod
    def _open_response_socket(local_ip: str) -> socket.socket:
        response_socket = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM,
        )

        try:
            response_socket.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_BROADCAST,
                1,
            )
            response_socket.bind((local_ip, 0))
        except OSError:
            response_socket.close()
            raise

        return response_socket

    def _send_discovery_response(
        self,
        destination_id: str,
        destination_address: tuple[str, int],
    ) -> None:

        message = BaseMessage(
            message_type=MessageType.DISCOVERY_RESPONSE,
            source_id=self.device_id,
            destination_id=destination_id,
            payload={
                "device_name": self.device_name,
                "tcp_port": self.tcp_port,
                "protocol_version": self.PROTOCOL_VERSION,
                "screen_width": self.screen_width,
                "screen_height": self.screen_height,
            },
        )

        data = message.to_bytes()

        if isinstance(self._socket, socket.socket):
            # Reply from every local interface (best subnet match first) so
            # the peer receives the response on multi-NIC Windows hosts.
            local_ips = self._local_ipv4_addresses()
            preferred_ip = self._interface_ip_for_host(
                destination_address[0]
            )

            if preferred_ip in local_ips:
                local_ips.remove(preferred_ip)
                local_ips.insert(0, preferred_ip)

            for local_ip in local_ips:
                try:
                    response_socket = self._open_response_socket(local_ip)
                except OSError:
                    logger.debug(
                        "Could not respond from interface %s.",
                        local_ip,
                    )
                    continue

                try:
                    response_socket.sendto(data, destination_address)
                    return
                except OSError:
                    logger.debug(
                        "Could not respond from interface %s.",
                        local_ip,
                    )
                finally:
                    response_socket.close()

        self._send_message(message, destination_address)

    def _send_message(
        self,
        message: BaseMessage,
        destination: tuple[str, int],
    ) -> None:

        discovery_socket = self._socket

        if discovery_socket is None:
            return

        try:
            discovery_socket.sendto(
                message.to_bytes(),
                destination,
            )

        except OSError:
            if not self._stop_event.is_set():
                logger.exception("Failed to send discovery message.")

    def _handle_message(
        self,
        message: BaseMessage,
        sender_address: tuple[str, int],
    ) -> None:

        if message.source_id == self.device_id:
            return

        if (
            not isinstance(message.source_id, str)
            or not message.source_id
            or len(message.source_id) > self.MAX_DEVICE_ID_LENGTH
        ):
            return

        if message.message_type == MessageType.DISCOVERY_REQUEST:

            if message.destination_id != "*":
                return

            if not self._is_valid_payload(message.payload):
                return

            self._send_discovery_response(
                message.source_id,
                sender_address,
            )

        elif message.message_type == MessageType.DISCOVERY_RESPONSE:

            if message.destination_id != self.device_id:
                return

            if not self._is_valid_payload(message.payload):
                return

            self._register_device(
                message,
                sender_address[0],
            )

    
    def _is_valid_payload(self, payload: dict) -> bool:

        device_name = payload.get("device_name")
        tcp_port = payload.get("tcp_port")
        protocol_version = payload.get("protocol_version")
        screen_width = payload.get("screen_width")
        screen_height = payload.get("screen_height")

        if not isinstance(device_name, str):
            return False

        if not device_name.strip():
            return False

        if len(device_name) > self.MAX_DEVICE_NAME_LENGTH:
            return False

        if (
            not isinstance(tcp_port, int)
            or isinstance(tcp_port, bool)
            or not 1 <= tcp_port <= 65535
        ):
            return False

        if (
            not isinstance(protocol_version, int)
            or isinstance(protocol_version, bool)
            or protocol_version < 1
        ):
            return False

        if screen_width is not None and (
            not isinstance(screen_width, int)
            or isinstance(screen_width, bool)
            or not 0 < screen_width <= 32768
        ):
            return False

        return not (
            screen_height is not None
            and (
                not isinstance(screen_height, int)
                or isinstance(screen_height, bool)
                or not 0 < screen_height <= 32768
            )
        )

    def _register_device(
        self,
        message: BaseMessage,
        sender_host: str,
    ) -> None:

        payload = message.payload

        device = DiscoveredDevice(
            device_id=message.source_id,
            device_name=payload["device_name"].strip(),
            host=sender_host,
            port=payload["tcp_port"],
            protocol_version=payload["protocol_version"],
            last_seen=time.monotonic(),
            screen_width=payload.get("screen_width", 0),
            screen_height=payload.get("screen_height", 0),
        )

        with self._devices_lock:
            previous_device = self._discovered_devices.get(
                device.device_id
            )

            self._discovered_devices[device.device_id] = device

        if (
            (
                previous_device is None
                or previous_device.host != device.host
                or previous_device.port != device.port
                or previous_device.device_name != device.device_name
                or previous_device.protocol_version != device.protocol_version
                or previous_device.screen_width != device.screen_width
                or previous_device.screen_height != device.screen_height
            )
            and self.on_device_discovered is not None
        ):
            try:
                self.on_device_discovered(device)
            except Exception:
                logger.exception(
                    "Device discovery callback failed."
                )

    def _remove_expired_devices(self, current_time: float) -> None:

        expired_devices = []

        with self._devices_lock:
            for device_id, device in list(
                self._discovered_devices.items()
            ):
                if (
                    current_time - device.last_seen
                    > self.DEVICE_TIMEOUT
                ):
                    expired_devices.append(device)
                    del self._discovered_devices[device_id]

        if self.on_device_lost is not None:
            for device in expired_devices:
                try:
                    self.on_device_lost(device)
                except Exception:
                    logger.exception(
                        "Device lost callback failed."
                    )