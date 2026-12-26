import queue
from abc import ABC, abstractmethod

from mouseshare.core.events import BaseEvent


class InputCapture(ABC):

    def __init__(self, event_queue: queue.Queue):
        if not isinstance(event_queue, queue.Queue):
            raise TypeError("event_queue must be an instance of queue.Queue.")

        self.event_queue = event_queue

    @abstractmethod
    def start(self) -> None:
        pass

    @abstractmethod
    def stop(self) -> None:
        pass


class InputInjector(ABC):

    @abstractmethod
    def inject(self, event: BaseEvent) -> None:
        pass