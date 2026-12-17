import unittest
from types import SimpleNamespace

from neural_cortex.directory import CREATOR, AgentDirectory, AuthorizationError
from neural_cortex.models.gateway import GatewayError, ModelGateway
from neural_cortex.seed import seed_roster
from neural_cortex.usage_stats import creator_usage
from tests.test_runtime import Clock, activate


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.d = AgentDirectory()
        self.ids = seed_roster(self.d)
        self.a = self.ids["backend"]
        activate(self.d, self.a)
        self.clock = Clock()
        self.g = ModelGateway(self.d, clock=self.clock)

    def reg(self, model_id, kind, commercial_ok=True, pin=None, pout=None):
        return self.g.register_model(actor=CREATOR, model_id=model_id, kind=kind,
                                     licence="Apache-2.0" if commercial_ok else "non-commercial",
                                     commercial_ok=commercial_ok,
                                     eur_per_mtok_in=pin, eur_per_mtok_out=pout)

    def test_paid_disabled_by_default(self):
        self.assertFalse(self.g.policy()["paid_enabled"])
        self.assertIsNone(self.g.policy()["monthly_budget_eur"])
        self.reg("cloud-x", "paid", pin=1.0, pout=2.0)
        self.g.set_model_enabled(actor=CREATOR, model_id="cloud-x", enabled=True)
        d = self.g.request(agent_id=self.a, tokens_in=1000, max_tokens_out=1000)
        self.assertFalse(d.allowed)
        self.assertIn("paid usage disabled", d.reason)

    def test_local_preferred_over_free_and_paid(self):
        self.reg("cloud-x", "paid", pin=1.0, pout=2.0)
        self.reg("free-y", "free")
        self.reg("local-z", "local")
        for m in ("cloud-x", "free-y"):
            self.g.set_model_enabled(actor=CREATOR, model_id=m, enabled=True)
        self.g.approve_budget(actor=CREATOR, monthly_budget_eur=10)
        d = self.g.request(agent_id=self.a, tokens_in=10, max_tokens_out=10)
        self.assertEqual((d.model_id, d.kind, d.estimated_cost_eur), ("local-z", "local", 0.0))

    def test_external_models_start_disabled(self):
        self.reg("free-y", "free")
        d = self.g.request(agent_id=self.a, tokens_in=10, max_tokens_out=10)
        self.assertFalse(d.allowed)
        self.assertIn("disabled", d.reason)
        self.g.set_model_enabled(actor=CREATOR, model_id="free-y", enabled=True)
        self.assertTrue(self.g.request(agent_id=self.a, tokens_in=10, max_tokens_out=10).allowed)

    def test_non_commercial_licence_refused(self):
        self.reg("nc-local", "local", commercial_ok=False)
        d = self.g.request(agent_id=self.a, tokens_in=10, max_tokens_out=10)
        self.assertFalse(d.allowed)
        self.assertIn("commercial", d.reason)

    def test_budget_and_agent_cap_enforced(self):
        self.reg("cloud-x", "paid", pin=1000.0, pout=1000.0)  # 1 EUR per 1,000 tokens
        self.g.set_model_enabled(actor=CREATOR, model_id="cloud-x", enabled=True)
        self.g.approve_budget(actor=CREATOR, monthly_budget_eur=3, agent_cap_eur=2)
        ok = self.g.request(agent_id=self.a, tokens_in=500, max_tokens_out=500)
        self.assertTrue(ok.allowed)
        self.assertAlmostEqual(ok.estimated_cost_eur, 1.0)
        self.assertTrue(self.g.request(agent_id=self.a, tokens_in=500, max_tokens_out=500).allowed)
        capped = self.g.request(agent_id=self.a, tokens_in=500, max_tokens_out=500)
        self.assertFalse(capped.allowed)
        self.assertIn("per-agent cap", capped.reason)
        other = self.ids["test"]
        activate(self.d, other)
        self.assertTrue(self.g.request(agent_id=other, tokens_in=500, max_tokens_out=500).allowed)
        over = self.g.request(agent_id=other, tokens_in=500, max_tokens_out=500)
        self.assertIn("monthly budget", over.reason)

    def test_paid_model_without_price_unusable(self):
        self.reg("cloud-np", "paid")
        self.g.set_model_enabled(actor=CREATOR, model_id="cloud-np", enabled=True)
        self.g.approve_budget(actor=CREATOR, monthly_budget_eur=5)
        d = self.g.request(agent_id=self.a, tokens_in=1, max_tokens_out=1)
        self.assertIn("no creator-entered price", d.reason)

    def test_only_creator_changes_policy_and_denials_are_ledgered(self):
        with self.assertRaises(AuthorizationError):
            self.g.approve_budget(actor=self.a, monthly_budget_eur=100)
        self.assertFalse(self.g.policy()["paid_enabled"])
        self.assertTrue(any(e.action == "DENIED:approve_budget" for e in self.d.ledger_entries()))

    def test_budget_must_be_positive(self):
        with self.assertRaises(GatewayError):
            self.g.approve_budget(actor=CREATOR, monthly_budget_eur=0)
        with self.assertRaises(GatewayError):
            self.reg("free-priced", "free", pin=1.0, pout=1.0)

    def test_disable_paid_again(self):
        self.reg("cloud-x", "paid", pin=1.0, pout=1.0)
        self.g.set_model_enabled(actor=CREATOR, model_id="cloud-x", enabled=True)
        self.g.approve_budget(actor=CREATOR, monthly_budget_eur=5)
        self.g.disable_paid(actor=CREATOR)
        self.assertFalse(self.g.request(agent_id=self.a, tokens_in=1, max_tokens_out=1).allowed)

    def test_inactive_agent_refused_and_every_decision_ledgered(self):
        self.reg("local-z", "local")
        d = self.g.request(agent_id=self.ids["frontend"], tokens_in=1, max_tokens_out=1)
        self.assertFalse(d.allowed)
        acts = [e.action for e in self.d.ledger_entries()]
        self.assertIn("MODEL_REQUEST_DENIED", acts)
        self.g.request(agent_id=self.a, tokens_in=1, max_tokens_out=1)
        self.assertIn("MODEL_REQUEST_ALLOWED", [e.action for e in self.d.ledger_entries()])
        self.assertTrue(self.d.verify_ledger().ok)

    def test_usage_report_and_estimate(self):
        self.reg("cloud-x", "paid", pin=2.0, pout=8.0)
        self.assertAlmostEqual(self.g.estimate("cloud-x", 1_000_000, 500_000)["estimated_cost_eur"],
                               6.0)
        self.reg("local-z", "local")
        self.g.request(agent_id=self.a, tokens_in=100, max_tokens_out=50)
        r = self.g.usage_report()
        self.assertEqual(r["by_model"]["local-z"]["requests"], 1)
        self.assertEqual(r["spent_eur"], 0)
        self.assertFalse(r["paid_enabled"])


class CreatorUsageTests(unittest.TestCase):
    def e(self, ts, actor="creator", action="RENAME"):
        return SimpleNamespace(ts=ts, actor=actor, action=action)

    def test_sessions_and_estimate(self):
        es = [self.e("2026-12-17T10:00:00+00:00"), self.e("2026-12-17T10:20:00+00:00"),
              self.e("2026-12-17T14:00:00+00:00"), self.e("2026-12-18T09:00:00+00:00", action="BUDGET"),
              self.e("2026-12-17T10:10:00+00:00", actor="agt_x"),
              self.e("2026-12-17T10:11:00+00:00", action="DENIED:x")]
        u = creator_usage(es)
        self.assertEqual(u["actions"], 4)
        self.assertEqual(u["sessions"], 3)
        self.assertEqual(u["active_days"], 2)
        self.assertAlmostEqual(u["estimated_active_hours"], round((20 + 5 + 5) / 60, 2))
        self.assertIn("estimate", u["label"])

    def test_real_ledger(self):
        d = AgentDirectory()
        seed_roster(d)
        u = creator_usage(d.ledger_entries())
        self.assertGreater(u["actions"], 0)
        self.assertEqual(u["sessions"], 1)


if __name__ == "__main__":
    unittest.main()
