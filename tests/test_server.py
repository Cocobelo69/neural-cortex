import http.client
import json
import threading
import unittest

from neural_cortex.directory import AgentDirectory
from neural_cortex.seed import seed_roster
from neural_cortex.server import serve

TOKEN = "test-token-123"


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = AgentDirectory()
        cls.f = seed_roster(cls.d)
        cls.httpd = serve(cls.d, TOKEN, port=0)
        cls.port = cls.httpd.server_address[1]
        # Handler captured port=0 for host checks; rebuild with the real port.
        from neural_cortex.server import make_handler
        cls.httpd.RequestHandlerClass = make_handler(cls.d, TOKEN, cls.port)
        cls.t = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.t.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def req(self, method, path, body=None, token=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Host": host or f"127.0.0.1:{self.port}"}
        if token:
            headers["X-Creator-Token"] = token
        data = None
        if body is not None:
            data = json.dumps(body)
            headers["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=headers)
        r = c.getresponse()
        raw = r.read()
        c.close()
        try:
            return r.status, json.loads(raw)
        except json.JSONDecodeError:
            return r.status, raw

    def test_read_endpoints(self):
        s, agents = self.req("GET", "/api/agents")
        self.assertEqual(s, 200)
        self.assertGreaterEqual(len(agents), 41)
        s, summ = self.req("GET", "/api/summary")
        self.assertEqual(summ["coordinator"], self.f["coord"])
        s, v = self.req("GET", "/api/ledger/verify")
        self.assertTrue(v["ok"])

    def test_write_requires_token(self):
        s, _ = self.req("POST", "/api/agents", {"name": "X", "specialisation": "Y",
                                                "division": "DATA"})
        self.assertEqual(s, 401)
        s, _ = self.req("POST", "/api/agents", {"name": "X", "specialisation": "Y",
                                                "division": "DATA"}, token="wrong")
        self.assertEqual(s, 401)

    def test_create_and_rename_with_token(self):
        s, r = self.req("POST", "/api/agents", {"name": "Lyra", "specialisation": "NLP",
                                                "division": "DATA"}, token=TOKEN)
        self.assertEqual(s, 201)
        aid = r["agent"]["id"]
        s, r = self.req("POST", f"/api/agents/{aid}/rename", {"name": "Lyra II"}, token=TOKEN)
        self.assertEqual(s, 200)
        self.assertEqual(r["agent"]["id"], aid)
        s, h = self.req("GET", f"/api/agents/{aid}/history")
        self.assertEqual([e["action"] for e in h], ["CREATE_AGENT", "RENAME"])

    def test_execute_ceiling_refused_over_http(self):
        s, r = self.req("POST", f"/api/agents/{self.f['backend']}/permission",
                        {"level": "EXECUTE"}, token=TOKEN)
        self.assertEqual(s, 400)

    def test_bad_input_is_400(self):
        s, _ = self.req("POST", "/api/agents", {"name": "Z", "specialisation": "Y",
                                                "division": "NOPE"}, token=TOKEN)
        self.assertEqual(s, 400)

    def test_foreign_host_header_rejected(self):
        s, _ = self.req("GET", "/api/agents", host="evil.example:80")
        self.assertEqual(s, 403)

    def test_static_path_traversal_blocked(self):
        s, _ = self.req("GET", "/../neural_cortex/cli.py")
        self.assertEqual(s, 404)


if __name__ == "__main__":
    unittest.main()
