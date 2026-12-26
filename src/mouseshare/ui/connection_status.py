from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout


class ConnectionStatusWidget(QFrame):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("connectionCard")
        self.setMinimumHeight(130)

        self.setStyleSheet("""
            QFrame#connectionCard {
                background-color: #171426;
                border: 1px solid #7546D8;
                border-radius: 14px;
            }
        """)

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(18, 16, 18, 16)
        self.layout.setSpacing(8)

        self.title_label = QLabel("Connection Status")
        self.title_label.setStyleSheet("""
            color: #A78BFA;
            font-size: 14px;
            font-weight: bold;
            background-color: transparent;
        """)

        self.status_label = QLabel("Disconnected")
        self.status_label.setStyleSheet("""
            color: #F87171;
            font-size: 20px;
            font-weight: bold;
            background-color: transparent;
        """)

        self.description_label = QLabel(
            "Waiting for connection..."
        )
        self.description_label.setWordWrap(True)
        self.description_label.setStyleSheet("""
            color: #A1A1AA;
            font-size: 12px;
            background-color: transparent;
        """)

        self.detail_label = QLabel("")
        self.detail_label.setWordWrap(True)
        self.detail_label.setStyleSheet("""
            color: #C4B5FD;
            font-size: 12px;
            background-color: transparent;
        """)

        self.layout.addWidget(self.title_label)
        self.layout.addWidget(self.status_label)
        self.layout.addWidget(self.description_label)
        self.layout.addWidget(self.detail_label)

    def set_status(
        self,
        status: str,
        description: str,
        detail: str = "",
    ) -> None:

        self.status_label.setText(status)
        self.description_label.setText(description)
        self.detail_label.setText(detail)

        status_colors = {
            "connected": "#4ADE80",
            "online": "#A78BFA",
            "connecting": "#FBBF24",
            "disconnected": "#F87171",
            "offline": "#F87171",
            "error": "#F87171",
        }

        color = status_colors.get(
            status.strip().lower(),
            "#A78BFA",
        )

        self.status_label.setStyleSheet(f"""
            color: {color};
            font-size: 20px;
            font-weight: bold;
            background-color: transparent;
        """)
