
from .integrity import IntegrityManager


class AuthenticationManager:

    def __init__(self, integrity_manager: IntegrityManager):
        self.integrity_manager = integrity_manager

    def authenticate(
        self,
        data: bytes,
        signature: bytes,
        public_key: bytes
    ) -> bool:
        return self.integrity_manager.verify(
            data,
            signature,
            public_key
        )