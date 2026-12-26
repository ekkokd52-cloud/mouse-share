from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from mouseshare.core.events import MouseMove
from mouseshare.input.platforms import macos


@pytest.fixture
def capture(monkeypatch):
    fake_quartz = SimpleNamespace(
        kCGEventMouseMoved=1,
        kCGEventLeftMouseDragged=2,
        kCGEventRightMouseDragged=3,
        kCGEventOtherMouseDragged=4,

        kCGEventLeftMouseDown=5,
        kCGEventLeftMouseUp=6,
        kCGEventRightMouseDown=7,
        kCGEventRightMouseUp=8,
        kCGEventOtherMouseDown=9,
        kCGEventOtherMouseUp=10,

        kCGEventScrollWheel=11,
        kCGEventKeyDown=12,
        kCGEventKeyUp=13,

        kCGEventSourceUserData=14,
        kCGMouseEventButtonNumber=15,
        kCGScrollWheelEventPointDeltaAxis1=16,
        kCGScrollWheelEventPointDeltaAxis2=17,
        kCGKeyboardEventKeycode=18,

        kCGEventFlagsChanged=19,
        kCGEventTapDisabledByTimeout=20,
        kCGEventTapDisabledByUserInput=21,
        kCGMouseEventDeltaX=22,
        kCGMouseEventDeltaY=23,

        CGEventGetLocation=Mock(return_value=(100, 100)),
        CGEventGetIntegerValueField=Mock(return_value=0),
        CGEventTapEnable=Mock(),
        CGAssociateMouseAndMouseCursorPosition=Mock(),
    )

    monkeypatch.setattr(macos, "Quartz", fake_quartz)

    instance = macos.MacOSInputCapture.__new__(
        macos.MacOSInputCapture
    )

    instance.event_queue = __import__("queue").Queue()
    instance.previous_mouse_position = None
    instance.mouse_position_initialized = False
    instance.edge_switch_handler = None
    instance.local_input_blocked = None
    instance.event_tap = None

    return instance


def test_first_mouse_event_initializes_position(capture):
    event = Mock()

    result = capture.event_callback(
        None,
        1,
        event,
        None,
    )

    assert result is event
    assert capture.previous_mouse_position == (100, 100)
    assert capture.mouse_position_initialized is True
    assert capture.event_queue.empty()


def test_mouse_move_captures_delta_and_absolute_position(
    capture,
    monkeypatch,
):
    capture.previous_mouse_position = (100, 100)
    capture.mouse_position_initialized = True

    monkeypatch.setattr(
        macos.Quartz,
        "CGEventGetLocation",
        Mock(return_value=(120, 115)),
    )

    event = Mock()

    capture.event_callback(
        None,
        macos.Quartz.kCGEventMouseMoved,
        event,
        None,
    )

    captured_event = capture.event_queue.get_nowait()

    assert captured_event == MouseMove(20, 15, 120, 115)
    assert capture.previous_mouse_position == (120, 115)


@pytest.mark.parametrize(
    "event_type",
    [
        1,
        2,
        3,
        4,
    ],
)
def test_mouse_movement_events_are_captured(
    capture,
    monkeypatch,
    event_type,
):
    capture.previous_mouse_position = (100, 100)
    capture.mouse_position_initialized = True

    monkeypatch.setattr(
        macos.Quartz,
        "CGEventGetLocation",
        Mock(return_value=(110, 105)),
    )

    capture.event_callback(
        None,
        event_type,
        Mock(),
        None,
    )

    assert capture.event_queue.get_nowait() == MouseMove(
        10,
        5,
        110,
        105,
    )


def test_mouse_move_with_no_position_change_does_not_create_event(
    capture,
):
    capture.previous_mouse_position = (100, 100)
    capture.mouse_position_initialized = True

    macos.Quartz.CGEventGetLocation.return_value = (100, 100)

    capture.event_callback(
        None,
        macos.Quartz.kCGEventMouseMoved,
        Mock(),
        None,
    )

    assert capture.event_queue.empty()


def test_blocked_mouse_move_forwards_delta_and_swallows_event(
    capture,
):
    capture.local_input_blocked = lambda: True

    def field(event, name):
        return {22: 7, 23: -3}.get(name, 0)

    macos.Quartz.CGEventGetIntegerValueField.side_effect = field

    result = capture.event_callback(None, 1, Mock(), None)

    assert result is None
    assert capture.event_queue.get_nowait() == MouseMove(7, -3)
    macos.Quartz.CGAssociateMouseAndMouseCursorPosition.assert_called_once_with(
        False
    )


def test_blocked_key_event_is_swallowed(capture):
    capture.local_input_blocked = lambda: True

    assert capture.event_callback(None, 12, Mock(), None) is None


def test_unblocked_restores_cursor_association(capture):
    blocked = {"value": True}
    capture.local_input_blocked = lambda: blocked["value"]

    capture.event_callback(None, 1, Mock(), None)

    blocked["value"] = False
    event = Mock()

    assert capture.event_callback(None, 1, event, None) is event

    calls = (
        macos.Quartz.CGAssociateMouseAndMouseCursorPosition.call_args_list
    )

    assert [call.args[0] for call in calls] == [False, True]


def test_injected_mouse_move_triggers_edge_switch_without_forwarding(
    capture,
):
    handler = Mock(return_value=False)
    capture.edge_switch_handler = handler

    macos.Quartz.CGEventGetIntegerValueField.return_value = (
        macos.INJECTED_EVENT_MARKER
    )

    event = Mock()

    assert capture.event_callback(None, 1, event, None) is event
    handler.assert_called_once_with(100, 100)
    assert capture.event_queue.empty()


def test_event_tap_is_reenabled_after_timeout(capture):
    capture.event_tap = object()
    event = Mock()

    assert capture.event_callback(None, 20, event, None) is event

    macos.Quartz.CGEventTapEnable.assert_called_once_with(
        capture.event_tap,
        True,
    )
