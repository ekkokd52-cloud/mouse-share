import ctypes
import logging
import math
import sys
import threading
from ctypes import wintypes

logger = logging.getLogger(__name__)

from ...core.events import (
    BaseEvent,
    KeyboardEvent,
    MouseClick,
    MouseMove,
    ScrollEvent,
)
from ...core.interfaces.input import InputCapture, InputInjector
from ...core.key_codes import (
    ConsumerKeyCode,
    HIDUsage,
    HIDUsagePage,
    KeyboardKeyCode,
)

# Windows hook constants
LLMHF_INJECTED = 0x01
LLKHF_INJECTED = 0x10
LLKHF_LOWER_IL_INJECTED = 0x02

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14

WM_QUIT = 0x0012
WM_MOUSEMOVE = 0x0200

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_VIRTUALDESK = 0x4000

SM_CXSCREEN = 0
SM_CYSCREEN = 1
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010

MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040

MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000

WHEEL_DELTA = 120

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

# Windows media virtual-key codes
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3
VK_PLAY = 0xFA

HOOKPROC = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
    ctypes.c_ssize_t,
    ctypes.c_int,
    wintypes.WPARAM,
    wintypes.LPARAM,
)


class POINT(ctypes.Structure):
    _fields_ = [
        ("x", wintypes.LONG),
        ("y", wintypes.LONG),
    ]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_int32),
        ("dy", ctypes.c_int32),
        ("mouseData", ctypes.c_uint32),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_uint16),
        ("wScan", ctypes.c_uint16),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", ctypes.c_uint32),
        ("wParamL", ctypes.c_uint16),
        ("wParamH", ctypes.c_uint16),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("data", INPUT_UNION),
    ]


