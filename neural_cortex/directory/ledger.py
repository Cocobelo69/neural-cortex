"""Append-only, hash-chained audit ledger.

Each entry stores the SHA-256 of its own canonical content plus the hash of
the previous entry. ``verify`` recomputes the chain, so an edited, deleted or
reordered row is detected. This gives tamper *evidence*, not tamper
*prevention*: anyone with write access to the database file can rewrite the
whole chain. Anchoring the head hash somewhere independent (an offline copy,
a signed checkpoint) is an open design item recorded in docs/STATUS.md.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

GENESIS = "0" * 64

SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_ledger (
    seq        INTEGER PRIMARY KEY,
    ts         TEXT NOT NULL,
    actor      TEXT NOT NULL,
    action     TEXT NOT NULL,
    subject_id TEXT,
    payload    TEXT NOT NULL,
    prev_hash  TEXT NOT NULL,
    hash       TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_ledger
BEGIN SELECT RAISE(ABORT, 'audit ledger is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_ledger
BEGIN SELECT RAISE(ABORT, 'audit ledger is append-only'); END;
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _digest(seq: int, ts: str, actor: str, action: str, subject_id: str | None,
            payload: str, prev_hash: str) -> str:
    body = json.dumps([seq, ts, actor, action, subject_id, payload, prev_hash],
                      separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class LedgerEntry:
    seq: int
    ts: str
    actor: str
    action: str
    subject_id: str | None
    payload: dict
    prev_hash: str
    hash: str


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    entries: int
    first_bad_seq: int | None = None
    reason: str = ""


class AuditLedger:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        conn.executescript(SCHEMA)

    def append(self, *, actor: str, action: str, subject_id: str | None,
               payload: dict) -> LedgerEntry:
        row = self._conn.execute(
            "SELECT seq, hash FROM audit_ledger ORDER BY seq DESC LIMIT 1").fetchone()
        seq, prev = (row[0] + 1, row[1]) if row else (1, GENESIS)
        ts = _now()
        body = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        h = _digest(seq, ts, actor, action, subject_id, body, prev)
        self._conn.execute(
            "INSERT INTO audit_ledger(seq, ts, actor, action, subject_id, payload, prev_hash, hash)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (seq, ts, actor, action, subject_id, body, prev, h))
        return LedgerEntry(seq, ts, actor, action, subject_id, payload, prev, h)

    def entries(self, subject_id: str | None = None) -> list[LedgerEntry]:
        q = "SELECT seq, ts, actor, action, subject_id, payload, prev_hash, hash FROM audit_ledger"
        args: tuple = ()
        if subject_id is not None:
            q += " WHERE subject_id = ?"
            args = (subject_id,)
        q += " ORDER BY seq"
        return [LedgerEntry(r[0], r[1], r[2], r[3], r[4], json.loads(r[5]), r[6], r[7])
                for r in self._conn.execute(q, args)]

    def verify(self) -> VerifyResult:
        prev = GENESIS
        expected_seq = 1
        count = 0
        for r in self._conn.execute(
                "SELECT seq, ts, actor, action, subject_id, payload, prev_hash, hash"
                " FROM audit_ledger ORDER BY seq"):
            seq, ts, actor, action, subject_id, payload, prev_hash, h = r
            if seq != expected_seq:
                return VerifyResult(False, count, seq, f"gap in sequence: expected {expected_seq}")
            if prev_hash != prev:
                return VerifyResult(False, count, seq, "prev_hash does not match previous entry")
            if _digest(seq, ts, actor, action, subject_id, payload, prev_hash) != h:
                return VerifyResult(False, count, seq, "entry content does not match its hash")
            prev = h
            expected_seq += 1
            count += 1
        return VerifyResult(True, count)

    def head(self) -> str:
        row = self._conn.execute(
            "SELECT hash FROM audit_ledger ORDER BY seq DESC LIMIT 1").fetchone()
        return row[0] if row else GENESIS
