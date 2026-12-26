import queue

import pytest

from mouseshare.core.events import BaseEvent
from mouseshare.core.interfaces.input import InputCapture, InputInjector


class TestInputCapture:

    def test_requires_queue(self):
        with pytest.raises(TypeError):
            InputCapture([])

    def test_stores_event_queue(self):
        event_queue = queue.Queue()

        class TestCapture(InputCapture):
            def start(self):
                pass

            def stop(self):
                pass

        capture = TestCapture(event_queue)

        assert capture.event_queue is event_queue


class TestInputInjector:

    def test_injector_is_abstract(self):
        with pytest.raises(TypeError):
            InputInjector()

    def test_accepts_base_event(self):
        class TestInjector(InputInjector):
            def inject(self, event: BaseEvent):
                self.received_event = event

        injector = TestInjector()
        event = BaseEvent()

        injector.inject(event)

        assert injector.received_event is event