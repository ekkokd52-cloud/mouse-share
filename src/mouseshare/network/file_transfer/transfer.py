from pathlib import Path


class FileTransfer:

    CHUNK_SIZE = 256 * 1024
    MAX_FILE_SIZE = 2 * 1024 * 1024 * 1024

    def __init__(
        self,
        transfer_id: str,
        file_name: str,
        file_size: int,
        sha256: str,
    ):
        if not isinstance(transfer_id, str):
            raise TypeError("transfer_id must be a string.")

        if not transfer_id.strip():
            raise ValueError("transfer_id cannot be empty.")

        if "/" in transfer_id or "\\" in transfer_id or "\0" in transfer_id:
            raise ValueError("Invalid transfer_id.")

        if not isinstance(file_name, str):
            raise TypeError("file_name must be a string.")

        if not file_name.strip():
            raise ValueError("file_name cannot be empty.")

        if "/" in file_name or "\\" in file_name or "\0" in file_name:
            raise ValueError("File name must be a name, not a path.")

        if Path(file_name).name != file_name:
            raise ValueError("Invalid file name.")

        if not isinstance(file_size, int) or isinstance(file_size, bool):
            raise TypeError("file_size must be an integer.")

        if not 0 <= file_size <= self.MAX_FILE_SIZE:
            raise ValueError("Invalid file size.")

        if not isinstance(sha256, str):
            raise TypeError("sha256 must be a string.")

        if (
            len(sha256) != 64
            or any(char not in "0123456789abcdefABCDEF" for char in sha256)
        ):
            raise ValueError("Invalid SHA-256 hash.")

        self.transfer_id = transfer_id
        self.file_name = file_name
        self.file_size = file_size
        self.sha256 = sha256.lower()

        self.total_chunks = (
            file_size + self.CHUNK_SIZE - 1
        ) // self.CHUNK_SIZE

        self.transferred_chunks = 0
        self.is_completed = False

        self.temp_path: Path | None = None
        self.final_path: Path | None = None
        self.calculated_sha256: str | None = None

    def mark_chunk_transferred(self) -> None:
        if self.is_completed:
            raise RuntimeError("Transfer is already completed.")

        if self.transferred_chunks >= self.total_chunks:
            raise RuntimeError("All chunks have already been transferred.")

        self.transferred_chunks += 1

    def get_progress(self) -> float:
        if self.total_chunks == 0:
            return 100.0 if self.is_completed else 0.0

        return (
            self.transferred_chunks / self.total_chunks
        ) * 100

    def verify_integrity(self) -> bool:
        if self.calculated_sha256 is None:
            raise RuntimeError("The file hash has not been calculated yet.")

        return self.sha256 == self.calculated_sha256.lower()