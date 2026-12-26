from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


class IntegrityManager:

    def sign(
        self,
        data: bytes,
        private_key: Ed25519PrivateKey
    ) -> bytes:
        return private_key.sign(data)

    def verify(
        self,
        data: bytes,
        signature: bytes,
        public_key: bytes
    ) -> bool:
        try:
            key = Ed25519PublicKey.from_public_bytes(public_key)
            key.verify(signature, data)
            return True

        except (InvalidSignature, ValueError):
            return False