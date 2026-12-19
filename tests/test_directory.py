import sqlite3
import unittest

from neural_cortex.directory import (CREATOR, AgentDirectory, AuthorizationError, Decision,
                                     DirectoryError)
from neural_cortex.seed import ROSTER, WORKS_WITH, seed_roster


def activate(d, agent_id):
    d.set_status(actor=CREATOR, agent_id=agent_id, status="TESTING")
    d.set_status(actor=CREATOR, agent_id=agent_id, status="ACTIVE")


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

    def test_near_duplicate_names_warn(self):
        mk(self.d, "Backend engineer")
        self.assertTrue(mk(self.d, "Back-end Engineer").warnings)
        self.assertTrue(mk(self.d, "Backend engineers").warnings)
        self.assertFalse(mk(self.d, "Test engineer").warnings)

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
            self.d.set_permission_level(actor=me, agent_id=self.a.id, level="PROPOSE")
        with self.assertRaises(AuthorizationError):
            self.d.assign_role(actor=me, agent_id=self.a.id, role="COORDINATOR")
        self.assertEqual(self.d.get(self.a.id).name, "Alpha")

    def test_refused_attempts_are_audited(self):
        with self.assertRaises(AuthorizationError):
            self.d.set_permission_level(actor=f"agent:{self.a.id}", agent_id=self.a.id,
                                        level="PROPOSE")
        actions = [h["action"] for h in self.d.history(self.a.id)]
        self.assertIn("DENIED:SET_PERMISSION", actions)
        self.assertTrue(self.d.ledger.verify().ok)

    def test_agent_name_suggestion_is_recorded_not_applied(self):
        self.d.suggest_name(actor=f"agent:{self.a.id}", agent_id=self.a.id, name="Orion")
        self.assertEqual(self.d.get(self.a.id).name, "Alpha")
        self.assertEqual(self.d.name_suggestions(self.a.id)[0]["name"], "Orion")

    def test_restricted_and_execute_cannot_be_granted(self):
        for level in ("RESTRICTED", "EXECUTE"):
            with self.assertRaises(DirectoryError):
                self.d.set_permission_level(actor=CREATOR, agent_id=self.a.id, level=level)
            with self.assertRaises(DirectoryError):
                mk(self.d, "X" + level, permission_level=level)

    def test_lifecycle_draft_testing_active(self):
        self.assertEqual(self.a.status, "DRAFT")
        self.assertEqual(self.d.check_permission(self.a.id, "READ").decision, Decision.DENY)
        with self.assertRaises(DirectoryError):  # no skipping testing
            self.d.set_status(actor=CREATOR, agent_id=self.a.id, status="ACTIVE")
        self.d.set_status(actor=CREATOR, agent_id=self.a.id, status="TESTING")
        self.assertEqual(self.d.check_permission(self.a.id, "READ").decision, Decision.DENY)
        self.d.set_status(actor=CREATOR, agent_id=self.a.id, status="ACTIVE")
        self.assertEqual(self.d.check_permission(self.a.id, "READ").decision, Decision.ALLOW)

    def test_suspension_takes_effect_immediately(self):
        self.d.configure(actor=CREATOR, agent_id=self.a.id, changes={"proposal_scope": ["deployment"]})
        self.d.set_permission_level(actor=CREATOR, agent_id=self.a.id, level="PROPOSE")
        activate(self.d, self.a.id)
        self.assertEqual(self.d.check_permission(self.a.id, "PROPOSE", "deployment").decision,
                         Decision.NEEDS_APPROVAL)
        self.assertEqual(self.d.check_permission(self.a.id, "EXECUTE").decision, Decision.DENY)
        self.d.set_status(actor=CREATOR, agent_id=self.a.id, status="SUSPENDED")
        self.assertEqual(self.d.check_permission(self.a.id, "READ").decision, Decision.DENY)

    def test_invalid_style_and_wave_rejected(self):
        with self.assertRaises(DirectoryError):
            mk(self.d, "S", communication_style="domineering")
        with self.assertRaises(DirectoryError):
            self.d.configure(actor=CREATOR, agent_id=self.a.id, changes={"wave": 9})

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
        t = mk(d, "Template", permitted_tools=["git", "npm"], permission_level="PROPOSE",
               proposal_scope=["deployment"], capabilities=["react"], wave=1).agent
        activate(d, t.id)
        d.rename(actor=CREATOR, agent_id=t.id, new_name="Template v2")
        d.suggest_name(actor="agent:x", agent_id=t.id, name="Something")
        r = d.create_from_template(actor=CREATOR, template_id=t.id, name="Clone")
        c = r.agent
        self.assertNotEqual(c.id, t.id)
        self.assertEqual(c.specialisation, t.specialisation)
        self.assertEqual(c.capabilities, ("react",))
        self.assertEqual(c.permitted_tools, ())
        self.assertEqual(c.proposal_scope, ())
        self.assertEqual(c.permission_level.value, "READ")
        self.assertEqual(c.status, "DRAFT")
        self.assertIsNone(c.wave)
        self.assertEqual(c.template_source, t.id)
        self.assertEqual(d.name_suggestions(c.id), [])
        self.assertEqual([h["action"] for h in d.history(c.id)], ["CREATE_AGENT"])
        self.assertTrue(any("not copied" in w for w in r.warnings))


