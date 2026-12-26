from __future__ import annotations

import base64
import binascii
import hashlib
from pathlib import Path
from typing import TYPE_CHECKING

from ..protocol import BaseMessage, MessageType
from .receiver import FileReceiver
from .sender import FileSender
from .transfer import FileTransfer

if TYPE_CHECKING:
    from ..session import ConnectionManager


class FileTransferManager:

    def __init__(
        self,
        connection_manager: ConnectionManager,
        receiver: FileReceiver,
    ):
        if not isinstance(receiver, FileReceiver):
            raise TypeError(
                "receiver must be a FileReceiver instance."
            )

        self.connection_manager = connection_manager
        self.sender = FileSender(connection_manager)
        self.receiver = receiver

        self.connection_manager.set_file_transfer_manager(self)

        self.incoming_source_id: str | None = None
        self.expected_chunk_index = 0

    def send_file(
        self,
        file_path: str | Path,
        device_id: str,
    ) -> FileTransfer:
        source_path = Path(file_path)

        transfer = self.sender.send_file(
            file_path=source_path,
            device_id=device_id,
        )

        connection = self.connection_manager.get_connection(device_id)

        if connection is None:
            raise ConnectionError("Device is NOT connected.")

        start_message = BaseMessage(
            message_type=MessageType.FILE_START,
            source_id=self.connection_manager.device_id,
            destination_id=device_id,
            payload={
                "transfer_id": transfer.transfer_id,
                "file_name": transfer.file_name,
                "file_size": transfer.file_size,
                "sha256": transfer.sha256,
            },
        )

        connection.send(start_message.to_bytes())

        file_hash = hashlib.sha256()
        bytes_sent = 0

        try:
            with source_path.open("rb") as file:
                while True:
                    chunk = file.read(FileTransfer.CHUNK_SIZE)

                    if not chunk:
                        break

                    file_hash.update(chunk)
                    bytes_sent += len(chunk)

                    chunk_index = transfer.transferred_chunks

                    chunk_message = BaseMessage(
                        message_type=MessageType.FILE_CHUNK,
                        source_id=self.connection_manager.device_id,
                        destination_id=device_id,
                        payload={
                            "transfer_id": transfer.transfer_id,
                            "chunk_index": chunk_index,
                            "data": base64.b64encode(chunk).decode("ascii"),
                        },
                    )

                    connection.send(chunk_message.to_bytes())
                    transfer.mark_chunk_transferred()

            if bytes_sent != transfer.file_size:
                raise RuntimeError(
                    "File size changed during transfer."
                )

            if file_hash.hexdigest() != transfer.sha256:
                raise RuntimeError(
                    "File content changed during transfer."
                )

            end_message = BaseMessage(
                message_type=MessageType.FILE_END,
                source_id=self.connection_manager.device_id,
                destination_id=device_id,
                payload={
                    "transfer_id": transfer.transfer_id,
                },
            )

            connection.send(end_message.to_bytes())

        except (OSError, ConnectionError):
            self.connection_manager.remove_connection(device_id)
            raise

        return transfer

    def handle_message(self, message: BaseMessage) -> Path | None:
        if not isinstance(message, BaseMessage):
            raise TypeError("Message must be a BaseMessage instance.")

        if message.destination_id != self.connection_manager.device_id:
            raise ValueError("Message is not addressed to this device.")

        if message.message_type == MessageType.FILE_START:
            self._handle_file_start(message)

        elif message.message_type == MessageType.FILE_CHUNK:
            self._handle_file_chunk(message)

        elif message.message_type == MessageType.FILE_END:
            return self._handle_file_end(message)

        elif message.message_type == MessageType.FILE_CANCEL:
            self._handle_file_cancel(message)

        else:
            raise ValueError("Unsupported file transfer message.")

        return None

    def _handle_file_start(self, message: BaseMessage) -> None:
        if self.receiver.current_transfer is not None:
            raise RuntimeError("Another file transfer is already active.")

        payload = message.payload

        required_fields = {
            "transfer_id",
            "file_name",
            "file_size",
            "sha256",
        }

        if set(payload) != required_fields:
            raise ValueError("Invalid FILE_START payload.")

        transfer = FileTransfer(
            transfer_id=payload["transfer_id"],
            file_name=payload["file_name"],
            file_size=payload["file_size"],
            sha256=payload["sha256"],
        )

        self.receiver.start_transfer(transfer)

        self.incoming_source_id = message.source_id
        self.expected_chunk_index = 0

    def _handle_file_chunk(self, message: BaseMessage) -> None:
        transfer = self.receiver.current_transfer

        if transfer is None:
            raise RuntimeError("No active file transfer.")

        if message.source_id != self.incoming_source_id:
            raise ValueError("Unexpected file transfer sender.")

        payload = message.payload

        required_fields = {
            "transfer_id",
            "chunk_index",
            "data",
        }

        if set(payload) != required_fields:
            raise ValueError("Invalid FILE_CHUNK payload.")

        if payload["transfer_id"] != transfer.transfer_id:
            raise ValueError("Transfer ID does not match.")

        chunk_index = payload["chunk_index"]

        if (
            not isinstance(chunk_index, int)
            or isinstance(chunk_index, bool)
        ):
            raise TypeError("Chunk index must be an integer.")

        if chunk_index != self.expected_chunk_index:
            raise ValueError("Unexpected chunk order.")

        encoded_data = payload["data"]

        if not isinstance(encoded_data, str):
            raise TypeError("Chunk data must be a string.")

        max_encoded_size = (
            (FileTransfer.CHUNK_SIZE + 2) // 3
        ) * 4

        if not encoded_data or len(encoded_data) > max_encoded_size:
            raise ValueError("Invalid encoded chunk size.")

        try:
            chunk = base64.b64decode(
                encoded_data,
                validate=True,
            )
        except (ValueError, binascii.Error) as error:
            raise ValueError("Invalid encoded chunk data.") from error

        self.receiver.write_chunk(chunk)
        self.expected_chunk_index += 1

    def _handle_file_end(self, message: BaseMessage) -> Path:
        transfer = self.receiver.current_transfer

        if transfer is None:
            raise RuntimeError("No active file transfer.")

        if message.source_id != self.incoming_source_id:
            raise ValueError("Unexpected file transfer sender.")

        if set(message.payload) != {"transfer_id"}:
            raise ValueError("Invalid FILE_END payload.")

        if message.payload["transfer_id"] != transfer.transfer_id:
            raise ValueError("Transfer ID does not match.")

        self.receiver.finish_transfer()

        final_path = transfer.final_path

        if final_path is None:
            raise RuntimeError("Completed file path is not available.")

        self.incoming_source_id = None
        self.expected_chunk_index = 0

        return final_path

    def _handle_file_cancel(self, message: BaseMessage) -> None:
        transfer = self.receiver.current_transfer

        if transfer is None:
            raise RuntimeError("No active file transfer.")

        if message.source_id != self.incoming_source_id:
            raise ValueError("Unexpected file transfer sender.")

        if set(message.payload) != {"transfer_id"}:
            raise ValueError("Invalid FILE_CANCEL payload.")

        if message.payload["transfer_id"] != transfer.transfer_id:
            raise ValueError("Transfer ID does not match.")

        self.receiver.abort_transfer()

        self.incoming_source_id = None
        self.expected_chunk_index = 0