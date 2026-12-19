"""Emergency stop latch: DEVELOPMENT SUBSTITUTE for the emergency-stop device.

Production design (Document 1, Document 6 milestone 5.2, gate G1): the stop runs on
its own device, reachable when the coordinator and the policy engine are down,
with no agent access. Until that device exists (purchase postponed by the
creator, 17 Dec 2026), this latch reproduces the *behaviour* on one machine:

* it is a plain file read directly by the runtime on every tick, so it works
  with the coordinator, the policy engine and the web server down;
* it is fail-closed: the runtime may run only if the file exists and says RUN;
  a missing, unreadable or unexpected file means STOPPED;
* stopping is always allowed and does not depend on the audit ledger (the
  record is attempted after the stop); resuming needs the creator and a ledger
  record first;
* it is NOT independent hardware: anything that can stop or corrupt this
  machine defeats it. It must never be reported as production-ready.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

RUN = "RUN"
CREATOR = "creator"
PRODUCTION_READY = False


class StopLatch:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _write(self, content: str) -> None:
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    def initialise(self) -> None:
        """Create the latch in the RUN state if it does not exist (used by init)."""
        if not self.path.exists():
            self._write(RUN)

    def status(self) -> dict:
        try:
            raw = self.path.read_text()
        except FileNotFoundError:
            return {"stopped": True, "reason": "latch file missing (fail-closed)"}
        except OSError as e:
            return {"stopped": True, "reason": f"latch unreadable (fail-closed): {e}"}
        if raw.strip() == RUN:
            return {"stopped": False, "reason": ""}
        try:
            info = json.loads(raw)
            return {"stopped": True, "reason": info.get("reason", "stopped"),
                    "by": info.get("by"), "at": info.get("at")}
        except ValueError:
            return {"stopped": True, "reason": "latch content not recognised (fail-closed)"}

    def stopped(self) -> bool:
        return self.status()["stopped"]

    def engage(self, *, by: str, reason: str, directory=None) -> dict:
        """Stop now. Allowed for anyone with access to the latch; recorded after."""
        info = {"state": "STOP", "by": by, "reason": reason or "emergency stop",
                "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        self._write(json.dumps(info))
        recorded = False
        if directory is not None:
            try:
                directory.audit(actor=by, action="EMERGENCY_STOP", subject_id=None, payload=info)
                recorded = True
            except Exception:   # the stop must hold even when the ledger is unwritable
                recorded = False
        return {**info, "ledger_recorded": recorded}

    def resume(self, *, actor: str, directory) -> None:
        """Only the creator resumes, and only with a ledger record first."""
        if actor != CREATOR:
            raise PermissionError("only the creator can resume after an emergency stop")
        directory.audit(actor=actor, action="EMERGENCY_RESUME", subject_id=None,
                        payload={"previous": self.status()})
        self._write(RUN)
