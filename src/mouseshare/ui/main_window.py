import ipaddress
import logging
import queue
import random
import sys
import threading
from datetime import datetime

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from mouseshare.clipboard.manager import ClipboardManager
from mouseshare.core.device_identity import DeviceIdentity
from mouseshare.input.computer import Computer
from mouseshare.input.controller import InputController
from mouseshare.input.edge_switch_controller import EdgeSwitchController
from mouseshare.input.edge_switching import (
    Edge,
    EdgeSwitching,
    ScreenBounds,
)
from mouseshare.input.topology import DeviceTopology
from mouseshare.network.discovery import DiscoveredDevice, Discovery
from mouseshare.network.session import ConnectionManager
from mouseshare.permissions.manager import (
    get_permission_hint,
    request_network_access,
)
from mouseshare.utils.logger import install_global_exception_hooks

from ..core.events import ConnectionFailed
from ..core.interfaces.event_publisher import LocalEventPublisher
from .adapters.event_adapter import EventAdapter
from .connection_status import ConnectionStatusWidget
from .device_pannel import DevicePanel
from .dialogs import PairingDialog
from .settings import SettingsWidget

logger = logging.getLogger(__name__)


class DeviceConnectionWorker(QThread):
    connection_succeeded = Signal(str)
    connection_failed = Signal(str, str)

    def __init__(self, connection_manager, device=None, host=None):
        super().__init__()
        self.connection_manager = connection_manager
        self.device = device
        self.host = host

    def run(self):
        target = (
            self.device.device_id
            if self.device is not None
            else self.host
        )

        try:
            if self.host is not None:
                device_id = self.connection_manager.connect_to_host(
                    self.host
                )
            else:
                device_id = self.device.device_id
                self.connection_manager.connect(
                    device_id=self.device.device_id,
                    host=self.device.host,
                    port=self.device.port,
                )
        except Exception as error:  # noqa: BLE001
            logger.warning(
                "Could not connect to %s: %s",
                target,
                error,
            )
            self.connection_failed.emit(target, str(error))
        else:
            self.connection_succeeded.emit(device_id)


