import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from neural_cortex.directory import CREATOR, AgentDirectory
from neural_cortex.models.gateway import ModelGateway
from neural_cortex.models.local_backend import BackendError, LocalChatBackend
from neural_cortex.runtime import Runtime, RuntimeError_
from neural_cortex.seed import seed_roster
from tests.test_runtime import activate


class FakeLlama(BaseHTTPRequestHandler):
    calls = []
    reply = "Risposta di prova."

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeLlama.calls.append(body)
        out = json.dumps({"model": "fake-3b", "choices": [{"message": {"content": FakeLlama.reply}}],
                          "usage": {"prompt_tokens": 12, "completion_tokens": 4}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


class BackendTests(unittest.TestCase):
    def test_only_loopback_allowed(self):
        for url in ("http://192.168.1.5:8080", "https://api.example.com", "http://example.com"):
            with self.assertRaises(BackendError):
                LocalChatBackend(url)
        LocalChatBackend("http://127.0.0.1:8080")
        LocalChatBackend("http://localhost:11434")

    def test_reasoning_block_removed(self):
        import neural_cortex.models.local_backend as lb
        b = LocalChatBackend("http://127.0.0.1:8080")

        class R:
            def __init__(self, d): self.d = d
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return json.dumps(self.d).encode()
        b._opener = type("O", (), {"open": lambda s, req, timeout: R(
            {"choices": [{"message": {"content": "<think>hmm</think>\nRisposta."}}]})})()
        self.assertEqual(b.chat([])["text"], "Risposta.")
        b._opener = type("O", (), {"open": lambda s, req, timeout: R(
            {"choices": [{"message": {"content": "<think>never ends"}}]})})()
        with self.assertRaises(BackendError):
            b.chat([])

    def test_unreachable_is_backend_error(self):
        with self.assertRaises(BackendError):
            LocalChatBackend("http://127.0.0.1:9", timeout_s=1).chat([{"role": "user", "content": "x"}])


class ModelAgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeLlama)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        FakeLlama.calls.clear()
        self.d = AgentDirectory()
        self.ids = seed_roster(self.d)
        for k in ("coord", "techdoc", "backend"):
            activate(self.d, self.ids[k])
        self.rt = Runtime(self.d)
        self.gw = ModelGateway(self.d)
        self.gw.register_model(actor=CREATOR, model_id="local-3b", kind="local",
                               licence="Apache-2.0", commercial_ok=True)
        self.backend = LocalChatBackend(self.url, timeout_s=5)

    def attach(self, key="techdoc"):
        self.rt.attach_model_agent(actor=CREATOR, agent_id=self.ids[key], gateway=self.gw,
                                   backend=self.backend, model_id="local-3b",
                                   exception_note="test")

    def run_ticks(self, n=40):
        for _ in range(n):
            self.rt.tick()
            if all(t["state"] not in ("queued", "running") for t in self.rt.activity()["tasks"]):
                return
            time.sleep(0.02)

    def test_answer_is_a_labelled_hypothesis_and_ledgered(self):
        self.attach()
        self.rt.submit_task(actor=CREATOR, title="Che cos'è gVisor?",
                            pipeline=["Technical documentation researcher"], work_units=1)
        self.run_ticks()
        act = self.rt.activity()
        self.assertEqual(act["tasks"][0]["state"], "done")
        res = self.rt.message([m for m in act["messages"] if m["type"] == "result"][0]["msg_id"])
        self.assertEqual(act["tasks"][0]["result"], "Risposta di prova.")
        self.assertEqual(res["body"]["answer"], "Risposta di prova.")
        self.assertTrue(res["body"]["experimental"])
        self.assertEqual(res["claims"][0]["kind"], "hypothesis")
        self.assertEqual(FakeLlama.calls[0]["messages"][1]["content"], "Che cos'è gVisor?")
        self.assertNotIn("tools", FakeLlama.calls[0])
        acts = [e.action for e in self.d.ledger_entries()]
        self.assertIn("CREATOR_EXCEPTION_MODEL_AGENT", acts)
        self.assertIn("MODEL_REQUEST_ALLOWED", acts)

    def test_other_agents_stay_stubs(self):
        self.attach()
        self.rt.submit_task(actor=CREATOR, title="stub", pipeline=["Backend engineer"], work_units=1)
        self.run_ticks()
        self.assertEqual(FakeLlama.calls, [])

    def test_only_read_or_analyse_and_not_shared_roles(self):
        with self.assertRaises(RuntimeError_):
            self.attach("coord")
        with self.assertRaises(RuntimeError_):
            self.rt.attach_model_agent(actor="agt_x", agent_id=self.ids["techdoc"], gateway=self.gw,
                                       backend=self.backend, model_id="local-3b", exception_note="x")

    def test_gateway_refusal_fails_task(self):
        self.gw.register_model(actor=CREATOR, model_id="cloud", kind="paid",
                               licence="proprietary", commercial_ok=True,
                               eur_per_mtok_in=1, eur_per_mtok_out=1)
        self.rt.attach_model_agent(actor=CREATOR, agent_id=self.ids["techdoc"], gateway=self.gw,
                                   backend=self.backend, model_id="cloud", exception_note="x")
        self.rt.submit_task(actor=CREATOR, title="q", pipeline=["Technical documentation researcher"],
                            work_units=1)
        self.run_ticks()
        t = self.rt.activity()["tasks"][0]
        self.assertEqual(t["state"], "failed")
        self.assertIn("disabled", t["error"])
        self.assertEqual(FakeLlama.calls, [])

    def test_backend_down_fails_task_cleanly(self):
        self.backend = LocalChatBackend("http://127.0.0.1:9", timeout_s=1)
        self.attach()
        self.rt.submit_task(actor=CREATOR, title="q", pipeline=["Technical documentation researcher"],
                            work_units=1)
        self.run_ticks(100)
        t = self.rt.activity()["tasks"][0]
        self.assertEqual(t["state"], "failed")
        self.assertIn("unreachable", t["error"])


if __name__ == "__main__":
    unittest.main()
