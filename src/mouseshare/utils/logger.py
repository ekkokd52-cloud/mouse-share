import faulthandler
import logging
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

LOG_DIR = Path.home() / ".mouseshare" / "logs"
LOG_FILE = LOG_DIR / "mouseshare.log"
ISSUES_FILE = LOG_DIR / "issues_detail.log"
FAULT_FILE = LOG_DIR / "faulthandler.log"

MAX_LOG_SIZE = 10 * 1024 * 1024
LOG_BACKUP_COUNT = 10
ISSUES_BACKUP_COUNT = 15

_CONFIG_LOCK = threading.RLock()
_HOOKS_INSTALLED = False
_FAULTHANDLER_STREAM = None
_LOGGING_CONFIGURED = False


def _ensure_log_directory() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def _format_exception(
    exc_type: type[BaseException],
    exc_value: BaseException,
    exc_tb: TracebackType | None,
) -> str:
    return "".join(
        traceback.format_exception(exc_type, exc_value, exc_tb)
    ).strip()


def _configure_logging() -> None:
    global _LOGGING_CONFIGURED

    with _CONFIG_LOCK:
        if _LOGGING_CONFIGURED:
            return

        _ensure_log_directory()

        root_logger = logging.getLogger("mouseshare")
        root_logger.setLevel(logging.DEBUG)
        root_logger.propagate = False

        formatter = logging.Formatter(
            fmt=(
                "%(asctime)s.%(msecs)03d | "
                "%(levelname)-8s | "
                "%(name)s | "
                "%(pathname)s:%(lineno)d (%(funcName)s) | "
                "Thread:%(threadName)s(%(thread)d) | "
                "Process:%(process)d | "
                "%(message)s"
            ),
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        if sys.stdout is not None:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.DEBUG)
            console_handler.setFormatter(formatter)
            root_logger.addHandler(console_handler)

        file_handler = RotatingFileHandler(
            filename=LOG_FILE,
            maxBytes=MAX_LOG_SIZE,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)

        issues_handler = RotatingFileHandler(
            filename=ISSUES_FILE,
            maxBytes=MAX_LOG_SIZE,
            backupCount=ISSUES_BACKUP_COUNT,
            encoding="utf-8",
        )
        issues_handler.setLevel(logging.WARNING)
        issues_handler.setFormatter(formatter)

        root_logger.addHandler(file_handler)
        root_logger.addHandler(issues_handler)

        _LOGGING_CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    _configure_logging()

    if name == "mouseshare":
        return logging.getLogger("mouseshare")

    if name.startswith("mouseshare."):
        logger_name = name
    else:
        logger_name = f"mouseshare.{name}"

    return logging.getLogger(logger_name)


def install_global_exception_hooks(
    logger_name: str = "fatal",
) -> None:
    global _HOOKS_INSTALLED
    global _FAULTHANDLER_STREAM

    with _CONFIG_LOCK:
        if _HOOKS_INSTALLED:
            return

        fatal_logger = get_logger(logger_name)

        def _sys_hook(
            exc_type: type[BaseException],
            exc_value: BaseException,
            exc_tb: TracebackType | None,
        ) -> None:
            details = _format_exception(
                exc_type,
                exc_value,
                exc_tb,
            )

            fatal_logger.critical(
                "UNCAUGHT MAIN EXCEPTION:\n%s",
                details,
            )

            sys.__excepthook__(
                exc_type,
                exc_value,
                exc_tb,
            )

        def _thread_hook(
            args: threading.ExceptHookArgs,
        ) -> None:
            thread_name = (
                args.thread.name if args.thread else "unknown"
            )
            thread_id = (
                args.thread.ident if args.thread else -1
            )

            details = _format_exception(
                args.exc_type,
                args.exc_value,
                args.exc_traceback,
            )

            fatal_logger.critical(
                "UNCAUGHT THREAD EXCEPTION "
                "(name=%s, ident=%s):\n%s",
                thread_name,
                thread_id,
                details,
            )

        sys.excepthook = _sys_hook
        threading.excepthook = _thread_hook

        _ensure_log_directory()

        _FAULTHANDLER_STREAM = FAULT_FILE.open(
            "a",
            encoding="utf-8",
        )

        faulthandler.enable(
            file=_FAULTHANDLER_STREAM,
            all_threads=True,
        )

        _HOOKS_INSTALLED = True


def log_exception(
    logger: logging.Logger,
    context: str,
    exc: BaseException | None = None,
) -> None:
    if exc is not None:
        logger.error(
            "%s | %s: %s",
            context,
            type(exc).__name__,
            exc,
            exc_info=(
                type(exc),
                exc,
                exc.__traceback__,
            ),
        )
    else:
        logger.exception(context)