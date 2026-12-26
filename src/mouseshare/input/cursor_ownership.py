from threading import Lock


class CursorOwnership:
    def __init__(self, device_id: str):
        if not isinstance(device_id, str) or not device_id.strip():
            raise ValueError("device_id must be a non-empty string")

        self.device_id = device_id
        self._owner_id = device_id
        self._lock = Lock()

    def is_owner(self) -> bool:
        with self._lock:
            return self._owner_id == self.device_id

    def get_owner(self) -> str:
        with self._lock:
            return self._owner_id

    def transfer_to(self, device_id: str) -> None:
        if not isinstance(device_id, str) or not device_id.strip():
            raise ValueError("device_id must be a non-empty string")

        with self._lock:
            self._owner_id = device_id

    def restore(self) -> None:
        with self._lock:
            self._owner_id = self.device_id