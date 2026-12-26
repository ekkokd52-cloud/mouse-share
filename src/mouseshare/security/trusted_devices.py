import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PublicKey,
)


class TrustedDevicesStore:

    def __init__(self, database_path: Path | None = None):
        if database_path is None:
            database_path = (
                Path.home()
                / ".mouseshare"
                / "mouseshare.db"
            )

        self.database_path = Path(database_path)

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self._create_table()

    def _create_table(self) -> None:
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS trusted_devices (
                    device_id TEXT PRIMARY KEY,
                    device_name TEXT NOT NULL,
                    public_key BLOB NOT NULL,
                    fingerprint TEXT NOT NULL,
                    paired_at TEXT NOT NULL
                )
            """)

    @staticmethod
    def _validate_public_key(
        public_key: bytes,
        fingerprint: str
    ) -> None:
        if not isinstance(public_key, bytes) or len(public_key) != 32:
            raise ValueError("Invalid Ed25519 public key.")

        if not isinstance(fingerprint, str):
            raise TypeError("Invalid fingerprint.")

        try:
            Ed25519PublicKey.from_public_bytes(public_key)
        except ValueError as error:
            raise ValueError("Invalid Ed25519 public key.") from error

        expected_fingerprint = hashlib.sha256(public_key).hexdigest()

        if fingerprint != expected_fingerprint:
            raise ValueError("Fingerprint does not match public key.")

    def add_device(
        self,
        device_id: str,
        device_name: str,
        public_key: bytes,
        fingerprint: str,
        paired_at: str
    ) -> None:

        if not isinstance(device_id, str) or not device_id.strip():
            raise ValueError("Invalid device ID.")

        if not isinstance(device_name, str) or not device_name.strip():
            raise ValueError("Invalid device name.")

        if not isinstance(paired_at, str) or not paired_at.strip():
            raise ValueError("Invalid pairing timestamp.")

        self._validate_public_key(public_key, fingerprint)

        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.execute(
                """
                INSERT INTO trusted_devices (
                    device_id,
                    device_name,
                    public_key,
                    fingerprint,
                    paired_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    device_id,
                    device_name,
                    public_key,
                    fingerprint,
                    paired_at
                )
            )

    def get_device(self, device_id: str) -> dict | None:
        with closing(sqlite3.connect(self.database_path)) as connection:
            connection.row_factory = sqlite3.Row

            result = connection.execute(
                """
                SELECT *
                FROM trusted_devices
                WHERE device_id = ?
                """,
                (device_id,)
            ).fetchone()

        if result is None:
            return None

        return dict(result)

    def remove_device(self, device_id: str) -> bool:
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            cursor = connection.execute(
                    """
                    DELETE FROM trusted_devices
                    WHERE device_id = ?
                    """,
                    (device_id,)
                )

            return cursor.rowcount > 0

    def get_all_devices(self) -> list[dict]:
        with closing(sqlite3.connect(self.database_path)) as connection:
            connection.row_factory = sqlite3.Row

            results = connection.execute(
                """
                SELECT *
                FROM trusted_devices
                ORDER BY paired_at
                """
            ).fetchall()

        return [dict(device) for device in results]