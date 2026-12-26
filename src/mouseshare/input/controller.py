import logging
import queue
import threading
import time
from collections.abc import Callable

from mouseshare.core.events import BaseEvent
from mouseshare.input.computer import Computer
from mouseshare.input.edge_switch_controller import EdgeSwitchController

logger = logging.getLogger(__name__)


class InputController:

    REQUEST_COOLDOWN = 1.0
    ARRIVAL_COOLDOWN = 0.3

    def __init__(
        self,
        computer: Computer,
        send_event: Callable[[BaseEvent], None],
        on_error: Callable[[Exception], None] | None = None,
        edge_switch_controller: EdgeSwitchController | None = None,
        request_cursor_transfer: Callable[[str, int, int], None] | None = None,
    ):
        if not isinstance(computer, Computer):
            raise TypeError("computer must be an instance of Computer.")

        if not callable(send_event):
            raise TypeError("send_event must be callable.")

        if on_error is not None and not callable(on_error):
            raise TypeError("on_error must be callable.")

        if (
            edge_switch_controller is not None
            and not isinstance(edge_switch_controller, EdgeSwitchController)
        ):
            raise TypeError(
                "edge_switch_controller must be an EdgeSwitchController instance."
            )

        if (
            request_cursor_transfer is not None
            and not callable(request_cursor_transfer)
        ):
            raise TypeError("request_cursor_transfer must be callable.")

        if (
            edge_switch_controller is not None
            and request_cursor_transfer is None
        ):
            raise ValueError(
                "request_cursor_transfer is required when edge switching is enabled."
            )

        self.computer = computer
        self.event_queue = computer.event_queue
        self.send_event = send_event
        self.on_error = on_error
        self.edge_switch_controller = edge_switch_controller
        self.request_cursor_transfer = request_cursor_transfer

        self._running = False
        self._stop_event = threading.Event()
        self._state_lock = threading.RLock()
        self._ownership_lock = threading.Lock()
        self._is_cursor_owner = True
        self._transfer_blocked_until = 0.0

        self._capture_thread: threading.Thread | None = None
        self._processing_thread: threading.Thread | None = None
        self._last_error: Exception | None = None

        self.computer.local_input_blocked = self.is_forwarding_input
        self.computer.input_capture.local_input_blocked = (
            self.is_forwarding_input
        )

        if self.edge_switch_controller is not None:
            self.computer.edge_switch_handler = self.handle_edge_switch
            self.computer.input_capture.edge_switch_handler = (
                self.handle_edge_switch
            )

    @property
    def is_running(self) -> bool:
        with self._state_lock:
            return self._running

    @property
    def last_error(self) -> Exception | None:
        with self._state_lock:
            return self._last_error

    def set_cursor_owner(self, is_owner: bool) -> None:
        if not isinstance(is_owner, bool):
            raise TypeError("is_owner must be a boolean.")

        with self._ownership_lock:
            if self._is_cursor_owner == is_owner:
                return

            self._is_cursor_owner = is_owner

        if is_owner:
            self._block_transfers_for(self.ARRIVAL_COOLDOWN)

        logger.info("Cursor ownership changed: is_owner=%s", is_owner)

    def is_cursor_owner(self) -> bool:
        with self._ownership_lock:
            return self._is_cursor_owner

    def is_forwarding_input(self) -> bool:
        return not self.is_cursor_owner()

    def _block_transfers_for(self, seconds: float) -> None:
        with self._state_lock:
            self._transfer_blocked_until = max(
                self._transfer_blocked_until,
                time.monotonic() + seconds,
            )

    def _transfers_blocked(self) -> bool:
        with self._state_lock:
            return time.monotonic() < self._transfer_blocked_until

    def handle_edge_switch(self, x: float, y: float) -> bool:
        if (
            self.edge_switch_controller is None
            or self.request_cursor_transfer is None
        ):
            return False

        if not self.is_cursor_owner():
            return False

        if self._transfers_blocked():
            return False

        try:
            target = self.edge_switch_controller.resolve_cursor_transfer(
                x,
                y,
            )

            if target is None:
                return False

            self._block_transfers_for(self.REQUEST_COOLDOWN)

            self.request_cursor_transfer(
                target.connection.destination_device_id,
                int(target.position.x),
                int(target.position.y),
            )

            return True

        except Exception as error:
            self._report_error(error)
            return False

    def _report_error(self, error: Exception) -> None:
        logger.error("Input controller error: %s", error, exc_info=error)
        with self._state_lock:
            self._last_error = error

        if self.on_error is not None:
            try:
                self.on_error(error)
            except Exception:
                logger.exception("Error callback failed.")

    def start(self) -> None:
        with self._state_lock:
            if self._running:
                return

            if (
                self._capture_thread is not None
                and self._capture_thread.is_alive()
            ):
                raise RuntimeError("Input capture thread is still running.")

            if (
                self._processing_thread is not None
                and self._processing_thread.is_alive()
            ):
                raise RuntimeError(
                    "Input processing thread is still running."
                )

            self._stop_event.clear()
            self._last_error = None
            self._running = True

            self._capture_thread = threading.Thread(
                target=self._start_capture,
                name="MouseShare-Capture",
                daemon=True,
            )

            self._processing_thread = threading.Thread(
                target=self._process_events,
                name="MouseShare-Input-Processor",
                daemon=True,
            )

            capture_thread = self._capture_thread
            processing_thread = self._processing_thread

        try:
            processing_thread.start()
            capture_thread.start()
        except Exception as error:
            self._stop_event.set()

            try:
                self.computer.stop_capture()
            except Exception:
                logger.exception("Could not stop input capture after startup failure.")

            with self._state_lock:
                self._running = False

            self._report_error(error)
            raise RuntimeError(
                "Could not start input controller."
            ) from error

    def _start_capture(self) -> None:
        try:
            self.computer.start_capture()
        except Exception as error:
            if not self._stop_event.is_set():
                self._report_error(error)
                self._stop_event.set()
        finally:
            if not self._stop_event.is_set():
                self._stop_event.set()

            with self._state_lock:
                self._running = False


    def _process_events(self) -> None:
        while not self._stop_event.is_set():
            try:
                event = self.event_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            try:
                if not isinstance(event, BaseEvent):
                    logger.warning(
                        "Ignoring invalid local event: %s",
                        type(event).__name__,
                    )
                    continue

                if self.is_cursor_owner():
                    logger.debug(
                        "Dropping local event while cursor owner: %s",
                        event,
                    )
                    continue

                logger.debug("Forwarding local event: %s", event)
                self.send_event(event)

            except Exception as error:
                self._report_error(error)

            finally:
                self.event_queue.task_done()


    def handle_remote_event(self, event: BaseEvent) -> None:
        if not isinstance(event, BaseEvent):
            raise TypeError("event must be an instance of BaseEvent.")

        if not self.is_running:
            raise RuntimeError("InputController is not running.")

        try:
            with self._ownership_lock:
                if not self._is_cursor_owner:
                    logger.debug(
                        "Dropping remote event while not cursor owner: %s",
                        event,
                    )
                    return

                logger.debug("Injecting remote event: %s", event)
                self.computer.inject_event(event)

        except Exception as error:
            self._report_error(error)
            raise

    def stop(self) -> None:
        with self._state_lock:
            capture_thread = self._capture_thread
            processing_thread = self._processing_thread

            if (
                not self._running
                and capture_thread is None
                and processing_thread is None
            ):
                return

            self._stop_event.set()

        try:
            self.computer.stop_capture()
        except Exception as error:
            self._report_error(error)

        current_thread = threading.current_thread()

        if (
            capture_thread is not None
            and capture_thread is not current_thread
        ):
            capture_thread.join(timeout=5)

        if (
            processing_thread is not None
            and processing_thread is not current_thread
        ):
            processing_thread.join(timeout=5)

        with self._state_lock:
            self._running = False

            if capture_thread is None or not capture_thread.is_alive():
                self._capture_thread = None

            if (
                processing_thread is None
                or not processing_thread.is_alive()
            ):
                self._processing_thread = None