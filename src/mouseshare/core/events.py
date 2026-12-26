from dataclasses import dataclass

from .key_codes import HIDUsage


class BaseEvent:
    pass


@dataclass(frozen=True)
class MouseMove(BaseEvent):
    dx: float
    dy: float
    x: float | None = None
    y: float | None = None


@dataclass(frozen=True)
class MouseClick(BaseEvent):
    button: str
    pressed: bool


@dataclass(frozen=True)
class KeyboardEvent(BaseEvent):
    key: HIDUsage
    pressed: bool


@dataclass(frozen=True)
class ScrollEvent(BaseEvent):
    dx: float
    dy: float


@dataclass(frozen=True)
class ConnectionFailed(BaseEvent):
    error_message: str