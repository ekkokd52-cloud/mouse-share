from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from mouseshare.security.integrity import IntegrityManager


def test_valid_signature():
    manager = IntegrityManager()
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    data = b"MouseShare message"
    signature = manager.sign(data, private_key)

    assert manager.verify(
        data,
        signature,
        public_key.public_bytes_raw()
    ) is True


def test_modified_data_rejected():
    manager = IntegrityManager()
    private_key = Ed25519PrivateKey.generate()

    data = b"MouseShare message"
    signature = manager.sign(data, private_key)

    assert manager.verify(
        b"Modified message",
        signature,
        private_key.public_key().public_bytes_raw()
    ) is False


def test_invalid_signature_rejected():
    manager = IntegrityManager()
    private_key = Ed25519PrivateKey.generate()

    assert manager.verify(
        b"MouseShare message",
        b"invalid signature",
        private_key.public_key().public_bytes_raw()
    ) is False