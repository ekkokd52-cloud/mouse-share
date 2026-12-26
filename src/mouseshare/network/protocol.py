import json
from enum import Enum
from typing import Any


class MessageType(Enum):
    PING = "ping"
    PONG = "pong"
    HELLO = "hello"
    FILE_START = "file_start"
    FILE_CHUNK = "file_chunk"
    FILE_END = "file_end"
    FILE_CANCEL = "file_cancel"
    CLIPBOARD_UPDATE = "clipboard_update"
    DISCOVERY_REQUEST = "discovery_request"
    DISCOVERY_RESPONSE = "discovery_response"
    EVENT = "event"
    CURSOR_TRANSFER = "cursor_transfer"
    CURSOR_TRANSFER_REQUEST = "cursor_transfer_request"
    CURSOR_TRANSFER_ACCEPT = "cursor_transfer_accept"
    CURSOR_TRANSFER_REJECT = "cursor_transfer_reject"
    CURSOR_TRANSFER_COMMIT = "cursor_transfer_commit"
    CURSOR_TRANSFER_COMMIT_ACK = "cursor_transfer_commit_ack"
    CURSOR_TRANSFER_FINALIZE = "cursor_transfer_finalize"
    CURSOR_TRANSFER_CANCEL = "cursor_transfer_cancel"
    CURSOR_TRANSFER_FINALIZE_ACK = "cursor_transfer_finalize_ack"


class BaseMessage:

    def __init__(
        self,
        message_type: MessageType,
        source_id: str,
        destination_id: str,
        payload: dict[str, Any],
    ):
        if not isinstance(message_type, MessageType):
            raise TypeError("message_type must be an instance of MessageType.")

        if not isinstance(source_id, str):
            raise TypeError("source_id must be a string.")

        if not source_id.strip():
            raise ValueError("source_id cannot be empty.")

        if not isinstance(destination_id, str):
            raise TypeError("destination_id must be a string.")

        if not destination_id.strip():
            raise ValueError("destination_id cannot be empty.")

        if not isinstance(payload, dict):
            raise TypeError("payload must be a dictionary.")

        self.message_type = message_type
        self.source_id = source_id
        self.destination_id = destination_id
        self.payload = payload

    def to_dict(self) -> dict[str, Any]:
        return {
            "message_type": self.message_type.value,
            "source_id": self.source_id,
            "destination_id": self.destination_id,
            "payload": self.payload,
        }

    def to_json(self) -> str:
        return json.dumps(
            self.to_dict(),
            ensure_ascii=False,
            allow_nan=False,
        )

    def to_bytes(self) -> bytes:
        return self.to_json().encode("utf-8")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BaseMessage":
        if not isinstance(data, dict):
            raise TypeError("Data must be a dictionary.")

        required_fields = {
            "message_type",
            "source_id",
            "destination_id",
            "payload",
        }

        if set(data) != required_fields:
            raise ValueError("Invalid message fields.")

        if not isinstance(data["message_type"], str):
            raise TypeError("message_type must be a string.")

        if not isinstance(data["source_id"], str):
            raise TypeError("source_id must be a string.")

        if not isinstance(data["destination_id"], str):
            raise TypeError("destination_id must be a string.")

        if not isinstance(data["payload"], dict):
            raise TypeError("payload must be a dictionary.")

        try:
            message_type = MessageType(data["message_type"])
        except ValueError as error:
            raise ValueError("Unknown message type.") from error

        return cls(
            message_type=message_type,
            source_id=data["source_id"],
            destination_id=data["destination_id"],
            payload=data["payload"],
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "BaseMessage":
        if not isinstance(data, bytes):
            raise TypeError("The data type must be bytes.")

        try:
            json_data = data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("Invalid UTF-8 data.") from error

        try:
            message_data = json.loads(json_data)
        except json.JSONDecodeError as error:
            raise ValueError("Invalid JSON data.") from error

        return cls.from_dict(message_data)