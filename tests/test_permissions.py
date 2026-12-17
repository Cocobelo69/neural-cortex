import unittest

from neural_cortex.directory.permissions import Decision, OperationClass as O, evaluate


class PermissionTests(unittest.TestCase):
    def test_restricted_always_denied_even_at_execute(self):
        r = evaluate(agent_status="ACTIVE", permission_level=O.EXECUTE, operation=O.RESTRICTED)
        self.assertEqual(r.decision, Decision.DENY)

    def test_execute_always_needs_creator_approval(self):
        r = evaluate(agent_status="ACTIVE", permission_level=O.EXECUTE, operation=O.EXECUTE)
        self.assertEqual(r.decision, Decision.NEEDS_APPROVAL)

    def test_operation_above_ceiling_denied(self):
        r = evaluate(agent_status="ACTIVE", permission_level=O.ANALYSE, operation=O.CREATE)
        self.assertEqual(r.decision, Decision.DENY)

    def test_operation_within_ceiling_allowed(self):
        for op in (O.READ, O.ANALYSE, O.CREATE, O.PROPOSE):
            r = evaluate(agent_status="ACTIVE", permission_level=O.PROPOSE, operation=op)
            self.assertEqual(r.decision, Decision.ALLOW, op)

    def test_inactive_suspended_archived_agents_denied_everything(self):
        for status in ("INACTIVE", "SUSPENDED", "ARCHIVED"):
            r = evaluate(agent_status=status, permission_level=O.EXECUTE, operation=O.READ)
            self.assertEqual(r.decision, Decision.DENY, status)

    def test_restricted_is_not_a_valid_ceiling(self):
        r = evaluate(agent_status="ACTIVE", permission_level=O.RESTRICTED, operation=O.READ)
        self.assertEqual(r.decision, Decision.DENY)


if __name__ == "__main__":
    unittest.main()