# Keyboard scan code -> HID key
WINDOWS_KEY_MAPPING = {
    # Letters
    (0x1E, False): KeyboardKeyCode.KEY_A,
    (0x30, False): KeyboardKeyCode.KEY_B,
    (0x2E, False): KeyboardKeyCode.KEY_C,
    (0x20, False): KeyboardKeyCode.KEY_D,
    (0x12, False): KeyboardKeyCode.KEY_E,
    (0x21, False): KeyboardKeyCode.KEY_F,
    (0x22, False): KeyboardKeyCode.KEY_G,
    (0x23, False): KeyboardKeyCode.KEY_H,
    (0x17, False): KeyboardKeyCode.KEY_I,
    (0x24, False): KeyboardKeyCode.KEY_J,
    (0x25, False): KeyboardKeyCode.KEY_K,
    (0x26, False): KeyboardKeyCode.KEY_L,
    (0x32, False): KeyboardKeyCode.KEY_M,
    (0x31, False): KeyboardKeyCode.KEY_N,
    (0x18, False): KeyboardKeyCode.KEY_O,
    (0x19, False): KeyboardKeyCode.KEY_P,
    (0x10, False): KeyboardKeyCode.KEY_Q,
    (0x13, False): KeyboardKeyCode.KEY_R,
    (0x1F, False): KeyboardKeyCode.KEY_S,
    (0x14, False): KeyboardKeyCode.KEY_T,
    (0x16, False): KeyboardKeyCode.KEY_U,
    (0x2F, False): KeyboardKeyCode.KEY_V,
    (0x11, False): KeyboardKeyCode.KEY_W,
    (0x2D, False): KeyboardKeyCode.KEY_X,
    (0x15, False): KeyboardKeyCode.KEY_Y,
    (0x2C, False): KeyboardKeyCode.KEY_Z,

    # Numbers
    (0x02, False): KeyboardKeyCode.KEY_1,
    (0x03, False): KeyboardKeyCode.KEY_2,
    (0x04, False): KeyboardKeyCode.KEY_3,
    (0x05, False): KeyboardKeyCode.KEY_4,
    (0x06, False): KeyboardKeyCode.KEY_5,
    (0x07, False): KeyboardKeyCode.KEY_6,
    (0x08, False): KeyboardKeyCode.KEY_7,
    (0x09, False): KeyboardKeyCode.KEY_8,
    (0x0A, False): KeyboardKeyCode.KEY_9,
    (0x0B, False): KeyboardKeyCode.KEY_0,

    # Main controls
    (0x1C, False): KeyboardKeyCode.KEY_ENTER,
    (0x01, False): KeyboardKeyCode.KEY_ESCAPE,
    (0x0E, False): KeyboardKeyCode.KEY_BACKSPACE,
    (0x0F, False): KeyboardKeyCode.KEY_TAB,
    (0x39, False): KeyboardKeyCode.KEY_SPACE,
    (0x3A, False): KeyboardKeyCode.KEY_CAPS_LOCK,

    # Punctuation
    (0x0C, False): KeyboardKeyCode.KEY_MINUS,
    (0x0D, False): KeyboardKeyCode.KEY_EQUAL,
    (0x1A, False): KeyboardKeyCode.KEY_LEFT_BRACKET,
    (0x1B, False): KeyboardKeyCode.KEY_RIGHT_BRACKET,
    (0x2B, False): KeyboardKeyCode.KEY_BACKSLASH,
    (0x27, False): KeyboardKeyCode.KEY_SEMICOLON,
    (0x28, False): KeyboardKeyCode.KEY_APOSTROPHE,
    (0x29, False): KeyboardKeyCode.KEY_GRAVE,
    (0x33, False): KeyboardKeyCode.KEY_COMMA,
    (0x34, False): KeyboardKeyCode.KEY_PERIOD,
    (0x35, False): KeyboardKeyCode.KEY_SLASH,

    # Function keys
    (0x3B, False): KeyboardKeyCode.KEY_F1,
    (0x3C, False): KeyboardKeyCode.KEY_F2,
    (0x3D, False): KeyboardKeyCode.KEY_F3,
    (0x3E, False): KeyboardKeyCode.KEY_F4,
    (0x3F, False): KeyboardKeyCode.KEY_F5,
    (0x40, False): KeyboardKeyCode.KEY_F6,
    (0x41, False): KeyboardKeyCode.KEY_F7,
    (0x42, False): KeyboardKeyCode.KEY_F8,
    (0x43, False): KeyboardKeyCode.KEY_F9,
    (0x44, False): KeyboardKeyCode.KEY_F10,
    (0x57, False): KeyboardKeyCode.KEY_F11,
    (0x58, False): KeyboardKeyCode.KEY_F12,

    # Modifier keys
    (0x1D, False): KeyboardKeyCode.LEFT_CONTROL,
    (0x1D, True): KeyboardKeyCode.RIGHT_CONTROL,
    (0x2A, False): KeyboardKeyCode.LEFT_SHIFT,
    (0x36, False): KeyboardKeyCode.RIGHT_SHIFT,
    (0x38, False): KeyboardKeyCode.LEFT_ALT,
    (0x38, True): KeyboardKeyCode.RIGHT_ALT,
    (0x5B, True): KeyboardKeyCode.LEFT_GUI,
    (0x5C, True): KeyboardKeyCode.RIGHT_GUI,

    # Navigation
    (0x52, True): KeyboardKeyCode.KEY_INSERT,
    (0x53, True): KeyboardKeyCode.KEY_DELETE_FORWARD,
    (0x47, True): KeyboardKeyCode.KEY_HOME,
    (0x4F, True): KeyboardKeyCode.KEY_END,
    (0x49, True): KeyboardKeyCode.KEY_PAGE_UP,
    (0x51, True): KeyboardKeyCode.KEY_PAGE_DOWN,
    (0x4B, True): KeyboardKeyCode.KEY_LEFT_ARROW,
    (0x4D, True): KeyboardKeyCode.KEY_RIGHT_ARROW,
    (0x50, True): KeyboardKeyCode.KEY_DOWN_ARROW,
    (0x48, True): KeyboardKeyCode.KEY_UP_ARROW,

    # Numeric keypad
    (0x52, False): KeyboardKeyCode.KEYPAD_0,
    (0x4F, False): KeyboardKeyCode.KEYPAD_1,
    (0x50, False): KeyboardKeyCode.KEYPAD_2,
    (0x51, False): KeyboardKeyCode.KEYPAD_3,
    (0x4B, False): KeyboardKeyCode.KEYPAD_4,
    (0x4C, False): KeyboardKeyCode.KEYPAD_5,
    (0x4D, False): KeyboardKeyCode.KEYPAD_6,
    (0x47, False): KeyboardKeyCode.KEYPAD_7,
    (0x48, False): KeyboardKeyCode.KEYPAD_8,
    (0x49, False): KeyboardKeyCode.KEYPAD_9,
    (0x53, False): KeyboardKeyCode.KEYPAD_DECIMAL,
    (0x37, False): KeyboardKeyCode.KEYPAD_MULTIPLY,
    (0x4A, False): KeyboardKeyCode.KEYPAD_SUBTRACT,
    (0x4E, False): KeyboardKeyCode.KEYPAD_ADD,
    (0x35, True): KeyboardKeyCode.KEYPAD_DIVIDE,
    (0x1C, True): KeyboardKeyCode.KEYPAD_ENTER,

    # Additional keys
    (0x37, True): KeyboardKeyCode.KEY_PRINT_SCREEN,
    (0x46, False): KeyboardKeyCode.KEY_SCROLL_LOCK,
    (0x45, False): KeyboardKeyCode.KEY_NUM_LOCK,
    (0x5D, True): KeyboardKeyCode.KEY_APPLICATION,
    (0x56, False): KeyboardKeyCode.KEY_NON_US_BACKSLASH,
    (0x59, False): KeyboardKeyCode.KEYPAD_EQUAL,

    # Function keys F13-F24
    (0x64, False): KeyboardKeyCode.KEY_F13,
    (0x65, False): KeyboardKeyCode.KEY_F14,
    (0x66, False): KeyboardKeyCode.KEY_F15,
    (0x67, False): KeyboardKeyCode.KEY_F16,
    (0x68, False): KeyboardKeyCode.KEY_F17,
    (0x69, False): KeyboardKeyCode.KEY_F18,
    (0x6A, False): KeyboardKeyCode.KEY_F19,
    (0x6B, False): KeyboardKeyCode.KEY_F20,
    (0x6C, False): KeyboardKeyCode.KEY_F21,
    (0x6D, False): KeyboardKeyCode.KEY_F22,
    (0x6E, False): KeyboardKeyCode.KEY_F23,
    (0x76, False): KeyboardKeyCode.KEY_F24,
}

