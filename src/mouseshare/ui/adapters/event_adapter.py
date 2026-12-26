from PySide6.QtCore import QObject, Signal

from ...core.events import BaseEvent


class EventAdapter(QObject):

    event_received = Signal(BaseEvent)

    def __init__(self, publisher):
       super().__init__()
       self.publisher = publisher
       self.publisher.subscribe(self.handle_event)

    def handle_event(self, event):
        self.event_received.emit(event)