import unittest

from neural_cortex.directory import CREATOR, AgentDirectory
from neural_cortex.runtime import Runtime, RuntimeError_, Settings
from neural_cortex.seed import seed_roster


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


def activate(d, agent_id):
    d.set_status(actor=CREATOR, agent_id=agent_id, status="TESTING")
    d.set_status(actor=CREATOR, agent_id=agent_id, status="ACTIVE")


class RuntimeBase(unittest.TestCase):
    def setUp(self):
        self.d = AgentDirectory()
        self.ids = seed_roster(self.d)
        for k in ("coord", "audit", "curator", "backend", "test", "review", "deploy",
                  "techdoc", "depaudit"):
            activate(self.d, self.ids[k])
        self.clock = Clock()
        self.rt = Runtime(self.d, settings=Settings(), clock=self.clock)

    def run_until_idle(self, max_ticks=100):
        for _ in range(max_ticks):
            self.rt.tick()
            self.clock.t += 0.5
            act = self.rt.activity()
            if not any(t["state"] in ("queued", "running") for t in act["tasks"]):
                return act
        self.fail("tasks did not finish")


class MessageTests(RuntimeBase):
    def test_message_is_ledgered_before_stored(self):
        m = self.rt.send(sender=self.ids["backend"], recipient=self.ids["test"], type="status",
                         body={"ok": 1})
        entry = [e for e in self.d.ledger.entries() if e.seq == m["ledger_seq"]][0]
        self.assertEqual(entry.action, "MESSAGE:status")
        self.assertEqual(entry.payload["msg_id"], m["msg_id"])
        self.assertTrue(self.d.verify_ledger().ok)

    def test_inactive_agents_cannot_send_or_receive(self):
        with self.assertRaises(RuntimeError_):  # Frontend engineer is DRAFT
            self.rt.send(sender=self.ids["frontend"], recipient=self.ids["test"], type="status",
                         body={})
        with self.assertRaises(RuntimeError_):
            self.rt.send(sender=self.ids["test"], recipient=self.ids["frontend"], type="status",
                         body={})
        self.assertIn("DENIED:MESSAGE", [e.action for e in self.d.ledger.entries()])
        self.assertEqual(self.rt.activity()["messages"], [])

    def test_results_need_labelled_claims_and_facts_need_evidence(self):
        a, b = self.ids["test"], self.ids["review"]
        with self.assertRaises(RuntimeError_):
            self.rt.send(sender=a, recipient=b, type="result", body={})
        with self.assertRaises(RuntimeError_):
            self.rt.send(sender=a, recipient=b, type="result", body={},
                         claims=[{"kind": "opinion", "text": "x"}])
        with self.assertRaises(RuntimeError_):
            self.rt.send(sender=a, recipient=b, type="result", body={},
                         claims=[{"kind": "fact", "text": "the build works"}])
        self.rt.send(sender=a, recipient=b, type="result", body={},
                     claims=[{"kind": "fact", "text": "the build works", "evidence": ["run-1"]}])
        self.rt.send(sender=a, recipient=b, type="result", body={},
                     claims=[{"kind": "hypothesis", "text": "it may be slow"}])

    def test_unwritable_ledger_blocks_the_message(self):
        def broken(**kw):
            raise OSError("disk full")
        self.d.audit = broken
        with self.assertRaises(OSError):
            self.rt.send(sender=self.ids["backend"], recipient=self.ids["test"], type="status",
                         body={})
        self.assertEqual(self.rt.activity()["messages"], [])


