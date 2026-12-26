import ctypes
from unittest.mock import MagicMock, Mock

import pytest

from mouseshare.core.events import (
    ConnectionFailed,
    KeyboardEvent,
    MouseClick,
    MouseMove,
    ScrollEvent,
)
from mouseshare.core.key_codes import ConsumerKeyCode
from mouseshare.input.platforms.windows import (
    HID_TO_WINDOWS_KEY_MAPPING,
    INPUT,
    INPUT_KEYBOARD,
    INPUT_MOUSE,
    KEYEVENTF_KEYUP,
    KEYEVENTF_SCANCODE,
    MOUSEEVENTF_HWHEEL,
    MOUSEEVENTF_LEFTDOWN,
    MOUSEEVENTF_LEFTUP,
    MOUSEEVENTF_MIDDLEDOWN,
    MOUSEEVENTF_MIDDLEUP,
    MOUSEEVENTF_MOVE,
    MOUSEEVENTF_RIGHTDOWN,
    MOUSEEVENTF_RIGHTUP,
    MOUSEEVENTF_WHEEL,
    WINDOWS_KEY_MAPPING,
    WINDOWS_MEDIA_KEY_MAPPING,
    WINDOWS_VK_TO_MEDIA_KEY_MAPPING,
    HIDUsage,
    HIDUsagePage,
    KeyboardKeyCode,
    WindowsInputInjector,
)


def test_windows_media_mapping_contains_play():
    assert WINDOWS_MEDIA_KEY_MAPPING[ConsumerKeyCode.PLAY] == 0xFA


def test_windows_media_mapping_reverse_is_correct():
    for consumer_key, virtual_key in WINDOWS_MEDIA_KEY_MAPPING.items():
        assert WINDOWS_VK_TO_MEDIA_KEY_MAPPING[virtual_key] == consumer_key


def test_windows_media_mapping_has_no_duplicate_virtual_keys():
    virtual_keys = list(WINDOWS_MEDIA_KEY_MAPPING.values())

    assert len(virtual_keys) == len(set(virtual_keys))


def test_windows_media_mapping_is_complete_in_reverse():
    assert len(WINDOWS_MEDIA_KEY_MAPPING) == len(WINDOWS_VK_TO_MEDIA_KEY_MAPPING)


def test_windows_key_mapping_has_no_duplicate_hid_keys():
    hid_keys = list(WINDOWS_KEY_MAPPING.values())

    assert len(hid_keys) == len(set(hid_keys))


def test_windows_key_mapping_reverse_is_correct():
    for scan_code, hid_key in WINDOWS_KEY_MAPPING.items():
        assert HID_TO_WINDOWS_KEY_MAPPING[hid_key] == scan_code


def test_windows_key_mapping_has_same_number_of_entries():
    assert len(WINDOWS_KEY_MAPPING) == len(HID_TO_WINDOWS_KEY_MAPPING)


