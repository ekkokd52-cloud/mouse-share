"""Windows Firewall helpers for MouseShare peer-to-peer traffic."""

import ctypes
import logging
import sys

logger = logging.getLogger(__name__)

FIREWALL_RULE_NAME = "MouseShare"
UDP_DISCOVERY_PORT = 24801
TCP_PORT_RANGE = "24800-24900"


def firewall_rule_arguments() -> list[list[str]]:
    return [
        [
            "advfirewall",
            "firewall",
            "delete",
            "rule",
            f"name={FIREWALL_RULE_NAME} UDP",
        ],
        [
            "advfirewall",
            "firewall",
            "add",
            "rule",
            f"name={FIREWALL_RULE_NAME} UDP",
            "dir=in",
            "action=allow",
            "protocol=UDP",
            f"localport={UDP_DISCOVERY_PORT}",
            "profile=any",
        ],
        [
            "advfirewall",
            "firewall",
            "delete",
            "rule",
            f"name={FIREWALL_RULE_NAME} TCP",
        ],
        [
            "advfirewall",
            "firewall",
            "add",
            "rule",
            f"name={FIREWALL_RULE_NAME} TCP",
            "dir=in",
            "action=allow",
            "protocol=TCP",
            f"localport={TCP_PORT_RANGE}",
            "profile=any",
        ],
    ]


def firewall_hint() -> str:
    return (
        "If another Windows computer is not discovered, allow "
        "UDP 24801 and TCP 24800-24900 in Windows Firewall "
        "(Settings > General > Allow Firewall Access)."
    )


def request_firewall_access() -> bool:
    """Request elevated netsh rules via UAC. Returns True if launched."""
    if not sys.platform.startswith("win"):
        return False

    try:
        shell32 = ctypes.windll.shell32
        shell32.ShellExecuteW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_int,
        ]
        shell32.ShellExecuteW.restype = ctypes.c_void_p

        # Pass the fixed netsh commands inline (no writable script file)
        # and let "runas" trigger the standard UAC prompt.
        commands = [
            "netsh " + " ".join(args)
            for args in firewall_rule_arguments()
        ]

        result = shell32.ShellExecuteW(
            None,
            "runas",
            "cmd.exe",
            '/c "' + " & ".join(commands) + '"',
            None,
            0,
        )

        launched = int(result) > 32
        if not launched:
            logger.warning(
                "Firewall elevation was cancelled or failed (code=%s).",
                result,
            )

        return launched

    except Exception:
        logger.exception("Could not request Windows Firewall access.")
        return False