class TaskTests(RuntimeBase):
    def test_pipeline_runs_through_real_messages(self):
        t = self.rt.submit_task(actor=CREATOR, title="Build a small app",
                                pipeline=["Backend engineer", "Test engineer", "Code reviewer"])
        act = self.run_until_idle()
        tasks = [x for x in act["tasks"] if x["trace_id"] == t["trace_id"]]
        self.assertEqual(sorted(x["state"] for x in tasks), ["done"] * 3)
        msgs = [m for m in act["messages"] if m["trace_id"] == t["trace_id"]]
        coord = self.ids["coord"]
        pairs = [(m["type"], m["sender"], m["recipient"]) for m in msgs]
        for k in ("backend", "test", "review"):
            self.assertIn(("task", coord, self.ids[k]), pairs)
            self.assertIn(("result", self.ids[k], coord), pairs)
        self.assertEqual(len(msgs), 6)
        self.assertTrue(self.d.verify_ledger().ok)

    def test_progress_is_monotonic_and_reaches_one(self):
        self.rt.submit_task(actor=CREATOR, title="t", pipeline=["Backend engineer"], work_units=4)
        seen = []
        for _ in range(10):
            self.rt.tick()
            self.clock.t += 0.5
            tasks = self.rt.activity()["tasks"]
            seen.append(tasks[0]["progress"])
        self.assertEqual(seen, sorted(seen))
        self.assertEqual(seen[-1], 1.0)
        self.assertEqual(self.rt.agent_states()[self.ids["backend"]], "idle")

    def test_only_creator_submits(self):
        with self.assertRaises(RuntimeError_):
            self.rt.submit_task(actor=self.ids["backend"], title="x", pipeline=["SOFTWARE"])

    def test_no_active_coordinator_means_safe_state(self):
        self.d.set_status(actor=CREATOR, agent_id=self.ids["coord"], status="SUSPENDED")
        self.rt.submit_task(actor=CREATOR, title="t", pipeline=["Backend engineer"])
        for _ in range(5):
            self.rt.tick()
        act = self.rt.activity()
        self.assertEqual([t["state"] for t in act["tasks"]], ["queued"])
        self.assertEqual(act["messages"], [])
        self.assertTrue(any("safe state" in e["message"] for e in act["events"]))
        self.assertEqual(self.rt.health()["status"], "degraded")

    def test_concurrency_limit(self):
        for k in ("frontend", "api", "db", "debug", "docs", "website", "uiux"):
            activate(self.d, self.ids[k])
        for i in range(10):
            self.rt.submit_task(actor=CREATOR, title=f"t{i}", pipeline=["SOFTWARE"], work_units=20)
        self.rt.tick()
        self.assertEqual(self.rt.summary()["concurrent_agents"], 5)

    def test_failing_task_sets_error_state(self):
        self.rt.submit_task(actor=CREATOR, title="[fail] broken", pipeline=["Backend engineer"])
        self.rt.tick()
        act = self.rt.activity()
        self.assertEqual(act["tasks"][0]["state"], "failed")
        self.assertEqual(act["agent_states"][self.ids["backend"]], "error")
        self.assertIn("error", [m["type"] for m in act["messages"]])
        self.assertTrue(any(e["level"] == "ERROR" for e in act["events"]))
        h = self.rt.health()
        self.assertEqual(h["status"], "degraded")
        self.assertFalse([c for c in h["checks"] if c["name"] == "agents in error"][0]["ok"])

    def test_error_state_clears_when_agent_completes_new_task(self):
        self.rt.submit_task(actor=CREATOR, title="[fail] broken", pipeline=["Backend engineer"])
        self.rt.tick()
        self.rt.submit_task(actor=CREATOR, title="ok", pipeline=["Backend engineer"], work_units=1)
        self.rt.tick()
        self.rt.tick()
        self.assertNotEqual(self.rt.activity()["agent_states"][self.ids["backend"]], "error")
        self.assertEqual(self.rt.health()["status"], "ok")

    def test_side_effect_task_past_deadline_is_outcome_unknown_not_retried(self):
        t = self.rt.submit_task(actor=CREATOR, title="deploy", pipeline=["Backend engineer"],
                                work_units=50, side_effects=True)
        self.rt.tick()
        self.clock.t += 31
        self.rt.tick()
        for _ in range(3):
            self.clock.t += 1
            self.rt.tick()
        task = [x for x in self.rt.activity()["tasks"] if x["task_id"] == t["task_id"]][0]
        self.assertEqual(task["state"], "outcome_unknown")
        self.assertEqual(task["attempts"], 1)
        self.assertFalse(self.rt.health()["checks"][3]["ok"])

    def test_idempotent_task_retried_then_failed(self):
        t = self.rt.submit_task(actor=CREATOR, title="slow", pipeline=["Backend engineer"],
                                work_units=50)
        for _ in range(4):
            self.rt.tick()
            self.clock.t += 31
            self.rt.tick()
        task = [x for x in self.rt.activity()["tasks"] if x["task_id"] == t["task_id"]][0]
        self.assertEqual(task["state"], "failed")
        self.assertEqual(task["attempts"], 3)

    def test_suspension_mid_task_gives_task_back(self):
        t = self.rt.submit_task(actor=CREATOR, title="t", pipeline=["Backend engineer"],
                                work_units=20)
        self.rt.tick()
        self.d.set_status(actor=CREATOR, agent_id=self.ids["backend"], status="SUSPENDED")
        self.rt.tick()
        act = self.rt.activity()
        task = [x for x in act["tasks"] if x["task_id"] == t["task_id"]][0]
        self.assertEqual(task["state"], "queued")
        self.assertEqual(act["agent_states"][self.ids["backend"]], "suspended")

    def test_states_cover_unavailable_and_stale_heartbeat(self):
        self.rt.tick()
        st = self.rt.agent_states()
        self.assertEqual(st[self.ids["frontend"]], "unavailable")  # DRAFT
        self.assertEqual(st[self.ids["backend"]], "idle")
        self.clock.t += 10  # no tick: heartbeats go stale
        self.assertEqual(self.rt.agent_states()[self.ids["backend"]], "unavailable")
        self.assertFalse(self.rt.health()["checks"][2]["ok"])

    def test_activity_cursor_returns_only_new_messages(self):
        self.rt.send(sender=self.ids["backend"], recipient=self.ids["test"], type="status", body={})
        cur = self.rt.activity()["cursor"]
        self.rt.send(sender=self.ids["test"], recipient=self.ids["backend"], type="status", body={})
        new = self.rt.activity(since_seq=cur)["messages"]
        self.assertEqual(len(new), 1)
        self.assertEqual(new[0]["sender"], self.ids["test"])

    def test_summary_separates_capacity_configured_active_concurrent(self):
        self.rt.tick()
        s = self.rt.summary()
        self.assertEqual((s["capacity"], s["configured_agents"], s["active_agents"],
                          s["concurrent_agents"]), (250, 41, 9, 0))


