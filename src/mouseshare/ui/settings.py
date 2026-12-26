import socket
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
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


class SettingsWidget(QWidget):
    settings_saved = Signal(str, bool)

    def __init__(self, parent=None, device_id: str = ""):
        super().__init__(parent)

        self.settings = QSettings("MouseShare", "MouseShare")
        self.device_name = self.settings.value("device_name", "", type=str)

        if not self.device_name:
            self.device_name = socket.gethostname() or "My Computer"
            self.settings.setValue("device_name", self.device_name)
            self.settings.sync()

        self.device_id = device_id

        self.setStyleSheet("background-color: #11101B;")

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(20, 20, 20, 20)
        self.main_layout.setSpacing(18)

        self._create_header()
        self._create_settings_content()

    def _create_header(self):
        self.title = QLabel("Settings")
        self.title.setStyleSheet("""
            color: #FFFFFF;
            font-size: 26px;
            font-weight: bold;
        """)

        self.description = QLabel(
            "Customize how MouseShare works on this device."
        )
        self.description.setStyleSheet("""
            color: #A1A1AA;
            font-size: 12px;
        """)

        self.main_layout.addWidget(self.title)
        self.main_layout.addWidget(self.description)

    def _create_settings_content(self):
        self.content_layout = QHBoxLayout()
        self.content_layout.setSpacing(16)

        self.main_layout.addLayout(self.content_layout)

        self.save_button = QPushButton("Save Changes")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.setFixedWidth(140)
        self.save_button.setMinimumHeight(40)
        self.save_button.setStyleSheet("""
            QPushButton {
                background-color: #7546D8;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #8B5CF6;
            }
        """)
        self.save_button.clicked.connect(self.save_settings)

        self.main_layout.addWidget(
            self.save_button,
            alignment=Qt.AlignmentFlag.AlignRight,
        )

        self._create_navigation()
        self._create_pages()

    def _create_navigation(self):
        self.navigation_card = QFrame()
        self.navigation_card.setFixedWidth(170)
        self.navigation_card.setStyleSheet("""
            QFrame {
                background-color: #171426;
                border: 1px solid #29243A;
                border-radius: 12px;
            }
        """)

        self.navigation_layout = QVBoxLayout(self.navigation_card)
        self.navigation_layout.setContentsMargins(10, 14, 10, 14)
        self.navigation_layout.setSpacing(8)
        self.navigation_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop
        )

        navigation_title = QLabel("CATEGORIES")
        navigation_title.setStyleSheet("""
            color: #77718D;
            font-size: 10px;
            font-weight: bold;
            padding: 4px 8px;
            border: none;
        """)

        self.navigation_layout.addWidget(navigation_title)

        self.navigation_group = QButtonGroup(self)
        self.navigation_group.setExclusive(True)

        self.general_button = self._create_navigation_button(
            "General"
        )
        self.clipboard_button = self._create_navigation_button(
            "Clipboard"
        )

        self.navigation_group.addButton(self.general_button, 0)
        self.navigation_group.addButton(self.clipboard_button, 1)

        self.general_button.setChecked(True)

        self.navigation_layout.addWidget(self.general_button)
        self.navigation_layout.addWidget(self.clipboard_button)
        self.navigation_layout.addStretch()

        self.content_layout.addWidget(self.navigation_card)

    def _create_navigation_button(self, title):
        button = QPushButton(title)
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setStyleSheet("""
            QPushButton {
                color: #C4C0D3;
                background-color: transparent;
                border: none;
                border-radius: 7px;
                padding: 11px 10px;
                text-align: left;
                font-size: 13px;
            }

            QPushButton:hover {
                background-color: #211B35;
                color: #FFFFFF;
            }

            QPushButton:checked {
                background-color: #30234D;
                color: #C4B5FD;
                font-weight: bold;
                border-left: 3px solid #8B5CF6;
            }
        """)
        return button

    def _create_pages(self):
        self.pages = QStackedWidget()
        self.content_layout.addWidget(self.pages, 1)

        self.general_page = self._create_general_page()
        self.clipboard_page = self._create_clipboard_page()

        self.pages.addWidget(self.general_page)
        self.pages.addWidget(self.clipboard_page)

        self.general_button.clicked.connect(
            lambda: self.pages.setCurrentIndex(0)
        )
        self.clipboard_button.clicked.connect(
            lambda: self.pages.setCurrentIndex(1)
        )

    def _create_general_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        section_title = QLabel("General")
        section_title.setStyleSheet("""
            color: #FFFFFF;
            font-size: 18px;
            font-weight: bold;
        """)

        section_description = QLabel(
            "Manage the basic identity of this device."
        )
        section_description.setStyleSheet("""
            color: #A1A1AA;
            font-size: 12px;
        """)

        layout.addWidget(section_title)
        layout.addWidget(section_description)

        self.device_card = self._create_card()
        card_layout = QVBoxLayout(self.device_card)
        card_layout.setContentsMargins(20, 18, 20, 20)
        card_layout.setSpacing(10)

        device_title = QLabel("Device Name")
        device_title.setStyleSheet(self._field_title_style())

        device_description = QLabel(
            "This name is shown to other devices on your network."
        )
        device_description.setStyleSheet(self._description_style())

        self.device_name_input = QLineEdit()
        self.device_name_input.setPlaceholderText(
            "Enter your device name"
        )
        self.device_name_input.setText(self.device_name)
        self.device_name_input.setMinimumHeight(40)
        self.device_name_input.setStyleSheet("""
            QLineEdit {
                background-color: #211B35;
                color: #FFFFFF;
                border: 1px solid #39304F;
                border-radius: 7px;
                padding: 8px 11px;
                font-size: 13px;
            }

            QLineEdit:focus {
                border: 1px solid #8B5CF6;
            }
        """)

        card_layout.addWidget(device_title)
        card_layout.addWidget(device_description)
        card_layout.addWidget(self.device_name_input)

        if self.device_id:
            device_id_title = QLabel("Device ID")
            device_id_title.setStyleSheet(self._field_title_style())

            device_id_value = QLabel(self.device_id)
            device_id_value.setStyleSheet(self._description_style())
            device_id_value.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            device_id_value.setWordWrap(True)

            card_layout.addSpacing(6)
            card_layout.addWidget(device_id_title)
            card_layout.addWidget(device_id_value)

        layout.addWidget(self.device_card)

        if sys.platform.startswith("win"):
            from ..permissions.manager import (
                get_permission_hint,
                request_network_access,
            )

            firewall_card = self._create_card()
            firewall_layout = QVBoxLayout(firewall_card)
            firewall_layout.setContentsMargins(20, 18, 20, 20)
            firewall_layout.setSpacing(10)

            firewall_title = QLabel("Windows Firewall")
            firewall_title.setStyleSheet(self._field_title_style())

            firewall_description = QLabel(
                get_permission_hint() or ""
            )
            firewall_description.setWordWrap(True)
            firewall_description.setStyleSheet(
                self._description_style()
            )

            self.firewall_button = QPushButton(
                "Allow Firewall Access"
            )
            self.firewall_button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            self.firewall_button.setFixedWidth(190)
            self.firewall_button.setMinimumHeight(36)
            self.firewall_button.setStyleSheet("""
                QPushButton {
                    background-color: #211B35;
                    color: #C4B5FD;
                    border: 1px solid #7546D8;
                    border-radius: 8px;
                    padding: 8px 12px;
                    font-size: 13px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #30234D;
                }
            """)
            self.firewall_button.clicked.connect(
                request_network_access
            )

            firewall_layout.addWidget(firewall_title)
            firewall_layout.addWidget(firewall_description)
            firewall_layout.addWidget(
                self.firewall_button,
                alignment=Qt.AlignmentFlag.AlignLeft,
            )
            layout.addWidget(firewall_card)

        layout.addStretch()

        return page

    def _create_clipboard_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        section_title = QLabel("Clipboard")
        section_title.setStyleSheet("""
            color: #FFFFFF;
            font-size: 18px;
            font-weight: bold;
        """)

        section_description = QLabel(
            "Control clipboard sharing between your devices."
        )
        section_description.setStyleSheet("""
            color: #A1A1AA;
            font-size: 12px;
        """)

        layout.addWidget(section_title)
        layout.addWidget(section_description)

        self.clipboard_card = self._create_card()
        card_layout = QVBoxLayout(self.clipboard_card)
        card_layout.setContentsMargins(20, 18, 20, 20)
        card_layout.setSpacing(10)

        clipboard_title = QLabel("Clipboard Sharing")
        clipboard_title.setStyleSheet(self._field_title_style())

        clipboard_description = QLabel(
            "Allow MouseShare to share clipboard content "
            "between connected devices."
        )
        clipboard_description.setWordWrap(True)
        clipboard_description.setStyleSheet(self._description_style())

        self.clipboard_checkbox = QCheckBox(
            "Enable Clipboard Sharing"
        )
        self.clipboard_checkbox.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.clipboard_checkbox.setChecked(
            self.settings.value(
                "clipboard_enabled",
                False,
                type=bool,
            )
        )

        checkmark_path = (
            Path(__file__).parent / "assets" / "checkmark.svg"
        )

        self.clipboard_checkbox.setStyleSheet(f"""
            QCheckBox {{
                color: #FFFFFF;
                font-size: 13px;
                spacing: 10px;
                background-color: transparent;
            }}

            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
            }}

            QCheckBox::indicator:checked {{
                background-color: #211B35;
                border: 1px solid #A78BFA;
                border-radius: 4px;
                image: url("{checkmark_path.as_posix()}");
            }}

            QCheckBox::indicator:unchecked {{
                background-color: #211B35;
                border: 1px solid #7546D8;
                border-radius: 4px;
            }}
        """)

        card_layout.addWidget(clipboard_title)
        card_layout.addWidget(clipboard_description)
        card_layout.addSpacing(8)
        card_layout.addWidget(self.clipboard_checkbox)

        layout.addWidget(self.clipboard_card)
        layout.addStretch()

        return page

    @staticmethod
    def _create_card():
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #171426;
                border: 1px solid #39304F;
                border-radius: 12px;
            }
        """)
        return card

    @staticmethod
    def _field_title_style():
        return """
            color: #C4B5FD;
            font-size: 14px;
            font-weight: bold;
            background-color: transparent;
            border: none;
        """

    @staticmethod
    def _description_style():
        return """
            color: #A1A1AA;
            font-size: 12px;
            background-color: transparent;
            border: none;
        """

    def save_settings(self):
        device_name = self.device_name_input.text().strip()

        if not device_name:
            QMessageBox.warning(
                self,
                "Invalid Device Name",
                "Device name cannot be empty.",
            )
            return

        clipboard_enabled = self.clipboard_checkbox.isChecked()

        self.settings.setValue("device_name", device_name)
        self.device_name = device_name
        self.settings.setValue(
            "clipboard_enabled",
            clipboard_enabled,
        )

        self.settings_saved.emit(
            device_name,
            clipboard_enabled,
        )

        QMessageBox.information(
            self,
            "Settings Saved",
            "Settings saved successfully.",
        )