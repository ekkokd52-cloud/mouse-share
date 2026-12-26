from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from ..network.discovery import DiscoveredDevice


class DevicePanel(QFrame):

    pair_requested = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("deviceListCard")

        self._devices: dict[str, DiscoveredDevice] = {}
        self._connected_ids: set[str] = set()

        self.setStyleSheet("""
            QFrame#deviceListCard {
                background-color: #171426;
                border: 1px solid #7546D8;
                border-radius: 14px;
            }

            QLabel {
                background-color: transparent;
            }

            QListWidget {
                background-color: #211B35;
                color: #FFFFFF;
                border: 1px solid #29243A;
                border-radius: 9px;
                padding: 6px;
                outline: none;
            }

            QListWidget::item {
                padding: 12px;
                border-radius: 6px;
            }

            QListWidget::item:selected {
                background-color: #7546D8;
            }

            QListWidget::item:hover {
                background-color: #3B2A5A;
            }

            QPushButton {
                background-color: #7546D8;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 18px;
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

        self.card_layout = QVBoxLayout(self)
        self.card_layout.setContentsMargins(25, 20, 25, 20)
        self.card_layout.setSpacing(12)

        self.title_label = QLabel("Available Devices")
        self.title_label.setStyleSheet("""
            color: #A78BFA;
            font-size: 16px;
            font-weight: bold;
        """)

        self.card_layout.addWidget(self.title_label)

        self.description_label = QLabel(
            "Devices discovered on your local network"
        )
        self.description_label.setStyleSheet("""
            color: #A1A1AA;
            font-size: 12px;
        """)

        self.card_layout.addWidget(self.description_label)

        self.device_list = QListWidget()
        self.device_list.setMinimumHeight(180)
        self.device_list.currentItemChanged.connect(
            self._update_selection
        )

        self.card_layout.addWidget(self.device_list)

        self.details_label = QLabel(
            "Select a device to view its information."
        )
        self.details_label.setWordWrap(True)
        self.details_label.setStyleSheet("""
            color: #A1A1AA;
            font-size: 12px;
        """)

        self.card_layout.addWidget(self.details_label)

        self.pair_button = QPushButton("Pair Selected Device")
        self.pair_button.setEnabled(False)
        self.pair_button.clicked.connect(self._request_pairing)

        self.card_layout.addWidget(
            self.pair_button,
            alignment=Qt.AlignmentFlag.AlignRight,
        )

        self.empty_state_label = QLabel(
            "No devices found. Waiting for discovery..."
        )
        self.empty_state_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.empty_state_label.setStyleSheet("""
            color: #A1A1AA;
            font-size: 13px;
            padding: 20px;
        """)

        self.card_layout.addWidget(self.empty_state_label)

    def set_devices(
        self,
        devices: list[DiscoveredDevice],
    ) -> None:

        selected_item = self.device_list.currentItem()

        selected_device_id = None

        if selected_item is not None:
            selected_device_id = selected_item.data(
                Qt.ItemDataRole.UserRole
            )

        self._devices = {
            device.device_id: device
            for device in devices
        }

        self.device_list.blockSignals(True)
        self.device_list.clear()

        selected_item = None

        for device in devices:
            status = (
                "● Connected"
                if device.device_id in self._connected_ids
                else "○ Discovered"
            )
            item = QListWidgetItem(
                f"{device.device_name}  —  "
                f"{device.host}:{device.port}  [{status}]"
            )

            item.setData(
                Qt.ItemDataRole.UserRole,
                device.device_id,
            )

            self.device_list.addItem(item)

            if device.device_id == selected_device_id:
                selected_item = item

        self.device_list.blockSignals(False)

        self.empty_state_label.setVisible(not devices)

        if selected_item is not None:
            self.device_list.setCurrentItem(selected_item)

        elif devices:
            self.device_list.setCurrentRow(0)

        else:
            self.details_label.setText(
                "Select a device to view its information."
            )
            self.pair_button.setEnabled(False)

    def _update_selection(
        self,
        current: QListWidgetItem | None,
        previous: QListWidgetItem | None,
    ) -> None:

        if current is None:
            self.details_label.setText(
                "Select a device to view its information."
            )
            self.pair_button.setEnabled(False)
            return

        device_id = current.data(Qt.ItemDataRole.UserRole)
        device = self._devices.get(device_id)

        if device is None:
            self.pair_button.setEnabled(False)
            return

        connected = device.device_id in self._connected_ids

        self.details_label.setText(
            f"Device ID: {device.device_id}\n"
            f"Address: {device.host}:{device.port}\n"
            f"Protocol Version: {device.protocol_version}\n"
            f"Status: {'Connected' if connected else 'Discovered'}"
        )

        self.pair_button.setEnabled(not connected)
        self.pair_button.setText(
            "Connected" if connected else "Pair Selected Device"
        )

    def set_connected_devices(
        self,
        device_ids,
    ) -> None:
        self._connected_ids = set(device_ids)
        self.set_devices(list(self._devices.values()))

    def _request_pairing(self) -> None:

        current_item = self.device_list.currentItem()

        if current_item is None:
            return

        device_id = current_item.data(
            Qt.ItemDataRole.UserRole
        )

        device = self._devices.get(device_id)

        if device is not None:
            self.pair_requested.emit(device)