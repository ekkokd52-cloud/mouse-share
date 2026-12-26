import hashlib

from .encryption import DeviceKeyManager
from .trusted_devices import TrustedDevicesStore


class PairingManager:

    def __init__(self, key_manager: DeviceKeyManager, trusted_devices_store: TrustedDevicesStore):
        self.key_manager = key_manager
        self.trusted_devices_store = trusted_devices_store

    def get_fingerprint(self, public_key: bytes) -> str:
        if not isinstance(public_key, bytes) or len(public_key) != 32:
            raise ValueError("Invalid Ed25519 public key.")

        fingerprint = hashlib.sha256(public_key).hexdigest()
        return fingerprint

    def pair_device(self, device_id: str, device_name: str, public_key: bytes,
                     verified_fingerprint: str, paired_at: str) -> None:
        calculated_fingerprint = self.get_fingerprint(public_key)
        if calculated_fingerprint != verified_fingerprint:
            raise ValueError("Device fingerprint is NOT approved.")

        self.trusted_devices_store.add_device(
            device_id,
            device_name,
            public_key,
            calculated_fingerprint,
            paired_at
        )

    def is_paired(self, device_id: str) -> bool:
        device = self.trusted_devices_store.get_device(device_id)
        return device is not None

    def unpair_device(self, device_id: str) -> bool:
        removed_device = self.trusted_devices_store.remove_device(device_id)
        return removed_device