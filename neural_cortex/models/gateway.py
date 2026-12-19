"""Model gateway policy: local first, paid APIs off until the creator approves a budget.

Creator's instruction of 17 Dec 2026 (G0 register D03, D06, D07):
* prioritise local models and free options where practical;
* support cloud models in the design, but keep paid API usage DISABLED until the
  creator explicitly approves a budget;
* track usage, enforce spending limits, give cost estimates;
* use is personal as well as commercial, so a model whose licence does not allow
  commercial use is refused.

This module is the accounting and policy layer only. It makes no network call
and runs no model: inference backends need installation, which waits for G0
(Document 6, milestone 5.4). Every policy change and every request decision is
written to the audit ledger before it takes effect.

Prices are never invented here: a paid model has no price until the creator
enters one, and a paid model without a price cannot be used.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from dataclasses import dataclass, asdict
from pathlib import Path

from ..directory.store import AgentDirectory, AuthorizationError, CREATOR

KINDS = ("local", "free", "paid")      # preference order for routing
SCHEMA = """
CREATE TABLE IF NOT EXISTS models (
    model_id      TEXT PRIMARY KEY,
    kind          TEXT NOT NULL,
    licence       TEXT NOT NULL,
    commercial_ok INTEGER NOT NULL,
    external      INTEGER NOT NULL,
    enabled       INTEGER NOT NULL,
    eur_per_mtok_in  REAL,
    eur_per_mtok_out REAL,
    note          TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS policy (
    k TEXT PRIMARY KEY, v TEXT
);
CREATE TABLE IF NOT EXISTS usage (
    seq        INTEGER PRIMARY KEY AUTOINCREMENT,
    ts         REAL NOT NULL,
    month      TEXT NOT NULL,
    agent_id   TEXT NOT NULL,
    model_id   TEXT,
    kind       TEXT,
    tokens_in  INTEGER NOT NULL,
    tokens_out INTEGER NOT NULL,
    cost_eur   REAL NOT NULL,
    decision   TEXT NOT NULL,
    reason     TEXT NOT NULL
);
"""


class GatewayError(Exception):
    pass


@dataclass(frozen=True)
class Decision:
    allowed: bool
    model_id: str | None
    kind: str | None
    estimated_cost_eur: float
    reason: str


def _month(ts: float) -> str:
    return time.strftime("%Y-%m", time.gmtime(ts))


def _locked(fn):
    def wrapper(self, *a, **kw):
        with self._lock:
            return fn(self, *a, **kw)
    wrapper.__name__, wrapper.__doc__ = fn.__name__, fn.__doc__
    return wrapper


class ModelGateway:
    def __init__(self, directory: AgentDirectory, path: str | Path = ":memory:",
                 clock=time.time):
        self.d = directory
        self.clock = clock
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self._conn.executescript(SCHEMA)
        defaults = {"paid_enabled": "0", "monthly_budget_eur": "", "agent_cap_eur": "",
                    "usage_mode": "personal+commercial"}
        for k, v in defaults.items():
            self._conn.execute("INSERT OR IGNORE INTO policy(k, v) VALUES (?, ?)", (k, v))

    # ----------------------------------------------------------- policy
    def _p(self, k: str) -> str:
        return self._conn.execute("SELECT v FROM policy WHERE k=?", (k,)).fetchone()[0]

    def _set(self, k: str, v: str) -> None:
        self._conn.execute("UPDATE policy SET v=? WHERE k=?", (v, k))

    def _creator(self, actor: str, action: str) -> None:
        if actor != CREATOR:
            self.d.audit(actor=actor, action=f"DENIED:{action}", subject_id=None,
                         payload={"reason": "only the creator may change model policy"})
            raise AuthorizationError(f"{actor} may not {action}; only the creator can")

    @_locked
    def policy(self) -> dict:
        budget = self._p("monthly_budget_eur")
        cap = self._p("agent_cap_eur")
        return {"paid_enabled": self._p("paid_enabled") == "1",
                "monthly_budget_eur": float(budget) if budget else None,
                "agent_cap_eur": float(cap) if cap else None,
                "usage_mode": self._p("usage_mode"),
                "preference": list(KINDS)}

    @_locked
    def register_model(self, *, actor: str, model_id: str, kind: str, licence: str,
                       commercial_ok: bool, eur_per_mtok_in: float | None = None,
                       eur_per_mtok_out: float | None = None, note: str = "") -> dict:
        """Add a model to the registry. External models (free or paid) start disabled."""
        self._creator(actor, "register_model")
        if kind not in KINDS:
            raise GatewayError(f"kind must be one of {KINDS}")
        if not model_id.strip():
            raise GatewayError("model_id required")
        for price in (eur_per_mtok_in, eur_per_mtok_out):
            if price is not None and price < 0:
                raise GatewayError("prices cannot be negative")
        if kind != "paid" and (eur_per_mtok_in or eur_per_mtok_out):
            raise GatewayError("only paid models carry a price")
        external = kind != "local"
        row = dict(model_id=model_id.strip(), kind=kind, licence=licence,
                   commercial_ok=bool(commercial_ok), external=external,
                   enabled=not external, eur_per_mtok_in=eur_per_mtok_in,
                   eur_per_mtok_out=eur_per_mtok_out, note=note)
        self.d.audit(actor=actor, action="MODEL_REGISTER", subject_id=row["model_id"], payload=row)
        self._conn.execute(
            "INSERT INTO models VALUES (:model_id, :kind, :licence, :commercial_ok, :external,"
            " :enabled, :eur_per_mtok_in, :eur_per_mtok_out, :note)", row)
        return row

    @_locked
    def set_model_enabled(self, *, actor: str, model_id: str, enabled: bool) -> None:
        """External models need the creator's explicit enablement (they send data out)."""
        self._creator(actor, "set_model_enabled")
        if self._model(model_id) is None:
            raise GatewayError("unknown model")
        self.d.audit(actor=actor, action="MODEL_ENABLE", subject_id=model_id,
                     payload={"enabled": bool(enabled)})
        self._conn.execute("UPDATE models SET enabled=? WHERE model_id=?", (int(enabled), model_id))

    @_locked
    def approve_budget(self, *, actor: str, monthly_budget_eur: float,
                       agent_cap_eur: float | None = None) -> dict:
        """Creator approves a monthly budget; only this turns paid usage on."""
        self._creator(actor, "approve_budget")
        if monthly_budget_eur is None or monthly_budget_eur <= 0:
            raise GatewayError("a positive monthly budget is required to enable paid usage")
        if agent_cap_eur is not None and not 0 < agent_cap_eur <= monthly_budget_eur:
            raise GatewayError("per-agent cap must be positive and within the monthly budget")
        payload = {"monthly_budget_eur": monthly_budget_eur, "agent_cap_eur": agent_cap_eur}
        self.d.audit(actor=actor, action="BUDGET_APPROVE", subject_id=None, payload=payload)
        self._set("monthly_budget_eur", str(monthly_budget_eur))
        self._set("agent_cap_eur", "" if agent_cap_eur is None else str(agent_cap_eur))
        self._set("paid_enabled", "1")
        return self.policy()

    @_locked
    def disable_paid(self, *, actor: str) -> None:
        self._creator(actor, "disable_paid")
        self.d.audit(actor=actor, action="BUDGET_DISABLE", subject_id=None, payload={})
        self._set("paid_enabled", "0")

    # ----------------------------------------------------------- estimates
    def _model(self, model_id: str):
        r = self._conn.execute("SELECT * FROM models WHERE model_id=?", (model_id,)).fetchone()
        if r is None:
            return None
        keys = ("model_id", "kind", "licence", "commercial_ok", "external", "enabled",
                "eur_per_mtok_in", "eur_per_mtok_out", "note")
        return dict(zip(keys, r))

    @staticmethod
    def _cost(m: dict, tokens_in: int, tokens_out: int) -> float | None:
        if m["kind"] != "paid":
            return 0.0
        if m["eur_per_mtok_in"] is None or m["eur_per_mtok_out"] is None:
            return None
        return round(tokens_in / 1e6 * m["eur_per_mtok_in"]
                     + tokens_out / 1e6 * m["eur_per_mtok_out"], 6)

    @_locked
    def estimate(self, model_id: str, tokens_in: int, tokens_out: int) -> dict:
        m = self._model(model_id)
        if m is None:
            raise GatewayError("unknown model")
        c = self._cost(m, tokens_in, tokens_out)
        return {"model_id": model_id, "kind": m["kind"], "estimated_cost_eur": c,
                "basis": "creator-entered price" if m["kind"] == "paid" else "no charge",
                "label": "estimate"}

    def _spent(self, month: str, agent_id: str | None = None) -> float:
        q = "SELECT COALESCE(SUM(cost_eur),0) FROM usage WHERE month=? AND decision='allowed'"
        args: list = [month]
        if agent_id:
            q += " AND agent_id=?"
            args.append(agent_id)
        return self._conn.execute(q, args).fetchone()[0]

    # ----------------------------------------------------------- requests
    @_locked
    def request(self, *, agent_id: str, tokens_in: int, max_tokens_out: int,
                model_id: str | None = None) -> Decision:
        """Pick a model for one call and reserve its worst-case cost, or refuse.

        Routing tries local, then free, then paid; a named model_id is checked
        against the same rules. Nothing is sent anywhere by this prototype.
        """
        now = self.clock()
        month = _month(now)
        if tokens_in < 0 or max_tokens_out < 0:
            raise GatewayError("token counts cannot be negative")
        agent = self.d.get(agent_id)
        if agent.status != "ACTIVE":
            return self._log(now, month, agent_id, None, None, tokens_in, max_tokens_out, 0.0,
                             False, f"agent is {agent.status}, not ACTIVE")
        pol = self.policy()
        rows = ([self._model(model_id)] if model_id else
                [self._model(r[0]) for r in self._conn.execute(
                    "SELECT model_id FROM models ORDER BY CASE kind WHEN 'local' THEN 0 "
                    "WHEN 'free' THEN 1 ELSE 2 END, model_id")])
        reasons = []
        for m in rows:
            if m is None:
                reasons.append("unknown model")
                continue
            why = self._refusal(m, pol, agent_id, month, tokens_in, max_tokens_out)
            if why:
                reasons.append(f"{m['model_id']}: {why}")
                continue
            cost = self._cost(m, tokens_in, max_tokens_out)
            return self._log(now, month, agent_id, m["model_id"], m["kind"], tokens_in,
                             max_tokens_out, cost, True, "within policy")
        return self._log(now, month, agent_id, model_id, None, tokens_in, max_tokens_out, 0.0,
                         False, "; ".join(reasons) or "no model registered")

    def _refusal(self, m, pol, agent_id, month, tin, tout) -> str | None:
        if not m["enabled"]:
            return "disabled (external models need the creator's enablement)"
        if "commercial" in pol["usage_mode"] and not m["commercial_ok"]:
            return f"licence {m['licence']} does not allow commercial use"
        if m["kind"] != "paid":
            return None
        if not pol["paid_enabled"]:
            return "paid usage disabled until the creator approves a budget"
        cost = self._cost(m, tin, tout)
        if cost is None:
            return "no creator-entered price"
        if self._spent(month) + cost > pol["monthly_budget_eur"]:
            return "monthly budget would be exceeded"
        if pol["agent_cap_eur"] is not None and \
                self._spent(month, agent_id) + cost > pol["agent_cap_eur"]:
            return "per-agent cap would be exceeded"
        return None

    def _log(self, now, month, agent_id, model_id, kind, tin, tout, cost, allowed, reason):
        decision = "allowed" if allowed else "denied"
        self.d.audit(actor=agent_id, action=f"MODEL_REQUEST_{decision.upper()}",
                     subject_id=model_id, payload={"tokens_in": tin, "max_tokens_out": tout,
                                                   "reserved_cost_eur": cost, "reason": reason})
        self._conn.execute(
            "INSERT INTO usage(ts, month, agent_id, model_id, kind, tokens_in, tokens_out,"
            " cost_eur, decision, reason) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (now, month, agent_id, model_id, kind, tin, tout, cost, decision, reason))
        return Decision(allowed, model_id if allowed else None, kind if allowed else None,
                        cost, reason)

    # ----------------------------------------------------------- reporting
    @_locked
    def usage_report(self, month: str | None = None) -> dict:
        now = self.clock()
        month = month or _month(now)
        by = lambda col: {r[0]: {"requests": r[1], "tokens_in": r[2], "tokens_out": r[3],
                                 "cost_eur": round(r[4], 6)}
                          for r in self._conn.execute(
                              f"SELECT {col}, COUNT(*), SUM(tokens_in), SUM(tokens_out),"
                              f" SUM(cost_eur) FROM usage WHERE month=? AND decision='allowed'"
                              f" GROUP BY {col}", (month,))}
        denied = self._conn.execute("SELECT COUNT(*) FROM usage WHERE month=? AND decision='denied'",
                                    (month,)).fetchone()[0]
        spent = self._spent(month)
        pol = self.policy()
        tm = time.gmtime(now)
        day, days = tm.tm_mday, 31 if tm.tm_mon in (1, 3, 5, 7, 8, 10, 12) else (
            30 if tm.tm_mon != 2 else (29 if tm.tm_year % 4 == 0 else 28))
        projected = round(spent / day * days, 4) if month == _month(now) else spent
        return {"month": month, "spent_eur": round(spent, 6),
                "projected_month_eur": projected, "projection_label": "estimate (linear)",
                "budget_eur": pol["monthly_budget_eur"], "paid_enabled": pol["paid_enabled"],
                "by_agent": by("agent_id"), "by_model": by("model_id"), "denied_requests": denied,
                "note": "costs are reserved at max output; no model was actually called"}

    @_locked
    def models(self) -> list[dict]:
        return [self._model(r[0]) for r in
                self._conn.execute("SELECT model_id FROM models ORDER BY kind, model_id")]
