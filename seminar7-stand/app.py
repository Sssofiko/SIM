import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

counters = {"2xx": 0, "5xx": 0}
fail_mode = False
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        global fail_mode
        parsed = urlparse(self.path)
        if parsed.path == "/metrics":
            with lock:
                body = (
                    "# HELP http_requests_total Requests by status class.\n"
                    "# TYPE http_requests_total counter\n"
                    f'http_requests_total{{status="2xx"}} {counters["2xx"]}\n'
                    f'http_requests_total{{status="5xx"}} {counters["5xx"]}\n'
                )
            self._send(200, body)
            return
        if parsed.path == "/fail":
            fail_mode = parse_qs(parsed.query).get("mode", ["on"])[0] == "on"
            self._send(200, f"fail_mode={str(fail_mode).lower()}\n")
            return
        with lock:
            if fail_mode:
                counters["5xx"] += 1
                code, body = 500, "internal error\n"
            else:
                counters["2xx"] += 1
                code, body = 200, "ok\n"
        self._send(code, body)

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
