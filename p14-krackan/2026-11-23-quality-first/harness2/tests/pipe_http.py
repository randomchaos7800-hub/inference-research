"""Run the real mock HTTP handler over pipes when socket I/O is restricted."""
import argparse
import http.client
import io
import os
from pathlib import Path
import runpy
import select
import sys
import threading
from types import SimpleNamespace
import urllib.request

from mock_server import H


def read_pipe(fd, size, timeout):
    if timeout is not None and not select.select([fd], [], [], timeout)[0]:
        raise TimeoutError("mock HTTP pipe idle")
    return os.read(fd, size)


class PipeReader(io.RawIOBase):
    def __init__(self, fd, timeout):
        self.fd = os.dup(fd)
        self.timeout = timeout

    def readable(self):
        return True

    def readinto(self, buffer):
        data = read_pipe(self.fd, len(buffer), self.timeout)
        buffer[:len(data)] = data
        return len(data)

    def close(self):
        if not self.closed:
            os.close(self.fd)
        super().close()


class PipeEndpoint:
    def __init__(self, reader, writer, timeout=None):
        self.reader, self.writer = reader, writer
        self.timeout = timeout

    def makefile(self, mode, buffering=None):
        if mode == "rb":
            return io.BufferedReader(PipeReader(self.reader, self.timeout))
        return os.fdopen(os.dup(self.writer), mode, buffering or -1)

    def sendall(self, data):
        view = memoryview(data)
        while view:
            view = view[os.write(self.writer, view):]

    def close(self):
        if self.reader is not None:
            os.close(self.reader)
            os.close(self.writer)
            self.reader = self.writer = None


class PipeConnection(http.client.HTTPConnection):
    def __init__(self, host, *, servers, **kwargs):
        super().__init__(host, **kwargs)
        self.server = servers[self.port]

    def connect(self):
        request_in, request_out = os.pipe()
        response_in, response_out = os.pipe()
        self.sock = PipeEndpoint(response_in, request_out, self.timeout)
        peer = PipeEndpoint(request_in, response_out)

        def handle():
            try:
                H(peer, ("mock", self.port), self.server)
            except BrokenPipeError:
                pass
            finally:
                peer.close()

        threading.Thread(target=handle, daemon=True).start()


class PipeHandler(urllib.request.HTTPHandler):
    def __init__(self, servers):
        super().__init__()
        self.servers = servers

    def http_open(self, req):
        def connect(host, **kwargs):
            return PipeConnection(host, servers=self.servers, **kwargs)

        return self.do_open(connect, req)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workdir", type=Path)
    parser.add_argument("target")
    parser.add_argument("args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    with (args.workdir / "req-ctl.jsonl").open("a") as ctl, (args.workdir / "req-noctl.jsonl").open("a") as noctl:
        servers = {8191: SimpleNamespace(no_control=False, log_file=ctl),
                   8192: SimpleNamespace(no_control=True, log_file=noctl)}
        urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({}), PipeHandler(servers)))
        sys.argv = [args.target, *args.args]
        runpy.run_path(args.target, run_name="__main__")
