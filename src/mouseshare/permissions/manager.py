"""Platform permission and firewall guidance."""

import sys

from .windows import firewall_hint, request_firewall_access


def get_permission_hint() -> str | None:
    if sys.platform.startswith("win"):
        return firewall_hint()

    if sys.platform == "darwin":
        return (
            "macOS requires Input Monitoring and Accessibility access "
            "for MouseShare in System Settings > Privacy & Security."
        )

    return None


def request_network_access() -> bool:
    if sys.platform.startswith("win"):
        return request_firewall_access()

    return False
