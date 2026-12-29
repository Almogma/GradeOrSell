"""A small in-memory stand-in for Redis. For this computer only, never for a server."""

import select
import socket
import sys
import threading
import time
from pathlib import Path

import quotas
from fakeredis import FakeRedis, TcpFakeServer
from fakeredis._clients import _tcp_server


class _Out:
    """Waits for room instead of failing, because the socket does not block."""

    closed = True

    def __init__(self, connection: socket.socket) -> None:
        self._connection = connection

    def write(self, data: bytes) -> int:
        left = memoryview(data)
        while left:
            try:
                left = left[self._connection.send(left) :]
            except BlockingIOError:
                select.select([], [self._connection], [], 1)
        return len(data)

    def flush(self) -> None: ...

    def close(self) -> None: ...


class Handler(_tcp_server.TCPFakeRequestHandler):
    # fakeredis does this with fcntl, which Windows does not have. Without it, an answer
    # to a waiting command (BRPOP, which Celery uses) is never sent.
    def setup(self) -> None:
        super().setup()
        self.connection.setblocking(False)
        self.wfile = _Out(self.connection)
        self.writer.writer = self.wfile


if __name__ == "__main__":
    server = TcpFakeServer(("127.0.0.1", int(sys.argv[1])))
    server.RequestHandlerClass = Handler
    server.daemon_threads = True
    store, file = FakeRedis(server=server.fake_server), Path(sys.argv[2])
    quotas.load(store, file, time.time())
    threading.Thread(target=quotas.keep, args=(store, file), daemon=True).start()
    server.serve_forever()
