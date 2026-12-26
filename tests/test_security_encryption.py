from mouseshare.security.encryption import DeviceKeyManager


def test_device_key_creation_and_loading():
    manager = DeviceKeyManager()
    manager.load_or_create()

    first_public_key = manager.public_key_bytes
    first_fingerprint = manager.fingerprint

    assert len(first_public_key) == 32
    assert len(first_fingerprint) == 64

    second_manager = DeviceKeyManager()
    second_manager.load_or_create()

    assert second_manager.public_key_bytes == first_public_key
    assert second_manager.fingerprint == first_fingerprint