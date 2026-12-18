import json
import threading
import unittest
from http.client import HTTPConnection
from app import Handler, ThreadingHTTPServer


class TestAPI(unittest.TestCase):
    def test_api(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                def call(path, status=200, method="GET"):
                    with_connection = HTTPConnection(*server.server_address, timeout=5)
                    with_connection.request(method, path)
                    response = with_connection.getresponse()
                    self.assertEqual(response.status, status)
                    return response.read()
                self.assertTrue(json.loads(call("/health"))["ok"])
                n = json.loads(call("/"))["sessions"]
                self.assertEqual(json.loads(call("/session", method="POST"))["sessions"], n+1)
                call("/missing", 404)
                self.assertIn(b"study_errors_total", call("/metrics"))
            finally:
                server.shutdown()
