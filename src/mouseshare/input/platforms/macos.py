import ctypes
import logging
import math
import threading

import CoreFoundation
import Quartz
from AppKit import NSEvent, NSSystemDefined

from ...core.events import KeyboardEvent, MouseClick, MouseMove, ScrollEvent
from ...core.interfaces.input import InputCapture, InputInjector
from ...core.key_codes import HIDUsage, HIDUsagePage
from .macos_key_mapping import (
    HID_TO_MACOS_CONSUMER_MAPPING,
    HID_TO_MACOS_MAPPING,
    MACOS_KEY_MAPPING,
)

INJECTED_EVENT_MARKER = 0x4D4F555345534841

iokit = ctypes.CDLL(
    "/System/Library/Frameworks/IOKit.framework/IOKit"
)
corefoundation = ctypes.CDLL(
    "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
)

c_void_p = ctypes.c_void_p
c_int32 = ctypes.c_int32
c_uint32 = ctypes.c_uint32
c_long = ctypes.c_long

common_modes = c_void_p.in_dll(
    corefoundation,
    "kCFRunLoopCommonModes",
).value

IOHIDValueCallback = ctypes.CFUNCTYPE(
    None,
    c_void_p,
    c_int32,
    c_void_p,
    c_void_p,
)

iokit.IOHIDManagerRegisterInputValueCallback.restype = None
iokit.IOHIDManagerRegisterInputValueCallback.argtypes = [
    c_void_p,
    IOHIDValueCallback,
    c_void_p,
]

iokit.IOHIDManagerCreate.restype = c_void_p
iokit.IOHIDManagerCreate.argtypes = [c_void_p, ctypes.c_int]

iokit.IOHIDManagerSetDeviceMatching.restype = None
iokit.IOHIDManagerSetDeviceMatching.argtypes = [c_void_p, c_void_p]

iokit.IOHIDManagerScheduleWithRunLoop.restype = None
iokit.IOHIDManagerScheduleWithRunLoop.argtypes = [
    c_void_p,
    c_void_p,
    c_void_p,
]

iokit.IOHIDManagerOpen.restype = c_int32
iokit.IOHIDManagerOpen.argtypes = [c_void_p, ctypes.c_int]

iokit.IOHIDValueGetElement.restype = c_void_p
iokit.IOHIDValueGetElement.argtypes = [c_void_p]

iokit.IOHIDElementGetUsagePage.restype = c_uint32
iokit.IOHIDElementGetUsagePage.argtypes = [c_void_p]

iokit.IOHIDElementGetUsage.restype = c_uint32
iokit.IOHIDElementGetUsage.argtypes = [c_void_p]

iokit.IOHIDValueGetIntegerValue.restype = c_long
iokit.IOHIDValueGetIntegerValue.argtypes = [c_void_p]

iokit.IOHIDManagerClose.restype = c_int32
iokit.IOHIDManagerClose.argtypes = [c_void_p, ctypes.c_int]

corefoundation.CFRelease.restype = None
corefoundation.CFRelease.argtypes = [c_void_p]

# PyObjC's CFRunLoopRef cannot be passed directly to ctypes functions.
corefoundation.CFRunLoopGetCurrent.restype = c_void_p
corefoundation.CFRunLoopGetCurrent.argtypes = []

logger = logging.getLogger(__name__)

MACOS_MODIFIER_FLAGS = {
    54: Quartz.kCGEventFlagMaskCommand,
    55: Quartz.kCGEventFlagMaskCommand,
    56: Quartz.kCGEventFlagMaskShift,
    60: Quartz.kCGEventFlagMaskShift,
    58: Quartz.kCGEventFlagMaskAlternate,
    61: Quartz.kCGEventFlagMaskAlternate,
    59: Quartz.kCGEventFlagMaskControl,
    62: Quartz.kCGEventFlagMaskControl,
    57: Quartz.kCGEventFlagMaskAlphaShift,
}


