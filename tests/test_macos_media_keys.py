from unittest.mock import patch

import pytest

from mouseshare.core.events import KeyboardEvent
from mouseshare.core.key_codes import (
    ConsumerKeyCode,
    HIDUsage,
    HIDUsagePage,
)
from mouseshare.input.platforms.macos import MacOSInputInjector

MEDIA_KEYS = [
    ConsumerKeyCode.VOLUME_INCREMENT,
    ConsumerKeyCode.VOLUME_DECREMENT,
    ConsumerKeyCode.MUTE,
    ConsumerKeyCode.PLAY_PAUSE,
    ConsumerKeyCode.SCAN_NEXT_TRACK,
    ConsumerKeyCode.SCAN_PREVIOUS_TRACK,
]


@pytest.mark.parametrize("key_code", MEDIA_KEYS)
def test_inject_media_key(key_code):
    injector = MacOSInputInjector()

    key = HIDUsage(
        HIDUsagePage.CONSUMER,
        key_code.value,
    )

    with patch(
        "mouseshare.input.platforms.macos.NSEvent"
    ) as mock_nsevent, patch(
        "mouseshare.input.platforms.macos.Quartz.CGEventPost"
    ) as mock_post:

        mock_event = mock_nsevent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_.return_value
        mock_event.CGEvent.return_value = object()

        injector.inject(KeyboardEvent(key, True))
        injector.inject(KeyboardEvent(key, False))

        assert mock_nsevent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_.call_count == 2
        assert mock_post.call_count == 2


def test_unknown_media_key_is_ignored():
    injector = MacOSInputInjector()

    key = HIDUsage(
        HIDUsagePage.CONSUMER,
        0xFFFF,
    )

    with patch(
        "mouseshare.input.platforms.macos.NSEvent"
    ) as mock_nsevent, patch(
        "mouseshare.input.platforms.macos.Quartz.CGEventPost"
    ) as mock_post:

        injector.inject(KeyboardEvent(key, True))

        mock_nsevent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_.assert_not_called()
        mock_post.assert_not_called()
