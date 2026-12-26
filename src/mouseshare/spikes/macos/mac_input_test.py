import Quartz


class InputMonitoringPermissionError(Exception):
    pass

class MacPermissionManager:
    def __init__(self):
        pass

    def has_input_monitoring_permission(self):
        test = Quartz.CGPreflightListenEventAccess()
        if test is False:
            raise InputMonitoringPermissionError(
                "You don't have the permission"
                "please check your system setting."
            )
