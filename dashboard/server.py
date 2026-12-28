"""Office dashboard: a small local web server. The yadom shooter is its first section.

    python dashboard/server.py [--port 8080] [--shooter http://IP] [--shooter-mac aa:bb:..]

Anyone on the same network opens http://<this PC>:8080/. Data lives in dashboard/data/.
"""
import argparse
import json
import mimetypes
import pathlib
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))

from sections import SECTIONS  # noqa: E402
from shooter_client import ShooterClient  # noqa: E402
from store import Store  # noqa: E402
from sync import Syncer  # noqa: E402

STATIC = HERE / "static"
MAX_BODY = 15 * 1024 * 1024


class HttpError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Request:
    def __init__(self, method, path, query, headers, body, match):
        self.method, self.path, self.query, self.headers, self.body, self.match = method, path, query, headers, body, match

    def json(self):
        try:
            v = json.loads(self.body or b"null")
        except ValueError:
            raise HttpError(400, "body is not JSON") from None
        if not isinstance(v, dict):
            raise HttpError(400, "body must be a JSON object")
        return v


class App:
    def __init__(self, db_path, data_dir, shooter_url=None):
        self.data_dir = pathlib.Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.store = Store(db_path)
        if shooter_url:
            self.store.update_settings(shooter_url=shooter_url)
        self.syncer = Syncer(self.store, self.client)
        from netfind import find_by_mac
        self.find_by_mac = find_by_mac   # swapped out in tests
        self.routes = []
        for section in SECTIONS:
            for method, pattern, handler in section.routes(self):
                self.routes.append((method, re.compile(pattern + r"\Z"), handler))
        self.routes.append(("GET", re.compile(r"/api/sections\Z"), self.sections))

    def client(self):
        url = self.store.get_settings()["shooter_url"]
        return ShooterClient(url) if url else None

    def sections(self, req):
        return 200, [{"name": s.NAME, "title": s.TITLE} for s in SECTIONS]

    def close(self, httpd):
        self.syncer.stop()
        httpd.shutdown()
        httpd.server_close()
        self.store.close()

    def handle(self, method, raw_path, headers, body):
        url = urllib.parse.urlsplit(raw_path)
        path = urllib.parse.unquote(url.path)
        query = dict(urllib.parse.parse_qsl(url.query))
        for m, pattern, handler in self.routes:
            match = pattern.match(path)
            if match and m == method:
                try:
                    return handler(Request(method, path, query, headers, body, match))
                except HttpError as e:
                    return e.status, {"error": str(e)}
        if method == "GET":
            return self.static(path)
        return 404, {"error": "not found"}

    @staticmethod
    def static_file(path):
        """The file under static/ for a URL path, or None. Checked as plain names before any file
        system call: a UNC or drive path must never be opened (Windows would go out over SMB)."""
        parts = [p for p in path.split("/") if p] or ["index.html"]
        if any(p in (".", "..") or re.search(r'[\\:*?"<>|\x00]', p) for p in parts):
            return None
        f = STATIC.joinpath(*parts)
        return f if f.is_file() else None

    def static(self, path):
        if path == "/plan":
            name = self.store.get_settings()["plan_file"]
            f = self.data_dir / name if name else None
        else:
            f = self.static_file(path)
        if not f or not f.is_file():
            return 404, {"error": "not found"}
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        return 200, f.read_bytes(), ctype


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _serve(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                result = (413, {"error": "too big"})
            else:
                result = app.handle(self.command, self.path, self.headers, self.rfile.read(n) if n else b"")
            status, body = result[0], result[1]
            if isinstance(body, (bytes, bytearray)):
                data, ctype = bytes(body), result[2]
            else:
                data, ctype = json.dumps(body, ensure_ascii=False).encode(), "application/json; charset=utf-8"
            if ctype.startswith("text/"):
                ctype += "; charset=utf-8"
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PUT = do_DELETE = _serve

    return Handler


def make_server(port, db_path, data_dir, shooter_url=None, start_sync=True, host="0.0.0.0"):
    app = App(db_path, data_dir, shooter_url)
    httpd = ThreadingHTTPServer((host, port), make_handler(app))
    httpd.daemon_threads = True
    import threading
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    if start_sync:
        app.syncer.start()
    return httpd, app


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--db", default=str(HERE / "data" / "dashboard.db"))
    ap.add_argument("--shooter", help="the shooter's URL, e.g. http://192.0.2.50 (kept in the settings)")
    ap.add_argument("--shooter-mac", help="find the shooter by its WiFi MAC instead")
    ap.add_argument("--demo", action="store_true",
                    help="run against a built-in fake shooter (one unplaced button, a press every 20 s); data in dashboard/data-demo/")
    args = ap.parse_args()
    url = args.shooter
    if args.demo:
        import threading
        import time
        from fake_shooter import FakeShooter
        fake = FakeShooter(0)
        fake.start()
        fake.add_paired("02:00:00:00:00:01")

        def presses():
            while True:
                time.sleep(20)
                fake.press("02:00:00:00:00:01")
        threading.Thread(target=presses, daemon=True).start()
        url = fake.url
        if args.db == ap.get_default("db"):
            args.db = str(HERE / "data-demo" / "dashboard.db")
    if not url and args.shooter_mac:
        from netfind import find_by_mac
        ip = find_by_mac(args.shooter_mac)
        if not ip:
            sys.exit(f"shooter {args.shooter_mac} not found on this network")
        url = f"http://{ip}"
    data = pathlib.Path(args.db).parent
    httpd, app = make_server(args.port, args.db, data, shooter_url=url)
    print(f"dashboard on http://localhost:{args.port}/  (shooter: {app.store.get_settings()['shooter_url'] or 'not set'})")
    try:
        import time
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        app.close(httpd)


if __name__ == "__main__":
    main()
