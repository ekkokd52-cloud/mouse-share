from dataclasses import FrozenInstanceError
from unittest.mock import MagicMock

import pytest

from mouseshare.core.actions import (
    BaseAction,
    ConnectAction,
    DisconnectAction,
    StartSharingAction,
    StopSharingAction,
)
from mouseshare.core.controller import CoreController
from mouseshare.core.events import (
    BaseEvent,
    ConnectionFailed,
    KeyboardEvent,
    MouseClick,
    MouseMove,
    ScrollEvent,
)
from mouseshare.core.key_codes import (
    ConsumerKeyCode,
    HIDUsage,
    HIDUsagePage,
    KeyboardKeyCode,
)


class TestBaseEvent:

    def test_base_event_can_be_created(self):
        event = BaseEvent()

        assert isinstance(event, BaseEvent)


class TestMouseMove:

    def test_creates_mouse_move(self):
        event = MouseMove(dx=10.5, dy=-5.5)

        assert event.dx == 10.5
        assert event.dy == -5.5
        assert event.x is None
        assert event.y is None

    def test_accepts_absolute_coordinates(self):
        event = MouseMove(
            dx=10,
            dy=20,
            x=500,
            y=300,
        )

        assert event.x == 500
        assert event.y == 300

    def test_is_base_event(self):
        assert isinstance(MouseMove(1, 2), BaseEvent)

    def test_is_immutable(self):
        event = MouseMove(1, 2)

        with pytest.raises(FrozenInstanceError):
            event.dx = 10


class TestMouseClick:

    def test_creates_mouse_click(self):
        event = MouseClick(
            button="left",
            pressed=True,
        )

        assert event.button == "left"
        assert event.pressed is True

    def test_accepts_released_state(self):
        event = MouseClick(
            button="right",
            pressed=False,
        )

        assert event.pressed is False

    def test_is_base_event(self):
        assert isinstance(
            MouseClick("left", True),
            BaseEvent,
        )

    def test_is_immutable(self):
        event = MouseClick("left", True)

        with pytest.raises(FrozenInstanceError):
            event.pressed = False


class TestKeyboardEvent:

    def test_creates_keyboard_event(self):
        key = HIDUsage(
            HIDUsagePage.KEYBOARD_KEYPAD,
            KeyboardKeyCode.KEY_A.value,
        )

        event = KeyboardEvent(
            key=key,
            pressed=True,
        )

        assert event.key == key
        assert event.pressed is True

    def test_accepts_released_state(self):
        key = HIDUsage(
            HIDUsagePage.KEYBOARD_KEYPAD,
            KeyboardKeyCode.KEY_A.value,
        )

        event = KeyboardEvent(key, False)

        assert event.pressed is False

    def test_is_base_event(self):
        key = HIDUsage(
            HIDUsagePage.KEYBOARD_KEYPAD,
            KeyboardKeyCode.KEY_A.value,
        )

        assert isinstance(
            KeyboardEvent(key, True),
            BaseEvent,
        )

    def test_is_immutable(self):
        key = HIDUsage(
            HIDUsagePage.KEYBOARD_KEYPAD,
            KeyboardKeyCode.KEY_A.value,
        )

        event = KeyboardEvent(key, True)

        with pytest.raises(FrozenInstanceError):
            event.pressed = False


class TestScrollEvent:

    def test_creates_scroll_event(self):
        event = ScrollEvent(dx=2.5, dy=-3.5)

        assert event.dx == 2.5
        assert event.dy == -3.5

    def test_is_base_event(self):
        assert isinstance(ScrollEvent(1, 2), BaseEvent)

    def test_is_immutable(self):
        event = ScrollEvent(1, 2)

        with pytest.raises(FrozenInstanceError):
            event.dx = 5


