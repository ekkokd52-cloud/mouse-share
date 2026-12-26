import hashlib
from pathlib import Path
from shutil import copyfileobj
from typing import BinaryIO

from .transfer import FileTransfer


class FileReceiver:

    def __init__(self, destination_folder: Path):
        self.destination_folder = Path(destination_folder)

        if not self.destination_folder.exists():
            raise FileNotFoundError(
                "Destination folder does not exist."
            )

        if not self.destination_folder.is_dir():
            raise NotADirectoryError(
                "Destination path is not a directory."
            )

        self.temp_path: Path | None = None
        self.current_transfer: FileTransfer | None = None
        self.file: BinaryIO | None = None
        self.bytes_received = 0

    def start_transfer(self, transfer: FileTransfer) -> None:
        if not isinstance(transfer, FileTransfer):
            raise TypeError(
                "Transfer must be a FileTransfer instance."
            )

        if self.current_transfer is not None:
            raise RuntimeError(
                "Another file transfer is already active."
            )

        if transfer.is_completed:
            raise ValueError("Transfer is already completed.")

        temp_path = (
            self.destination_folder
            / (transfer.transfer_id + ".tmp")
        )

        try:
            self.file = temp_path.open("xb")
        except OSError:
            self.file = None
            raise

        self.current_transfer = transfer
        self.temp_path = temp_path
        self.bytes_received = 0
        transfer.temp_path = temp_path

    def close_transfer(self) -> None:
        if self.file is not None:
            self.file.close()
            self.file = None

    def _reset_transfer(self) -> None:
        self.current_transfer = None
        self.temp_path = None
        self.file = None
        self.bytes_received = 0

    def abort_transfer(self) -> None:
        temp_path = self.temp_path

        try:
            self.close_transfer()
        finally:
            try:
                if temp_path is not None:
                    temp_path.unlink(missing_ok=True)
            finally:
                self._reset_transfer()

    def write_chunk(self, chunk: bytes) -> None:
        if self.current_transfer is None:
            raise RuntimeError("No active file transfer.")

        if self.file is None:
            raise RuntimeError("No file is currently open.")

        if not isinstance(chunk, bytes):
            raise TypeError("Chunk must be bytes.")

        if not chunk:
            raise ValueError("Chunk cannot be empty.")

        transfer = self.current_transfer

        if transfer.transferred_chunks >= transfer.total_chunks:
            raise RuntimeError(
                "All chunks have already been received."
            )

        remaining_size = transfer.file_size - self.bytes_received

        expected_chunk_size = min(
            FileTransfer.CHUNK_SIZE,
            remaining_size,
        )

        if len(chunk) != expected_chunk_size:
            raise ValueError("Invalid chunk size.")

        try:
            written_size = self.file.write(chunk)

            if written_size != len(chunk):
                raise OSError(
                    "Could not write the complete chunk."
                )

            self.bytes_received += written_size
            transfer.mark_chunk_transferred()

        except Exception:
            self.abort_transfer()
            raise

    def finish_transfer(self) -> None:
        if self.current_transfer is None:
            raise RuntimeError("No active file transfer.")

        transfer = self.current_transfer

        if self.temp_path is None:
            raise RuntimeError(
                "Temporary file path is not available."
            )

        temp_path = self.temp_path
        final_path = self.destination_folder / transfer.file_name
        final_created = False

        try:
            if transfer.transferred_chunks != transfer.total_chunks:
                raise RuntimeError(
                    "File transfer is incomplete. "
                    "Not all chunks have been received."
                )

            if self.bytes_received != transfer.file_size:
                raise ValueError(
                    "Received file size does not match expected size."
                )

            self.close_transfer()

            if temp_path.stat().st_size != transfer.file_size:
                raise ValueError(
                    "Received file size does not match expected size."
                )

            file_hash = hashlib.sha256()

            with temp_path.open("rb") as temp_file:
                while True:
                    chunk = temp_file.read(FileTransfer.CHUNK_SIZE)

                    if not chunk:
                        break

                    file_hash.update(chunk)

            transfer.calculated_sha256 = file_hash.hexdigest()

            if not transfer.verify_integrity():
                raise ValueError(
                    "File integrity verification failed."
                )

            with (
                    temp_path.open("rb") as source_file,
                    final_path.open("xb") as destination_file,
                ):
                    final_created = True

                    copyfileobj(
                        source_file,
                        destination_file,
                        FileTransfer.CHUNK_SIZE,
                    )

            temp_path.unlink()

            transfer.final_path = final_path
            transfer.is_completed = True

            self._reset_transfer()

        except Exception as error:
            try:
                self.abort_transfer()
            except OSError as cleanup_error:
                error.add_note(
                    f"Temporary file cleanup failed: {cleanup_error}"
                )

            if final_created:
                try:
                    final_path.unlink(missing_ok=True)
                except OSError as cleanup_error:
                    error.add_note(
                        f"Partial destination cleanup failed: {cleanup_error}"
                    )

            raise