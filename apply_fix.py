"""Run from the project root: python apply_fix.py"""
import re
from pathlib import Path

CONTROLLER = Path("src/mouseshare/input/edge_switch_controller.py")
WINDOWS = Path("src/mouseshare/input/platforms/windows.py")

HELPER = '''def _clamp_to_desktop(self, position):
    # A low-level hook reports the position before Windows clips it.
    if self.user32 is None:
        return position

    # 76..79: virtual desktop left, top, width, height
    left, top, width, height = (
        self.user32.GetSystemMetrics(i) for i in (76, 77, 78, 79)
    )

    if width <= 0 or height <= 0:
        return position

    x, y = position
    return (
        min(max(x, left), left + width - 1),
        min(max(y, top), top + height - 1),
    )

'''

CLAMP = '''local = self._screen_bounds[self.device_id]
x = min(max(x, local.origin_x), local.origin_x + local.width - 1)
y = min(max(y, local.origin_y), local.origin_y + local.height - 1)

'''


def indent(block, spaces):
    return "".join(
        " " * spaces + line if line.strip() else line
        for line in block.splitlines(True)
    )


def load(path):
    raw = path.read_bytes()
    newline = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("utf-8").replace("\r\n", "\n"), newline


def save(path, text, newline):
    path.write_bytes(text.replace("\n", newline).encode("utf-8"))


def fix_controller():
    text, newline = load(CONTROLLER)
    if "local.origin_x + local.width - 1" in text:
        return "already fixed"
    match = re.search(r"^([ \t]*)destination_position = mapper\.map_position\(", text, re.M)
    if not match:
        return "NOT FOUND: mapper.map_position"
    block = indent(CLAMP, len(match[1]))
    save(CONTROLLER, text[:match.start()] + block + text[match.start():], newline)
    return "fixed"


def fix_windows():
    text, newline = load(WINDOWS)
    if "_clamp_to_desktop" in text:
        return "already fixed"
    call = re.compile(r"self\.edge_switch_handler\(\s*\*position\s*\)")
    method = re.search(r"^([ \t]*)def _run_edge_switch\(", text, re.M)
    if not method or not call.search(text):
        return "NOT FOUND: _run_edge_switch / edge_switch_handler(*position)"
    block = indent(HELPER, len(method[1]))
    text = text[:method.start()] + block + text[method.start():]
    text = call.sub("self.edge_switch_handler(*self._clamp_to_desktop(position))", text)
    save(WINDOWS, text, newline)
    return "fixed"


for path, fix in ((CONTROLLER, fix_controller), (WINDOWS, fix_windows)):
    print(path, "->", fix() if path.exists() else "FILE NOT FOUND (run from project root)")
