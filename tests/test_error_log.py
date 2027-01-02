"""A page that fails leaves its cause in the log of the web service, without anything about the reader."""
import io
import logging
from unittest import mock

from django.conf import settings
from django.test import Client, SimpleTestCase, override_settings


class ErrorLogTests(SimpleTestCase):
    def _written(self, path: str, **headers) -> tuple[int, str]:
        """The answer's status and what the error stream received, with DEBUG off as on the server."""
        stream = io.StringIO()
        handler = next(h for h in logging.getLogger().handlers if type(h) is logging.StreamHandler)
        with mock.patch.object(handler, "stream", stream):
            answer = Client(raise_request_exception=False).get(path, **headers)
        return answer.status_code, stream.getvalue()

    @override_settings(DEBUG=False)
    def test_a_failing_page_writes_its_path_and_traceback_and_no_header(self):
        with mock.patch("reader.changes.pages_read", side_effect=RuntimeError("the cause")):
            status, text = self._written("/about/", HTTP_USER_AGENT="a-reader", REMOTE_ADDR="198.51.100.7")
        self.assertEqual(status, 500)
        self.assertIn("/about/", text)
        self.assertIn("RuntimeError: the cause", text)
        self.assertEqual(text.count("Traceback (most recent call last)"), 1, "written once")
        self.assertNotIn("a-reader", text)
        self.assertNotIn("198.51.100.7", text)

    @override_settings(DEBUG=False)
    def test_a_page_that_is_not_found_and_a_foreign_host_write_nothing(self):
        self.assertEqual(self._written("/no-such-page/"), (404, ""))
        self.assertEqual(self._written("/about/", HTTP_HOST="evil.example"), (400, ""))

    def test_the_handler_does_not_wait_for_debug(self):
        self.assertNotIn("filters", settings.LOGGING["handlers"]["stderr"])
