from abc import ABC, abstractmethod


class NetworkTransport(ABC):

    @abstractmethod
    def connect(self, host: str, port: int) -> None:
        raise NotImplementedError

    @abstractmethod
    def send(self, data: bytes) -> None:
        raise NotImplementedError

    @abstractmethod
    def receive(self) -> bytes:
        raise NotImplementedError

    @abstractmethod
    def close(self) -> None:
        raise NotImplementedError