import tempfile
import threading
import unittest
from pathlib import Path

from neural_cortex.directory import CREATOR, AgentDirectory
from neural_cortex.seed import seed_roster


class ConcurrencyTests(unittest.TestCase):
    def test_parallel_reads_and_writes_on_one_directory(self):
        # Regression: the HTTP server shares one directory across threads; unserialised
        # access returned corrupted rows under parallel requests.
        with tempfile.TemporaryDirectory() as tmp:
            d = AgentDirectory(Path(tmp) / "dir.db")
            ids = list(seed_roster(d).values())
            errors = []

            def reader():
                try:
                    for _ in range(40):
                        self.assertEqual(len(d.list()), 41)
                        d.summary()
                        d.relationships()
                        d.verify_ledger()
                except Exception as e:  # noqa: BLE001
                    errors.append(e)

            def writer(n):
                try:
                    for i in range(15):
                        d.rename(actor=CREATOR, agent_id=ids[n], new_name=f"W{n}-{i}")
                except Exception as e:  # noqa: BLE001
                    errors.append(e)

            ts = [threading.Thread(target=reader) for _ in range(6)]
            ts += [threading.Thread(target=writer, args=(n,)) for n in range(4)]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            self.assertEqual(errors, [])
            self.assertTrue(d.verify_ledger().ok)
            d.close()


if __name__ == "__main__":
    unittest.main()
