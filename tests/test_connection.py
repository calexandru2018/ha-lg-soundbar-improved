"""Connection-lifecycle tests for LGSoundbarClient against a local fake bar.

They cover the dead-connection cases that used to leave the client stuck:
the bar closing the socket, the bar going silent (half-open connection), and
a send failing on a dead socket.
"""

import socket
import threading
import time

import protocol
import pytest


class FakeBar:
    """A TCP server that accepts connections and can drop or ignore them."""

    def __init__(self) -> None:
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", 0))
        self.server.listen()
        self.port = self.server.getsockname()[1]
        self.connections: list[socket.socket] = []
        self._thread = threading.Thread(target=self._accept, daemon=True)
        self._thread.start()

    def _accept(self) -> None:
        while True:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            self.connections.append(conn)

    def push(self, payload: dict) -> None:
        self.connections[-1].sendall(protocol.encrypt(payload))

    def drop_all(self) -> None:
        for conn in self.connections:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            conn.close()

    def close(self) -> None:
        self.drop_all()
        # shutdown() wakes the thread blocked in accept(); close() alone doesn't.
        try:
            self.server.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.server.close()
        self._thread.join(2)


class _BrokenPipeSocket:
    """Wraps a real socket; sending fails like a dead connection does."""

    def __init__(self, real: socket.socket) -> None:
        self._real = real

    def sendall(self, data: bytes) -> None:
        raise BrokenPipeError(32, "Broken pipe")

    def __getattr__(self, name: str):
        return getattr(self._real, name)


def wait_for(condition, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture(autouse=True)
def _allow_sockets(socket_enabled):
    """These tests talk to a real local socket; the HA test plugin blocks them."""
    yield


@pytest.fixture
def bar():
    fake = FakeBar()
    yield fake
    fake.close()


def make_client(bar: FakeBar, **kwargs):
    events: list[bool] = []
    messages: list[dict] = []
    client = protocol.LGSoundbarClient(
        "127.0.0.1",
        bar.port,
        on_message=messages.append,
        on_availability=events.append,
        **kwargs,
    )
    return client, events, messages


def test_receives_pushes(bar):
    client, events, messages = make_client(bar)
    try:
        assert wait_for(lambda: client.available)
        bar.push({"msg": "SPK_LIST_VIEW_INFO", "data": {"b_powerstatus": True}})
        assert wait_for(lambda: messages)
        assert messages[0]["data"] == {"b_powerstatus": True}
    finally:
        client.close()


def test_reconnects_after_bar_closes_connection(bar):
    client, events, _ = make_client(bar)
    try:
        assert wait_for(lambda: client.available)
        bar.drop_all()
        assert wait_for(lambda: False in events), "drop not reported"
        assert wait_for(lambda: len(bar.connections) >= 2), "no reconnect"
        assert wait_for(lambda: client.available)
        assert events[:3] == [True, False, True]
    finally:
        client.close()


def test_silent_connection_is_dropped_and_reopened(bar):
    # The bar keeps the socket open but never answers (half-open connection).
    client, events, _ = make_client(bar, read_timeout=0.3)
    try:
        assert wait_for(lambda: client.available)
        assert wait_for(lambda: False in events), "silence not detected"
        assert wait_for(lambda: len(bar.connections) >= 2), "no reconnect"
    finally:
        client.close()


def test_send_on_dead_socket_raises_connection_error_and_recovers(bar):
    client, events, _ = make_client(bar)
    try:
        assert wait_for(lambda: client.available)
        # Simulate the failure seen in the field: sendall raises EPIPE on a
        # connection the listener still thinks is open.
        client._sock = _BrokenPipeSocket(client._sock)
        with pytest.raises(ConnectionError):
            client.set("SPK_LIST_VIEW_INFO", {"b_powerkey": True})
        assert not client.available
        assert wait_for(lambda: len(bar.connections) >= 2), "no reconnect"
        assert wait_for(lambda: client.available)
    finally:
        client.close()


def test_request_all_raises_when_not_connected():
    # Nothing listens on this port: request_all must not fail silently.
    probe_sock = socket.socket()
    probe_sock.bind(("127.0.0.1", 0))
    port = probe_sock.getsockname()[1]
    probe_sock.close()
    client = protocol.LGSoundbarClient("127.0.0.1", port)
    try:
        with pytest.raises(ConnectionError):
            client.request_all()
    finally:
        client.close()
