"""Not a test: a made-up Redis for real programs that share one bus. It is fakeredis behind a
socket in a folder, so that no network is used and nothing outlives the program that holds it.

    python made_up_bus.py SOCKET     serve until killed
"""

from __future__ import annotations

import contextlib
import socketserver
import sys
import threading
from collections.abc import Iterator
from itertools import count

from fakeredis import FakeServer
from fakeredis._tcp_server import TCPFakeRequestHandler


class _Handler(TCPFakeRequestHandler):
    def setup(self) -> None:
        # Every client of a Unix socket has the same empty address, and the handler files the
        # clients by it.
        self.client_address = f"client-{next(self.server.client_ids)}"  # type: ignore[assignment]
        super().setup()


class _Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, path: str) -> None:
        super().__init__(path, _Handler)  # type: ignore[arg-type]
        self.fake_server = FakeServer()
        self.client_ids = count()
        self.clients: dict[str, object] = {}
        self._shutdown_event = threading.Event()


@contextlib.contextmanager
def serving(path: str) -> Iterator[str]:
    """Serve in a thread of this process; give the address for `SERAC_REDIS_URL`."""
    server = _Server(path)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"unix://{path}"
    finally:
        server._shutdown_event.set()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    with _Server(sys.argv[1]) as running:
        running.serve_forever()