class MainWindow(QWidget):
    devices_updated = Signal(object)
    connections_updated = Signal()
    report_error = Signal(str)

    MAX_AUTO_RETRIES = 3

    def __init__(
            self,
            event_adapter: EventAdapter,
            clipboard_manager: ClipboardManager,
            connection_manager: ConnectionManager,
            device_identity: DeviceIdentity,
            input_controller,
            screen_bounds: ScreenBounds,
            edge_switch_controller: EdgeSwitchController,
        ):
        super().__init__()

        self.setWindowTitle("Mouse Sharing App")
        self.resize(860, 560)

        self.connection_workers = {}
        self.connecting_devices = set()
        self.registered_peers = set()
        self._fallback_scheduled = set()
        self._auto_retries = {}
        self._activity_messages = []

        self.clipboard_manager = clipboard_manager
        self.connection_manager = connection_manager
        self.device_identity = device_identity
        self.screen_bounds = screen_bounds
        self.edge_switch_controller = edge_switch_controller
        self.input_controller = input_controller
        self.discovery = None

        self.connection_manager.set_local_screen_bounds(
            self.screen_bounds.width,
            self.screen_bounds.height,
        )
        self.connection_manager.set_clipboard_manager(
            self.clipboard_manager
        )

        # main layout
        self.main_layout = QHBoxLayout(self)

        # sidebar
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setStyleSheet("""
            QWidget#sidebar {
                background-color: #11101B;
                border: 1px solid #29243A;
                border-right: 1px solid #7546D8;
                border-radius: 14px;
            }
        """)
        self.sidebar.setFixedWidth(200)
        self.main_layout.addWidget(self.sidebar)

        self.sidebar_layout = QVBoxLayout(self.sidebar)
        self.sidebar_layout.setSpacing(12)
        self.sidebar_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.logo_label = QLabel("MouseShare")
        self.logo_label.setStyleSheet("""
            color: #A78BFA;
            font-size: 20px;
            font-weight: bold;
        """)

        self.sidebar_layout.addWidget(self.logo_label)
        self.dashboard_button = QPushButton("Dashboard")
        self.sidebar_layout.addWidget(self.dashboard_button)
        self.sidebar_layout.addSpacing(24)
        self.devices_button = QPushButton("Devices")
        self.sidebar_layout.addWidget(self.devices_button)
        self.sidebar_layout.addSpacing(24)
        self.settings_button = QPushButton("Settings")
        self.sidebar_layout.addWidget(self.settings_button)
        sidebar_button_style = """
            QPushButton {
                background-color: #211B35;
                color: #FFFFFF;
                border: none;
                border-radius: 9px;
                padding: 14px 12px;
                min-height: 22px;
                text-align: left;
                font-size: 14px;
            }

            QPushButton:hover {
                background-color: #7546D8;
            }
        """
        self.dashboard_button.setStyleSheet(sidebar_button_style)
        self.devices_button.setStyleSheet(sidebar_button_style)
        self.settings_button.setStyleSheet(sidebar_button_style)

        sidebar_hint = get_permission_hint()
        if sidebar_hint:
            self.permission_hint_label = QLabel(sidebar_hint)
            self.permission_hint_label.setWordWrap(True)
            self.permission_hint_label.setStyleSheet("""
                color: #A1A1AA;
                font-size: 10px;
                background-color: transparent;
            """)
            self.sidebar_layout.addStretch()
            self.sidebar_layout.addWidget(self.permission_hint_label)

        # content area
        self.content_area = QWidget()
        self.main_layout.addWidget(self.content_area)

        self.content_layout = QVBoxLayout(self.content_area)

        # header
        self.header = QWidget()
        self.header.setFixedHeight(70)
        self.content_layout.addWidget(self.header)

        self.header_layout = QHBoxLayout(self.header)

        self.header_title = QLabel("Overview")
        self.header_title.setStyleSheet("""
            color: #FFFFFF;
            font-size: 24px;
            font-weight: bold;
        """)
        self.header_layout.addWidget(self.header_title)
        self.header_layout.addStretch()

        self.system_status = QLabel("● SYSTEM OFFLINE")
        self.system_status.setStyleSheet("""
            color: #F87171;
            font-size: 12px;
            font-weight: bold;
        """)

        self.header_layout.addWidget(self.system_status)

        # dashboard
        self.pages = QStackedWidget()
        self.content_layout.addWidget(self.pages)
        self.dashboard = QWidget()
        self.pages.addWidget(self.dashboard)

        self.dashboard_layout = QVBoxLayout(self.dashboard)

        # connection card
        self.connection_status = ConnectionStatusWidget()
        self.dashboard_layout.addWidget(self.connection_status)

        # connected devices card
        self.devices_card = QFrame()
        self.devices_card.setObjectName("devicesCard")
        self.devices_card.setStyleSheet("""
            QFrame#devicesCard {
                background-color: #171426;
                border: 1px solid #7546D8;
                border-radius: 14px;
                padding: 15px;
            }
        """)

        self.devices_card_layout = QVBoxLayout(self.devices_card)

        self.devices_title = QLabel("Connected Devices")
        self.devices_title.setStyleSheet("""
            color: #A78BFA;
            font-size: 14px;
            font-weight: bold;
        """)

        self.devices_card_layout.addWidget(self.devices_title)
        self.devices_count = QLabel("0 Devices Connected")
        self.devices_count.setStyleSheet("""
            color: #FFFFFF;
            font-size: 20px;
            font-weight: bold;
        """)
        self.devices_card_layout.addWidget(self.devices_count)
        self.devices_description = QLabel("No devices connected yet")
        self.devices_description.setStyleSheet("""
            color: #A1A1AA;
            font-size: 12px;
        """)
        self.devices_card_layout.addWidget(self.devices_description)

        self.dashboard_layout.addWidget(self.devices_card)

        # sharing controls
        self.controls_layout = QHBoxLayout()

        self.start_button = QPushButton("Start Sharing")
        self.controls_layout.addWidget(self.start_button)
        self.stop_button = QPushButton("Stop Sharing")
        self.stop_button.setEnabled(False)
        self.controls_layout.addWidget(self.stop_button)

        self.dashboard_layout.addLayout(self.controls_layout)
        self.start_button.setStyleSheet("""
            QPushButton {
                background-color: #7546D8;
                color: white;
                border: none;
                border-radius: 9px;
                padding: 12px 24px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #8B5CF6;
            }
            QPushButton:disabled {
                background-color: #29243A;
                color: #77718A;
            }
        """)

        self.stop_button.setStyleSheet("""
            QPushButton {
                background-color: #211B35;
                color: white;
                border: 1px solid #7546D8;
                border-radius: 9px;
                padding: 12px 24px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #3B2A5A;
            }
            QPushButton:disabled {
                background-color: #29243A;
                color: #77718A;
                border-color: #39304F;
            }
        """)

        self.activity_card = QFrame()
        self.activity_card.setMinimumHeight(100)
        self.activity_card.setObjectName("activityCard")
        self.activity_card.setStyleSheet("""
            QFrame#activityCard {
                background-color: #171426;
                border: 1px solid #7546D8;
                border-radius: 14px;
                padding: 15px;
            }
        """)
        self.dashboard_layout.addWidget(self.activity_card)
        self.activity_card_layout = QVBoxLayout(self.activity_card)
        self.activity_card_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.activity_title = QLabel("Recent Activity")
        self.activity_title.setStyleSheet("""
            color: #A78BFA;
            font-size: 14px;
            font-weight: bold;
        """)
        self.activity_card_layout.addWidget(self.activity_title)
        self.activity_message = QLabel("No recent activity")
        self.activity_message.setWordWrap(True)
        self.activity_message.setStyleSheet("""
            color: #A1A1AA;
            font-size: 12px;
            background-color: transparent;
        """)
        self.activity_card_layout.addWidget(self.activity_message)

        # devices page
        self.devices_page = QWidget()
        self.devices_page.setStyleSheet("""
            background-color: #11101B;
        """)

        self.pages.addWidget(self.devices_page)

        self.devices_page_layout = QVBoxLayout(self.devices_page)
        self.devices_page_layout.setContentsMargins(20, 20, 20, 20)

        self.device_panel = DevicePanel()
        self.devices_page_layout.addWidget(self.device_panel)

        self.device_panel.pair_requested.connect(
            self.open_pairing_dialog
        )

        self.devices_updated.connect(self.device_panel.set_devices)

        # manual direct connection fallback (works even if UDP is blocked)
        self.direct_connect_card = QFrame()
        self.direct_connect_card.setObjectName("directConnectCard")
        self.direct_connect_card.setStyleSheet("""
            QFrame#directConnectCard {
                background-color: #171426;
                border: 1px solid #7546D8;
                border-radius: 14px;
            }
        """)
        direct_layout = QVBoxLayout(self.direct_connect_card)
        direct_layout.setContentsMargins(20, 16, 20, 16)
        direct_layout.setSpacing(8)

        direct_title = QLabel("Connect Directly by IP")
        direct_title.setStyleSheet("""
            color: #A78BFA;
            font-size: 14px;
            font-weight: bold;
            background-color: transparent;
        """)
        direct_description = QLabel(
            "If a device is not discovered automatically, enter its "
            "IP address to connect directly."
        )
        direct_description.setWordWrap(True)
        direct_description.setStyleSheet("""
            color: #A1A1AA;
            font-size: 12px;
            background-color: transparent;
        """)

        direct_row = QHBoxLayout()
        self.direct_host_input = QLineEdit()
        self.direct_host_input.setPlaceholderText(
            "Peer IP address (e.g. 192.168.1.20)"
        )
        self.direct_host_input.setMinimumHeight(36)
        self.direct_host_input.setStyleSheet("""
            QLineEdit {
                background-color: #211B35;
                color: #FFFFFF;
                border: 1px solid #39304F;
                border-radius: 7px;
                padding: 6px 11px;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 1px solid #8B5CF6;
            }
        """)
        self.direct_connect_button = QPushButton("Connect to IP")
        self.direct_connect_button.setMinimumHeight(36)
        self.direct_connect_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.direct_connect_button.setStyleSheet("""
            QPushButton {
                background-color: #7546D8;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #8B5CF6;
            }
            QPushButton:disabled {
                background-color: #29243A;
                color: #77718A;
            }
        """)

        direct_row.addWidget(self.direct_host_input, 1)
        direct_row.addWidget(self.direct_connect_button)
        direct_layout.addWidget(direct_title)
        direct_layout.addWidget(direct_description)
        direct_layout.addLayout(direct_row)
        self.devices_page_layout.addWidget(self.direct_connect_card)

        if sys.platform.startswith("win"):
            firewall_row = QHBoxLayout()
            firewall_hint = QLabel(get_permission_hint() or "")
            firewall_hint.setWordWrap(True)
            firewall_hint.setStyleSheet("""
                color: #A1A1AA;
                font-size: 11px;
                background-color: transparent;
            """)
            self.firewall_button = QPushButton("Allow Firewall Access")
            self.firewall_button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            self.firewall_button.setStyleSheet("""
                QPushButton {
                    background-color: #211B35;
                    color: #C4B5FD;
                    border: 1px solid #7546D8;
                    border-radius: 8px;
                    padding: 8px 14px;
                    font-size: 12px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #30234D;
                }
            """)
            firewall_row.addWidget(firewall_hint, 1)
            firewall_row.addWidget(self.firewall_button)
            self.devices_page_layout.addLayout(firewall_row)
            self.firewall_button.clicked.connect(
                self._request_firewall_access
            )

        self.devices_page_layout.addStretch()

        # settings page
        self.settings_page = SettingsWidget(
            self,
            device_id=self.device_identity.get_device_id(),
        )
        self.settings_page.settings_saved.connect(
            self.handle_settings_saved
        )

        if self.settings_page.clipboard_checkbox.isChecked():
            self.clipboard_manager.start()

        self.pages.addWidget(self.settings_page)

        # sidebar navigation
        self.dashboard_button.clicked.connect(
            lambda: self.show_page(self.dashboard, "Overview")
        )

        self.devices_button.clicked.connect(
            lambda: self.show_page(self.devices_page, "Devices")
        )

        self.settings_button.clicked.connect(
            lambda: self.show_page(self.settings_page, "Settings")
        )

        # event adapter
        self.event_adapter = event_adapter
        self.event_adapter.event_received.connect(self.handle_event)

        self.start_button.clicked.connect(self.start_sharing)
        self.stop_button.clicked.connect(self.stop_sharing)
        self.direct_connect_button.clicked.connect(
            self.connect_by_ip
        )
        self.direct_host_input.returnPressed.connect(
            self.connect_by_ip
        )

        self.connections_updated.connect(
            self.update_connected_devices
        )
        self.report_error.connect(self._show_error)

        self.connection_manager.set_connection_change_handler(
            self.connections_updated.emit
        )

        self.update_connected_devices()

    def show_page(self, page: QWidget, title: str) -> None:
        self.pages.setCurrentWidget(page)
        self.header_title.setText(title)

    def _set_activity(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._activity_messages.insert(0, f"{timestamp} — {message}")
        del self._activity_messages[5:]
        self.activity_message.setText(
            "\n".join(self._activity_messages)
        )

    def _show_error(self, message: str) -> None:
        logger.error("MouseShare runtime error: %s", message)
        self._set_activity(f"Error: {message}")
        self.connection_status.set_status(
            "Error",
            "Input capture or transfer error",
            message,
        )

    def _reconcile_cursor_ownership(self) -> None:
        connected = self.connection_manager.get_connected_device_ids()
        if not connected:
            if not self.connection_manager.is_cursor_owner:
                self.connection_manager._set_cursor_ownership(True)
            return

        # For 2-device use, keep a single deterministic owner.
        peer_ids = sorted(
            device_id for device_id in connected
            if device_id != self.device_identity.get_device_id()
        )
        if not peer_ids:
            return
        active_peer = peer_ids[0]
        should_own = self.device_identity.get_device_id() < active_peer
        if self.connection_manager.is_cursor_owner != should_own:
            self.connection_manager._set_cursor_ownership(should_own)

    def _request_firewall_access(self) -> None:
        launched = request_network_access()
        if launched:
            QMessageBox.information(
                self,
                "Windows Firewall",
                "Approve the Windows prompt to allow MouseShare "
                "traffic (UDP 24801, TCP 24800-24900).",
            )
        else:
            QMessageBox.information(
                self,
                "Windows Firewall",
                get_permission_hint()
                or "Could not open the firewall configuration prompt.",
            )

    def start_sharing(self):
        device_name = self.settings_page.device_name_input.text().strip()

        if not device_name:
            QMessageBox.warning(
                self,
                "Device Name Required",
                "Please set a device name in Settings before sharing."
            )
            return

        try:
            self.connection_manager.start_listener()
            self.input_controller.start()

            self.discovery = Discovery(
                self.device_identity,
                device_name,
                self.connection_manager.listening_port,
                screen_width=self.screen_bounds.width,
                screen_height=self.screen_bounds.height,
                on_device_discovered=self.handle_device_discovered,
                on_device_lost=self.handle_device_lost,
            )

            self.discovery.start()
            self.sync_edge_topology()

            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(True)
            self.direct_connect_button.setEnabled(True)

            self._set_activity("Sharing started; discovering devices...")
            self.update_connected_devices()

        except (OSError, ValueError, RuntimeError) as error:
            self.input_controller.stop()

            if self.discovery is not None:
                self.discovery.stop()
                self.discovery = None

            self.connection_manager.stop_listener()

            QMessageBox.critical(
                self,
                "Start Sharing Failed",
                str(error)
            )

    def _peer_device(self, device_id: str) -> DiscoveredDevice | None:
        if self.discovery is None:
            return None

        return next(
            (
                device
                for device in self.discovery.get_devices()
                if device.device_id == device_id
            ),
            None,
        )

    def _start_connection(self, device: DiscoveredDevice) -> bool:
        device_id = device.device_id

        if (
            device_id == self.device_identity.get_device_id()
            or self.connection_manager.get_connection(device_id) is not None
            or device_id in self.connecting_devices
        ):
            return False

        self.connecting_devices.add(device_id)

        worker = DeviceConnectionWorker(
            self.connection_manager,
            device=device,
        )
        self._attach_worker(device_id, worker)
        return True

    def _start_direct_connection(self, host: str) -> bool:
        if host in self.connecting_devices:
            return False

        self.connecting_devices.add(host)

        worker = DeviceConnectionWorker(
            self.connection_manager,
            host=host,
        )
        self._attach_worker(host, worker)
        return True

    def _attach_worker(
        self,
        target: str,
        worker: DeviceConnectionWorker,
    ) -> None:
        worker.connection_succeeded.connect(
            self.handle_connection_succeeded
        )
        worker.connection_failed.connect(
            self.handle_connection_failed
        )
        def cleanup():
            self.connecting_devices.discard(target)

            if self.connection_workers.get(target) is worker:
                self.connection_workers.pop(target, None)

        worker.finished.connect(cleanup)

        self.connection_workers[target] = worker
        self._set_activity(f"Connecting to {target[:16]}...")
        worker.start()

    def _schedule_auto_connect(self, device: DiscoveredDevice) -> None:
        device_id = device.device_id
        local_id = self.device_identity.get_device_id()

        if local_id > device_id:
            # The lower-ID device connects immediately. If its UDP response
            # or TCP connection was lost (common on Windows networks), this
            # device retries after a short random delay.
            if device_id not in self._fallback_scheduled:
                self._fallback_scheduled.add(device_id)
                delay = random.randint(2500, 4000)
                QTimer.singleShot(
                    delay,
                    lambda d=device_id: self._retry_auto_connect(d),
                )
            return

        self._auto_retries.pop(device_id, None)
        self._start_connection(device)

    def _retry_auto_connect(self, device_id: str) -> None:
        self._fallback_scheduled.discard(device_id)

        if self.discovery is None:
            return

        if (
            self.connection_manager.get_connection(device_id) is not None
            or device_id in self.connecting_devices
        ):
            return

        device = self._peer_device(device_id)

        if device is not None:
            self._start_connection(device)

    def handle_device_discovered(self, device: DiscoveredDevice):
        if self.discovery is not None:
            self.devices_updated.emit(
                self.discovery.get_devices()
            )

        self.connections_updated.emit()
        self._set_activity(
            f"Discovered {device.device_name} ({device.host})"
        )

        if device.device_id == self.device_identity.get_device_id():
            return

        self._schedule_auto_connect(device)

    def handle_device_lost(self, device: DiscoveredDevice):
        if self.discovery is not None:
            self.devices_updated.emit(
                self.discovery.get_devices()
            )

        self.connections_updated.emit()
        self._set_activity(f"Lost {device.device_name}")

    def stop_sharing(self):
        self.input_controller.stop()

        if self.discovery is not None:
            self.discovery.stop()
            self.discovery = None

        self.connection_manager.stop_listener()

        for device_id in self.connection_manager.get_connected_device_ids():
            self.connection_manager.remove_connection(device_id)

        for worker in list(self.connection_workers.values()):
            if worker.isRunning():
                worker.terminate()

        self.connection_workers.clear()
        self.connecting_devices.clear()
        self._fallback_scheduled.clear()
        self._auto_retries.clear()

        for device_id in list(self.registered_peers):
            self.unregister_peer(device_id)

        self.devices_updated.emit([])
        self.connection_status.set_status(
            "Offline",
            "Sharing stopped",
        )
        self.system_status.setText("● SYSTEM OFFLINE")
        self.system_status.setStyleSheet("""
            color: #F87171;
            font-size: 12px;
            font-weight: bold;
        """)
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.direct_connect_button.setEnabled(False)
        self._set_activity("Sharing stopped")
        self.update_connected_devices()

    def open_pairing_dialog(self, device):
        dialog = PairingDialog(device, self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        self._auto_retries.pop(device.device_id, None)
        self._start_connection(device)

    def connect_by_ip(self):
        host = self.direct_host_input.text().strip()

        if not host:
            QMessageBox.warning(
                self,
                "Peer Address Required",
                "Enter the IP address of the other computer.",
            )
            return

        try:
            ipaddress.ip_address(host)
        except ValueError:
            QMessageBox.warning(
                self,
                "Invalid IP Address",
                f"'{host}' is not a valid IPv4 or IPv6 address.",
            )
            return

        self._start_direct_connection(host)

    def handle_event(self, event):
        if isinstance(event, ConnectionFailed):
            self.connection_status.set_status(
                "Error",
                event.error_message
            )
            self._set_activity(f"Connection failed: {event.error_message}")

    def handle_settings_saved(
        self,
        device_name: str,
        clipboard_enabled: bool,
    ) -> None:
        if clipboard_enabled:
            self.clipboard_manager.start()
        else:
            self.clipboard_manager.stop()

        if self.discovery is not None:
            self.discovery.device_name = device_name
            self._set_activity(f"Device name updated to {device_name}")

    def handle_connection_succeeded(self, device_id: str):
        self.connecting_devices.discard(device_id)
        self._fallback_scheduled.discard(device_id)
        self._auto_retries.pop(device_id, None)

        self._set_activity(f"Connected to {device_id[:8]}")
        self.update_connected_devices()

    def handle_connection_failed(
        self,
        device_id: str,
        error_message: str,
    ):
        self.connecting_devices.discard(device_id)

        logger.warning(
            "Failed to connect to device %s: %s",
            device_id,
            error_message,
        )
        self._set_activity(
            f"Could not connect to {device_id[:16]}: {error_message}"
        )

        # Only retry automatic connections (direct manual attempts are
        # reported once so the user can fix the address or firewall).
        if self.discovery is not None and device_id in (
            device.device_id for device in self.discovery.get_devices()
        ):
            attempts = self._auto_retries.get(device_id, 0)

            if attempts < self.MAX_AUTO_RETRIES:
                self._auto_retries[device_id] = attempts + 1
                delay = random.randint(3000, 5000)
                QTimer.singleShot(
                    delay,
                    lambda d=device_id: self._retry_auto_connect(d),
                )

        self.update_connected_devices()

    def sync_edge_topology(self):
        local_id = self.device_identity.get_device_id()
        connected = set(self.connection_manager.get_connected_device_ids())

        for device_id in list(self.registered_peers):
            if device_id not in connected:
                self.unregister_peer(device_id)

        if self.discovery is not None:
            discovered = {
                device.device_id: device
                for device in self.discovery.get_devices()
            }
        else:
            discovered = {}

        for device_id in connected - self.registered_peers:
            bounds = self.connection_manager.get_peer_screen_bounds(
                device_id
            )

            if bounds is None:
                device = discovered.get(device_id)

                if (
                    device is not None
                    and device.screen_width > 0
                    and device.screen_height > 0
                ):
                    bounds = (
                        device.screen_width,
                        device.screen_height,
                    )

            if bounds is None:
                # Older peers do not advertise screen dimensions; assume
                # an identical display rather than skipping topology setup.
                bounds = (
                    self.screen_bounds.width,
                    self.screen_bounds.height,
                )

            self.register_peer(
                local_id,
                device_id,
                bounds[0],
                bounds[1],
            )

    def register_peer(
        self,
        local_id: str,
        device_id: str,
        width: int,
        height: int,
    ):
        if local_id < device_id:
            local_edge, peer_edge = Edge.RIGHT, Edge.LEFT
        else:
            local_edge, peer_edge = Edge.LEFT, Edge.RIGHT

        topology = self.edge_switch_controller.topology
        existing = self.edge_switch_controller.get_screen_bounds(
            device_id
        )

        if existing is not None and (
            existing.width != width or existing.height != height
        ):
            self.unregister_peer(device_id)
            existing = None

        if existing is None:
            try:
                self.edge_switch_controller.register_screen(
                    device_id,
                    ScreenBounds(
                        width=width,
                        height=height,
                    ),
                )
            except (TypeError, ValueError):
                logger.exception(
                    "Could not register screen for %s.",
                    device_id,
                )
                self.unregister_peer(device_id)
                return

        try:
            topology.connect(
                source_device_id=local_id,
                edge=local_edge,
                destination_device_id=device_id,
                destination_edge=peer_edge,
            )

            topology.connect(
                source_device_id=device_id,
                edge=peer_edge,
                destination_device_id=local_id,
                destination_edge=local_edge,
            )
        except (TypeError, ValueError):
            logger.exception(
                "Could not register device topology for %s.",
                device_id,
            )
            self.unregister_peer(device_id)
            return

        self.registered_peers.add(device_id)

    def unregister_peer(self, device_id: str):
        local_id = self.device_identity.get_device_id()
        topology = self.edge_switch_controller.topology

        for edge in Edge:
            for source_id in (local_id, device_id):
                connection = topology.get_connection(source_id, edge)

                if connection is not None and device_id in (
                    connection.source_device_id,
                    connection.destination_device_id,
                ):
                    topology.disconnect(source_id, edge)

        if self.edge_switch_controller.get_screen_bounds(device_id):
            self.edge_switch_controller.unregister_screen(device_id)

        self.registered_peers.discard(device_id)

    def update_connected_devices(self):
        self.sync_edge_topology()
        self._reconcile_cursor_ownership()

        connected_ids = (
            self.connection_manager.get_connected_device_ids()
        )
        self.device_panel.set_connected_devices(connected_ids)

        count = len(connected_ids)

        self.devices_count.setText(
            f"{count} Devices Connected"
        )

        if count == 0:
            self.devices_description.setText(
                "No devices connected yet"
            )
        else:
            self.devices_description.setText(
                "Move your cursor to the edge of the screen "
                "to switch between devices."
            )

        if self.discovery is not None:
            if count > 0:
                self.connection_status.set_status(
                    "Connected",
                    f"{count} device(s) connected",
                    f"Listening on port "
                    f"{self.connection_manager.listening_port}",
                )
                self.system_status.setText("● SYSTEM ONLINE")
                self.system_status.setStyleSheet("""
                    color: #4ADE80;
                    font-size: 12px;
                    font-weight: bold;
                """)
            else:
                self.connection_status.set_status(
                    "Online",
                    "Waiting for connection...",
                    f"Listening on port "
                    f"{self.connection_manager.listening_port}",
                )
                self.system_status.setText("● SYSTEM ONLINE")
                self.system_status.setStyleSheet("""
                    color: #A78BFA;
                    font-size: 12px;
                    font-weight: bold;
                """)
        else:
            self.connection_status.set_status(
                "Offline",
                "Sharing is not active",
            )
            self.system_status.setText("● SYSTEM OFFLINE")
            self.system_status.setStyleSheet("""
                color: #F87171;
                font-size: 12px;
                font-weight: bold;
            """)


def _enable_windows_dpi_awareness() -> None:
    """Make Qt geometry and Windows raw input coordinates match."""
    if not sys.platform.startswith("win"):
        return

    try:
        ctypes = __import__("ctypes")
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 (-4)
        ctypes.windll.user32.SetProcessDpiAwarenessContext(
            ctypes.c_void_p(-4)
        )
    except Exception:  # noqa: BLE001
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            logger.debug(
                "Could not enable Windows per-monitor DPI awareness.",
                exc_info=True,
            )


def main():
    install_global_exception_hooks()
    _enable_windows_dpi_awareness()
    app = QApplication(sys.argv)

    event_publisher = LocalEventPublisher()
    event_adapter = EventAdapter(event_publisher)

    device_identity = DeviceIdentity()
    device_id = device_identity.get_device_id()

    connection_manager = ConnectionManager(device_id)
    clipboard_manager = ClipboardManager(connection_manager)

    screen = app.primaryScreen()
    if screen is None:
        raise RuntimeError("No primary screen is available.")

    screen_geometry = screen.geometry()

    pixel_ratio = (
        screen.devicePixelRatio()
        if sys.platform.startswith("win")
        else 1.0
    )

    screen_bounds = ScreenBounds(
        width=round(screen_geometry.width() * pixel_ratio),
        height=round(screen_geometry.height() * pixel_ratio),
        origin_x=round(screen_geometry.x() * pixel_ratio),
        origin_y=round(screen_geometry.y() * pixel_ratio),
    )

    edge_switching = EdgeSwitching(
        screen_bounds=screen_bounds,
    )

    topology = DeviceTopology()

    edge_switch_controller = EdgeSwitchController(
        device_id=device_id,
        edge_switching=edge_switching,
        topology=topology,
        screen_bounds=screen_bounds,
    )

    cursor_transfer_queue = queue.Queue()
    stop_transfer_worker = threading.Event()

    computer = Computer()

    def request_cursor_transfer(
        destination_id: str,
        x: int,
        y: int,
    ) -> None:
        cursor_transfer_queue.put((destination_id, x, y))

    input_controller = InputController(
        computer=computer,
        send_event=connection_manager.broadcast_event,
        edge_switch_controller=edge_switch_controller,
        request_cursor_transfer=request_cursor_transfer,
    )

    def handle_remote_event(event) -> None:
        if not input_controller.is_running:
            return

        try:
            input_controller.handle_remote_event(event)
        except Exception:
            logger.exception("Failed to handle remote input event.")

    connection_manager.set_event_handler(handle_remote_event)

    connection_manager.set_cursor_ownership_handler(
        input_controller.set_cursor_owner
    )

    def handle_cursor_transfer(
        source_device_id: str,
        x: int,
        y: int,
    ) -> None:
        entry_x, entry_y = edge_switch_controller.get_entry_position(
            x,
            y,
        )

        computer.move_mouse_to(entry_x, entry_y)

    connection_manager.set_cursor_transfer_handler(
        handle_cursor_transfer
    )

    def process_cursor_transfers() -> None:
        while not stop_transfer_worker.is_set():
            try:
                destination_id, x, y = cursor_transfer_queue.get(
                    timeout=0.1
                )
            except queue.Empty:
                continue

            try:
                connection_manager.send_cursor_transfer(
                    destination_id=destination_id,
                    x=x,
                    y=y,
                )
            except Exception:
                logger.exception(
                    "Failed to send cursor transfer."
                )
            finally:
                cursor_transfer_queue.task_done()

    transfer_thread = threading.Thread(
        target=process_cursor_transfers,
        name="MouseShare-Cursor-Transfer",
        daemon=True,
    )
    transfer_thread.start()

    window = MainWindow(
        event_adapter=event_adapter,
        clipboard_manager=clipboard_manager,
        connection_manager=connection_manager,
        device_identity=device_identity,
        input_controller=input_controller,
        screen_bounds=screen_bounds,
        edge_switch_controller=edge_switch_controller,
    )

    input_controller.on_error = (
        lambda error: window.report_error.emit(str(error))
    )

    def shutdown() -> None:
        stop_transfer_worker.set()
        window.stop_sharing()
        clipboard_manager.stop()
        transfer_thread.join(timeout=2)

    app.aboutToQuit.connect(shutdown)

    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