class TestConnectionFailed:

    def test_creates_connection_failed_event(self):
        event = ConnectionFailed(
            error_message="Connection refused."
        )

        assert event.error_message == "Connection refused."

    def test_is_base_event(self):
        event = ConnectionFailed("Connection failed.")

        assert isinstance(event, BaseEvent)

    def test_is_immutable(self):
        event = ConnectionFailed("Connection failed.")

        with pytest.raises(FrozenInstanceError):
            event.error_message = "Another error."


class TestBaseAction:

    def test_base_action_can_be_created(self):
        action = BaseAction()

        assert isinstance(action, BaseAction)


class TestConnectAction:

    def test_creates_connect_action(self):
        action = ConnectAction(
            device_id="device-1",
            host="192.168.1.10",
            port=5000,
        )

        assert action.device_id == "device-1"
        assert action.host == "192.168.1.10"
        assert action.port == 5000

    def test_is_base_action(self):
        action = ConnectAction("device-1", "localhost", 5000)

        assert isinstance(action, BaseAction)

    def test_is_immutable(self):
        action = ConnectAction("device-1", "localhost", 5000)

        with pytest.raises(FrozenInstanceError):
            action.port = 6000


class TestDisconnectAction:

    def test_creates_disconnect_action(self):
        action = DisconnectAction("device-1")

        assert action.device_id == "device-1"

    def test_is_base_action(self):
        assert isinstance(
            DisconnectAction("device-1"),
            BaseAction,
        )

    def test_is_immutable(self):
        action = DisconnectAction("device-1")

        with pytest.raises(FrozenInstanceError):
            action.device_id = "device-2"


class TestStartSharingAction:

    def test_creates_start_sharing_action(self):
        action = StartSharingAction("device-1")

        assert action.device_id == "device-1"

    def test_is_base_action(self):
        assert isinstance(
            StartSharingAction("device-1"),
            BaseAction,
        )

    def test_is_immutable(self):
        action = StartSharingAction("device-1")

        with pytest.raises(FrozenInstanceError):
            action.device_id = "device-2"


class TestStopSharingAction:

    def test_creates_stop_sharing_action(self):
        action = StopSharingAction("device-1")

        assert action.device_id == "device-1"

    def test_is_base_action(self):
        assert isinstance(
            StopSharingAction("device-1"),
            BaseAction,
        )

    def test_is_immutable(self):
        action = StopSharingAction("device-1")

        with pytest.raises(FrozenInstanceError):
            action.device_id = "device-2"


class TestHIDUsagePage:

    def test_usage_page_values(self):
        assert HIDUsagePage.GENERIC_DESKTOP.value == 0x01
        assert HIDUsagePage.KEYBOARD_KEYPAD.value == 0x07
        assert HIDUsagePage.CONSUMER.value == 0x0C


class TestKeyboardKeyCode:

    def test_letter_key_values(self):
        assert KeyboardKeyCode.KEY_A.value == 0x04
        assert KeyboardKeyCode.KEY_Z.value == 0x1D

    def test_number_key_values(self):
        assert KeyboardKeyCode.KEY_1.value == 0x1E
        assert KeyboardKeyCode.KEY_0.value == 0x27

    def test_function_key_values(self):
        assert KeyboardKeyCode.KEY_F1.value == 0x3A
        assert KeyboardKeyCode.KEY_F12.value == 0x45
        assert KeyboardKeyCode.KEY_F24.value == 0x73

    def test_modifier_key_values(self):
        assert KeyboardKeyCode.LEFT_CONTROL.value == 0xE0
        assert KeyboardKeyCode.LEFT_SHIFT.value == 0xE1
        assert KeyboardKeyCode.RIGHT_CONTROL.value == 0xE4
        assert KeyboardKeyCode.RIGHT_GUI.value == 0xE7