def test_keyboard_hook_ignores_injected_events():
    from mouseshare.input.platforms.windows import (
        KBDLLHOOKSTRUCT,
        LLKHF_INJECTED,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.keyboard_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    key_info = KBDLLHOOKSTRUCT()
    key_info.flags = LLKHF_INJECTED

    callback_data = ctypes.pointer(key_info)

    capture._keyboard_hook_callback(
        0,
        0x0100,
        ctypes.cast(callback_data, ctypes.c_void_p).value,
    )

    capture.event_queue.put.assert_not_called()
    capture.user32.CallNextHookEx.assert_called_once()


def test_keyboard_hook_captures_key_down():
    from mouseshare.core.events import KeyboardEvent
    from mouseshare.core.key_codes import (
        HIDUsage,
        HIDUsagePage,
        KeyboardKeyCode,
    )
    from mouseshare.input.platforms.windows import (
        KBDLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.keyboard_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    key_info = KBDLLHOOKSTRUCT()
    key_info.vkCode = 0x41
    key_info.scanCode = 0x1E
    key_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(key_info),
        ctypes.c_void_p,
    ).value

    capture._keyboard_hook_callback(
        0,
        0x0100,
        callback_data,
    )

    capture.event_queue.put.assert_called_once_with(
        KeyboardEvent(
            HIDUsage(
                HIDUsagePage.KEYBOARD_KEYPAD,
                KeyboardKeyCode.KEY_A.value,
            ),
            True,
        )
    )


def test_keyboard_hook_captures_key_up():
    from mouseshare.core.events import KeyboardEvent
    from mouseshare.core.key_codes import (
        HIDUsage,
        HIDUsagePage,
        KeyboardKeyCode,
    )
    from mouseshare.input.platforms.windows import (
        KBDLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.keyboard_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    key_info = KBDLLHOOKSTRUCT()
    key_info.vkCode = 0x41
    key_info.scanCode = 0x1E
    key_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(key_info),
        ctypes.c_void_p,
    ).value

    capture._keyboard_hook_callback(
        0,
        0x0101,
        callback_data,
    )

    capture.event_queue.put.assert_called_once_with(
        KeyboardEvent(
            HIDUsage(
                HIDUsagePage.KEYBOARD_KEYPAD,
                KeyboardKeyCode.KEY_A.value,
            ),
            False,
        )
    )


def test_keyboard_hook_captures_media_key_up():
    from mouseshare.core.events import KeyboardEvent
    from mouseshare.core.key_codes import (
        ConsumerKeyCode,
        HIDUsage,
        HIDUsagePage,
    )
    from mouseshare.input.platforms.windows import (
        KBDLLHOOKSTRUCT,
        VK_VOLUME_UP,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.keyboard_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    key_info = KBDLLHOOKSTRUCT()
    key_info.vkCode = VK_VOLUME_UP
    key_info.scanCode = 0
    key_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(key_info),
        ctypes.c_void_p,
    ).value

    capture._keyboard_hook_callback(
        0,
        0x0101,
        callback_data,
    )

    capture.event_queue.put.assert_called_once_with(
        KeyboardEvent(
            HIDUsage(
                HIDUsagePage.CONSUMER,
                ConsumerKeyCode.VOLUME_INCREMENT.value,
            ),
            False,
        )
    )


def test_keyboard_hook_captures_media_key():
    from mouseshare.core.events import KeyboardEvent
    from mouseshare.core.key_codes import (
        ConsumerKeyCode,
        HIDUsage,
        HIDUsagePage,
    )
    from mouseshare.input.platforms.windows import (
        KBDLLHOOKSTRUCT,
        VK_VOLUME_UP,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.keyboard_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    key_info = KBDLLHOOKSTRUCT()
    key_info.vkCode = VK_VOLUME_UP
    key_info.scanCode = 0
    key_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(key_info),
        ctypes.c_void_p,
    ).value

    capture._keyboard_hook_callback(
        0,
        0x0100,
        callback_data,
    )

    capture.event_queue.put.assert_called_once_with(
        KeyboardEvent(
            HIDUsage(
                HIDUsagePage.CONSUMER,
                ConsumerKeyCode.VOLUME_INCREMENT.value,
            ),
            True,
        )
    )


def test_keyboard_hook_captures_extended_key():
    from mouseshare.core.events import KeyboardEvent
    from mouseshare.core.key_codes import (
        HIDUsage,
        HIDUsagePage,
        KeyboardKeyCode,
    )
    from mouseshare.input.platforms.windows import (
        KBDLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.keyboard_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    key_info = KBDLLHOOKSTRUCT()
    key_info.vkCode = 0x25
    key_info.scanCode = 0x4B
    key_info.flags = 0x01

    callback_data = ctypes.cast(
        ctypes.pointer(key_info),
        ctypes.c_void_p,
    ).value

    capture._keyboard_hook_callback(
        0,
        0x0100,
        callback_data,
    )

    capture.event_queue.put.assert_called_once_with(
        KeyboardEvent(
            HIDUsage(
                HIDUsagePage.KEYBOARD_KEYPAD,
                KeyboardKeyCode.KEY_LEFT_ARROW.value,
            ),
            True,
        )
    )


def test_mouse_hook_captures_mouse_move():
    from mouseshare.core.events import MouseMove
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()
    capture.last_mouse_position = (100, 100)
    capture.edge_switch_handler = None

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.pt.x = 120
    mouse_info.pt.y = 115
    mouse_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(
        0,
        0x0200,
        callback_data,
    )

    print("Last position:", capture.last_mouse_position)
    print("Queue calls:", capture.event_queue.put.call_args_list)

    capture.event_queue.put.assert_called_once_with(
        MouseMove(20, 15, 120, 115)
    )

    assert capture.last_mouse_position == (120, 115)


def test_mouse_hook_captures_left_click():
    from mouseshare.core.events import MouseClick
    from mouseshare.input.platforms.windows import (
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    from mouseshare.input.platforms.windows import MSLLHOOKSTRUCT

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x0201, callback_data)

    capture.event_queue.put.assert_called_once_with(MouseClick("left", True))


def test_mouse_hook_captures_left_click_release():
    from mouseshare.core.events import MouseClick
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x0202, callback_data)

    capture.event_queue.put.assert_called_once_with(MouseClick("left", False))


def test_mouse_hook_captures_right_click():
    from mouseshare.core.events import MouseClick
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x0204, callback_data)

    capture.event_queue.put.assert_called_once_with(MouseClick("right", True))


def test_mouse_hook_captures_right_click_release():
    from mouseshare.core.events import MouseClick
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x0205, callback_data)

    capture.event_queue.put.assert_called_once_with(MouseClick("right", False))


