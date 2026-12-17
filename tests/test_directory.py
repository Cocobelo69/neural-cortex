import sqlite3
import unittest

from neural_cortex.directory import (CREATOR, AgentDirectory, AuthorizationError, Decision,
                                     DirectoryError)
from neural_cortex.seed import seed_demo, seed_foundation


def mk(d, name="Alpha", **kw):
    args = dict(actor=CREATOR, name=name, specialisation="Frontend", division="SOFTWARE")
    args.update(kw)
    return d.create(**args)


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.d = AgentDirectory()

    def test_ids_are_unique_and_prefixed(self):
        ids = {mk(self.d, f"A{i}").agent.id for i in range(250)}
        self.assertEqual(len(ids), 250)
        self.assertTrue(all(i.startswith("agt_") and len(i) == 36 for i in ids))

    def test_directory_holds_250_agents(self):
        for i in range(250):
            mk(self.d, f"Agent {i}")
        self.assertEqual(self.d.summary()["configured"], 250)

    def test_id_cannot_be_changed_even_with_raw_sql(self):
        a = mk(self.d).agent
        with self.assertRaises(sqlite3.IntegrityError):
            self.d._conn.execute("UPDATE agents SET id='agt_x' WHERE id=?", (a.id,))

    def test_agents_cannot_be_deleted(self):
        a = mk(self.d).agent
        with self.assertRaises(sqlite3.IntegrityError):
            self.d._conn.execute("DELETE FROM agents WHERE id=?", (a.id,))

    def test_rename_keeps_id_relationships_and_history(self):
        a = mk(self.d, "Alpha").agent
        b = mk(self.d, "Beta").agent
        self.d.relate(actor=CREATOR, source_id=a.id, target_id=b.id, kind="COLLABORATES")
        r = self.d.rename(actor=CREATOR, agent_id=a.id, new_name="Aurora")
        self.assertEqual(r.agent.id, a.id)
        self.assertEqual(r.agent.name, "Aurora")
        self.assertEqual(r.agent.version, 2)
        self.assertIn({"source": a.id, "target": b.id, "kind": "COLLABORATES"},
                      self.d.relationships())
        actions = [h["action"] for h in self.d.history(a.id)]
        self.assertEqual(actions, ["CREATE_AGENT", "RELATE", "RENAME"])
        rename = [h for h in self.d.history(a.id) if h["action"] == "RENAME"][0]
        self.assertEqual(rename["payload"]["from"], "Alpha")

    def test_duplicate_names_warn_but_are_allowed(self):
        mk(self.d, "Nova")
        r = mk(self.d, "nova")
        self.assertTrue(r.warnings)
        self.assertEqual(len(self.d.list()), 2)

    def test_empty_or_long_names_rejected(self):
        with self.assertRaises(DirectoryError):
            mk(self.d, "   ")
        with self.assertRaises(DirectoryError):
            mk(self.d, "x" * 81)

    def test_stale_version_rejected(self):
        a = mk(self.d).agent
        self.d.rename(actor=CREATOR, agent_id=a.id, new_name="B")
        with self.assertRaises(DirectoryError):
            self.d.rename(actor=CREATOR, agent_id=a.id, new_name="C", expected_version=1)


class CreatorAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.d = AgentDirectory()
        self.a = mk(self.d).agent

    def test_agent_cannot_rename_or_repermission_itself(self):
        me = f"agent:{self.a.id}"
        with self.assertRaises(AuthorizationError):
            self.d.rename(actor=me, agent_id=self.a.id, new_name="Supreme")
        with self.assertRaises(AuthorizationError):
            self.d.set_permission_level(actor=me, agent_id=self.a.id, level="EXECUTE")
        with self.assertRaises(AuthorizationError):
            self.d.assign_role(actor=me, agent_id=self.a.id, role="COORDINATOR")
        self.assertEqual(self.d.get(self.a.id).name, "Alpha")

    def test_refused_attempts_are_audited(self):
        with self.assertRaises(AuthorizationError):
            self.d.set_permission_level(actor=f"agent:{self.a.id}", agent_id=self.a.id,
                                        level="EXECUTE")
        actions = [h["action"] for h in self.d.history(self.a.id)]
        self.assertIn("DENIED:SET_PERMISSION", actions)
        self.assertTrue(self.d.ledger.verify().ok)

    def test_agent_name_suggestion_is_recorded_not_applied(self):
        self.d.suggest_name(actor=f"agent:{self.a.id}", agent_id=self.a.id, name="Orion")
        self.assertEqual(self.d.get(self.a.id).name, "Alpha")
        self.assertEqual(self.d.name_suggestions(self.a.id)[0]["name"], "Orion")

    def test_restricted_cannot_be_granted(self):
        with self.assertRaises(DirectoryError):
            self.d.set_permission_level(actor=CREATOR, agent_id=self.a.id, level="RESTRICTED")

    def test_new_agents_start_inactive_and_cannot_act(self):
        self.assertEqual(self.a.status, "INACTIVE")
        self.assertEqual(self.d.check_permission(self.a.id, "READ").decision, Decision.DENY)
        self.d.set_status(actor=CREATOR, agent_id=self.a.id, status="ACTIVE")
        self.assertEqual(self.d.check_permission(self.a.id, "READ").decision, Decision.ALLOW)

    def test_suspension_takes_effect_immediately(self):
        self.d.set_permission_level(actor=CREATOR, agent_id=self.a.id, level="EXECUTE")
        self.d.set_status(actor=CREATOR, agent_id=self.a.id, status="ACTIVE")
        self.assertEqual(self.d.check_permission(self.a.id, "EXECUTE").decision,
                         Decision.NEEDS_APPROVAL)
        self.d.set_status(actor=CREATOR, agent_id=self.a.id, status="SUSPENDED")
        self.assertEqual(self.d.check_permission(self.a.id, "READ").decision, Decision.DENY)

    def test_archived_is_terminal_and_frozen(self):
        self.d.set_status(actor=CREATOR, agent_id=self.a.id, status="ARCHIVED")
        with self.assertRaises(DirectoryError):
            self.d.set_status(actor=CREATOR, agent_id=self.a.id, status="ACTIVE")
        with self.assertRaises(DirectoryError):
            self.d.rename(actor=CREATOR, agent_id=self.a.id, new_name="Back")
        self.assertEqual(self.d.get(self.a.id).status, "ARCHIVED")  # record kept

    def test_configure_rejects_protected_fields(self):
        for field in ("id", "permission_level", "status", "organisational_role"):
            with self.assertRaises(DirectoryError):
                self.d.configure(actor=CREATOR, agent_id=self.a.id, changes={field: "x"})

    def test_configure_changes_fields_and_logs_before_after(self):
        r = self.d.configure(actor=CREATOR, agent_id=self.a.id,
                             changes={"specialisation": "Backend", "permitted_tools": ["git"]})
        self.assertEqual(r.agent.specialisation, "Backend")
        self.assertEqual(r.agent.permitted_tools, ("git",))
        entry = [h for h in self.d.history(self.a.id) if h["action"] == "CONFIGURE"][0]
        self.assertEqual(entry["payload"]["before"]["specialisation"], "Frontend")


