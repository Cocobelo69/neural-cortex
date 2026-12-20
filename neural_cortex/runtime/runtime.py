"""Stub agent runtime: real tasks, real messages, real state (Document 6, Phase 5).

This is the first source of *genuine operational data* for NEURAL CORTEX.
Agents here are stubs, as Document 6 prescribes before gate G1: no language
model, no network, no tools. They still do real work (a deterministic
computation), exchange real messages through the bus, report real progress,
and fail for real when a task makes them fail. Everything the visualisation
shows as activity comes from these tables, never from invented events.

Stores: this module keeps its own SQLite file, the *operational store*,
separate from the Agent Directory's control-plane store (Document 1 Δ1.14).
Every message and every task transition is written to the audit ledger
*before* it takes effect; if the ledger write fails, nothing happens.

Rules implemented from Document 1 "Delivery rules" and "Failure modes":
* typed message envelope with trace id, priority and claim labels;
* results and findings must carry labelled claims; a "fact" needs a source or
  evidence (Fourth Law as a schema rule);
* only ACTIVE agents may send or receive;
* the coordinator only routes; if it is not ACTIVE, nothing is routed (fail closed);
* at most ``max_concurrency`` tasks run at once (Document 6: about 5 on Stage 1);
* a task past its deadline: idempotent -> retried up to a limit, then failed;
  with side effects -> "outcome_unknown", never retried automatically;
* an agent suspended mid-task gives the task back (or outcome_unknown).
"""

from __future__ import annotations

import hashlib
import json
import os
import resource
import sys
import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from ..directory.store import AgentDirectory, DirectoryError

RUNTIME_KIND = "stub"
MESSAGE_TYPES = ("task", "result", "finding", "objection", "proposal", "approval_request",
                 "status", "error")