def test_mouse_hook_captures_middle_click():
    from mouseshare.core.events import MouseClick
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x0207, callback_data)

    capture.event_queue.put.assert_called_once_with(MouseClick("middle", True))


def test_mouse_hook_captures_middle_click_release():
    from mouseshare.core.events import MouseClick
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x0208, callback_data)

    capture.event_queue.put.assert_called_once_with(MouseClick("middle", False))


def test_mouse_hook_captures_vertical_scroll():
    from mouseshare.core.events import ScrollEvent
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0
    mouse_info.mouseData = 120 << 16

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x020A, callback_data)

    capture.event_queue.put.assert_called_once_with(ScrollEvent(0, 1))


def test_mouse_hook_captures_horizontal_scroll():
    from mouseshare.core.events import ScrollEvent
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0
    mouse_info.mouseData = 120 << 16

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x020E, callback_data)

    capture.event_queue.put.assert_called_once_with(ScrollEvent(1, 0))


def test_mouse_hook_captures_negative_vertical_scroll():
    from mouseshare.core.events import ScrollEvent
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0
    mouse_info.mouseData = (-120 & 0xFFFF) << 16

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x020A, callback_data)

    capture.event_queue.put.assert_called_once_with(ScrollEvent(0, -1))


def test_mouse_hook_captures_negative_horizontal_scroll():
    from mouseshare.core.events import ScrollEvent
    from mouseshare.input.platforms.windows import (
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = 0
    mouse_info.mouseData = (-120 & 0xFFFF) << 16

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x020E, callback_data)

    capture.event_queue.put.assert_called_once_with(ScrollEvent(-1, 0))


def test_mouse_hook_ignores_injected_mouse_move():
    from mouseshare.input.platforms.windows import (
        LLMHF_INJECTED,
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()
    capture.last_mouse_position = (100, 100)

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.pt.x = 150
    mouse_info.pt.y = 150
    mouse_info.flags = LLMHF_INJECTED

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x0200, callback_data)

    capture.event_queue.put.assert_not_called()
    assert capture.last_mouse_position == (150, 150)