class TemplateTests(unittest.TestCase):
    def test_template_copies_role_but_not_identity_history_or_permissions(self):
        d = AgentDirectory()
        t = mk(d, "Template", permitted_tools=["git", "npm"], permission_level="CREATE",
               capabilities=["react"]).agent
        d.set_status(actor=CREATOR, agent_id=t.id, status="ACTIVE")
        d.rename(actor=CREATOR, agent_id=t.id, new_name="Template v2")
        d.suggest_name(actor="agent:x", agent_id=t.id, name="Something")
        r = d.create_from_template(actor=CREATOR, template_id=t.id, name="Clone")
        c = r.agent
        self.assertNotEqual(c.id, t.id)
        self.assertEqual(c.specialisation, t.specialisation)
        self.assertEqual(c.capabilities, ("react",))
        self.assertEqual(c.permitted_tools, ())
        self.assertEqual(c.permission_level.value, "READ")
        self.assertEqual(c.status, "INACTIVE")
        self.assertEqual(c.template_source, t.id)
        self.assertEqual(d.name_suggestions(c.id), [])
        self.assertEqual([h["action"] for h in d.history(c.id)], ["CREATE_AGENT"])
        self.assertTrue(any("not copied" in w for w in r.warnings))


class CoordinatorTests(unittest.TestCase):
    def test_coordinator_has_no_extra_permission_and_is_replaceable(self):
        d = AgentDirectory()
        f = seed_foundation(d)
        coord = d.get(f["coordinator"])
        self.assertEqual(coord.organisational_role, "COORDINATOR")
        self.assertEqual(coord.permission_level.value, "PROPOSE")
        d.set_status(actor=CREATOR, agent_id=coord.id, status="ACTIVE")
        self.assertEqual(d.check_permission(coord.id, "EXECUTE").decision, Decision.DENY)

        new = mk(d, "Coordinatore B", division="SHARED").agent
        d.assign_role(actor=CREATOR, agent_id=new.id, role="COORDINATOR")
        self.assertEqual(d.role_holder("COORDINATOR").id, new.id)
        old = d.get(coord.id)
        self.assertIsNone(old.organisational_role)
        self.assertEqual(old.name, "Coordinatore")  # identity preserved
        self.assertTrue(d.history(coord.id))

    def test_audit_agent_cannot_execute_or_create(self):
        d = AgentDirectory()
        f = seed_foundation(d)
        d.set_status(actor=CREATOR, agent_id=f["audit"], status="ACTIVE")
        self.assertEqual(d.check_permission(f["audit"], "ANALYSE").decision, Decision.ALLOW)
        for op in ("CREATE", "PROPOSE", "EXECUTE"):
            self.assertEqual(d.check_permission(f["audit"], op).decision, Decision.DENY, op)

    def test_archiving_role_holder_releases_role(self):
        d = AgentDirectory()
        f = seed_foundation(d)
        r = d.set_status(actor=CREATOR, agent_id=f["coordinator"], status="ARCHIVED")
        self.assertIsNone(d.role_holder("COORDINATOR"))
        self.assertTrue(r.warnings)
        self.assertIsNone(d.summary()["coordinator"])


class SeedTests(unittest.TestCase):
    def test_demo_seed_is_marked_and_ledger_verifies(self):
        d = AgentDirectory()
        f = seed_foundation(d)
        n = seed_demo(d, f)
        demo = [a for a in d.list() if a.demo]
        self.assertEqual(len(demo), n)
        self.assertTrue(all(a.name.startswith("DEMO ") for a in demo))
        self.assertFalse(d.get(f["coordinator"]).demo)
        self.assertTrue(d.ledger.verify().ok)
        self.assertFalse(d.summary()["runtime"]["connected"])


if __name__ == "__main__":
    unittest.main()
