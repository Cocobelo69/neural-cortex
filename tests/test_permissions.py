import unittest

from neural_cortex.directory.permissions import (GRANTABLE_LEVELS, Decision,
                                                 OperationClass as O, evaluate)


def ev(op, level=O.PROPOSE, status="ACTIVE", action=None, scope=()):
    return evaluate(agent_status=status, permission_level=level, operation=op,
                    action_type=action, proposal_scope=scope).decision


class PermissionTests(unittest.TestCase):
    def test_ladder_has_no_execute(self):
        self.assertNotIn(O.EXECUTE, GRANTABLE_LEVELS)
        self.assertNotIn(O.RESTRICTED, GRANTABLE_LEVELS)

    def test_agent_can_never_execute_directly(self):
        for level in GRANTABLE_LEVELS:
            self.assertEqual(ev(O.EXECUTE, level), Decision.DENY, level)

    def test_restricted_always_denied(self):
        self.assertEqual(ev(O.RESTRICTED), Decision.DENY)

    def test_propose_only_within_scope_and_needs_approval(self):
        self.assertEqual(ev(O.PROPOSE, action="deployment", scope=("deployment",)),
                         Decision.NEEDS_APPROVAL)
        self.assertEqual(ev(O.PROPOSE, action="publishing", scope=("deployment",)), Decision.DENY)
        self.assertEqual(ev(O.PROPOSE, action=None, scope=("deployment",)), Decision.DENY)

    def test_propose_denied_below_propose_ceiling_even_with_scope(self):
        self.assertEqual(ev(O.PROPOSE, O.CREATE, action="deployment", scope=("deployment",)),
                         Decision.DENY)

    def test_operation_above_ceiling_denied(self):
        self.assertEqual(ev(O.CREATE, O.ANALYSE), Decision.DENY)

    def test_operation_within_ceiling_allowed(self):
        for op in (O.READ, O.ANALYSE, O.CREATE):
            self.assertEqual(ev(op, O.CREATE), Decision.ALLOW, op)

    def test_non_active_agents_denied_everything(self):
        for status in ("DRAFT", "TESTING", "SUSPENDED", "ARCHIVED"):
            self.assertEqual(ev(O.READ, status=status), Decision.DENY, status)


if __name__ == "__main__":
    unittest.main()
