from ..network.session import ConnectionManager
from .actions import (
    BaseAction,
    ConnectAction,
    DisconnectAction,
    StartSharingAction,
    StopSharingAction,
)
from .events import ConnectionFailed
from .interfaces.event_publisher import EventPublisher
from .interfaces.input import InputCapture, InputInjector
from .interfaces.security import SecurityProvider


class CoreController:

    def __init__(
        self,
        connection: ConnectionManager,
        security: SecurityProvider,
        input_capture: InputCapture,
        input_injector: InputInjector,
        publisher: EventPublisher
    ):
        self.connection_manager = connection
        self.security = security
        self.input_capture = input_capture
        self.input_injector = input_injector
        self.event_publisher = publisher

    def receive_action(self, action: BaseAction):
        self.dispatch_action(action)

    def dispatch_action(self, action: BaseAction):
        if isinstance(action, ConnectAction):
            try:
                self.connection_manager.connect(
                    device_id=action.device_id,
                    host=action.host,
                    port=action.port
                )
            except OSError as error:
                event = ConnectionFailed(error_message=str(error))
                self.event_publisher.publish(event)
        elif isinstance(action, DisconnectAction):
            self.connection_manager.remove_connection(action.device_id)
        elif isinstance(action, StartSharingAction):
            try:
                self.connection_manager.start_listener()
            except OSError as error:
                event = ConnectionFailed(error_message=str(error))
                self.event_publisher.publish(event)
        elif isinstance(action, StopSharingAction):
            self.connection_manager.stop_listener()
