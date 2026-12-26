from abc import ABC, abstractmethod


class SecurityProvider(ABC):

    @abstractmethod
    def authenticate(self, device_id: str, credentials: bytes) -> bool:
        pass

    @abstractmethod
    def encrypt(self, data: bytes) -> bytes:
        pass

    @abstractmethod
    def decrypt(self, data: bytes) -> bytes:
        pass

    @abstractmethod
    def verify_integrity(self, signature: bytes, data: bytes) -> bool:
        pass