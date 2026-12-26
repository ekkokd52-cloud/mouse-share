import hashlib

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mouseshare.security.encryption import DeviceKeyManager
from mouseshare.security.pairing import PairingManager
from mouseshare.security.trusted_devices import TrustedDevicesStore


@pytest.fixture
def pairing_manager(tmp_path):
    database_path = tmp_path / "test.db"
    trusted_devices_store = TrustedDevicesStore(database_path)
    key_manager = DeviceKeyManager()

    return PairingManager(key_manager, trusted_devices_store)


@pytest.fixture
def test_device():
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    fingerprint = hashlib.sha256(public_key).hexdigest()

    return public_key, fingerprint


def test_get_fingerprint(pairing_manager, test_device):
    public_key, expected_fingerprint = test_device

    result = pairing_manager.get_fingerprint(public_key)

    assert result == expected_fingerprint
    assert len(result) == 64


def test_get_fingerprint_rejects_invalid_key(pairing_manager):
    with pytest.raises(ValueError):
        pairing_manager.get_fingerprint(b"invalid")


def test_pair_device_success(pairing_manager, test_device):
    public_key, fingerprint = test_device

    pairing_manager.pair_device(
        "device-001",
        "Test Device",
        public_key,
        fingerprint,
        "2026-12-16T10:00:00",
    )

    device = pairing_manager.trusted_devices_store.get_device("device-001")

    assert device is not None
    assert device["device_name"] == "Test Device"
    assert device["public_key"] == public_key
    assert device["fingerprint"] == fingerprint


def test_pair_device_rejects_wrong_fingerprint(pairing_manager, test_device):
    public_key, _ = test_device

    with pytest.raises(ValueError):
        pairing_manager.pair_device(
            "device-001",
            "Test Device",
            public_key,
            "wrong-fingerprint",
            "2026-12-16T10:00:00",
        )

    assert pairing_manager.is_paired("device-001") is False


def test_is_paired(pairing_manager, test_device):
    public_key, fingerprint = test_device

    pairing_manager.pair_device(
        "device-001",
        "Test Device",
        public_key,
        fingerprint,
        "2026-12-16T10:00:00",
    )

    assert pairing_manager.is_paired("device-001") is True
    assert pairing_manager.is_paired("unknown-device") is False


def test_unpair_device(pairing_manager, test_device):
    public_key, fingerprint = test_device

    pairing_manager.pair_device(
        "device-001",
        "Test Device",
        public_key,
        fingerprint,
        "2026-12-16T10:00:00",
    )

    assert pairing_manager.unpair_device("device-001") is True
    assert pairing_manager.is_paired("device-001") is False
    assert pairing_manager.unpair_device("device-001") is False