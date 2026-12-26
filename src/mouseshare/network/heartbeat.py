from typing import Any

from .protocol import BaseMessage, MessageType


class Heartbeat:

    def __init__(
        self,
        transport: Any,
        source_id: str,
        destination_id: str,
    ):
        if not callable(getattr(transport, "send", None)):
            raise TypeError("Transport must provide a send method.")

        if not callable(getattr(transport, "receive", None)):
            raise TypeError("Transport must provide a receive method.")

        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("Source ID must be a non-empty string.")

        if not isinstance(destination_id, str) or not destination_id.strip():
            raise ValueError("Destination ID must be a non-empty string.")

        self.transport = transport
        self.source_id = source_id
        self.destination_id = destination_id

    def send_ping(self) -> None:
        if getattr(self.transport, "closed", False) is True:
            raise ConnectionError("Transport is closed.")

        ping_message = BaseMessage(
            message_type=MessageType.PING,
            source_id=self.source_id,
            destination_id=self.destination_id,
            payload={},
        )

        self.transport.send(ping_message.to_bytes())

    def receive_pong(self) -> bool:
        if getattr(self.transport, "closed", False) is True:
            return False

        try:
            received_data = self.transport.receive()
            received_message = BaseMessage.from_bytes(received_data)

        except (OSError, ConnectionError, TimeoutError, ValueError):
            return False

        return (
            received_message.message_type == MessageType.PONG
            and received_message.source_id == self.destination_id
            and received_message.destination_id == self.source_id
        )

    def check_connection(self) -> bool:
        if getattr(self.transport, "closed", False) is True:
            return False

        try:
            self.send_ping()
        except (OSError, ConnectionError, TimeoutError):
            return False

        return self.receive_pong()