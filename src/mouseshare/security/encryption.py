import base64
import hashlib

import keyring
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)


class DeviceKeyManager:
    SERVICE_NAME = "MouseShare"
    KEY_NAME = "device_identity_ed25519"

    def __init__(self):
        self._private_key: Ed25519PrivateKey | None = None

    def load_or_create(self) -> None:
        stored_key = keyring.get_password(
            self.SERVICE_NAME,
            self.KEY_NAME
        )

        if stored_key is None:
            private_key = Ed25519PrivateKey.generate()

            private_bytes = private_key.private_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PrivateFormat.Raw,
                encryption_algorithm=serialization.NoEncryption()
            )

            encoded_key = base64.b64encode(private_bytes).decode("ascii")

            keyring.set_password(
                self.SERVICE_NAME,
                self.KEY_NAME,
                encoded_key
            )

            self._private_key = private_key
            return

        try:
            private_bytes = base64.b64decode(
                stored_key,
                validate=True
            )

            self._private_key = Ed25519PrivateKey.from_private_bytes(
                private_bytes
            )

        except (ValueError, TypeError) as error:
            raise RuntimeError(
                "Stored device identity key is invalid."
            ) from error

    @property
    def public_key_bytes(self) -> bytes:
        if self._private_key is None:
            raise RuntimeError("Device keys have not been loaded.")

        return self._private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(
            self.public_key_bytes
        ).hexdigest()