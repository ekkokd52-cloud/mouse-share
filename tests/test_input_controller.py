import queue
import threading

import pytest

from mouseshare.core.events import BaseEvent
from mouseshare.input.computer import Computer
from mouseshare.input.controller import InputController


class FakeCapture:

    def __init__(self):
        self.started = threading.Event()
        self.stop_requested = threading.Event()
        self.raise_error = False

    def start(self):
        self.started.set()

        if self.raise_error:
            raise RuntimeError("Capture failed.")

        self.stop_requested.wait(timeout=2)

    def stop(self):
        self.stop_requested.set()


class FakeInjector:

    def __init__(self):
        self.received_events = []

    def inject(self, event):
        self.received_events.append(event)


class FakeComputer(Computer):
    def __init__(self, event_queue):
        super().__init__()
        self.event_queue = event_queue

    def _initialize_platform(self):
        self.input_capture = FakeCapture()
        self.input_injector = FakeInjector()


class TestInputController:

    def setup_method(self):
        self.event_queue = queue.Queue()
        self.computer = FakeComputer(self.event_queue)

        self.sent_events = []
        self.errors = []

        self.controller = InputController(
            computer=self.computer,
            send_event=self.sent_events.append,
            on_error=self.errors.append,
        )

    def teardown_method(self):
        self.controller.stop()

    def test_requires_computer_instance(self):
        with pytest.raises(TypeError):
            InputController(
                computer=object(),
                send_event=lambda event: None,
            )

    def test_requires_callable_send_event(self):
        with pytest.raises(TypeError):
            InputController(
                computer=self.computer,
                send_event=None,
            )

    def test_requires_callable_on_error(self):
        with pytest.raises(TypeError):
            InputController(
                computer=self.computer,
                send_event=lambda event: None,
                on_error="invalid",
            )

    def test_initial_state(self):
        assert self.controller.is_running is False
        assert self.controller.last_error is None

    def test_start_controller(self):
        self.controller.start()

        assert self.controller.is_running is True
        assert self.computer.input_capture.started.wait(timeout=1)

    def test_start_is_idempotent(self):
        self.controller.start()
        capture_thread = self.controller._capture_thread

        self.controller.start()

        assert self.controller._capture_thread is capture_thread

    def test_stop_controller(self):
        self.controller.start()
        self.controller.stop()

        assert self.controller.is_running is False
        assert self.computer.input_capture.stop_requested.is_set()

    def test_stop_is_idempotent(self):
        self.controller.start()

        self.controller.stop()
        self.controller.stop()

        assert self.controller.is_running is False

    def test_processes_queued_event(self):
        event = BaseEvent()

        self.controller.start()
        self.controller.set_cursor_owner(False)
        self.event_queue.put(event)
        assert self.controller.event_queue is self.event_queue

        self.controller._processing_thread.join(timeout=0.1)

        # The processing thread is still running.
        assert event in self.sent_events

    def test_send_event_error_is_reported(self):
        error = RuntimeError("Sending failed.")

        def failing_sender(event):
            raise error

        controller = InputController(
            computer=self.computer,
            send_event=failing_sender,
            on_error=self.errors.append,
        )

        controller.set_cursor_owner(False)
        controller.start()
        self.event_queue.put(BaseEvent())

        # Wait until the error is reported.
        import time

        deadline = time.monotonic() + 1

        while controller.last_error is None:
            if time.monotonic() >= deadline:
                pytest.fail("Error was not reported.")

            threading.Event().wait(0.01)

        assert controller.last_error is error
        assert self.errors == [error]

        controller.stop()

    def test_capture_error_is_reported(self):
        self.computer.input_capture.raise_error = True

        self.controller.start()

        capture_thread = self.controller._capture_thread
        capture_thread.join(timeout=1)

        assert isinstance(
            self.controller.last_error,
            RuntimeError,
        )

        assert self.controller.is_running is False

    def test_remote_event_requires_running_controller(self):
        with pytest.raises(RuntimeError):
            self.controller.handle_remote_event(BaseEvent())

    def test_injects_remote_event(self):
        self.controller.start()
        event = BaseEvent()

        self.controller.handle_remote_event(event)

        assert (
            self.computer.input_injector.received_events
            == [event]
        )

    def test_remote_event_requires_base_event(self):
        self.controller.start()

        with pytest.raises(TypeError):
            self.controller.handle_remote_event("invalid")

    def test_local_events_are_not_forwarded_while_cursor_is_local(self):
        self.controller.start()
        self.event_queue.put(BaseEvent())

        self.event_queue.join()

        assert self.sent_events == []

    def test_remote_event_is_ignored_while_cursor_is_remote(self):
        self.controller.start()
        self.controller.set_cursor_owner(False)

        self.controller.handle_remote_event(BaseEvent())

        assert self.computer.input_injector.received_events == []

    def test_local_input_is_blocked_only_while_cursor_is_remote(self):
        assert self.controller.is_forwarding_input() is False

        self.controller.set_cursor_owner(False)

        assert self.controller.is_forwarding_input() is True
        assert self.computer.input_capture.local_input_blocked() is True
