from abc import ABC, abstractmethod

from ..events import BaseEvent


class EventPublisher(ABC):

    @abstractmethod
    def publish(self, event: BaseEvent) -> None:
        pass

class LocalEventPublisher(EventPublisher):

    def publish(self, event: BaseEvent) -> None:
        for receive in self.receiver:
            receive(event)
    
    def __init__(self):
        self.receiver = []

    def subscribe(self, receive):
        self.receiver.append(receive)

    def unsubscribe(self, receive):
        self.receiver.remove(receive)