"""Offline HTTP adapter for a small manufacturing cell."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

from keybench.values import Problem, canonical

from .commands import READS, WRITES, decode, invoke
from .store import Store


MAX_BODY = 2 * 1024 * 1024


class BenchHandler(BaseHTTPRequestHandler):
    server_version = "KeyBench/1"

    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def reply(self, status, body):
        raw = canonical(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path in {"/healthz", "/health"}:
            self.reply(200, {"status": "ready"})
        elif self.path in {"/routes", "/commands"}:
            self.reply(200, {"read": sorted(READS), "write": sorted(WRITES)})
        else:
            self.reply(404, {"error": "route not found"})

    def do_POST(self):
        try:
            command = self.command_path()
            request = self.read_body()
            body = invoke(self.server.store, command, request)
        except Problem as error:
            self.reply(error.status, {"error": str(error)})
            return
        self.reply(200, body)

    def command_path(self):
        target = urlsplit(self.path)
        parts = target.path.split("/")
        if len(parts) != 3 or parts[1] != "v1" or not parts[2] or target.query:
            raise Problem("route not found", 404)
        return parts[2]

    def read_body(self):
        if self.headers.get_content_type() != "application/json":
            raise Problem("JSON content type required", 415)
        if self.headers.get("Transfer-Encoding"):
            raise Problem("request must specify a content length", 411)
        try:
            count = int(self.headers.get("Content-Length", ""))
        except ValueError as error:
            raise Problem("missing or invalid content length", 411) from error
        if count < 0 or count > MAX_BODY:
            raise Problem("request body too large", 413)
        try:
            body = self.rfile.read(count)
        except TimeoutError as error:
            raise Problem("timed out reading request", 408) from error
        if len(body) != count:
            raise Problem("incomplete request body")
        return decode(body)


def serve(path, host, port):
    store = Store(path)
    try:
        with HTTPServer((host, port), BenchHandler) as server:
            server.store = store
            server.serve_forever()
    finally:
        store.close()
