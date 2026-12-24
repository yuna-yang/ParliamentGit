import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from django.test import SimpleTestCase

from sources.fetch import FetchError, FetchPolicy, fetch, site_key, FetchTooLarge


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.server.agents.append(self.headers.get("User-Agent"))
        if self.path == "/ok":
            body = b"<html>ok</html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=iso-8859-1")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/big":
            self.send_response(200)
            self.send_header("Content-Length", "5000")
            self.end_headers()
            self.wfile.write(b"x" * 5000)
        elif self.path == "/chunked-big":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"y" * 5000)
        elif self.path == "/short":
            self.send_response(200)
            self.send_header("Content-Length", "900")
            self.end_headers()
            self.wfile.write(b"z" * 100)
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
        cls.server.agents = []
        cls.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        super().tearDownClass()

    def policy(self, **kw):
        base = dict(allowed_hosts=("127.0.0.1",), max_bytes=1000, timeout=5, min_interval=0.0, user_agent="test-agent/1", require_https=False)
        base.update(kw)
        return FetchPolicy(**base)

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def test_success_returns_bytes_charset_and_sends_the_user_agent(self):
        got = fetch(self.url("/ok"), self.policy())
        self.assertEqual((got.body, got.charset), (b"<html>ok</html>", "iso-8859-1"))
        self.assertEqual(self.server.agents[-1], "test-agent/1")

    def test_oversize_by_header_and_by_stream(self):
        for path in ("/big", "/chunked-big"):
            with self.assertRaisesMessage(FetchTooLarge, "limit"):  # its own kind: a caller can tell it from trouble
                fetch(self.url(path), self.policy())
        with self.assertRaises(FetchError) as caught:
            fetch(self.url("/short"), self.policy())
        self.assertNotIsInstance(caught.exception, FetchTooLarge)

    def test_incomplete_response_is_refused(self):
        with self.assertRaisesMessage(FetchError, "127.0.0.1"):
            fetch(self.url("/short"), self.policy())

    def test_redirect_to_foreign_host_refused(self):
        with self.assertRaisesMessage(FetchError, "redirect refused"):
            fetch(self.url("/redirect-out"), self.policy())

    def test_refusals_without_network(self):
        with self.assertRaisesMessage(FetchError, "allowlist"):
            fetch("https://evil.example/x", self.policy(require_https=True))
        with self.assertRaisesMessage(FetchError, "https"):
            fetch(self.url("/ok"), self.policy(require_https=True))
        with self.assertRaisesMessage(FetchError, "port"):
            fetch("https://127.0.0.1:8443/x", self.policy(require_https=True))
        with self.assertRaisesMessage(FetchError, "not a valid URL"):
            fetch("https://127.0.0.1:notaport/x", self.policy())

    def test_http_error_is_reported(self):
        with self.assertRaisesMessage(FetchError, "404") as raised:
            fetch(self.url("/missing"), self.policy())
        self.assertEqual(raised.exception.status, 404)  # callers tell "no such page" from trouble by this
        with self.assertRaises(FetchError) as refused:
            fetch("http://127.0.0.1:1/nothing-listens-here", self.policy())
        self.assertIsNone(refused.exception.status)

    def test_spacing_between_requests_to_same_site(self):
        slept, t = [], [0.0]
        pol = self.policy(min_interval=5.0, sleep=lambda s: slept.append(s), clock=lambda: t[0])
        fetch(self.url("/ok"), pol)
        t[0] = 1.0
        fetch(self.url("/ok"), pol)
        self.assertEqual(len(slept), 1)
        self.assertAlmostEqual(slept[0], 4.0)

    def test_chamber_host_aliases_share_one_spacing_key(self):
        self.assertEqual({site_key(h) for h in ("www.dekamer.be", "dekamer.be", "www.lachambre.be", "lachambre.be")}, {"dekamer.be"})