class MacOSInputCapture(InputCapture):
    local_input_blocked = None
    edge_switch_handler = None
    _forwarding = False

    def __init__(
        self,
        event_queue,
        edge_switch_handler=None,
        local_input_blocked=None,
    ):
        super().__init__(event_queue)

        self.event_tap = None
        self.run_loop_source = None
        self.run_loop = None

        self.previous_mouse_position = None
        self.mouse_position_initialized = False

        self.hid_manager = None
        self.hid_callback = None

        self._running = False
        self._ready = threading.Event()
        self._stop_requested = threading.Event()
        self._startup_error = None
        self._state_lock = threading.Lock()
        if edge_switch_handler is not None and not callable(edge_switch_handler):
            raise TypeError("edge_switch_handler must be callable.")

        self.edge_switch_handler = edge_switch_handler

        if local_input_blocked is not None and not callable(local_input_blocked):
            raise TypeError("local_input_blocked must be callable.")

        self.local_input_blocked = local_input_blocked

    def handle_hid_input(self, context, result, sender, value):
        try:
            if not value:
                return

            element = iokit.IOHIDValueGetElement(value)

            if not element:
                return

            usage_page = iokit.IOHIDElementGetUsagePage(element)
            usage = iokit.IOHIDElementGetUsage(element)

            if usage_page != HIDUsagePage.CONSUMER.value:
                return

            value_data = iokit.IOHIDValueGetIntegerValue(value)

            if value_data not in (0, 1):
                return

            key = HIDUsage(
                HIDUsagePage.CONSUMER,
                usage,
            )

            self.event_queue.put(
                KeyboardEvent(key, bool(value_data))
            )

        except Exception:
            logger.exception("HID callback error.")


    def _is_input_blocked(self):
        if self.local_input_blocked is None:
            return False

        try:
            return bool(self.local_input_blocked())
        except Exception:
            logger.exception("Local input block check failed.")
            return False

    def _run_edge_switch(self, x, y):
        if self.edge_switch_handler is None:
            return False

        try:
            return bool(self.edge_switch_handler(x, y))
        except Exception:
            logger.exception("Edge switching callback error.")
            return False

    def _sync_forwarding(self, blocked):
        if blocked and not self._forwarding:
            Quartz.CGAssociateMouseAndMouseCursorPosition(False)
            self._forwarding = True

        elif not blocked and self._forwarding:
            Quartz.CGAssociateMouseAndMouseCursorPosition(True)
            self._forwarding = False
            self.mouse_position_initialized = False

    def _is_injected(self, event):
        get_event_field = getattr(
            Quartz,
            "CGEventGetIntegerValueField",
            None,
        )

        if get_event_field is None:
            return False

        marker = get_event_field(
            event,
            Quartz.kCGEventSourceUserData,
        )

        return marker == INJECTED_EVENT_MARKER

    def event_callback(self, proxy, event_type, event, user_info):
        blocked = False

        try:
            if event_type in (
                Quartz.kCGEventTapDisabledByTimeout,
                Quartz.kCGEventTapDisabledByUserInput,
            ):
                if self.event_tap is not None:
                    Quartz.CGEventTapEnable(self.event_tap, True)

                return event

            blocked = self._is_input_blocked()
            self._sync_forwarding(blocked)

            is_move = event_type in (
                Quartz.kCGEventMouseMoved,
                Quartz.kCGEventLeftMouseDragged,
                Quartz.kCGEventRightMouseDragged,
                Quartz.kCGEventOtherMouseDragged,
            )

            if self._is_injected(event):
                if is_move and not blocked:
                    x, y = Quartz.CGEventGetLocation(event)
                    self._run_edge_switch(x, y)

                return event

            if is_move:
                x, y = Quartz.CGEventGetLocation(event)

                if blocked:
                    dx = Quartz.CGEventGetIntegerValueField(
                        event,
                        Quartz.kCGMouseEventDeltaX,
                    )
                    dy = Quartz.CGEventGetIntegerValueField(
                        event,
                        Quartz.kCGMouseEventDeltaY,
                    )

                    if dx != 0 or dy != 0:
                        self.event_queue.put(MouseMove(dx, dy))

                    return None

                if self._run_edge_switch(x, y):
                    self.previous_mouse_position = (x, y)
                    self.mouse_position_initialized = True
                    return None

                if not self.mouse_position_initialized:
                    self.previous_mouse_position = (x, y)
                    self.mouse_position_initialized = True
                else:
                    previous_x, previous_y = self.previous_mouse_position

                    dx = x - previous_x
                    dy = y - previous_y

                    if dx != 0 or dy != 0:
                        self.event_queue.put(
                            MouseMove(dx, dy, x, y)
                        )

                    self.previous_mouse_position = (x, y)

            elif event_type in (
                Quartz.kCGEventLeftMouseDown,
                Quartz.kCGEventLeftMouseUp,
            ):
                self.event_queue.put(
                    MouseClick(
                        "left",
                        event_type == Quartz.kCGEventLeftMouseDown,
                    )
                )

            elif event_type in (
                Quartz.kCGEventRightMouseDown,
                Quartz.kCGEventRightMouseUp,
            ):
                self.event_queue.put(
                    MouseClick(
                        "right",
                        event_type == Quartz.kCGEventRightMouseDown,
                    )
                )

            elif event_type in (
                Quartz.kCGEventOtherMouseDown,
                Quartz.kCGEventOtherMouseUp,
            ):
                button_number = Quartz.CGEventGetIntegerValueField(
                    event,
                    Quartz.kCGMouseEventButtonNumber,
                )

                if button_number == 2:
                    self.event_queue.put(
                        MouseClick(
                            "middle",
                            event_type == Quartz.kCGEventOtherMouseDown,
                        )
                    )

            elif event_type == Quartz.kCGEventScrollWheel:
                dx = Quartz.CGEventGetIntegerValueField(
                    event,
                    Quartz.kCGScrollWheelEventPointDeltaAxis2,
                )

                dy = Quartz.CGEventGetIntegerValueField(
                    event,
                    Quartz.kCGScrollWheelEventPointDeltaAxis1,
                )

                if dx != 0 or dy != 0:
                    self.event_queue.put(ScrollEvent(dx, dy))

            elif event_type in (
                Quartz.kCGEventKeyDown,
                Quartz.kCGEventKeyUp,
            ):
                key_code = Quartz.CGEventGetIntegerValueField(
                    event,
                    Quartz.kCGKeyboardEventKeycode,
                )

                key = MACOS_KEY_MAPPING.get(key_code)

                if key is not None:
                    self.event_queue.put(
                        KeyboardEvent(
                            key,
                            event_type == Quartz.kCGEventKeyDown,
                        )
                    )

            elif event_type == Quartz.kCGEventFlagsChanged:
                key_code = Quartz.CGEventGetIntegerValueField(
                    event,
                    Quartz.kCGKeyboardEventKeycode,
                )

                key = MACOS_KEY_MAPPING.get(key_code)
                flag_mask = MACOS_MODIFIER_FLAGS.get(key_code)

                if key is not None and flag_mask is not None:
                    flags = Quartz.CGEventGetFlags(event)

                    self.event_queue.put(
                        KeyboardEvent(key, bool(flags & flag_mask))
                    )

        except Exception:
            logger.exception("Event Tap callback error.")

        if blocked:
            return None

        return event

    def _create_event_mask(self):
        event_types = (
            Quartz.kCGEventMouseMoved,
            Quartz.kCGEventLeftMouseDown,
            Quartz.kCGEventLeftMouseUp,
            Quartz.kCGEventRightMouseDown,
            Quartz.kCGEventRightMouseUp,
            Quartz.kCGEventOtherMouseDown,
            Quartz.kCGEventOtherMouseUp,
            Quartz.kCGEventScrollWheel,
            Quartz.kCGEventKeyDown,
            Quartz.kCGEventKeyUp,
            Quartz.kCGEventFlagsChanged,
            Quartz.kCGEventLeftMouseDragged,
            Quartz.kCGEventRightMouseDragged,
            Quartz.kCGEventOtherMouseDragged,
        )

        event_mask = 0

        for event_type in event_types:
            event_mask |= Quartz.CGEventMaskBit(event_type)

        return event_mask


    def _cleanup(self):
        if self._forwarding:
            Quartz.CGAssociateMouseAndMouseCursorPosition(True)
            self._forwarding = False

        if self.hid_manager is not None:
            iokit.IOHIDManagerClose(self.hid_manager, 0)
            corefoundation.CFRelease(self.hid_manager)
            self.hid_manager = None

        self.hid_callback = None

        if self.event_tap is not None:
            Quartz.CGEventTapEnable(self.event_tap, False)
            Quartz.CFMachPortInvalidate(self.event_tap)
            self.event_tap = None

        if self.run_loop_source is not None:
            if self.run_loop is not None:
                CoreFoundation.CFRunLoopRemoveSource(
                    self.run_loop,
                    self.run_loop_source,
                    CoreFoundation.kCFRunLoopCommonModes,
                )

            self.run_loop_source = None

        self.run_loop = None

    def _run_capture(self):
        try:
            self.run_loop = CoreFoundation.CFRunLoopGetCurrent()

            self.event_tap = Quartz.CGEventTapCreate(
                Quartz.kCGSessionEventTap,
                Quartz.kCGTailAppendEventTap,
                Quartz.kCGEventTapOptionDefault,
                self._create_event_mask(),
                self.event_callback,
                None,
            )

            if self.event_tap is None:
                raise RuntimeError(
                    "Could not create Event Tap. Check Input Monitoring permission."
                )

            self.run_loop_source = (
                CoreFoundation.CFMachPortCreateRunLoopSource(
                    None,
                    self.event_tap,
                    0,
                )
            )

            if self.run_loop_source is None:
                raise RuntimeError("Could not create Run Loop Source.")

            CoreFoundation.CFRunLoopAddSource(
                self.run_loop,
                self.run_loop_source,
                CoreFoundation.kCFRunLoopCommonModes,
            )

            self.hid_callback = IOHIDValueCallback(
                self.handle_hid_input
            )

            self.hid_manager = iokit.IOHIDManagerCreate(None, 0)

            if not self.hid_manager:
                raise RuntimeError("Could not create HID Manager.")

            iokit.IOHIDManagerSetDeviceMatching(
                self.hid_manager,
                None,
            )

            iokit.IOHIDManagerSetDeviceMatching(
                self.hid_manager,
                None,
            )

            result = iokit.IOHIDManagerOpen(self.hid_manager, 0)

            if result != 0:
                # Media-key HID access is optional; regular mouse/keyboard
                # capture through the CGEventTap still works without it.
                logger.warning(
                    "Could not open HID Manager (error %s); "
                    "media-key capture is unavailable.",
                    result,
                )
                iokit.IOHIDManagerClose(self.hid_manager, 0)
                corefoundation.CFRelease(self.hid_manager)
                self.hid_manager = None
                self.hid_callback = None
            else:
                iokit.IOHIDManagerRegisterInputValueCallback(
                    self.hid_manager,
                    self.hid_callback,
                    None,
                )

                iokit.IOHIDManagerScheduleWithRunLoop(
                    self.hid_manager,
                    corefoundation.CFRunLoopGetCurrent(),
                    common_modes,
                )

            Quartz.CGEventTapEnable(self.event_tap, True)

            with self._state_lock:
                self._running = True

            self._ready.set()

            if not self._stop_requested.is_set():
                CoreFoundation.CFRunLoopRun()

        except Exception as error:  # noqa: BLE001
            self._startup_error = error
            self._ready.set()

        finally:
            self._cleanup()

            with self._state_lock:
                self._running = False

    def start(self):
        with self._state_lock:
            if self._running:
                return

            if self.run_loop is not None:
                raise RuntimeError(
                    "Input capture is already starting or stopping."
                )

            self._ready.clear()
            self._stop_requested.clear()
            self._startup_error = None

        self._run_capture()

        if self._startup_error is not None:
            raise RuntimeError(
                f"Failed to start macOS input capture: "
                f"{self._startup_error}"
            ) from self._startup_error

    def stop(self):
        self._stop_requested.set()

        with self._state_lock:
            run_loop = self.run_loop

        if run_loop is not None:
            CoreFoundation.CFRunLoopStop(run_loop)
            CoreFoundation.CFRunLoopWakeUp(run_loop)


