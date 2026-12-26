from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from mouseshare.security.authentication import AuthenticationManager
from mouseshare.security.integrity import IntegrityManager


def test_authentication_with_valid_signature():
    integrity = IntegrityManager()
    authentication = AuthenticationManager(integrity)

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    data = b"MouseShare authentication"
    signature = integrity.sign(data, private_key)

    assert authentication.authenticate(
        data,
        signature,
        public_key.public_bytes_raw()
    ) is True


def test_authentication_with_invalid_signature():
    integrity = IntegrityManager()
    authentication = AuthenticationManager(integrity)

    private_key = Ed25519PrivateKey.generate()

    assert authentication.authenticate(
        b"MouseShare authentication",
        b"invalid signature",
        private_key.public_key().public_bytes_raw()
    ) is False