class RosterAndRoleTests(unittest.TestCase):
    def setUp(self):
        self.d = AgentDirectory()
        self.ids = seed_roster(self.d)

    def test_roster_matches_document_4(self):
        agents = self.d.list()
        self.assertEqual(len(agents), 41)
        self.assertEqual(sum(1 for a in agents if a.division == "SHARED"), 3)
        per_div = {}
        for a in agents:
            per_div[a.division] = per_div.get(a.division, 0) + 1
        self.assertEqual(per_div, {"SHARED": 3, "SOFTWARE": 14, "RESEARCH": 6, "KNOWLEDGE": 2,
                                   "DATA": 5, "GEO": 3, "SOCIAL": 3, "SECURITY": 5})
        wave1 = sorted(a.name for a in agents if a.wave == 1)
        self.assertEqual(wave1, sorted([
            "Coordinator", "Audit agent", "Knowledge curator", "Backend engineer", "Test engineer",
            "Code reviewer", "Deployment planner", "Technical documentation researcher",
            "Dependency auditor"]))
        self.assertTrue(all(a.status == "DRAFT" for a in agents))
        self.assertEqual(len(self.d.relationships()), len(WORKS_WITH) + 1)
        self.assertTrue(self.d.ledger.verify().ok)

    def test_only_listed_roles_can_propose_and_only_their_action_types(self):
        proposers = {a.name: a.proposal_scope for a in self.d.list()
                     if a.permission_level.value == "PROPOSE"}
        self.assertEqual(proposers, {
            "Deployment planner": ("deployment", "production migration"),
            "Website developer": ("publishing",),
            "Configuration and access auditor": ("authorised scan",),
            "Log and network monitor": ("incident response",)})
        dp = self.ids["deploy"]
        activate(self.d, dp)
        self.assertEqual(self.d.check_permission(dp, "PROPOSE", "deployment").decision,
                         Decision.NEEDS_APPROVAL)
        self.assertEqual(self.d.check_permission(dp, "PROPOSE", "publishing").decision,
                         Decision.DENY)

    def test_research_agents_hold_analyse_only(self):
        for a in self.d.list():
            if a.division == "RESEARCH":
                self.assertEqual(a.permission_level.value, "ANALYSE", a.name)

    def test_coordinator_is_create_level_and_replaceable(self):
        coord = self.d.get(self.ids["coord"])
        self.assertEqual(coord.organisational_role, "COORDINATOR")
        activate(self.d, coord.id)
        self.assertEqual(self.d.check_permission(coord.id, "CREATE").decision, Decision.ALLOW)
        self.assertEqual(self.d.check_permission(coord.id, "PROPOSE", "deployment").decision,
                         Decision.DENY)
        new = mk(self.d, "Coordinator B", division="SHARED", permission_level="CREATE").agent
        self.d.assign_role(actor=CREATOR, agent_id=new.id, role="COORDINATOR")
        self.assertEqual(self.d.role_holder("COORDINATOR").id, new.id)
        old = self.d.get(coord.id)
        self.assertIsNone(old.organisational_role)
        self.assertEqual(old.name, "Coordinator")
        self.assertIn(coord.id, {r["source"] for r in self.d.relationships()}
                      | {r["target"] for r in self.d.relationships()})

    def test_audit_agent_reads_only(self):
        audit = self.ids["audit"]
        activate(self.d, audit)
        self.assertEqual(self.d.check_permission(audit, "READ").decision, Decision.ALLOW)
        for op in ("ANALYSE", "CREATE", "PROPOSE", "EXECUTE"):
            self.assertEqual(self.d.check_permission(audit, op, "x").decision, Decision.DENY, op)

    def test_archiving_role_holder_releases_role(self):
        r = self.d.set_status(actor=CREATOR, agent_id=self.ids["coord"], status="ARCHIVED")
        self.assertIsNone(self.d.role_holder("COORDINATOR"))
        self.assertTrue(r.warnings)
        self.assertIsNone(self.d.summary()["coordinator"])
        self.assertFalse(self.d.summary()["runtime"]["connected"])


if __name__ == "__main__":
    unittest.main()
