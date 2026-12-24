import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from django.test import SimpleTestCase

from sources.fetch import FetchError, FetchPolicy, fetch


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/ok":
            body = b"<html>ok</html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=iso-8859-1")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/big":
            body = b"x" * 5000
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/chunked-big":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"y" * 5000)
        elif self.path == "/redirect-out":
            self.send_response(302)
            self.send_header("Location", "http://localhost:1/elsewhere")
            self.end_headers()
        elif self.path == "/missing":
            self.send_error(404)


class FetchTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        super().tearDownClass()

    def policy(self, **kw):
        base = dict(allowed_hosts=("127.0.0.1",), max_bytes=1000, timeout=5, min_interval=0.0, user_agent="test", require_https=False)
        base.update(kw)
        return FetchPolicy(**base)

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def test_success_returns_bytes_and_charset(self):
        got = fetch(self.url("/ok"), self.policy())
        self.assertEqual(got.body, b"<html>ok</html>")
        self.assertEqual(got.charset, "iso-8859-1")

    def test_oversize_by_header_and_by_stream(self):
        with self.assertRaisesMessage(FetchError, "limit"):
            fetch(self.url("/big"), self.policy())
        with self.assertRaisesMessage(FetchError, "limit"):
            fetch(self.url("/chunked-big"), self.policy())

    def test_redirect_to_foreign_host_refused(self):
        with self.assertRaisesMessage(FetchError, "redirect refused"):
            fetch(self.url("/redirect-out"), self.policy())

    def test_host_not_allowed_and_https_required_without_network(self):
        with self.assertRaisesMessage(FetchError, "allowlist"):
            fetch("https://evil.example/x", self.policy(require_https=True))
        with self.assertRaisesMessage(FetchError, "https"):
            fetch(self.url("/ok"), self.policy(require_https=True))

    def test_http_error_is_reported(self):
        with self.assertRaisesMessage(FetchError, "404"):
            fetch(self.url("/missing"), self.policy())

    def test_spacing_between_requests_to_same_host(self):
        slept = []
        t = [0.0]
        pol = self.policy(min_interval=5.0, sleep=lambda s: slept.append(s), clock=lambda: t[0])
        fetch(self.url("/ok"), pol)
        t[0] = 1.0
        fetch(self.url("/ok"), pol)
        self.assertEqual(len(slept), 1)
        self.assertAlmostEqual(slept[0], 4.0)
