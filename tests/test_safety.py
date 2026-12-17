import tempfile
import unittest
from pathlib import Path

from neural_cortex.directory import CREATOR, AgentDirectory
from neural_cortex.runtime import Runtime, RuntimeError_
from neural_cortex.safety.auth import AuthResult, DevTokenAuthenticator
from neural_cortex.safety.estop import StopLatch
from neural_cortex.safety.readiness import report
from neural_cortex.seed import seed_roster
from tests.test_runtime import Clock, activate


class LatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "estop.latch"
        self.latch = StopLatch(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_fail_closed_when_missing_or_garbled(self):
        self.assertTrue(self.latch.stopped())                 # missing
        self.latch.initialise()
        self.assertFalse(self.latch.stopped())
        self.path.write_text("run please")
        self.assertTrue(self.latch.stopped())                 # unrecognised content

    def test_stop_holds_when_ledger_unwritable(self):
        self.latch.initialise()

        class BrokenDirectory:
            def audit(self, **kw):
                raise OSError("disk full")
        info = self.latch.engage(by="creator", reason="test", directory=BrokenDirectory())
        self.assertTrue(self.latch.stopped())
        self.assertFalse(info["ledger_recorded"])

    def test_only_creator_resumes_and_resume_needs_ledger(self):
        d = AgentDirectory()
        self.latch.initialise()
        self.latch.engage(by="creator", reason="x", directory=d)
        with self.assertRaises(PermissionError):
            self.latch.resume(actor="agt_x", directory=d)
        self.assertTrue(self.latch.stopped())

        class BrokenDirectory:
            def audit(self, **kw):
                raise OSError("disk full")
        with self.assertRaises(OSError):
            self.latch.resume(actor=CREATOR, directory=BrokenDirectory())
        self.assertTrue(self.latch.stopped())
        self.latch.resume(actor=CREATOR, directory=d)
        self.assertFalse(self.latch.stopped())
        acts = [e.action for e in d.ledger_entries()]
        self.assertIn("EMERGENCY_STOP", acts)
        self.assertIn("EMERGENCY_RESUME", acts)


class RuntimeStopTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.latch = StopLatch(Path(self.tmp.name) / "estop.latch")
        self.latch.initialise()
        self.d = AgentDirectory()
        self.ids = seed_roster(self.d)
        for k in ("coord", "backend"):
            activate(self.d, self.ids[k])
        self.clock = Clock()
        self.rt = Runtime(self.d, clock=self.clock, latch=self.latch)

    def tearDown(self):
        self.tmp.cleanup()

    def test_stop_halts_running_work_and_messages(self):
        safe = self.rt.submit_task(actor=CREATOR, title="safe", pipeline=["Backend engineer"],
                                   work_units=50)
        self.rt.tick()
        self.assertEqual(self.rt.summary()["concurrent_agents"], 1)
        self.latch.engage(by="creator", reason="drill", directory=self.d)
        n_msgs = len(self.rt.activity()["messages"])
        for _ in range(3):
            self.clock.t += 1
            self.rt.tick()
        act = self.rt.activity()
        task = [t for t in act["tasks"] if t["task_id"] == safe["task_id"]][0]
        self.assertEqual(task["state"], "queued")               # idempotent: handed back
        self.assertEqual(len(act["messages"]), n_msgs)          # nothing sent while stopped
        self.assertEqual(act["agent_states"][self.ids["backend"]], "stopped")
        with self.assertRaises(RuntimeError_):
            self.rt.send(sender=self.ids["coord"], recipient=self.ids["backend"], type="status",
                         body={})
        h = self.rt.health()
        self.assertEqual(h["status"], "degraded")
        self.assertTrue(any(e["message"].startswith("EMERGENCY STOP") for e in act["events"]))

    def test_side_effect_task_becomes_outcome_unknown(self):
        t = self.rt.submit_task(actor=CREATOR, title="deploy", pipeline=["Backend engineer"],
                                work_units=50, side_effects=True)
        self.rt.tick()
        self.latch.engage(by="creator", reason="drill")
        self.rt.tick()
        task = [x for x in self.rt.activity()["tasks"] if x["task_id"] == t["task_id"]][0]
        self.assertEqual(task["state"], "outcome_unknown")

    def test_stop_works_without_coordinator(self):
        self.d.set_status(actor=CREATOR, agent_id=self.ids["coord"], status="SUSPENDED")
        self.latch.engage(by="creator", reason="coordinator down")
        self.rt.tick()
        self.assertEqual(self.rt.activity()["agent_states"][self.ids["backend"]], "stopped")

    def test_resume_restores_work(self):
        self.latch.engage(by="creator", reason="drill", directory=self.d)
        self.rt.submit_task(actor=CREATOR, title="after", pipeline=["Backend engineer"],
                            work_units=1)
        self.rt.tick()
        self.assertEqual(self.rt.activity()["tasks"][0]["state"], "queued")
        self.latch.resume(actor=CREATOR, directory=self.d)
        for _ in range(3):
            self.clock.t += 0.5
            self.rt.tick()
        self.assertEqual(self.rt.activity()["tasks"][0]["state"], "done")


class AuthAndReadinessTests(unittest.TestCase):
    def test_dev_token_is_never_production(self):
        a = DevTokenAuthenticator("x" * 40)
        r = a.verify({"X-Creator-Token": "x" * 40})
        self.assertEqual(r.level, "dev-token")
        self.assertFalse(r.production_ready)
        self.assertIsNone(a.verify({"X-Creator-Token": "y" * 40}))
        self.assertIsNone(a.verify({}))
        self.assertTrue(AuthResult("creator", "fido2", "hardware-key").production_ready)
        self.assertFalse(AuthResult("creator", "passkey", "platform-passkey").production_ready)
        with self.assertRaises(ValueError):
            DevTokenAuthenticator("short")

    def test_readiness_never_claims_production(self):
        r = report()
        self.assertFalse(r["production_ready"])
        self.assertEqual(r["environment"], "development")
        names = {c["control"] for c in r["controls"]}
        self.assertTrue({"Creator authentication", "Emergency stop", "Sandboxing"} <= names)
        self.assertTrue(all(c["status"] == "development substitute" for c in r["controls"]))


if __name__ == "__main__":
    unittest.main()
