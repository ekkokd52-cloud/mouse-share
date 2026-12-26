import logging
import subprocess
import sys
import uuid

from PySide6.QtCore import QSettings

logger = logging.getLogger(__name__)


class DeviceIdentity:

    MACHINE_FINGERPRINT_KEY = "machine_fingerprint"

    def __init__(self, settings=None):
        self.settings = (
            settings
            if settings is not None
            else QSettings("MouseShare", "MouseShare")
        )

    def get_machine_fingerprint(self) -> str | None:
        """Return a stable identifier of the physical OS installation.

        QSettings lives under HKCU on Windows, so two Windows machines that
        share a roaming/copied user profile would otherwise generate the exact
        same device UUID and silently ignore each other during discovery.
        """
        try:
            if sys.platform == "win32":
                import winreg

                with winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"SOFTWARE\Microsoft\Cryptography",
                ) as key:
                    machine_guid, _ = winreg.QueryValueEx(
                        key,
                        "MachineGuid",
                    )

                if machine_guid:
                    return f"windows:{machine_guid}"

            elif sys.platform == "darwin":
                output = subprocess.check_output(
                    [
                        "ioreg",
                        "-rd1",
                        "-c",
                        "IOPlatformExpertDevice",
                    ],
                    text=True,
                    timeout=2,
                )

                for line in output.splitlines():
                    if "IOPlatformUUID" in line and '"' in line:
                        platform_uuid = line.split('"')[-2].strip()

                        if platform_uuid:
                            return f"macos:{platform_uuid}"

        except Exception:
            logger.debug(
                "Could not read OS machine fingerprint.",
                exc_info=True,
            )

        return None

    @staticmethod
    def _is_valid_uuid(value) -> bool:
        if not isinstance(value, str) or not value:
            return False

        try:
            return str(uuid.UUID(value)) == value
        except ValueError:
            return False

    def get_device_id(self) -> str:
        stored_fingerprint = self.settings.value(
            self.MACHINE_FINGERPRINT_KEY
        )
        current_fingerprint = self.get_machine_fingerprint()

        device_id = self.settings.value("device_id")

        # A copied/roaming user profile carries its old device_id to another
        # machine. Regenerate it whenever the underlying machine changes.
        if (
            stored_fingerprint
            and current_fingerprint
            and stored_fingerprint != current_fingerprint
        ):
            logger.info(
                "Machine fingerprint changed; generating a new device ID."
            )
            device_id = None

        if not self._is_valid_uuid(device_id):
            device_id = str(uuid.uuid4())
            self.settings.setValue("device_id", device_id)

        if (
            current_fingerprint
            and stored_fingerprint != current_fingerprint
        ):
            self.settings.setValue(
                self.MACHINE_FINGERPRINT_KEY,
                current_fingerprint,
            )

        self.settings.sync()
        return device_id