PRIORITIES = ("emergency", "high", "normal", "low")
CLAIM_KINDS = ("fact", "hypothesis", "assumption", "estimate", "recommendation")
TASK_STATES = ("queued", "running", "done", "failed", "outcome_unknown")
CREATOR = "creator"

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    seq        INTEGER PRIMARY KEY AUTOINCREMENT,
    msg_id     TEXT UNIQUE NOT NULL,
    trace_id   TEXT NOT NULL,
    sender     TEXT NOT NULL,
    recipient  TEXT NOT NULL,
    type       TEXT NOT NULL,
    priority   TEXT NOT NULL,
    task_ref   TEXT,
    body       TEXT NOT NULL,
    claims     TEXT NOT NULL,
    ledger_seq INTEGER NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    task_id     TEXT PRIMARY KEY,
    trace_id    TEXT NOT NULL,
    title       TEXT NOT NULL,
    capability  TEXT NOT NULL,
    pipeline    TEXT NOT NULL,
    step        INTEGER NOT NULL,
    assigned_to TEXT,
    state       TEXT NOT NULL,
    progress    REAL NOT NULL,
    work_units  INTEGER NOT NULL,
    side_effects INTEGER NOT NULL,
    attempts    INTEGER NOT NULL,
    deadline_s  REAL NOT NULL,
    started_at  REAL,
    finished_at REAL,
    result      TEXT,
    error       TEXT,
    created_at  REAL NOT NULL,
    updated_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_runtime (
    agent_id     TEXT PRIMARY KEY,
    state        TEXT NOT NULL,
    last_heartbeat REAL,
    cpu_seconds  REAL NOT NULL DEFAULT 0,
    tasks_done   INTEGER NOT NULL DEFAULT 0,
    tasks_failed INTEGER NOT NULL DEFAULT 0,
    last_error   TEXT,
    updated_at   REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    seq     INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      REAL NOT NULL,
    level   TEXT NOT NULL,
    source  TEXT NOT NULL,
    message TEXT NOT NULL
);
"""


class RuntimeError_(Exception):
    """Rejected runtime operation (invalid message, inactive agent, ...)."""


def max_rss_mb(ru_maxrss: int, platform: str | None = None) -> float:
    """ru_maxrss is in bytes on macOS and in KiB on Linux (getrusage(2))."""
    platform = platform or sys.platform
    return round(ru_maxrss / (1024 * 1024 if platform == "darwin" else 1024), 1)


@dataclass
class Settings:
    max_concurrency: int = 5          # Document 6: about 5 agents at once on Stage 1
    max_retries: int = 2              # idempotent tasks only
    heartbeat_timeout_s: float = 5.0  # no heartbeat for this long -> unavailable
    tick_stale_s: float = 5.0         # runtime loop considered stalled after this


def _locked(fn):
    def wrapper(self, *a, **kw):
        with self._lock:
            return fn(self, *a, **kw)
    wrapper.__name__, wrapper.__doc__ = fn.__name__, fn.__doc__
    return wrapper


class Runtime:
    def __init__(self, directory: AgentDirectory, path: str | Path = ":memory:",
                 settings: Settings | None = None, clock=time.time, latch=None):
        self.d = directory
        self.latch = latch          # emergency-stop latch (development substitute) or None
        self.model_agent = None     # experimental local-model agent, set by attach_model_agent
        self._pending = {}          # task_id -> Future of a model call
        self._pool = None
        self._stop_announced = False
        self.s = settings or Settings()
        self.clock = clock
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self._conn.executescript(SCHEMA)
        self.last_tick: float | None = None

    def close(self):
        self._conn.close()

    # --------------------------------------------------------------- helpers
    def _event(self, level: str, source: str, message: str) -> None:
        self._conn.execute("INSERT INTO events(ts, level, source, message) VALUES (?,?,?,?)",
                           (self.clock(), level, source, message))

    def _coordinator(self):
        c = self.d.role_holder("COORDINATOR")
        return c if c and c.status == "ACTIVE" else None

    def _rt(self, agent_id: str) -> dict:
        r = self._conn.execute(
            "SELECT state, last_heartbeat, cpu_seconds, tasks_done, tasks_failed, last_error"
            " FROM agent_runtime WHERE agent_id=?", (agent_id,)).fetchone()
        if not r:
            return {"state": "idle", "last_heartbeat": None, "cpu_seconds": 0.0,
                    "tasks_done": 0, "tasks_failed": 0, "last_error": None}
        return dict(zip(("state", "last_heartbeat", "cpu_seconds", "tasks_done",
                         "tasks_failed", "last_error"), r))

    def _set_rt(self, agent_id: str, **changes) -> None:
        cur = self._rt(agent_id)
        cur.update(changes)
        self._conn.execute(
            "INSERT INTO agent_runtime(agent_id, state, last_heartbeat, cpu_seconds, tasks_done,"
            " tasks_failed, last_error, updated_at) VALUES (?,?,?,?,?,?,?,?)"
            " ON CONFLICT(agent_id) DO UPDATE SET state=excluded.state,"
            " last_heartbeat=excluded.last_heartbeat, cpu_seconds=excluded.cpu_seconds,"
            " tasks_done=excluded.tasks_done, tasks_failed=excluded.tasks_failed,"
            " last_error=excluded.last_error, updated_at=excluded.updated_at",
            (agent_id, cur["state"], cur["last_heartbeat"], cur["cpu_seconds"],
             cur["tasks_done"], cur["tasks_failed"], cur["last_error"], self.clock()))

    def _task(self, task_id: str) -> dict:
        cols = ("task_id, trace_id, title, capability, pipeline, step, assigned_to, state,"
                " progress, work_units, side_effects, attempts, deadline_s, started_at,"
                " finished_at, result, error, created_at, updated_at")
        r = self._conn.execute(f"SELECT {cols} FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        if not r:
            raise RuntimeError_(f"unknown task {task_id}")
        t = dict(zip([c.strip() for c in cols.split(",")], r))
        t["pipeline"] = json.loads(t["pipeline"])
        t["side_effects"] = bool(t["side_effects"])
        return t

    def _update_task(self, task_id: str, **changes) -> None:
        changes["updated_at"] = self.clock()
        sets = ", ".join(f"{k}=?" for k in changes)
        self._conn.execute(f"UPDATE tasks SET {sets} WHERE task_id=?",
                           (*changes.values(), task_id))

    # ---------------------------------------------------------------- bus
    @_locked
    def send(self, *, sender: str, recipient: str, type: str, body: dict,
             trace_id: str | None = None, task_ref: str | None = None,
             priority: str = "normal", claims: list | None = None) -> dict:
        """Validate, audit, then store one message. Returns the stored message."""
        claims = claims or []
        if self._stopped():
            raise RuntimeError_("emergency stop engaged: no messages are sent")
        if type not in MESSAGE_TYPES:
            raise RuntimeError_(f"unknown message type {type!r}")
        if priority not in PRIORITIES:
            raise RuntimeError_(f"unknown priority {priority!r}")
        for who, aid in (("sender", sender), ("recipient", recipient)):
            if aid == CREATOR:
                continue
            try:
                a = self.d.get(aid)
            except DirectoryError:
                raise RuntimeError_(f"unknown {who} {aid}") from None
            if a.status != "ACTIVE":
                self.d.audit(actor=sender, action="DENIED:MESSAGE", subject_id=aid,
                             payload={"reason": f"{who} status {a.status}", "type": type})
                raise RuntimeError_(f"{who} {aid} is {a.status}, not ACTIVE")
        if type in ("result", "finding"):
            if not claims:
                raise RuntimeError_(f"a {type} must carry labelled claims")
        for c in claims:
            if c.get("kind") not in CLAIM_KINDS:
                raise RuntimeError_(f"claim kind must be one of {CLAIM_KINDS}")
            if c["kind"] == "fact" and not (c.get("sources") or c.get("evidence")):
                raise RuntimeError_("a claim labelled fact needs sources or evidence")
        msg_id = "msg_" + uuid.uuid4().hex
        trace_id = trace_id or "trc_" + uuid.uuid4().hex
        body_json = json.dumps(body, sort_keys=True)
        # Ledger first: no record, no message.
        entry = self.d.audit(actor=sender, action=f"MESSAGE:{type}", subject_id=recipient, payload={
            "msg_id": msg_id, "trace_id": trace_id, "task_ref": task_ref, "priority": priority,
            "body_sha256": hashlib.sha256(body_json.encode()).hexdigest(),
            "claims": claims, "runtime": RUNTIME_KIND})
        now = self.clock()
        self._conn.execute(
            "INSERT INTO messages(msg_id, trace_id, sender, recipient, type, priority, task_ref,"
            " body, claims, ledger_seq, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (msg_id, trace_id, sender, recipient, type, priority, task_ref, body_json,
             json.dumps(claims), entry.seq, now))
        return {"msg_id": msg_id, "trace_id": trace_id, "sender": sender, "recipient": recipient,
                "type": type, "priority": priority, "task_ref": task_ref, "body": body,
                "claims": claims, "ledger_seq": entry.seq, "created_at": now}

    # -------------------------------------------------------------- tasks
    @_locked
    def submit_task(self, *, actor: str, title: str, pipeline: list[str],
                    work_units: int = 4, side_effects: bool = False,
                    deadline_s: float = 30.0) -> dict:
        """Creator submits a task; each pipeline entry is a capability for one step.

        A capability is a division key (e.g. "SOFTWARE") or an exact specialisation
        (e.g. "Code reviewer"). Steps run in order under one trace id.
        """
        if actor != CREATOR:
            self.d.audit(actor=actor, action="DENIED:SUBMIT_TASK", subject_id=None,
                         payload={"reason": "only the creator submits tasks"})
            raise RuntimeError_("only the creator submits tasks")
        if not isinstance(title, str) or not title.strip():
            raise RuntimeError_("title must be a non-empty string")
        if not pipeline or not all(isinstance(p, str) and p.strip() for p in pipeline):
            raise RuntimeError_("pipeline must be a non-empty list of capabilities")
        if not isinstance(work_units, int) or not 1 <= work_units <= 50:
            raise RuntimeError_("work_units must be 1-50")
        trace_id = "trc_" + uuid.uuid4().hex
        return self._new_step(actor, trace_id, title.strip(), pipeline, 0, work_units,
                              side_effects, deadline_s)

    def _new_step(self, actor, trace_id, title, pipeline, step, work_units, side_effects,
                  deadline_s) -> dict:
        task_id = "tsk_" + uuid.uuid4().hex
        self.d.audit(actor=actor, action="TASK_CREATED", subject_id=None, payload={
            "task_id": task_id, "trace_id": trace_id, "title": title, "step": step,
            "capability": pipeline[step], "side_effects": side_effects, "runtime": RUNTIME_KIND})
        now = self.clock()
        self._conn.execute(
            "INSERT INTO tasks(task_id, trace_id, title, capability, pipeline, step, assigned_to,"
            " state, progress, work_units, side_effects, attempts, deadline_s, created_at,"
            " updated_at) VALUES (?,?,?,?,?,?,NULL,'queued',0,?,?,0,?,?,?)",
            (task_id, trace_id, title, pipeline[step], json.dumps(pipeline), step, work_units,
             int(side_effects), deadline_s, now, now))
        return self._task(task_id)

    def _transition(self, t: dict, state: str, reason: str, **extra) -> None:
        self.d.audit(actor="runtime", action=f"TASK_{state.upper()}", subject_id=t["assigned_to"],
                     payload={"task_id": t["task_id"], "trace_id": t["trace_id"],
                              "reason": reason, "runtime": RUNTIME_KIND})
        self._update_task(t["task_id"], state=state, **extra)

    # ------------------------------------------------------------ scheduling
    def _candidates(self, capability: str):
        out = []
        for a in self.d.list(include_archived=False):
            if a.status != "ACTIVE" or a.organisational_role:
                continue
            if a.specialisation == capability or a.division == capability:
                rt = self._rt(a.id)
                if rt["state"] in ("idle", "error"):
                    out.append((rt["tasks_done"], a.created_at, a))
        out.sort(key=lambda x: (x[0], x[1]))  # least-loaded first: rotation by evidence
        return [a for *_, a in out]

    @_locked
    def tick(self) -> None:
        """One step of the runtime: heartbeats, supervision, routing, stub work."""
        now = self.clock()
        self.last_tick = now
        if self._stopped():
            self._halt()
            return
        self._stop_announced = False
        active = [a for a in self.d.list(include_archived=False) if a.status == "ACTIVE"]
        active_ids = {a.id for a in active}
        for a in active:
            rt = self._rt(a.id)
            state = rt["state"] if rt["state"] in ("busy", "error") else "idle"
            self._set_rt(a.id, state=state, last_heartbeat=now)

        running = [self._task(r[0]) for r in self._conn.execute(
            "SELECT task_id FROM tasks WHERE state='running' ORDER BY created_at")]
        # Supervision: suspended/deactivated agents and missed deadlines.
        for t in running:
            if t["assigned_to"] not in active_ids:
                self._give_back(t, "assigned agent is no longer ACTIVE")
            elif now - t["started_at"] > t["deadline_s"]:
                self._give_back(t, "deadline exceeded")

        coord = self._coordinator()
        queued = [self._task(r[0]) for r in self._conn.execute(
            "SELECT task_id FROM tasks WHERE state='queued' ORDER BY created_at")]
        if queued and coord is None:
            self._event("WARN", "runtime",
                        f"no ACTIVE coordinator: safe state, {len(queued)} task(s) not routed")
        n_running = self._conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE state='running'").fetchone()[0]
        if coord is not None:
            for t in queued:
                if n_running >= self.s.max_concurrency:
                    break
                cands = self._candidates(t["capability"])
                if not cands:
                    continue
                agent = cands[0]
                self.send(sender=coord.id, recipient=agent.id, type="task",
                          trace_id=t["trace_id"], task_ref=t["task_id"],
                          body={"title": t["title"], "step": t["step"],
                                "capability": t["capability"]})
                t["assigned_to"] = agent.id
                self._transition(t, "running", "routed by coordinator", assigned_to=agent.id,
                                 started_at=now, attempts=t["attempts"] + 1, progress=0.0)
                self._set_rt(agent.id, state="busy", last_error=None)
                n_running += 1

        for r in self._conn.execute(
                "SELECT task_id FROM tasks WHERE state='running' ORDER BY created_at").fetchall():
            self._work(self._task(r[0]), coord)

    def _stopped(self) -> bool:
        return self.latch is not None and self.latch.stopped()

    def _halt(self) -> None:
        """Emergency stop: hand back every running task, route nothing, send nothing."""
        for r in self._conn.execute("SELECT task_id FROM tasks WHERE state='running'").fetchall():
            self._give_back(self._task(r[0]), "emergency stop")
        if not self._stop_announced:
            self._event("ERROR", "runtime", "EMERGENCY STOP engaged: no routing, no work, "
                        "no messages until the creator resumes")
            self._stop_announced = True

    def _give_back(self, t: dict, reason: str) -> None:
        self._pending.pop(t["task_id"], None)   # a late model answer is discarded
        agent = t["assigned_to"]
        if t["side_effects"]:
            self._transition(t, "outcome_unknown", reason + "; task has side effects: never "
                             "retried automatically", finished_at=self.clock())
            self._event("ERROR", agent, f"task {t['task_id'][:12]} outcome unknown ({reason})")
        elif t["attempts"] > self.s.max_retries:
            self._transition(t, "failed", reason + "; retry limit reached",
                             finished_at=self.clock(), error=reason)
            self._event("ERROR", agent, f"task {t['task_id'][:12]} failed ({reason})")
        else:
            self._transition(t, "queued", reason + "; requeued (idempotent)",
                             assigned_to=None, progress=0.0)
            self._event("WARN", agent, f"task {t['task_id'][:12]} requeued ({reason})")
        rt = self._rt(agent)
        if rt["state"] == "busy":
            self._set_rt(agent, state="idle")

    # ------------------------------------------------ experimental model agent
    MODEL_SYSTEM_PROMPT = (
        "You are a NEURAL CORTEX research agent in an experimental, read-only test. "
        "You have no tools and no network. Answer the creator's question briefly. "
        "Say clearly when you are unsure; never invent sources or facts.")

    @_locked
    def attach_model_agent(self, *, actor: str, agent_id: str, gateway, backend,
                           model_id: str, exception_note: str) -> None:
        """Creator exception: one READ/ANALYSE agent answers through a local model.

        Recorded in the ledger before it takes effect. The agent gets no tools and
        no network; its answers are labelled as hypotheses, never as facts.
        """
        if actor != CREATOR:
            raise RuntimeError_("only the creator can attach a model to an agent")
        a = self.d.get(agent_id)
        if str(getattr(a.permission_level, "value", a.permission_level)) not in ("READ", "ANALYSE"):
            raise RuntimeError_("the experimental model agent must have a READ or ANALYSE ceiling")
        if a.organisational_role:
            raise RuntimeError_("a shared role (coordinator, audit, curator) cannot be the test agent")
        self.d.audit(actor=CREATOR, action="CREATOR_EXCEPTION_MODEL_AGENT", subject_id=agent_id,
                     payload={"model_id": model_id, "backend": backend.base_url,
                              "ceiling": str(getattr(a.permission_level, "value", a.permission_level)),
                              "note": exception_note, "experimental": True,
                              "production_ready": False})
        from concurrent.futures import ThreadPoolExecutor
        self._pool = self._pool or ThreadPoolExecutor(max_workers=1)
        self.model_agent = {"agent_id": agent_id, "gateway": gateway, "backend": backend,
                            "model_id": model_id}

    def _fail(self, t: dict, coord, reason: str) -> None:
        agent = t["assigned_to"]
        rt = self._rt(agent)
        self._transition(t, "failed", f"agent error: {reason}", finished_at=self.clock(),
                         error=reason)
        self._set_rt(agent, state="error", last_error=reason, tasks_failed=rt["tasks_failed"] + 1)
        self._event("ERROR", agent, reason)
        if coord is not None:
            self.send(sender=agent, recipient=coord.id, type="error", trace_id=t["trace_id"],
                      task_ref=t["task_id"], priority="high", body={"error": reason})

    def _work_model(self, t: dict, coord) -> None:
        m = self.model_agent
        agent = t["assigned_to"]
        fut = self._pending.get(t["task_id"])
        if fut is None:
            prompt = t["title"]
            d = m["gateway"].request(agent_id=agent, model_id=m["model_id"],
                                     tokens_in=len(prompt) // 3 + 80, max_tokens_out=1024)
            if not d.allowed:
                return self._fail(t, coord, f"model gateway refused: {d.reason}")
            self._update_task(t["task_id"], progress=0.1,
                              deadline_s=max(t["deadline_s"], m["backend"].timeout_s + 15))
            self._pending[t["task_id"]] = self._pool.submit(
                m["backend"].chat, [{"role": "system", "content": self.MODEL_SYSTEM_PROMPT},
                                    {"role": "user", "content": prompt}], 1024)
            return
        if not fut.done():
            return
        del self._pending[t["task_id"]]
        try:
            out = fut.result()
        except Exception as e:  # noqa: BLE001
            return self._fail(t, coord, str(e))
        answer = (out["text"] or "").strip()[:4000]
        if coord is not None:
            self.send(sender=agent, recipient=coord.id, type="result", trace_id=t["trace_id"],
                      task_ref=t["task_id"],
                      body={"answer": answer, "model": out["model"], "experimental": True,
                            "tokens_in": out["tokens_in"], "tokens_out": out["tokens_out"]},
                      claims=[{"kind": "hypothesis",
                               "text": "local model output, not verified; no sources",
                               "confidence": 0.3}])
        rt = self._rt(agent)
        self._update_task(t["task_id"], progress=1.0)
        self._transition(t, "done", "experimental model answer", finished_at=self.clock(),
                         result=answer[:200])
        self._set_rt(agent, state="idle", tasks_done=rt["tasks_done"] + 1)
        if t["step"] + 1 < len(t["pipeline"]):
            self._new_step("runtime", t["trace_id"], t["title"], t["pipeline"], t["step"] + 1,
                           t["work_units"], t["side_effects"], t["deadline_s"])

    def _work(self, t: dict, coord) -> None:
        """Stub agent performs one unit of real, deterministic work."""
        agent = t["assigned_to"]
        if self.model_agent and agent == self.model_agent["agent_id"]:
            return self._work_model(t, coord)
        c0 = time.process_time()
        try:
            if t["title"].startswith("[fail]"):
                raise ValueError("stub task requested failure ([fail] prefix)")
            digest = hashlib.sha256(f"{t['task_id']}:{t['progress']}".encode())
            for _ in range(20000):
                digest = hashlib.sha256(digest.digest())
            done_units = round(t["progress"] * t["work_units"]) + 1
            progress = min(1.0, done_units / t["work_units"])
        except Exception as e:  # noqa: BLE001 - a stub failure is a real runtime error
            cpu = time.process_time() - c0
            rt = self._rt(agent)
            self._transition(t, "failed", f"agent error: {e}", finished_at=self.clock(),
                             error=str(e))
            self._set_rt(agent, state="error", last_error=str(e),
                         cpu_seconds=rt["cpu_seconds"] + cpu, tasks_failed=rt["tasks_failed"] + 1)
            self._event("ERROR", agent, f"{e}")
            if coord is not None:
                self.send(sender=agent, recipient=coord.id, type="error", trace_id=t["trace_id"],
                          task_ref=t["task_id"], priority="high", body={"error": str(e)})
            return
        cpu = time.process_time() - c0
        rt = self._rt(agent)
        self._set_rt(agent, cpu_seconds=rt["cpu_seconds"] + cpu)
        self._update_task(t["task_id"], progress=progress)
        if progress < 1.0:
            return
        result = digest.hexdigest()[:16]
        if coord is not None:
            self.send(sender=agent, recipient=coord.id, type="result", trace_id=t["trace_id"],
                      task_ref=t["task_id"], body={"digest": result},
                      claims=[{"kind": "fact", "text": f"stub computation produced {result}",
                               "evidence": [t["task_id"]], "confidence": 1.0}])
        self._transition(t, "done", "stub work complete", finished_at=self.clock(),
                         result=result)
        self._set_rt(agent, state="idle", tasks_done=rt["tasks_done"] + 1)
        if t["step"] + 1 < len(t["pipeline"]):
            self._new_step("runtime", t["trace_id"], t["title"], t["pipeline"], t["step"] + 1,
                           t["work_units"], t["side_effects"], t["deadline_s"])

    # -------------------------------------------------------------- queries
    def agent_states(self) -> dict[str, str]:
        """idle, active (busy), suspended, unavailable or error, for every agent."""
        now = self.clock()
        out = {}
        halted = self._stopped()
        for a in self.d.list():
            if halted and a.status == "ACTIVE":
                out[a.id] = "stopped"
                continue
            if a.status == "SUSPENDED":
                out[a.id] = "suspended"
                continue
            if a.status != "ACTIVE":
                out[a.id] = "unavailable"
                continue
            rt = self._rt(a.id)
            hb = rt["last_heartbeat"]
            if hb is None or now - hb > self.s.heartbeat_timeout_s:
                out[a.id] = "unavailable"
            elif rt["state"] == "busy":
                out[a.id] = "active"
            else:
                out[a.id] = rt["state"]  # idle or error
        return out

    @_locked
    def message(self, msg_id: str) -> dict | None:
        """One stored message with its full body and claims."""
        r = self._conn.execute(
            "SELECT seq, msg_id, trace_id, sender, recipient, type, priority, task_ref, body, claims,"
            " ledger_seq, created_at FROM messages WHERE msg_id=?", (msg_id,)).fetchone()
        if r is None:
            return None
        keys = ("seq", "msg_id", "trace_id", "sender", "recipient", "type", "priority", "task_ref",
                "body", "claims", "ledger_seq", "created_at")
        m = dict(zip(keys, r))
        m["body"], m["claims"] = json.loads(m["body"]), json.loads(m["claims"])
        return m

    @_locked
    def activity(self, since_seq: int = 0, window_s: float = 60.0) -> dict:
        now = self.clock()
        msgs = [dict(zip(("seq", "msg_id", "trace_id", "sender", "recipient", "type", "priority",
                          "task_ref", "ledger_seq", "created_at"), r))
                for r in self._conn.execute(
                    "SELECT seq, msg_id, trace_id, sender, recipient, type, priority, task_ref,"
                    " ledger_seq, created_at FROM messages WHERE seq > ? AND created_at >= ?"
                    " ORDER BY seq LIMIT 500", (since_seq, now - window_s))]
        tasks = [self._task(r[0]) for r in self._conn.execute(
            "SELECT task_id FROM tasks WHERE state IN ('queued','running') OR updated_at >= ?"
            " ORDER BY created_at DESC LIMIT 50", (now - window_s,))]
        events = [dict(zip(("seq", "ts", "level", "source", "message"), r))
                  for r in self._conn.execute(
                      "SELECT seq, ts, level, source, message FROM events WHERE ts >= ?"
                      " ORDER BY seq DESC LIMIT 30", (now - 300,))]
        rts = {r[0]: {"cpu_seconds": r[1], "tasks_done": r[2], "tasks_failed": r[3],
                      "last_error": r[4]}
               for r in self._conn.execute(
                   "SELECT agent_id, cpu_seconds, tasks_done, tasks_failed, last_error"
                   " FROM agent_runtime")}
        last = self._conn.execute("SELECT MAX(seq) FROM messages").fetchone()[0] or 0
        return {"runtime": RUNTIME_KIND, "now": now, "cursor": last, "messages": msgs,
                "tasks": tasks, "events": events, "agent_states": self.agent_states(),
                "agent_runtime": rts}

    @_locked
    def summary(self, capacity: int = 250) -> dict:
        states = self.agent_states()
        configured = sum(1 for a in self.d.list() if a.status != "ARCHIVED")
        running = self._conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE state='running'").fetchone()[0]
        return {
            "connected": True, "kind": RUNTIME_KIND,
            "capacity": capacity,                       # directory capacity (target)
            "configured_agents": configured,            # defined in the directory
            "active_agents": sum(1 for s in states.values() if s in ("idle", "active", "error")),
            "concurrent_agents": running,               # executing a task right now
            "max_concurrency": self.s.max_concurrency,
            "note": "stub agents: real tasks and messages, no language model",
        }

    @_locked
    def health(self) -> dict:
        now = self.clock()
        checks = []
        v = self.d.verify_ledger()
        checks.append({"name": "audit ledger", "ok": v.ok,
                       "detail": f"{v.entries} entries" if v.ok else v.reason})
        coord = self._coordinator()
        checks.append({"name": "coordinator", "ok": coord is not None,
                       "detail": "ACTIVE" if coord else "none ACTIVE: routing stopped (safe state)"})
        fresh = self.last_tick is not None and now - self.last_tick <= self.s.tick_stale_s
        checks.append({"name": "runtime loop", "ok": fresh,
                       "detail": "running" if fresh else "stalled or not started"})
        queued = self._conn.execute("SELECT COUNT(*) FROM tasks WHERE state='queued'").fetchone()[0]
        unknown = self._conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE state='outcome_unknown'").fetchone()[0]
        checks.append({"name": "outcome unknown", "ok": unknown == 0,
                       "detail": f"{unknown} task(s) need your reconciliation"})
        if self.latch is not None:
            st = self.latch.status()
            checks.append({"name": "emergency stop", "ok": not st["stopped"],
                           "detail": ("ENGAGED: " + st["reason"]) if st["stopped"]
                           else "released (development latch, not the production device)"})
        in_error = sorted(a for a, st in self.agent_states().items() if st == "error")
        checks.append({"name": "agents in error", "ok": not in_error,
                       "detail": f"{len(in_error)} agent(s) in error state" if in_error else "none"})
        ru = resource.getrusage(resource.RUSAGE_SELF)
        load = os.getloadavg() if hasattr(os, "getloadavg") else (None, None, None)
        errors = self._conn.execute(
            "SELECT COUNT(*) FROM events WHERE level='ERROR' AND ts >= ?", (now - 300,)).fetchone()[0]
        warns = self._conn.execute(
            "SELECT COUNT(*) FROM events WHERE level='WARN' AND ts >= ?", (now - 300,)).fetchone()[0]
        status = "ok" if all(c["ok"] for c in checks) else "degraded"
        return {"status": status, "checks": checks, "queued_tasks": queued,
                "errors_5min": errors, "warnings_5min": warns,
                "process": {"cpu_user_s": round(ru.ru_utime, 2), "cpu_system_s": round(ru.ru_stime, 2),
                            "max_rss_mb": max_rss_mb(ru.ru_maxrss),
                            "load_1m": load[0]},
                "runtime": RUNTIME_KIND}


class RuntimeLoop(threading.Thread):
    """Calls ``tick`` at a fixed interval until stopped. Errors are recorded, not hidden."""

    def __init__(self, runtime: Runtime, interval_s: float = 0.5):
        super().__init__(daemon=True)
        self.rt, self.interval = runtime, interval_s
        self._stop_evt = threading.Event()

    def run(self):
        while not self._stop_evt.is_set():
            try:
                self.rt.tick()
            except Exception as e:  # noqa: BLE001
                with self.rt._lock:
                    self.rt._event("ERROR", "runtime", f"tick failed: {e}")
            self._stop_evt.wait(self.interval)

    def stop(self):
        self._stop_evt.set()
