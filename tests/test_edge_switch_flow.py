import queue
import threading
import time

import pytest

from mouseshare.core.events import MouseMove
from mouseshare.input.computer import Computer
from mouseshare.input.controller import InputController
from mouseshare.input.edge_switch_controller import EdgeSwitchController
from mouseshare.input.edge_switching import (
    Edge,
    EdgeSwitching,
    ScreenBounds,
)
from mouseshare.input.topology import DeviceTopology
from mouseshare.network.session import ConnectionManager


class FakeCapture:

    def __init__(self):
        self.local_input_blocked = None
        self.edge_switch_handler = None
        self.stop_requested = threading.Event()

    def start(self):
        self.stop_requested.wait(timeout=30)

    def stop(self):
        self.stop_requested.set()


class FakeInjector:

    def __init__(self):
        self.events = []
        self.moves = []

    def inject(self, event):
        self.events.append(event)

    def move_mouse_to(self, x, y):
        self.moves.append((x, y))


class FakeComputer(Computer):

    def _initialize_platform(self):
        self.input_capture = FakeCapture()
        self.input_injector = FakeInjector()

    def move_mouse_to(self, x, y):
        self.input_injector.move_mouse_to(x, y)


class Node:

    def __init__(self, device_id, bounds):
        self.device_id = device_id
        self.bounds = bounds
        self.manager = ConnectionManager(device_id)
        self.computer = FakeComputer()
        self.sent = []
        self.transfers = queue.Queue()

        topology = DeviceTopology()

        self.edge_controller = EdgeSwitchController(
            device_id=device_id,
            edge_switching=EdgeSwitching(bounds),
            topology=topology,
            screen_bounds=bounds,
        )

        self.input = InputController(
            computer=self.computer,
            send_event=self.manager.broadcast_event,
            edge_switch_controller=self.edge_controller,
            request_cursor_transfer=lambda dest, x, y: (
                self.manager.send_cursor_transfer(dest, x, y)
            ),
        )

        self.manager.set_event_handler(self.input.handle_remote_event)
        self.manager.set_cursor_ownership_handler(
            self.input.set_cursor_owner
        )
        self.manager.set_cursor_transfer_handler(self.on_transfer)

    def on_transfer(self, source_id, x, y):
        entry = self.edge_controller.get_entry_position(x, y)
        self.computer.move_mouse_to(*entry)

    def press_cursor_at(self, x, y):
        return self.input.handle_edge_switch(x, y)


def wait_for(condition, timeout=3.0):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        if condition():
            return True

        time.sleep(0.01)

    return False


@pytest.fixture
def nodes():
    left = Node("device_a", ScreenBounds(1920, 1080))
    right = Node("device_b", ScreenBounds(1440, 900))

    for node in (left, right):
        node.manager.start_listener(host="127.0.0.1")
        node.input.start()

    left.edge_controller.register_screen("device_b", right.bounds)
    right.edge_controller.register_screen("device_a", left.bounds)

    left.edge_controller.topology.connect(
        "device_a", Edge.RIGHT, "device_b", Edge.LEFT
    )
    left.edge_controller.topology.connect(
        "device_b", Edge.LEFT, "device_a", Edge.RIGHT
    )
    right.edge_controller.topology.connect(
        "device_a", Edge.RIGHT, "device_b", Edge.LEFT
    )
    right.edge_controller.topology.connect(
        "device_b", Edge.LEFT, "device_a", Edge.RIGHT
    )

    left.manager.connect(
        "device_b",
        "127.0.0.1",
        right.manager.listening_port,
    )

    assert wait_for(
        lambda: right.manager.get_connection("device_a") is not None
    )

    yield left, right

    for node in (left, right):
        node.input.stop()
        node.manager.stop_listener()

        for device_id in node.manager.get_connected_device_ids():
            node.manager.remove_connection(device_id)


def test_cursor_crosses_to_peer_and_back(nodes):
    left, right = nodes

    assert left.input.is_cursor_owner()
    assert right.input.is_cursor_owner()

    assert left.press_cursor_at(1919, 540) is True

    assert wait_for(
        lambda: not left.input.is_cursor_owner()
        and right.input.is_cursor_owner()
    )

    assert len(right.computer.input_injector.moves) == 1

    entry_x, entry_y = right.computer.input_injector.moves[0]
    assert entry_x == 3
    assert abs(entry_y - 450) <= 2

    assert left.input.is_forwarding_input() is True
    assert right.input.is_forwarding_input() is False

    move = MouseMove(5, 0)
    left.input.event_queue.put(move)

    assert wait_for(
        lambda: move in right.computer.input_injector.events
    )

    time.sleep(0.35)

    assert right.press_cursor_at(0, 450) is True

    assert wait_for(
        lambda: left.input.is_cursor_owner()
        and not right.input.is_cursor_owner()
    )

    back_x, back_y = left.computer.input_injector.moves[0]
    assert back_x == 1920 - 1 - 3
    assert abs(back_y - 540) <= 3


def test_no_transfer_when_cursor_is_not_on_an_edge(nodes):
    left, _ = nodes

    assert left.press_cursor_at(960, 540) is False
    assert left.input.is_cursor_owner()


def test_transfer_is_not_repeated_during_cooldown(nodes):
    left, _ = nodes

    assert left.press_cursor_at(1919, 540) is True
    assert left.press_cursor_at(1919, 541) is False


def test_losing_last_connection_returns_cursor_to_local_device(nodes):
    left, right = nodes

    assert left.press_cursor_at(1919, 540) is True

    assert wait_for(lambda: not left.input.is_cursor_owner())

    left.manager.remove_connection("device_b")

    assert wait_for(left.input.is_cursor_owner)