class ScaleTests(unittest.TestCase):
    def test_250_active_agents_with_concurrency_cap(self):
        d = AgentDirectory()
        coord = d.create(actor=CREATOR, name="C", specialisation="Orchestration",
                         division="SHARED", permission_level="CREATE").agent
        d.assign_role(actor=CREATOR, agent_id=coord.id, role="COORDINATOR")
        activate(d, coord.id)
        for i in range(249):
            a = d.create(actor=CREATOR, name=f"Scale test {i}", specialisation="Stub",
                         division="DATA", permission_level="ANALYSE", source="test").agent
            activate(d, a.id)
        clock = Clock()
        rt = Runtime(d, clock=clock)
        for i in range(20):
            rt.submit_task(actor=CREATOR, title=f"t{i}", pipeline=["DATA"], work_units=2)
        for _ in range(30):
            rt.tick()
            clock.t += 0.5
            self.assertLessEqual(rt.summary()["concurrent_agents"], 5)
        s = rt.summary()
        self.assertEqual((s["configured_agents"], s["active_agents"]), (250, 250))
        self.assertTrue(all(t["state"] == "done" for t in rt.activity()["tasks"]))


if __name__ == "__main__":
    unittest.main()


class RssUnitTests(unittest.TestCase):
    def test_macos_reports_bytes_linux_kib(self):
        from neural_cortex.runtime.runtime import max_rss_mb
        self.assertEqual(max_rss_mb(28_202_496, "darwin"), 26.9)      # bytes -> 26.9 MB
        self.assertEqual(max_rss_mb(27_540, "linux"), 26.9)           # KiB -> 26.9 MB
