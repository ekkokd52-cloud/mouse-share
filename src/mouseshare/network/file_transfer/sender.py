import hashlib
from pathlib import Path
from uuid import uuid4

from ..session import ConnectionManager
from .transfer import FileTransfer


class FileSender:

    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager

    def send_file(self, file_path: str | Path, device_id: str) -> FileTransfer:
        source_path = Path(file_path)

        if not source_path.exists():
            raise FileNotFoundError("The file doesn't exist.")

        if not source_path.is_file():
            raise ValueError("The path does not point to a file.")

        if not device_id:
            raise ValueError("Device ID cannot be empty.")

        connection = self.connection_manager.get_connection(device_id)

        if connection is None:
            raise ConnectionError("Device is NOT connected.")

        file_size = source_path.stat().st_size

        if file_size > FileTransfer.MAX_FILE_SIZE:
            raise ValueError("File size exceeds the maximum allowed size.")

        file_hash = hashlib.sha256()

        with source_path.open("rb") as file:
            while True:
                chunk = file.read(FileTransfer.CHUNK_SIZE)

                if not chunk:
                    break

                file_hash.update(chunk)

        if source_path.stat().st_size != file_size:
            raise RuntimeError("File changed during hashing.")

        transfer = FileTransfer(
            transfer_id=str(uuid4()),
            file_name=source_path.name,
            file_size=file_size,
            sha256=file_hash.hexdigest(),
        )

        return transfer