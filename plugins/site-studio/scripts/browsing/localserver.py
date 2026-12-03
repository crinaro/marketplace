"""browsing.localserver: the loopback static server callers serve a page through, and its helpers (moved out of browser.py unchanged; each name stays
importable from `browser`)."""

import hashlib
import http.server
import mimetypes
import os
import threading
import urllib.parse
from browsing.errors import BrowserError


_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
          ".js": "text/javascript; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml",
          ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
          ".gif": "image/gif", ".pdf": "application/pdf", ".xml": "application/xml",
          ".txt": "text/plain; charset=utf-8", ".ico": "image/x-icon"}


def _ctype(path):
    ext = os.path.splitext(path)[1].lower()
    return _TYPES.get(ext) or mimetypes.guess_type(path)[0] or "application/octet-stream"


class LocalServer(object):
    """A `http.server` bound to 127.0.0.1 on an ephemeral port (or `port`), serving `directory` under `base`
    (for example "site": the page is then at http://127.0.0.1:PORT/site/), plus in-memory `routes`
    ({"/path": (content_type, bytes)}). A missing path answers the directory's 404.html with status
    404, as GitHub Pages does. `requests` records (path, status) for tests. Bound to loopback only:
    the constructor refuses anything else."""

    def __init__(self, directory=None, base="", routes=None, host="127.0.0.1", port=0):
        if host != "127.0.0.1":
            raise BrowserError("the local server binds to 127.0.0.1 only")
        self.directory = os.path.realpath(directory) if directory else None
        self._want_port = int(port)
        self.base = base.strip("/")
        self.routes = dict(routes or {})
        self.requests = []
        self._httpd = None
        self._thread = None
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _send(self, status, ctype, body, extra=None, head=False):
                outer.requests.append((self.path, status))
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                if not head:
                    self.wfile.write(body)

            def _serve(self, head):
                path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
                if path in outer.routes:
                    ctype, body = outer.routes[path]
                    return self._send(200, ctype, body, head=head)
                rel = path
                if outer.base:
                    prefix = "/" + outer.base
                    if path == "/" or path == prefix:
                        return self._send(301, "text/plain", b"", {"Location": prefix + "/"}, head)
                    if not path.startswith(prefix + "/"):
                        return self._not_found(head)
                    rel = path[len(prefix):]
                if outer.directory is None:
                    return self._not_found(head)
                full = os.path.realpath(os.path.join(outer.directory, *[p for p in rel.split("/") if p]))
                if full != outer.directory and not full.startswith(outer.directory + os.sep):
                    return self._not_found(head)
                if os.path.isdir(full):
                    full = os.path.join(full, "index.html")
                if not os.path.isfile(full):
                    return self._not_found(head)
                with open(full, "rb") as fh:
                    body = fh.read()
                self._send(200, _ctype(full), body, head=head)

            def _not_found(self, head):
                page = os.path.join(outer.directory, "404.html") if outer.directory else None
                if page and os.path.isfile(page):
                    with open(page, "rb") as fh:
                        return self._send(404, "text/html; charset=utf-8", fh.read(), head=head)
                self._send(404, "text/plain; charset=utf-8", b"not found", head=head)

            def do_GET(self):
                self._serve(False)

            def do_HEAD(self):
                self._serve(True)

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

        self._server_cls, self._handler = Server, Handler

    def start(self):
        self._httpd = self._server_cls(("127.0.0.1", self._want_port), self._handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()
        return False

    @property
    def origin(self):
        return "http://127.0.0.1:%d" % self.port

    def url(self, path=""):
        """The URL of `path` (relative to the base) on this server."""
        prefix = "/" + self.base if self.base else ""
        return self.origin + prefix + "/" + path.lstrip("/")


def is_local_url(url):
    """True for http(s) URLs on loopback, and file: (capture.py uses it under the CI case)."""
    p = urllib.parse.urlsplit(url)
    return p.scheme in ("http", "https") and (p.hostname or "") in ("127.0.0.1", "localhost", "::1")


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()