def test_mouse_hook_ignores_injected_mouse_click():
    from mouseshare.input.platforms.windows import (
        LLMHF_INJECTED,
        MSLLHOOKSTRUCT,
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()
    capture.last_mouse_position = None

    mouse_info = MSLLHOOKSTRUCT()
    mouse_info.flags = LLMHF_INJECTED

    callback_data = ctypes.cast(
        ctypes.pointer(mouse_info),
        ctypes.c_void_p,
    ).value

    capture._mouse_hook_callback(0, 0x0201, callback_data)

    capture.event_queue.put.assert_not_called()


def test_mouse_hook_ignores_negative_ncode():
    from mouseshare.input.platforms.windows import (
        WindowsInputCapture,
    )

    capture = WindowsInputCapture.__new__(WindowsInputCapture)
    capture.mouse_hook = None
    capture.user32 = Mock()
    capture.event_queue = Mock()

    capture._mouse_hook_callback(-1, 0x0201, 0)

    capture.event_queue.put.assert_not_called()
    capture.user32.CallNextHookEx.assert_called_once_with(None, -1, 0x0201, 0)


def test_injector_moves_mouse():
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector._send_input = MagicMock()

    injector.move_mouse(15, -10)

    injector._send_input.assert_called_once()

    input_data = injector._send_input.call_args.args[0]

    assert input_data.type == INPUT_MOUSE
    assert input_data.data.mi.dx == 15
    assert input_data.data.mi.dy == -10
    assert input_data.data.mi.dwFlags == MOUSEEVENTF_MOVE


@pytest.mark.parametrize(
    ("button", "pressed", "expected_flag"),
    [
        ("left", True, MOUSEEVENTF_LEFTDOWN),
        ("left", False, MOUSEEVENTF_LEFTUP),
        ("right", True, MOUSEEVENTF_RIGHTDOWN),
        ("right", False, MOUSEEVENTF_RIGHTUP),
        ("middle", True, MOUSEEVENTF_MIDDLEDOWN),
        ("middle", False, MOUSEEVENTF_MIDDLEUP),
    ],
)
def test_injector_clicks_mouse(button, pressed, expected_flag):
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector._send_input = MagicMock()

    injector.click_mouse(button, pressed)

    injector._send_input.assert_called_once()

    input_data = injector._send_input.call_args.args[0]

    assert input_data.type == INPUT_MOUSE
    assert input_data.data.mi.dwFlags == expected_flag


@pytest.mark.parametrize(
    ("dx", "dy", "expected_flag", "expected_delta"),
    [
        (0, 1, MOUSEEVENTF_WHEEL, 120),
        (0, -1, MOUSEEVENTF_WHEEL, -120),
        (1, 0, MOUSEEVENTF_HWHEEL, 120),
        (-1, 0, MOUSEEVENTF_HWHEEL, -120),
    ],
)
def test_injector_scrolls_mouse(dx, dy, expected_flag, expected_delta):
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector._send_input = MagicMock()

    injector.scroll(dx, dy)

    injector._send_input.assert_called_once()

    input_data = injector._send_input.call_args.args[0]

    assert input_data.type == INPUT_MOUSE
    assert input_data.data.mi.dwFlags == expected_flag

    actual_delta = ctypes.c_int32(input_data.data.mi.mouseData).value

    assert actual_delta == expected_delta


@pytest.mark.parametrize(
    ("pressed", "expected_key_up"),
    [
        (True, False),
        (False, True),
    ],
)
def test_injector_presses_keyboard_key(pressed, expected_key_up):
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector._send_input = MagicMock()

    key = HIDUsage(
        HIDUsagePage.KEYBOARD_KEYPAD,
        KeyboardKeyCode.KEY_A.value,
    )

    injector.press_key(key, pressed)

    injector._send_input.assert_called_once()

    input_data = injector._send_input.call_args.args[0]
    keyboard_input = input_data.data.ki

    assert input_data.type == INPUT_KEYBOARD
    assert keyboard_input.wVk == 0
    assert keyboard_input.wScan == HID_TO_WINDOWS_KEY_MAPPING[KeyboardKeyCode.KEY_A][0]
    assert keyboard_input.dwFlags & KEYEVENTF_SCANCODE

    assert bool(keyboard_input.dwFlags & KEYEVENTF_KEYUP) == expected_key_up


@pytest.mark.parametrize(
    ("pressed", "expected_flags"),
    [
        (True, 0),
        (False, KEYEVENTF_KEYUP),
    ],
)
def test_injector_presses_media_key(pressed, expected_flags):
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector._send_input = MagicMock()

    key = HIDUsage(
        HIDUsagePage.CONSUMER,
        ConsumerKeyCode.VOLUME_INCREMENT.value,
    )

    injector.press_key(key, pressed)

    injector._send_input.assert_called_once()

    input_data = injector._send_input.call_args.args[0]
    keyboard_input = input_data.data.ki

    assert input_data.type == INPUT_KEYBOARD
    assert (
        keyboard_input.wVk
        == WINDOWS_MEDIA_KEY_MAPPING[ConsumerKeyCode.VOLUME_INCREMENT]
    )
    assert keyboard_input.dwFlags == expected_flags


def test_injector_raises_error_when_send_input_fails(monkeypatch):
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector.user32 = MagicMock()
    injector.user32.SendInput.return_value = 0

    monkeypatch.setattr(
        ctypes,
        "get_last_error",
        lambda: 0,
        raising=False,
    )

    with pytest.raises(OSError, match="Windows failed to insert the input event."):
        injector._send_input(INPUT())


def test_injector_dispatches_mouse_move(monkeypatch):
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector.move_mouse = MagicMock()

    event = MouseMove(5, -3)
    injector.inject(event)

    injector.move_mouse.assert_called_once_with(5, -3)


@pytest.mark.parametrize(
    ("button", "pressed"),
    [
        ("left", True),
        ("left", False),
        ("right", True),
        ("right", False),
        ("middle", True),
        ("middle", False),
    ],
)
def test_injector_dispatches_mouse_click(button, pressed):
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector.click_mouse = MagicMock()

    event = MouseClick(button, pressed)
    injector.inject(event)

    injector.click_mouse.assert_called_once_with(button, pressed)


@pytest.mark.parametrize(
    ("dx", "dy"),
    [
        (0, 1),
        (0, -1),
        (1, 0),
        (-1, 0),
        (2, -3),
    ],
)
def test_injector_dispatches_scroll_event(dx, dy):
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector.scroll = MagicMock()

    event = ScrollEvent(dx, dy)
    injector.inject(event)

    injector.scroll.assert_called_once_with(dx, dy)


def test_injector_dispatches_keyboard_event():
    injector = WindowsInputInjector.__new__(WindowsInputInjector)
    injector.press_key = MagicMock()

    key = HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_A.value)
    event = KeyboardEvent(key, True)

    injector.inject(event)

    injector.press_key.assert_called_once_with(key, True)


def test_injector_raises_error_for_unsupported_event():
    injector = WindowsInputInjector.__new__(WindowsInputInjector)

    with pytest.raises(TypeError):
        injector.inject(ConnectionFailed("Connection lost"))


def test_injector_raises_error_for_unsupported_hid_page():
    injector = WindowsInputInjector.__new__(WindowsInputInjector)

    key = HIDUsage(HIDUsagePage.GENERIC_DESKTOP, 0x01)

    with pytest.raises(ValueError):
        injector.press_key(key, True)