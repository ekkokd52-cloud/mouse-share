"""Run from the project root: python hide_cursor.py"""
from pathlib import Path

WINDOWS = Path("src/mouseshare/input/platforms/windows.py")

BLOCK = '''

# --- Hide the parked cursor while input is forwarded to the other computer ---
_SYSTEM_CURSOR_IDS = (
    32512, 32513, 32514, 32515, 32516, 32642, 32643,
    32644, 32645, 32646, 32648, 32649, 32650, 32651,
)


def _set_cursor_visible(visible):
    if not sys.platform.startswith("win"):
        return
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)

        if visible:
            # SPI_SETCURSORS reloads the user's normal cursors.
            user32.SystemParametersInfoW(0x0057, 0, None, 0)
            return

        user32.CreateCursor.restype = ctypes.c_void_p
        user32.CreateCursor.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_char_p,
        ]
        user32.SetSystemCursor.argtypes = [ctypes.c_void_p, wintypes.DWORD]

        and_mask = b"\\xff" * 128
        xor_mask = bytes(128)

        for cursor_id in _SYSTEM_CURSOR_IDS:
            # SetSystemCursor destroys the handle, so create one per ID.
            blank = user32.CreateCursor(None, 0, 0, 32, 32, and_mask, xor_mask)
            user32.SetSystemCursor(blank, cursor_id)
    except Exception:
        logger.exception("Could not change cursor visibility.")


def _with_cursor(method, visible):
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        finally:
            _set_cursor_visible(visible)

    return wrapper


for _name, _visible in (
    ("_begin_forwarding", False),
    ("_end_forwarding", True),
    ("start", True),  # recover if a previous run crashed while hidden
    ("stop", True),
):
    setattr(
        WindowsInputCapture,
        _name,
        _with_cursor(getattr(WindowsInputCapture, _name), _visible),
    )
'''

if not WINDOWS.exists():
    raise SystemExit("windows.py not found (run from project root)")

raw = WINDOWS.read_bytes()
if b"_set_cursor_visible" in raw:
    print("already applied")
else:
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    WINDOWS.write_bytes(raw + BLOCK.encode().replace(b"\n", newline))
    print("applied")
