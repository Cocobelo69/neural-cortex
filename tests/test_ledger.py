import sqlite3
import unittest

from neural_cortex.directory.ledger import AuditLedger


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:", isolation_level=None)
        self.ledger = AuditLedger(self.conn)
        for i in range(5):
            self.ledger.append(actor="creator", action="X", subject_id="a", payload={"i": i})

    def test_intact_chain_verifies(self):
        r = self.ledger.verify()
        self.assertTrue(r.ok)
        self.assertEqual(r.entries, 5)

    def test_update_and_delete_are_blocked_by_triggers(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("UPDATE audit_ledger SET actor='mallory' WHERE seq=2")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM audit_ledger WHERE seq=2")

    def test_tampering_is_detected_when_triggers_are_bypassed(self):
        # Simulate an attacker with raw file access who drops the guard trigger.
        self.conn.execute("DROP TRIGGER audit_no_update")
        self.conn.execute("""UPDATE audit_ledger SET payload='{"i":99}' WHERE seq=3""")
        r = self.ledger.verify()
        self.assertFalse(r.ok)
        self.assertEqual(r.first_bad_seq, 3)

    def test_deleted_row_is_detected(self):
        self.conn.execute("DROP TRIGGER audit_no_delete")
        self.conn.execute("DELETE FROM audit_ledger WHERE seq=2")
        r = self.ledger.verify()
        self.assertFalse(r.ok)
        self.assertEqual(r.first_bad_seq, 3)


if __name__ == "__main__":
    unittest.main()
