from dataclasses import dataclass


class BaseAction:
    pass

@dataclass(frozen=True)
class ConnectAction(BaseAction):
    device_id: str
    host: str
    port: int


@dataclass(frozen=True)
class DisconnectAction(BaseAction):
    device_id: str


@dataclass(frozen=True)
class StartSharingAction(BaseAction):
    device_id: str


@dataclass(frozen=True)
class StopSharingAction(BaseAction):
    device_id: str