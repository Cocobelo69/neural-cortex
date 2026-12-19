import http.client
import json
import threading
import unittest

from neural_cortex.directory import AgentDirectory
from neural_cortex.seed import seed_roster
from neural_cortex.server import serve

TOKEN = "test-token-0123456789abcdef0123456789abcdef"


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

    def test_runtime_endpoints_without_runtime(self):
        s, act = self.req("GET", "/api/activity")
        self.assertEqual((s, act["runtime"], act["messages"]), (200, None, []))
        s, summ = self.req("GET", "/api/summary")
        self.assertFalse(summ["runtime"]["connected"])
        s, _ = self.req("POST", "/api/tasks", {"title": "x", "pipeline": ["SOFTWARE"]}, token=TOKEN)
        self.assertEqual(s, 409)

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


class RuntimeServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from neural_cortex.directory import CREATOR
        from neural_cortex.runtime import Runtime
        from neural_cortex.server import make_handler
        cls.d = AgentDirectory()
        cls.f = seed_roster(cls.d)
        for k in ("coord", "backend"):
            cls.d.set_status(actor=CREATOR, agent_id=cls.f[k], status="TESTING")
            cls.d.set_status(actor=CREATOR, agent_id=cls.f[k], status="ACTIVE")
        from neural_cortex.models.gateway import ModelGateway
        cls.rt = Runtime(cls.d)
        cls.gw = ModelGateway(cls.d)
        cls.httpd = serve(cls.d, TOKEN, port=0, runtime=cls.rt, gateway=cls.gw)
        cls.port = cls.httpd.server_address[1]
        cls.httpd.RequestHandlerClass = make_handler(cls.d, TOKEN, cls.port, cls.rt, cls.gw)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    req = ServerTests.req

    def test_models_endpoint_shows_paid_disabled(self):
        s, b = self.req("GET", "/api/models")
        self.assertEqual(s, 200)
        self.assertFalse(b["policy"]["paid_enabled"])
        self.assertIsNone(b["usage"]["budget_eur"])

    def test_auth_check(self):
        s, _ = self.req("POST", "/api/auth/check", {})
        self.assertEqual(s, 401)
        s, b = self.req("POST", "/api/auth/check", {}, token=TOKEN)
        self.assertEqual(s, 200)
        self.assertEqual(b["level"], "dev-token")
        self.assertFalse(b["production_ready"])

    def test_readiness_endpoint_never_production(self):
        s, b = self.req("GET", "/api/readiness")
        self.assertEqual(s, 200)
        self.assertFalse(b["production_ready"])
        self.assertEqual(b["auth"]["level"], "dev-token")

    def test_emergency_stop_endpoint_needs_token(self):
        s, _ = self.req("POST", "/api/emergency-stop", {"reason": "x"})
        self.assertEqual(s, 401)
        s, _ = self.req("POST", "/api/emergency-stop", {"reason": "x"}, token=TOKEN)
        self.assertEqual(s, 409)        # this test server has no latch configured

    def test_creator_usage_endpoint(self):
        s, b = self.req("GET", "/api/usage/creator")
        self.assertEqual(s, 200)
        self.assertGreater(b["actions"], 0)
        self.assertIn("estimate", b["label"])

    def test_task_submission_needs_token_and_produces_activity(self):
        s, _ = self.req("POST", "/api/tasks", {"title": "x", "pipeline": ["Backend engineer"]})
        self.assertEqual(s, 401)
        s, t = self.req("POST", "/api/tasks", {"title": "x", "pipeline": ["Backend engineer"],
                                               "work_units": 1}, token=TOKEN)
        self.assertEqual(s, 201)
        self.rt.tick()
        s, act = self.req("GET", "/api/activity?since=0")
        self.assertEqual(act["runtime"], "stub")
        self.assertEqual([m["type"] for m in act["messages"]], ["task", "result"])
        s, h = self.req("GET", "/api/health")
        self.assertIn(h["status"], ("ok", "degraded"))
        self.assertTrue(h["checks"][0]["ok"])
        s, summ = self.req("GET", "/api/summary")
        self.assertTrue(summ["runtime"]["connected"])
        self.assertEqual(summ["runtime"]["capacity"], 250)

    def test_bad_task_is_400(self):
        s, _ = self.req("POST", "/api/tasks", {"title": "", "pipeline": ["SOFTWARE"]}, token=TOKEN)
        self.assertEqual(s, 400)
