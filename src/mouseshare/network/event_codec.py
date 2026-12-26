from ..core.events import (
    BaseEvent,
    KeyboardEvent,
    MouseClick,
    MouseMove,
    ScrollEvent,
)
from ..core.key_codes import HIDUsage, HIDUsagePage


def event_to_payload(event: BaseEvent) -> dict:
    if isinstance(event, MouseMove):
        return {
            "type": "mouse_move",
            "dx": event.dx,
            "dy": event.dy,
            "x": event.x,
            "y": event.y,
        }

    if isinstance(event, MouseClick):
        return {
            "type": "mouse_click",
            "button": event.button,
            "pressed": event.pressed,
        }

    if isinstance(event, ScrollEvent):
        return {
            "type": "scroll",
            "dx": event.dx,
            "dy": event.dy,
        }

    if isinstance(event, KeyboardEvent):
        return {
            "type": "keyboard",
            "usage_page": event.key.usage_page.value,
            "usage_id": event.key.usage_id,
            "pressed": event.pressed,
        }

    raise TypeError("Unsupported event type.")


def payload_to_event(payload: dict) -> BaseEvent:
    event_type = payload.get("type")

    if event_type == "mouse_move":
        return MouseMove(
            dx=payload["dx"],
            dy=payload["dy"],
            x=payload["x"],
            y=payload["y"],
        )

    if event_type == "mouse_click":
        return MouseClick(
            button=payload["button"],
            pressed=payload["pressed"],
        )

    if event_type == "scroll":
        return ScrollEvent(
            dx=payload["dx"],
            dy=payload["dy"],
        )

    if event_type == "keyboard":
        key = HIDUsage(
            HIDUsagePage(payload["usage_page"]),
            payload["usage_id"],
        )
        return KeyboardEvent(
            key=key,
            pressed=payload["pressed"],
        )

    raise ValueError("Unsupported event type.")