HID_TO_WINDOWS_KEY_MAPPING = {
    key: scan_code
    for scan_code, key in WINDOWS_KEY_MAPPING.items()
}

WINDOWS_MEDIA_KEY_MAPPING = {
    ConsumerKeyCode.MUTE: VK_VOLUME_MUTE,
    ConsumerKeyCode.VOLUME_DECREMENT: VK_VOLUME_DOWN,
    ConsumerKeyCode.VOLUME_INCREMENT: VK_VOLUME_UP,
    ConsumerKeyCode.SCAN_NEXT_TRACK: VK_MEDIA_NEXT_TRACK,
    ConsumerKeyCode.SCAN_PREVIOUS_TRACK: VK_MEDIA_PREV_TRACK,
    ConsumerKeyCode.STOP: VK_MEDIA_STOP,
    ConsumerKeyCode.PLAY_PAUSE: VK_MEDIA_PLAY_PAUSE,
    ConsumerKeyCode.PLAY: VK_PLAY,
}

WINDOWS_VK_TO_MEDIA_KEY_MAPPING = {
    virtual_key: consumer_key
    for consumer_key, virtual_key in WINDOWS_MEDIA_KEY_MAPPING.items()
}


class WindowsInputCapture(InputCapture):
    local_input_blocked = None
    edge_switch_handler = None
    _forwarding = False
    _anchor = None

    def __init__(
        self,
        event_queue,
        edge_switch_handler=None,
        local_input_blocked=None,
    ):
        super().__init__(event_queue)

        if edge_switch_handler is not None and not callable(edge_switch_handler):
            raise TypeError("edge_switch_handler must be callable.")

        if local_input_blocked is not None and not callable(local_input_blocked):
            raise TypeError("local_input_blocked must be callable.")

        self.edge_switch_handler = edge_switch_handler
        self.local_input_blocked = local_input_blocked

        self._forwarding = False
        self._anchor = None

        self.running = False
        self.mouse_hook = None
        self.keyboard_hook = None

        self.hook_thread = None
        self.hook_thread_id = None

        self.mouse_callback = None
        self.keyboard_callback = None

        self.hook_ready = threading.Event()
        self.message_queue_ready = threading.Event()

        self.hook_error = None
        self.last_mouse_position = None
        self.user32 = None

        self._state_lock = threading.Lock()

    def start(self) -> None:
        if not sys.platform.startswith("win"):
            raise OSError(
                "WindowsInputCapture is only available on Windows."
            )

        with self._state_lock:
            if self.hook_thread is not None and self.hook_thread.is_alive():
                return

            self.hook_ready.clear()
            self.message_queue_ready.clear()
            self.hook_error = None
            self.running = True

            self.hook_thread = threading.Thread(
                target=self._run_hook_thread,
                daemon=True,
                name="WindowsInputHookThread",
            )
            self.hook_thread.start()

        if not self.hook_ready.wait(timeout=10):
            self.stop()
            raise TimeoutError(
                "Windows hooks installation timed out."
            )

        if self.hook_error is not None:
            error = self.hook_error
            self.stop()
            raise RuntimeError(
                "Windows hooks installation failed."
            ) from error

    def _run_hook_thread(self) -> None:
        user32 = None

        try:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

            kernel32.GetCurrentThreadId.argtypes = []
            kernel32.GetCurrentThreadId.restype = wintypes.DWORD

            user32.PeekMessageW.argtypes = [
                ctypes.POINTER(wintypes.MSG),
                wintypes.HWND,
                wintypes.UINT,
                wintypes.UINT,
                wintypes.UINT,
            ]
            user32.PeekMessageW.restype = wintypes.BOOL

            user32.GetMessageW.argtypes = [
                ctypes.POINTER(wintypes.MSG),
                wintypes.HWND,
                wintypes.UINT,
                wintypes.UINT,
            ]
            user32.GetMessageW.restype = ctypes.c_int

            user32.TranslateMessage.argtypes = [
                ctypes.POINTER(wintypes.MSG)
            ]
            user32.TranslateMessage.restype = wintypes.BOOL

            user32.DispatchMessageW.argtypes = [
                ctypes.POINTER(wintypes.MSG)
            ]
            user32.DispatchMessageW.restype = ctypes.c_ssize_t

            self.hook_thread_id = kernel32.GetCurrentThreadId()
            self.user32 = user32

            message = wintypes.MSG()

            # Create the thread message queue before accepting messages.
            user32.PeekMessageW(
                ctypes.byref(message),
                None,
                0,
                0,
                0,
            )
            self.message_queue_ready.set()

            self._install_hooks()
            self.hook_ready.set()

            while True:
                result = user32.GetMessageW(
                    ctypes.byref(message),
                    None,
                    0,
                    0,
                )

                if result == -1:
                    raise ctypes.WinError(ctypes.get_last_error())

                if result == 0:
                    break

                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))

        except Exception as error:  # noqa: BLE001
            self.hook_error = error
            self.hook_ready.set()

        finally:
            if user32 is not None:
                for hook in (self.mouse_hook, self.keyboard_hook):
                    if hook:
                        try:
                            user32.UnhookWindowsHookEx(hook)
                        except Exception:
                            logger.exception("Failed to unhook Windows hook.")

            self.mouse_hook = None
            self.keyboard_hook = None
            self.mouse_callback = None
            self.keyboard_callback = None
            self.user32 = None
            self.running = False
            self.hook_ready.set()

    def stop(self) -> None:
        thread = self.hook_thread

        if thread is None:
            return

        self.running = False

        if thread.is_alive():
            if not self.message_queue_ready.wait(timeout=5):
                thread.join(timeout=5)
            else:
                user32 = ctypes.WinDLL(
                    "user32",
                    use_last_error=True,
                )

                user32.PostThreadMessageW.argtypes = [
                    wintypes.DWORD,
                    wintypes.UINT,
                    wintypes.WPARAM,
                    wintypes.LPARAM,
                ]
                user32.PostThreadMessageW.restype = wintypes.BOOL

                if self.hook_thread_id is not None:
                    result = user32.PostThreadMessageW(
                        self.hook_thread_id,
                        WM_QUIT,
                        0,
                        0,
                    )

                    if not result and thread.is_alive():
                        error = ctypes.get_last_error()
                        if error:
                            raise ctypes.WinError(error)

                if threading.current_thread() is not thread:
                    thread.join(timeout=5)

        if thread.is_alive():
            raise TimeoutError("Hook thread did not stop.")

        self.hook_thread = None
        self.hook_thread_id = None
        self.message_queue_ready.clear()
        self.hook_ready.clear()
        self.last_mouse_position = None
        self._forwarding = False
        self._anchor = None

    def _is_input_blocked(self) -> bool:
        if self.local_input_blocked is None:
            return False

        try:
            return bool(self.local_input_blocked())
        except Exception:
            logger.exception("Local input block check failed.")
            return False

    def _run_edge_switch(self, position) -> bool:
        if self.edge_switch_handler is None:
            return False

        try:
            return bool(self.edge_switch_handler(*position))
        except Exception:
            logger.exception("Edge switching callback error.")
            return False

    def _begin_forwarding(self) -> None:
        width = self.user32.GetSystemMetrics(SM_CXSCREEN)
        height = self.user32.GetSystemMetrics(SM_CYSCREEN)

        self._anchor = (width // 2, height // 2)
        self._forwarding = True
        self.last_mouse_position = None

        self.user32.SetCursorPos(*self._anchor)

    def _end_forwarding(self) -> None:
        self._forwarding = False
        self._anchor = None
        self.last_mouse_position = None

    def _forward_mouse_move(self, position) -> None:
        if not self._forwarding:
            self._begin_forwarding()
            return

        anchor_x, anchor_y = self._anchor

        dx = position[0] - anchor_x
        dy = position[1] - anchor_y

        if dx == 0 and dy == 0:
            return

        self.event_queue.put(MouseMove(dx, dy))
        self.user32.SetCursorPos(anchor_x, anchor_y)

    def _queue_mouse_event(self, wParam, mouse_info) -> None:
        if wParam in (0x0201, 0x0202):
            self.event_queue.put(
                MouseClick("left", wParam == 0x0201)
            )

        elif wParam in (0x0204, 0x0205):
            self.event_queue.put(
                MouseClick("right", wParam == 0x0204)
            )

        elif wParam in (0x0207, 0x0208):
            self.event_queue.put(
                MouseClick("middle", wParam == 0x0207)
            )

        elif wParam in (0x020A, 0x020E):
            wheel_delta = ctypes.c_short(
                (mouse_info.mouseData >> 16) & 0xFFFF
            ).value

            if wParam == 0x020A:
                self.event_queue.put(
                    ScrollEvent(0, wheel_delta / WHEEL_DELTA)
                )
            else:
                self.event_queue.put(
                    ScrollEvent(wheel_delta / WHEEL_DELTA, 0)
                )

    def _mouse_hook_callback(self, nCode, wParam, lParam):
        try:
            if nCode >= 0:
                mouse_info = ctypes.cast(
                    lParam,
                    ctypes.POINTER(MSLLHOOKSTRUCT),
                ).contents

                blocked = self._is_input_blocked()

                if not blocked and self._forwarding:
                    self._end_forwarding()

                current_position = (
                    mouse_info.pt.x,
                    mouse_info.pt.y,
                )

                if mouse_info.flags & LLMHF_INJECTED:
                    if wParam == WM_MOUSEMOVE:
                        if not blocked:
                            self.last_mouse_position = current_position
                            self._run_edge_switch(current_position)

                elif wParam == WM_MOUSEMOVE:
                    if blocked:
                        self._forward_mouse_move(current_position)
                        return 1

                    if self._run_edge_switch(current_position):
                        self.last_mouse_position = current_position
                        return 1

                    if self.last_mouse_position is not None:
                        dx = (
                            current_position[0]
                            - self.last_mouse_position[0]
                        )
                        dy = (
                            current_position[1]
                            - self.last_mouse_position[1]
                        )

                        if dx != 0 or dy != 0:
                            self.event_queue.put(
                                MouseMove(
                                    dx,
                                    dy,
                                    current_position[0],
                                    current_position[1],
                                )
                            )

                    self.last_mouse_position = current_position

                else:
                    self._queue_mouse_event(wParam, mouse_info)

                    if blocked:
                        return 1

        except Exception:
            # Exceptions must never escape a ctypes hook callback.
            logger.exception("Mouse hook callback error.")

        return self.user32.CallNextHookEx(
            self.mouse_hook,
            nCode,
            wParam,
            lParam,
        )

    def _keyboard_hook_callback(self, nCode, wParam, lParam):
        try:
            if nCode >= 0:
                key_info = ctypes.cast(
                    lParam,
                    ctypes.POINTER(KBDLLHOOKSTRUCT),
                ).contents

                injected_flags = (
                    LLKHF_INJECTED | LLKHF_LOWER_IL_INJECTED
                )

                if not key_info.flags & injected_flags:
                    if wParam in (0x0100, 0x0104):
                        pressed = True
                    elif wParam in (0x0101, 0x0105):
                        pressed = False
                    else:
                        pressed = None

                    if pressed is not None:
                        blocked = self._is_input_blocked()

                        media_key = WINDOWS_VK_TO_MEDIA_KEY_MAPPING.get(
                            key_info.vkCode
                        )

                        if media_key is not None:
                            key = HIDUsage(
                                HIDUsagePage.CONSUMER,
                                media_key.value,
                            )
                            self.event_queue.put(
                                KeyboardEvent(key, pressed)
                            )
                        else:
                            is_extended = bool(
                                key_info.flags & 0x01
                            )

                            key_code = WINDOWS_KEY_MAPPING.get(
                                (key_info.scanCode, is_extended)
                            )

                            if key_code is not None:
                                key = HIDUsage(
                                    HIDUsagePage.KEYBOARD_KEYPAD,
                                    key_code.value,
                                )
                                self.event_queue.put(
                                    KeyboardEvent(key, pressed)
                                )

                        if blocked:
                            return 1

        except Exception:
            # Exceptions must never escape a ctypes hook callback.
            logger.exception("Keyboard hook callback error.")

        return self.user32.CallNextHookEx(
            self.keyboard_hook,
            nCode,
            wParam,
            lParam,
        )

    def _install_hooks(self) -> None:
        user32 = self.user32
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int,
            HOOKPROC,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        user32.SetWindowsHookExW.restype = ctypes.c_void_p

        user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        user32.UnhookWindowsHookEx.restype = wintypes.BOOL

        user32.CallNextHookEx.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t

        user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        user32.SetCursorPos.restype = wintypes.BOOL

        user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        user32.GetSystemMetrics.restype = ctypes.c_int

        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = ctypes.c_void_p

        module_handle = kernel32.GetModuleHandleW(None)

        if not module_handle:
            raise ctypes.WinError(ctypes.get_last_error())

        self.mouse_callback = HOOKPROC(
            self._mouse_hook_callback
        )
        self.keyboard_callback = HOOKPROC(
            self._keyboard_hook_callback
        )

        self.mouse_hook = user32.SetWindowsHookExW(
            WH_MOUSE_LL,
            self.mouse_callback,
            module_handle,
            0,
        )

        if not self.mouse_hook:
            raise ctypes.WinError(ctypes.get_last_error())

        self.keyboard_hook = user32.SetWindowsHookExW(
            WH_KEYBOARD_LL,
            self.keyboard_callback,
            module_handle,
            0,
        )

        if not self.keyboard_hook:
            error = ctypes.get_last_error()

            user32.UnhookWindowsHookEx(self.mouse_hook)
            self.mouse_hook = None

            raise ctypes.WinError(error)


class WindowsInputInjector(InputInjector):
    def __init__(self):
        if not sys.platform.startswith("win"):
            raise OSError(
                "WindowsInputInjector is only available on Windows."
            )

        self.user32 = ctypes.WinDLL(
            "user32",
            use_last_error=True,
        )

        self.user32.SendInput.argtypes = [
            wintypes.UINT,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        ]
        self.user32.SendInput.restype = wintypes.UINT

        self.user32.GetSystemMetrics.argtypes = [
            ctypes.c_int
        ]
        self.user32.GetSystemMetrics.restype = ctypes.c_int

    @staticmethod
    def _validate_number(value, name: str) -> None:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise TypeError(
                f"{name} must be a finite number."
            )

    @staticmethod
    def _validate_pressed(pressed: bool) -> None:
        if not isinstance(pressed, bool):
            raise TypeError("pressed must be a bool.")

    def _send_input(self, input_data: INPUT) -> None:
        inputs = (INPUT * 1)(input_data)

        sent = self.user32.SendInput(
            1,
            inputs,
            ctypes.sizeof(INPUT),
        )

        if sent != 1:
            error = ctypes.get_last_error()

            if error:
                raise ctypes.WinError(error)

            raise OSError(
                "Windows failed to insert the input event."
            )

    def move_mouse(self, dx: float, dy: float) -> None:
        self._validate_number(dx, "dx")
        self._validate_number(dy, "dy")

        mouse_input = MOUSEINPUT(
            dx=round(dx),
            dy=round(dy),
            mouseData=0,
            dwFlags=MOUSEEVENTF_MOVE,
            time=0,
            dwExtraInfo=0,
        )

        input_data = INPUT(
            type=INPUT_MOUSE,
            data=INPUT_UNION(mi=mouse_input),
        )

        self._send_input(input_data)

    def move_mouse_to(self, x: int, y: int) -> None:
        if isinstance(x, bool) or not isinstance(x, int):
            raise TypeError("x must be an integer.")

        if isinstance(y, bool) or not isinstance(y, int):
            raise TypeError("y must be an integer.")

        origin_x = self.user32.GetSystemMetrics(
            SM_XVIRTUALSCREEN
        )
        origin_y = self.user32.GetSystemMetrics(
            SM_YVIRTUALSCREEN
        )

        width = self.user32.GetSystemMetrics(
            SM_CXVIRTUALSCREEN
        )
        height = self.user32.GetSystemMetrics(
            SM_CYVIRTUALSCREEN
        )

        if width <= 1 or height <= 1:
            raise RuntimeError(
                "Invalid virtual desktop dimensions."
            )

        if not origin_x <= x < origin_x + width:
            raise ValueError(
                "x is outside the virtual desktop."
            )

        if not origin_y <= y < origin_y + height:
            raise ValueError(
                "y is outside the virtual desktop."
            )

        absolute_x = round(
            (x - origin_x) * 65535 / (width - 1)
        )
        absolute_y = round(
            (y - origin_y) * 65535 / (height - 1)
        )

        mouse_input = MOUSEINPUT(
            dx=absolute_x,
            dy=absolute_y,
            mouseData=0,
            dwFlags=(
                MOUSEEVENTF_MOVE
                | MOUSEEVENTF_ABSOLUTE
                | MOUSEEVENTF_VIRTUALDESK
            ),
            time=0,
            dwExtraInfo=0,
        )

        input_data = INPUT(
            type=INPUT_MOUSE,
            data=INPUT_UNION(mi=mouse_input),
        )

        self._send_input(input_data)

    def click_mouse(self, button: str, pressed: bool) -> None:
        self._validate_pressed(pressed)

        button_flags = {
            "left": (
                MOUSEEVENTF_LEFTDOWN,
                MOUSEEVENTF_LEFTUP,
            ),
            "right": (
                MOUSEEVENTF_RIGHTDOWN,
                MOUSEEVENTF_RIGHTUP,
            ),
            "middle": (
                MOUSEEVENTF_MIDDLEDOWN,
                MOUSEEVENTF_MIDDLEUP,
            ),
        }

        if button not in button_flags:
            raise ValueError(
                f"Unsupported mouse button: {button}"
            )

        down_flag, up_flag = button_flags[button]

        mouse_input = MOUSEINPUT(
            dx=0,
            dy=0,
            mouseData=0,
            dwFlags=down_flag if pressed else up_flag,
            time=0,
            dwExtraInfo=0,
        )

        input_data = INPUT(
            type=INPUT_MOUSE,
            data=INPUT_UNION(mi=mouse_input),
        )

        self._send_input(input_data)

    def scroll(self, dx: float, dy: float) -> None:
        self._validate_number(dx, "dx")
        self._validate_number(dy, "dy")

        if dy:
            mouse_input = MOUSEINPUT(
                dx=0,
                dy=0,
                mouseData=round(dy * WHEEL_DELTA),
                dwFlags=MOUSEEVENTF_WHEEL,
                time=0,
                dwExtraInfo=0,
            )

            input_data = INPUT(
                type=INPUT_MOUSE,
                data=INPUT_UNION(mi=mouse_input),
            )

            self._send_input(input_data)

        if dx:
            mouse_input = MOUSEINPUT(
                dx=0,
                dy=0,
                mouseData=round(dx * WHEEL_DELTA),
                dwFlags=MOUSEEVENTF_HWHEEL,
                time=0,
                dwExtraInfo=0,
            )

            input_data = INPUT(
                type=INPUT_MOUSE,
                data=INPUT_UNION(mi=mouse_input),
            )

            self._send_input(input_data)

    def inject_media_key(
        self,
        key: HIDUsage,
        pressed: bool,
    ) -> None:
        if not isinstance(key, HIDUsage):
            raise TypeError("key must be an HIDUsage.")

        self._validate_pressed(pressed)

        if key.usage_page != HIDUsagePage.CONSUMER:
            raise ValueError(
                "Media keys must use the CONSUMER HID page."
            )

        try:
            consumer_key = ConsumerKeyCode(key.usage_id)
        except ValueError as error:
            raise ValueError(
                f"Unsupported consumer key: {key.usage_id}"
            ) from error

        virtual_key = WINDOWS_MEDIA_KEY_MAPPING.get(
            consumer_key
        )

        if virtual_key is None:
            raise ValueError(
                f"Unsupported media key: {consumer_key}"
            )

        flags = 0

        if not pressed:
            flags |= KEYEVENTF_KEYUP

        keyboard_input = KEYBDINPUT(
            wVk=virtual_key,
            wScan=0,
            dwFlags=flags,
            time=0,
            dwExtraInfo=0,
        )

        input_data = INPUT(
            type=INPUT_KEYBOARD,
            data=INPUT_UNION(ki=keyboard_input),
        )

        self._send_input(input_data)

    def press_key(self, key: HIDUsage, pressed: bool) -> None:
        if not isinstance(key, HIDUsage):
            raise TypeError("key must be an HIDUsage.")

        self._validate_pressed(pressed)

        if key.usage_page == HIDUsagePage.KEYBOARD_KEYPAD:
            try:
                key_code = KeyboardKeyCode(key.usage_id)
            except ValueError as error:
                raise ValueError(
                    f"Unsupported keyboard key: {key.usage_id}"
                ) from error

            mapping = HID_TO_WINDOWS_KEY_MAPPING.get(
                key_code
            )

            if mapping is None:
                raise ValueError(
                    f"Unsupported key: {key_code}"
                )

            scan_code, is_extended = mapping

            flags = KEYEVENTF_SCANCODE

            if is_extended:
                flags |= KEYEVENTF_EXTENDEDKEY

            if not pressed:
                flags |= KEYEVENTF_KEYUP

            keyboard_input = KEYBDINPUT(
                wVk=0,
                wScan=scan_code,
                dwFlags=flags,
                time=0,
                dwExtraInfo=0,
            )

            input_data = INPUT(
                type=INPUT_KEYBOARD,
                data=INPUT_UNION(ki=keyboard_input),
            )

            self._send_input(input_data)

        elif key.usage_page == HIDUsagePage.CONSUMER:
            self.inject_media_key(key, pressed)

        else:
            raise ValueError(
                f"Unsupported HID usage page: {key.usage_page}"
            )

    def inject(self, event: BaseEvent) -> None:
        if not isinstance(event, BaseEvent):
            raise TypeError(
                "event must be an instance of BaseEvent."
            )

        if isinstance(event, MouseMove):
            self.move_mouse(event.dx, event.dy)

        elif isinstance(event, MouseClick):
            self.click_mouse(
                event.button,
                event.pressed,
            )

        elif isinstance(event, ScrollEvent):
            self.scroll(event.dx, event.dy)

        elif isinstance(event, KeyboardEvent):
            self.press_key(
                event.key,
                event.pressed,
            )

        else:
            raise TypeError(
                f"Unsupported event type: {type(event).__name__}"
            )