import hashlib
import sqlite3

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from mouseshare.security.trusted_devices import TrustedDevicesStore


def create_test_key():
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes_raw()
    fingerprint = hashlib.sha256(public_key).hexdigest()

    return public_key, fingerprint


def test_database_and_table_creation(tmp_path):
    database_path = tmp_path / "test_mouseshare.db"

    store = TrustedDevicesStore(database_path)

    assert store.database_path == database_path
    assert database_path.exists()

    with sqlite3.connect(database_path) as connection:
        result = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'trusted_devices'
        """).fetchone()

    assert result is not None


def test_add_device(tmp_path):
    database_path = tmp_path / "test_mouseshare.db"
    store = TrustedDevicesStore(database_path)

    public_key, fingerprint = create_test_key()

    store.add_device(
        device_id="device-001",
        device_name="MacBook",
        public_key=public_key,
        fingerprint=fingerprint,
        paired_at="2026-12-15T12:00:00+00:00"
    )

    with sqlite3.connect(database_path) as connection:
        result = connection.execute(
            """
            SELECT device_id, device_name, public_key, fingerprint, paired_at
            FROM trusted_devices
            WHERE device_id = ?
            """,
            ("device-001",)
        ).fetchone()

    assert result == (
        "device-001",
        "MacBook",
        public_key,
        fingerprint,
        "2026-12-15T12:00:00+00:00"
    )


def test_get_existing_device(tmp_path):
    store = TrustedDevicesStore(tmp_path / "test.db")
    public_key, fingerprint = create_test_key()

    store.add_device(
        device_id="device-001",
        device_name="MacBook",
        public_key=public_key,
        fingerprint=fingerprint,
        paired_at="2026-12-15T12:00:00+00:00"
    )

    device = store.get_device("device-001")

    assert device is not None
    assert device["device_id"] == "device-001"
    assert device["device_name"] == "MacBook"
    assert device["public_key"] == public_key
    assert device["fingerprint"] == fingerprint


def test_get_nonexistent_device(tmp_path):
    store = TrustedDevicesStore(tmp_path / "test.db")

    assert store.get_device("unknown-device") is None


def test_remove_existing_device(tmp_path):
    store = TrustedDevicesStore(tmp_path / "test.db")
    public_key, fingerprint = create_test_key()

    store.add_device(
        device_id="device-001",
        device_name="MacBook",
        public_key=public_key,
        fingerprint=fingerprint,
        paired_at="2026-12-15T12:00:00+00:00"
    )

    assert store.remove_device("device-001") is True
    assert store.get_device("device-001") is None


def test_remove_nonexistent_device(tmp_path):
    store = TrustedDevicesStore(tmp_path / "test.db")

    assert store.remove_device("unknown-device") is False


def test_get_all_devices(tmp_path):
    store = TrustedDevicesStore(tmp_path / "test.db")

    public_key_1, fingerprint_1 = create_test_key()
    public_key_2, fingerprint_2 = create_test_key()

    store.add_device(
        "device-001",
        "MacBook",
        public_key_1,
        fingerprint_1,
        "2026-12-15T10:00:00+00:00"
    )

    store.add_device(
        "device-002",
        "Windows PC",
        public_key_2,
        fingerprint_2,
        "2026-12-15T11:00:00+00:00"
    )

    devices = store.get_all_devices()

    assert len(devices) == 2
    assert devices[0]["device_id"] == "device-001"
    assert devices[1]["device_id"] == "device-002"


def test_get_all_devices_when_empty(tmp_path):
    store = TrustedDevicesStore(tmp_path / "test.db")

    assert store.get_all_devices() == []


def test_add_device_rejects_empty_device_id(tmp_path):
    store = TrustedDevicesStore(tmp_path / "test.db")
    public_key, fingerprint = create_test_key()

    with pytest.raises(ValueError):
        store.add_device(
            "",
            "MacBook",
            public_key,
            fingerprint,
            "2026-12-15T12:00:00+00:00"
        )


def test_add_device_rejects_empty_device_name(tmp_path):
    store = TrustedDevicesStore(tmp_path / "test.db")
    public_key, fingerprint = create_test_key()

    with pytest.raises(ValueError):
        store.add_device(
            "device-001",
            "   ",
            public_key,
            fingerprint,
            "2026-12-15T12:00:00+00:00"
        )


def test_add_device_rejects_mismatched_fingerprint(tmp_path):
    store = TrustedDevicesStore(tmp_path / "test.db")

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes_raw()

    with pytest.raises(ValueError):
        store.add_device(
            "device-001",
            "MacBook",
            public_key,
            "a" * 64,
            "2026-12-15T12:00:00+00:00"
        )