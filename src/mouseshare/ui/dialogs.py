from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..network.discovery import DiscoveredDevice


class BaseDeviceDialog(QDialog):

    def __init__(
        self,
        device: DiscoveredDevice,
        title: str,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)

        self.device = device

        self.setWindowTitle(title)
        self.setFixedWidth(430)
        self.setModal(True)

    def create_device_details(self) -> QFrame:
        details = QFrame()
        details.setObjectName("detailsCard")

        layout = QVBoxLayout(details)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        fields = (
            ("Device Name", self.device.device_name),
            ("Device ID", self.device.device_id),
            ("IP Address", self.device.host),
            ("Port", str(self.device.port)),
            ("Protocol Version", str(self.device.protocol_version)),
        )

        for name, value in fields:
            row = QHBoxLayout()

            name_label = QLabel(name)
            name_label.setObjectName("fieldName")

            value_label = QLabel(value)
            value_label.setObjectName("fieldValue")
            value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )

            row.addWidget(name_label)
            row.addStretch()
            row.addWidget(value_label)

            layout.addLayout(row)

        return details

    def create_buttons(
        self,
        accept_text: str,
    ) -> QDialogButtonBox:
        button_box = QDialogButtonBox()

        accept_button = QPushButton(accept_text)
        accept_button.setObjectName("primaryButton")

        cancel_button = QPushButton("Cancel")
        cancel_button.setObjectName("secondaryButton")

        button_box.addButton(
            accept_button,
            QDialogButtonBox.ButtonRole.AcceptRole,
        )

        button_box.addButton(
            cancel_button,
            QDialogButtonBox.ButtonRole.RejectRole,
        )

        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)

        return button_box


class PairingDialog(BaseDeviceDialog):

    def __init__(
        self,
        device: DiscoveredDevice,
        parent: QWidget | None = None,
    ):
        super().__init__(
            device=device,
            title="Pair New Device",
            parent=parent,
        )

        self.setStyleSheet("""
            QDialog {
                background-color: #11101B;
            }

            QFrame#detailsCard {
                background-color: #171426;
                border: 1px solid #7546D8;
                border-radius: 12px;
            }

            QLabel {
                background-color: transparent;
            }

            QLabel#iconLabel {
                color: #A78BFA;
                font-size: 34px;
                font-weight: bold;
            }

            QLabel#headingLabel {
                color: #FFFFFF;
                font-size: 20px;
                font-weight: bold;
            }

            QLabel#descriptionLabel {
                color: #A1A1AA;
                font-size: 12px;
            }

            QLabel#fieldName {
                color: #A1A1AA;
                font-size: 12px;
            }

            QLabel#fieldValue {
                color: #E4E4E7;
                font-size: 12px;
                font-weight: bold;
            }

            QFrame#warningCard {
                background-color: #211B35;
                border: 1px solid #7546D8;
                border-radius: 10px;
            }

            QLabel#warningLabel {
                color: #C4B5FD;
                font-size: 12px;
            }

            QPushButton {
                border: none;
                border-radius: 8px;
                padding: 10px 18px;
                min-width: 90px;
                font-size: 12px;
                font-weight: bold;
            }

            QPushButton#primaryButton {
                background-color: #7546D8;
                color: white;
            }

            QPushButton#primaryButton:hover {
                background-color: #8B5CF6;
            }

            QPushButton#secondaryButton {
                background-color: #29243A;
                color: #D4D4D8;
            }

            QPushButton#secondaryButton:hover {
                background-color: #3B2A5A;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(16)

        icon_label = QLabel("◇")
        icon_label.setObjectName("iconLabel")
        icon_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(icon_label)

        heading = QLabel("Pair New Device")
        heading.setObjectName("headingLabel")
        heading.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(heading)

        description = QLabel(
            "Review the device information before "
            "starting the pairing process."
        )
        description.setObjectName("descriptionLabel")
        description.setWordWrap(True)
        description.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(description)

        layout.addWidget(self.create_device_details())

        warning_card = QFrame()
        warning_card.setObjectName("warningCard")

        warning_layout = QVBoxLayout(warning_card)
        warning_layout.setContentsMargins(14, 12, 14, 12)

        warning_label = QLabel(
            "Security notice\n"
            "Only connect to devices on your own trusted network. "
            "This connection transfers mouse and keyboard input "
            "directly, without additional authentication."
        )
        warning_label.setObjectName("warningLabel")
        warning_label.setWordWrap(True)

        warning_layout.addWidget(warning_label)
        layout.addWidget(warning_card)

        layout.addWidget(
            self.create_buttons("Pair Device")
        )


class ConnectionDialog(BaseDeviceDialog):

    def __init__(
        self,
        device: DiscoveredDevice,
        parent: QWidget | None = None,
    ):
        super().__init__(
            device=device,
            title="Connect to Device",
            parent=parent,
        )

        self.setStyleSheet("""
            QDialog {
                background-color: #11101B;
            }

            QFrame#detailsCard {
                background-color: #171426;
                border: 1px solid #3B2A5A;
                border-radius: 12px;
            }

            QFrame#connectionCard {
                background-color: #211B35;
                border: 1px solid #3B2A5A;
                border-radius: 10px;
            }

            QLabel {
                background-color: transparent;
            }

            QLabel#iconLabel {
                color: #60A5FA;
                font-size: 34px;
                font-weight: bold;
            }

            QLabel#headingLabel {
                color: #FFFFFF;
                font-size: 20px;
                font-weight: bold;
            }

            QLabel#descriptionLabel {
                color: #A1A1AA;
                font-size: 12px;
            }

            QLabel#fieldName {
                color: #A1A1AA;
                font-size: 12px;
            }

            QLabel#fieldValue {
                color: #E4E4E7;
                font-size: 12px;
                font-weight: bold;
            }

            QLabel#connectionLabel {
                color: #93C5FD;
                font-size: 12px;
                font-weight: bold;
            }

            QPushButton {
                border: none;
                border-radius: 8px;
                padding: 10px 18px;
                min-width: 90px;
                font-size: 12px;
                font-weight: bold;
            }

            QPushButton#primaryButton {
                background-color: #2563EB;
                color: white;
            }

            QPushButton#primaryButton:hover {
                background-color: #3B82F6;
            }

            QPushButton#secondaryButton {
                background-color: #29243A;
                color: #D4D4D8;
            }

            QPushButton#secondaryButton:hover {
                background-color: #3B2A5A;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(16)

        icon_label = QLabel("⇄")
        icon_label.setObjectName("iconLabel")
        icon_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(icon_label)

        heading = QLabel("Connect to Device")
        heading.setObjectName("headingLabel")
        heading.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(heading)

        description = QLabel(
            "You are about to establish a connection "
            "with this device."
        )
        description.setObjectName("descriptionLabel")
        description.setWordWrap(True)
        description.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(description)

        layout.addWidget(self.create_device_details())

        connection_card = QFrame()
        connection_card.setObjectName("connectionCard")

        connection_layout = QVBoxLayout(connection_card)
        connection_layout.setContentsMargins(14, 12, 14, 12)

        connection_label = QLabel(
            "Connection type: Direct peer-to-peer"
        )
        connection_label.setObjectName("connectionLabel")

        connection_layout.addWidget(connection_label)
        layout.addWidget(connection_card)

        layout.addWidget(
            self.create_buttons("Connect")
        )