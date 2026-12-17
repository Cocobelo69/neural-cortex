"""Production readiness report: every development substitute is declared.

Nothing here can report ``production_ready: true`` while any control is a
substitute. Gate G1 (Document 6) requires the production column for all rows.
"""

from __future__ import annotations

CONTROLS = [
    # (control, development substitute in use, production requirement, needs purchase)
    ("Creator authentication", "local token file (dev-token)",
     "two FIDO2 hardware keys, one spare kept apart", True),
    ("Emergency stop", "file latch on the same machine, fail-closed",
     "own device, works with coordinator and policy engine down, no agent access", True),
    ("Control-plane store", "SQLite", "PostgreSQL control-plane instance", False),
    ("Operational store", "SQLite", "PostgreSQL operational instance with pgvector + AGE", False),
    ("Policy engine", "Python rules", "OPA policies with conformance tests", False),
    ("Approvals", "direct creator changes", "approval gateway, single-use signed tokens, "
     "execution service with intent and outcome records", False),
    ("Audit ledger", "local hash chain", "append-only PostgreSQL, hourly off-host copies, "
     "signed external checkpoints", False),
    ("Message bus", "SQLite table", "NATS with per-agent credentials and signed envelopes", False),
    ("Sandboxing", "none (stub agents run no code)", "gVisor on Linux before any "
     "code-running agent", False),
    ("Dependency admission", "none (no dependencies)", "Document 3 admission gate in an "
     "isolated VM", False),
    ("Model access", "policy and accounting only, no model called", "model gateway in its "
     "own zone, local backend, paid APIs only within an approved budget", False),
    ("Key escrow and backups", "none", "offline escrow in two places, encrypted off-site "
     "backups, quarterly restore drill", False),
]


def report(*, auth: dict | None = None, estop: dict | None = None) -> dict:
    rows = [{"control": c, "current": cur, "production": prod, "needs_purchase": buy,
             "status": "development substitute"} for c, cur, prod, buy in CONTROLS]
    return {
        "environment": "development",
        "production_ready": False,
        "substitutes": len(rows),
        "controls": rows,
        "auth": auth,
        "emergency_stop": estop,
        "statement": "Development prototype. No control here is production-ready; "
                     "gate G1 requires every production requirement above.",
    }