class TestConsumerKeyCode:

    def test_media_key_values(self):
        assert ConsumerKeyCode.PLAY.value == 0xB0
        assert ConsumerKeyCode.PAUSE.value == 0xB1
        assert ConsumerKeyCode.PLAY_PAUSE.value == 0xCD

    def test_audio_key_values(self):
        assert ConsumerKeyCode.MUTE.value == 0xE2
        assert ConsumerKeyCode.VOLUME_INCREMENT.value == 0xE9
        assert ConsumerKeyCode.VOLUME_DECREMENT.value == 0xEA

    def test_browser_key_values(self):
        assert ConsumerKeyCode.AC_HOME.value == 0x223
        assert ConsumerKeyCode.AC_BACK.value == 0x224
        assert ConsumerKeyCode.AC_FORWARD.value == 0x225


class TestHIDUsage:

    def test_creates_hid_usage(self):
        usage = HIDUsage(
            HIDUsagePage.KEYBOARD_KEYPAD,
            KeyboardKeyCode.KEY_A.value,
        )

        assert usage.usage_page == HIDUsagePage.KEYBOARD_KEYPAD
        assert usage.usage_id == 0x04

    def test_accepts_consumer_usage(self):
        usage = HIDUsage(
            HIDUsagePage.CONSUMER,
            ConsumerKeyCode.PLAY_PAUSE.value,
        )

        assert usage.usage_page == HIDUsagePage.CONSUMER
        assert usage.usage_id == 0xCD

    def test_is_immutable(self):
        usage = HIDUsage(
            HIDUsagePage.KEYBOARD_KEYPAD,
            0x04,
        )

        with pytest.raises(FrozenInstanceError):
            usage.usage_id = 0x05


class TestCoreController:

    def setup_method(self):
        self.connection = MagicMock()
        self.security = MagicMock()
        self.input_capture = MagicMock()
        self.input_injector = MagicMock()
        self.publisher = MagicMock()

        self.controller = CoreController(
            connection=self.connection,
            security=self.security,
            input_capture=self.input_capture,
            input_injector=self.input_injector,
            publisher=self.publisher,
        )

    def test_stores_dependencies(self):
        assert self.controller.connection_manager is self.connection
        assert self.controller.security is self.security
        assert self.controller.input_capture is self.input_capture
        assert self.controller.input_injector is self.input_injector
        assert self.controller.event_publisher is self.publisher

    def test_connect_action_calls_connection_manager(self):
        action = ConnectAction(
            device_id="device-1",
            host="192.168.1.10",
            port=5000,
        )

        self.controller.dispatch_action(action)

        self.connection.connect.assert_called_once_with(
            device_id="device-1",
            host="192.168.1.10",
            port=5000,
        )

    def test_connect_action_publishes_connection_failure(self):
        self.connection.connect.side_effect = OSError(
            "Connection refused."
        )

        action = ConnectAction(
            device_id="device-1",
            host="localhost",
            port=5000,
        )

        self.controller.dispatch_action(action)

        self.publisher.publish.assert_called_once_with(
            ConnectionFailed(
                error_message="Connection refused."
            )
        )

    def test_receive_action_dispatches_action(self):
        action = ConnectAction(
            device_id="device-1",
            host="localhost",
            port=5000,
        )

        self.controller.receive_action(action)

        self.connection.connect.assert_called_once()

    def test_non_oserror_is_not_silently_swallowed(self):
        self.connection.connect.side_effect = RuntimeError(
            "Unexpected failure."
        )

        action = ConnectAction(
            device_id="device-1",
            host="localhost",
            port=5000,
        )

        with pytest.raises(RuntimeError):
            self.controller.dispatch_action(action)

        self.publisher.publish.assert_not_called()

    @pytest.mark.parametrize(
        "action",
        [
            DisconnectAction("device-1"),
            StartSharingAction("device-1"),
            StopSharingAction("device-1"),
        ],
    )
    def test_unimplemented_actions_do_not_call_dependencies(self, action):
        self.controller.dispatch_action(action)

        self.connection.connect.assert_not_called()
        self.publisher.publish.assert_not_called()