class MacOSInputInjector(InputInjector):
    def __init__(self):
        Quartz.CGSetLocalEventsSuppressionInterval(0.0)

    def _validate_number(self, value, name):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be a number.")

        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite.")

    def _post_event(self, event):
        if event is None:
            raise RuntimeError("Could not create input event.")

        Quartz.CGEventSetIntegerValueField(
            event,
            Quartz.kCGEventSourceUserData,
            INJECTED_EVENT_MARKER,
        )

        Quartz.CGEventPost(
            Quartz.kCGHIDEventTap,
            event,
        )

    def move_mouse(self, dx, dy):
        self._validate_number(dx, "dx")
        self._validate_number(dy, "dy")

        event = Quartz.CGEventCreate(None)

        if event is None:
            raise RuntimeError("Could not get current mouse position.")

        x, y = Quartz.CGEventGetLocation(event)

        bounds = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID())

        min_x = int(bounds.origin.x)
        min_y = int(bounds.origin.y)
        max_x = min_x + int(bounds.size.width) - 1
        max_y = min_y + int(bounds.size.height) - 1

        self.move_mouse_to(
            min(max(round(x + dx), min_x), max_x),
            min(max(round(y + dy), min_y), max_y),
        )

    def move_mouse_to(self, x, y):
        if isinstance(x, bool) or not isinstance(x, int):
            raise TypeError("x must be an integer.")

        if isinstance(y, bool) or not isinstance(y, int):
            raise TypeError("y must be an integer.")

        event = Quartz.CGEventCreateMouseEvent(
            None,
            Quartz.kCGEventMouseMoved,
            (x, y),
            Quartz.kCGMouseButtonLeft,
        )

        self._post_event(event)

        Quartz.CGWarpMouseCursorPosition((x, y))

    def click_mouse(self, button, pressed):
        if not isinstance(pressed, bool):
            raise TypeError("pressed must be a boolean.")

        button_events = {
            "left": (
                Quartz.kCGEventLeftMouseDown,
                Quartz.kCGEventLeftMouseUp,
                Quartz.kCGMouseButtonLeft,
            ),
            "right": (
                Quartz.kCGEventRightMouseDown,
                Quartz.kCGEventRightMouseUp,
                Quartz.kCGMouseButtonRight,
            ),
            "middle": (
                Quartz.kCGEventOtherMouseDown,
                Quartz.kCGEventOtherMouseUp,
                Quartz.kCGMouseButtonCenter,
            ),
        }

        if button not in button_events:
            raise ValueError("Invalid mouse button.")

        event_down, event_up, button_number = button_events[button]

        current_event = Quartz.CGEventCreate(None)

        if current_event is None:
            raise RuntimeError("Could not get current mouse position.")

        location = Quartz.CGEventGetLocation(current_event)

        event_type = event_down if pressed else event_up

        event = Quartz.CGEventCreateMouseEvent(
            None,
            event_type,
            location,
            button_number,
        )

        self._post_event(event)

    def press_key(self, key):
        self._send_keyboard_event(key, True)

    def release_key(self, key):
        self._send_keyboard_event(key, False)

    def _send_keyboard_event(self, key, pressed):
        event = Quartz.CGEventCreateKeyboardEvent(
            None,
            key,
            pressed,
        )

        self._post_event(event)

    def inject_media_key(self, key: HIDUsage, pressed: bool):
        if not isinstance(pressed, bool):
            raise TypeError("pressed must be a boolean.")

        media_key = HID_TO_MACOS_CONSUMER_MAPPING.get(key)

        if media_key is None:
            return

        key_state = 0xA if pressed else 0xB
        data1 = (media_key << 16) | (key_state << 8)

        event = (
            NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
                NSSystemDefined,
                (0, 0),
                0,
                0,
                0,
                None,
                8,
                data1,
                -1,
            )
        )

        if event is None:
            raise RuntimeError("Could not create media key event.")

        self._post_event(event.CGEvent())

    def scroll(self, dx, dy):
        self._validate_number(dx, "dx")
        self._validate_number(dy, "dy")

        event = Quartz.CGEventCreateScrollWheelEvent(
            None,
            Quartz.kCGScrollEventUnitPixel,
            2,
            round(dy),
            round(dx),
        )

        self._post_event(event)

    def inject(self, event):
        if isinstance(event, MouseMove):
            self.move_mouse(event.dx, event.dy)

        elif isinstance(event, MouseClick):
            self.click_mouse(event.button, event.pressed)

        elif isinstance(event, KeyboardEvent):
            if event.key.usage_page is HIDUsagePage.KEYBOARD_KEYPAD:
                quartz_key = HID_TO_MACOS_MAPPING.get(event.key)

                if quartz_key is not None:
                    self._send_keyboard_event(
                        quartz_key,
                        event.pressed,
                    )

            elif event.key.usage_page is HIDUsagePage.CONSUMER:
                self.inject_media_key(event.key, event.pressed)

        elif isinstance(event, ScrollEvent):
            self.scroll(event.dx, event.dy)

        else:
            raise TypeError(
                f"Unsupported input event: {type(event).__name__}"
            )