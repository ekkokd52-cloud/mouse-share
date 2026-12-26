import logging

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from mouseshare.network.protocol import BaseMessage, MessageType

logger = logging.getLogger(__name__)


class ClipboardManager(QObject):

    _received_text = Signal(str)

    MAX_CLIPBOARD_SIZE = 1024 * 1024

    def __init__(self, connection_manager):
        super().__init__()

        if connection_manager is None:
            raise ValueError("connection_manager is required.")

        self.connection_manager = connection_manager
        self.clipboard = None
        self.enabled = False
        self._last_received_text = None
        self._last_sent_text = None

        self._received_text.connect(self._apply_received_text)

    def start(self) -> None:
        if self.enabled:
            return

        if QGuiApplication.instance() is None:
            raise RuntimeError(
                "A QGuiApplication instance is required."
            )

        self.clipboard = QGuiApplication.clipboard()
        self.clipboard.dataChanged.connect(
            self._on_clipboard_changed
        )

        self.enabled = True

    def stop(self) -> None:
        if not self.enabled:
            return

        if self.clipboard is not None:
            try:
                self.clipboard.dataChanged.disconnect(
                    self._on_clipboard_changed
                )
            except (RuntimeError, TypeError):
                logger.debug("Clipboard signal was already disconnected.")

        self.enabled = False
        self._last_received_text = None
        self._last_sent_text = None
        self.clipboard = None

    @Slot()
    def _on_clipboard_changed(self) -> None:
        if not self.enabled or self.clipboard is None:
            return

        text = self.clipboard.text()

        if text == self._last_received_text:
            self._last_received_text = None
            self._last_sent_text = text
            return

        if text == self._last_sent_text:
            return

        if len(text.encode("utf-8")) > self.MAX_CLIPBOARD_SIZE:
            logger.warning("Clipboard text is too large.")
            return

        self._last_sent_text = text
        self._broadcast_text(text)

    def _broadcast_text(self, text: str) -> None:
        with self.connection_manager._connections_lock:
            connections = list(
                self.connection_manager.connections.items()
            )

        for device_id, connection in connections:
            message = BaseMessage(
                message_type=MessageType.CLIPBOARD_UPDATE,
                source_id=self.connection_manager.device_id,
                destination_id=device_id,
                payload={"text": text},
            )

            try:
                connection.send(message.to_bytes())
            except OSError:
                logger.exception(
                    "Failed to send clipboard to device %s.",
                    device_id,
                )

    def handle_message(self, message: BaseMessage) -> None:
        if not isinstance(message, BaseMessage):
            raise TypeError(
                "Message must be a BaseMessage instance."
            )

        if message.message_type != MessageType.CLIPBOARD_UPDATE:
            raise ValueError("Invalid clipboard message type.")

        if message.source_id == self.connection_manager.device_id:
            return

        if not isinstance(message.payload, dict):
            raise TypeError("Clipboard payload must be a dictionary.")

        if set(message.payload) != {"text"}:
            raise ValueError("Invalid clipboard payload.")

        text = message.payload["text"]

        if not isinstance(text, str):
            raise TypeError("Clipboard content must be a string.")

        if len(text.encode("utf-8")) > self.MAX_CLIPBOARD_SIZE:
            raise ValueError("Clipboard content is too large.")

        if not self.enabled:
            return

        self._received_text.emit(text)

    @Slot(str)
    def _apply_received_text(self, text: str) -> None:
        if not self.enabled or self.clipboard is None:
            return

        if self.clipboard.text() == text:
            return

        self._last_received_text = text
        self.clipboard.setText(text)