import platform
from queue import Queue
from collections.abc import Callable

if platform.system() == "Darwin":
    from mouseshare.input.platforms.macos import (
        MacOSInputCapture,
        MacOSInputInjector,
    )
elif platform.system() == "Windows":
    from mouseshare.input.platforms.windows import (
        WindowsInputCapture,
        WindowsInputInjector,
    )
else:
    raise NotImplementedError(
        f"Unsupported operating system: {platform.system()}"
    )


class Computer:

    def __init__(
        self,
        edge_switch_handler: Callable[[float, float], bool] | None = None,
        local_input_blocked: Callable[[], bool] | None = None,
    ):
        self.event_queue = Queue()
        self.edge_switch_handler = edge_switch_handler
        self.local_input_blocked = local_input_blocked

        self.input_capture = None
        self.input_injector = None

        self._initialize_platform()

    def _initialize_platform(self):
        current_platform = platform.system()

        if current_platform == "Darwin":
            self.input_capture = MacOSInputCapture(
                self.event_queue,
                edge_switch_handler=self.edge_switch_handler,
                local_input_blocked=self.local_input_blocked,
            )
            self.input_injector = MacOSInputInjector()

        elif current_platform == "Windows":
            self.input_capture = WindowsInputCapture(
                self.event_queue,
                edge_switch_handler=self.edge_switch_handler,
                local_input_blocked=self.local_input_blocked,
            )
            self.input_injector = WindowsInputInjector()

        else:
            raise RuntimeError(
                f"Unsupported operating system: {current_platform}"
            )

    def start_capture(self):
        self.input_capture.start()

    def stop_capture(self):
        self.input_capture.stop()

    def inject_event(self, event):
        self.input_injector.inject(event)

    def move_mouse_to(self, x: int, y: int) -> None:
        self.input_injector.move_mouse_to(x, y)