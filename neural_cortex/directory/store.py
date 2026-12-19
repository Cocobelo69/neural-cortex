"""Agent Directory: identity and configuration service (Directive Part VIII).

Design rules enforced here, each covered by tests:

* Every agent gets an immutable internal ID at creation. Nothing can change it.
* Names are separate from IDs. Renaming never touches relationships,
  permissions or the audit history, which all reference the ID.
* Only the creator may create, rename, reconfigure, re-permission,
  (de)activate or archive agents. An agent may *suggest* a name, which is
  recorded, but never applied by the agent.
* Agents created from a template get a new ID, no history, no tools and the
  lowest permission ceiling, as a DRAFT, until the creator reviews them.
* Duplicate and near-duplicate names are allowed but produce a warning.
* Every change and every refused attempt is written to the audit ledger.
* The coordinator is an ordinary agent holding an organisational role. The
  role grants no extra permission and can be moved to another agent.

Lifecycle follows Document 1: draft -> testing -> active, plus suspended and
archived. In this prototype the creator changes status directly; in the
roadmap, activation and permission/model changes go through the approval
gateway (milestone 5.2), which does not exist yet.
"""

from __future__ import annotations

import difflib
import json
import re
import sqlite3
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .divisions import DIVISION_KEYS
from .ledger import AuditLedger
from .permissions import GRANTABLE_LEVELS, OperationClass, PermissionDecision, evaluate

CREATOR = "creator"

STATUSES = ("DRAFT", "TESTING", "ACTIVE", "SUSPENDED", "ARCHIVED")
_TRANSITIONS = {
    "DRAFT": {"TESTING", "ARCHIVED"},
    "TESTING": {"DRAFT", "ACTIVE", "ARCHIVED"},
    "ACTIVE": {"SUSPENDED", "ARCHIVED"},
    "SUSPENDED": {"TESTING", "ACTIVE", "ARCHIVED"},
    "ARCHIVED": set(),
}
ORGANISATIONAL_ROLES = ("COORDINATOR", "AUDIT", "CURATOR")
COMMUNICATION_STYLES = ("formal", "analytical", "scientific", "exploratory", "conversational")
RELATIONSHIP_KINDS = ("COLLABORATES", "CONSULTS", "REVIEWS", "AUDITS", "HANDS_OFF_TO")

# Fields the creator may edit through ``configure``.
CONFIGURABLE = ("specialisation", "division", "responsibilities", "description",
                "capabilities", "permitted_tools", "model", "communication_style",
                "proposal_scope", "wave")

SCHEMA = """
CREATE TABLE IF NOT EXISTS agents (
    id                  TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    specialisation      TEXT NOT NULL,
    division            TEXT NOT NULL,
    responsibilities    TEXT NOT NULL,
    description         TEXT NOT NULL,
    capabilities        TEXT NOT NULL,
    permitted_tools     TEXT NOT NULL,
    proposal_scope      TEXT NOT NULL,
    permission_level    TEXT NOT NULL,
    communication_style TEXT NOT NULL,
    wave                INTEGER,
    model               TEXT NOT NULL,
    version             INTEGER NOT NULL,
    status              TEXT NOT NULL,
    organisational_role TEXT,
    template_source     TEXT,
    source              TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS agents_id_immutable BEFORE UPDATE OF id ON agents
BEGIN SELECT RAISE(ABORT, 'agent id is immutable'); END;
CREATE TRIGGER IF NOT EXISTS agents_no_delete BEFORE DELETE ON agents
BEGIN SELECT RAISE(ABORT, 'agents are archived, never deleted'); END;
CREATE TABLE IF NOT EXISTS relationships (
    source_id TEXT NOT NULL REFERENCES agents(id),
    target_id TEXT NOT NULL REFERENCES agents(id),
    kind      TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (source_id, target_id, kind)
);
CREATE TABLE IF NOT EXISTS name_suggestions (
    seq        INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id   TEXT NOT NULL REFERENCES agents(id),
    suggested_by TEXT NOT NULL,
    name       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class DirectoryError(Exception):
    """Invalid request (bad value, unknown agent, illegal transition)."""


class AuthorizationError(DirectoryError):
    """The actor is not allowed to perform this change."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    specialisation: str
    division: str
    responsibilities: tuple[str, ...]
    description: str
    capabilities: tuple[str, ...]
    permitted_tools: tuple[str, ...]
    proposal_scope: tuple[str, ...]
    permission_level: OperationClass
    communication_style: str
    wave: int | None
    model: str
    version: int
    status: str
    organisational_role: str | None
    template_source: str | None
    source: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict:
        d = asdict(self)
        d["permission_level"] = self.permission_level.value
        for k in ("responsibilities", "capabilities", "permitted_tools", "proposal_scope"):
            d[k] = list(d[k])
        return d


@dataclass
class Result:
    agent: Agent
    warnings: list[str] = field(default_factory=list)


def _clean_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise DirectoryError("name must be a non-empty string")
    name = " ".join(name.split())
    if len(name) > 80:
        raise DirectoryError("name must be at most 80 characters")
    return name


def _name_key(name: str) -> str:
    return re.sub(r"[^0-9a-z]", "", name.casefold())


def _str_list(value, field_name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str) or not all(isinstance(v, str) for v in value):
        raise DirectoryError(f"{field_name} must be a list of strings")
    return tuple(v.strip() for v in value if v.strip())


def _locked(fn):
    """Serialise access: one SQLite connection is shared by the server's threads."""
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)
    wrapper.__name__, wrapper.__doc__ = fn.__name__, fn.__doc__
    return wrapper


class AgentDirectory:
    def __init__(self, path: str | Path = ":memory:"):
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self.ledger = AuditLedger(self._conn)

    def close(self) -> None:
        self._conn.close()

    @_locked
    def verify_ledger(self):
        return self.ledger.verify()

    @_locked
    def ledger_entries(self):
        return self.ledger.entries()

    @_locked
    def audit(self, *, actor: str, action: str, subject_id: str | None, payload: dict):
        """Append an operational record (runtime messages, task events) to the ledger.

        Raises if the write fails; callers must not proceed without the record
        (Document 1: "Audit ledger unwritable -> no action without a record").
        """
        with self._tx():
            return self.ledger.append(actor=actor, action=action, subject_id=subject_id,
                                      payload=payload)

    # ------------------------------------------------------------------ util
    def _tx(self):
        conn = self._conn

        class _Tx:
            def __enter__(self_inner):
                conn.execute("BEGIN IMMEDIATE")

            def __exit__(self_inner, exc_type, exc, tb):
                conn.execute("ROLLBACK" if exc_type else "COMMIT")
                return False
        return _Tx()

    def _require_creator(self, actor: str, action: str, subject_id: str | None) -> None:
        if actor != CREATOR:
            with self._tx():
                self.ledger.append(actor=actor, action=f"DENIED:{action}", subject_id=subject_id,
                                   payload={"reason": "only the creator may perform this change"})
            raise AuthorizationError(f"{actor} may not perform {action}; only the creator can")

    def _row_to_agent(self, r) -> Agent:
        return Agent(
            id=r[0], name=r[1], specialisation=r[2], division=r[3],
            responsibilities=tuple(json.loads(r[4])), description=r[5],
            capabilities=tuple(json.loads(r[6])), permitted_tools=tuple(json.loads(r[7])),
            proposal_scope=tuple(json.loads(r[8])), permission_level=OperationClass(r[9]),
            communication_style=r[10], wave=r[11], model=r[12], version=r[13], status=r[14],
            organisational_role=r[15], template_source=r[16], source=r[17],
            created_at=r[18], updated_at=r[19])

    _COLS = ("id, name, specialisation, division, responsibilities, description, capabilities,"
             " permitted_tools, proposal_scope, permission_level, communication_style, wave,"
             " model, version, status, organisational_role, template_source, source,"
             " created_at, updated_at")

    @_locked
    def get(self, agent_id: str) -> Agent:
        r = self._conn.execute(f"SELECT {self._COLS} FROM agents WHERE id = ?", (agent_id,)).fetchone()
        if r is None:
            raise DirectoryError(f"unknown agent {agent_id}")
        return self._row_to_agent(r)

    @_locked
    def list(self, *, include_archived: bool = True) -> list[Agent]:
        q = f"SELECT {self._COLS} FROM agents"
        if not include_archived:
            q += " WHERE status != 'ARCHIVED'"
        q += " ORDER BY created_at, id"
        return [self._row_to_agent(r) for r in self._conn.execute(q)]

    def _duplicate_warnings(self, name: str, exclude_id: str | None = None) -> list[str]:
        """Warn on duplicate or near-duplicate display names (Document 1)."""
        key = _name_key(name)
        out = []
        for other_id, other in self._conn.execute(
                "SELECT id, name FROM agents WHERE status != 'ARCHIVED' AND id IS NOT ?",
                (exclude_id,)):
            okey = _name_key(other)
            if okey == key:
                out.append(f"name '{name}' duplicates '{other}' ({other_id})")
            elif key and okey and difflib.SequenceMatcher(None, key, okey).ratio() >= 0.88:
                out.append(f"name '{name}' is very similar to '{other}' ({other_id})")
        return out

    def _validate_division(self, division: str) -> None:
        if division not in DIVISION_KEYS:
            raise DirectoryError(f"unknown division {division!r}")

    def _write(self, a: Agent) -> None:
        self._conn.execute(
            "UPDATE agents SET name=?, specialisation=?, division=?, responsibilities=?,"
            " description=?, capabilities=?, permitted_tools=?, proposal_scope=?,"
            " permission_level=?, communication_style=?, wave=?, model=?,"
            " version=?, status=?, organisational_role=?, updated_at=? WHERE id=?",
            (a.name, a.specialisation, a.division, json.dumps(list(a.responsibilities)),
             a.description, json.dumps(list(a.capabilities)), json.dumps(list(a.permitted_tools)),
             json.dumps(list(a.proposal_scope)), a.permission_level.value,
             a.communication_style, a.wave, a.model, a.version, a.status,
             a.organisational_role, a.updated_at, a.id))

    @staticmethod
    def _bump(a: Agent, **changes) -> Agent:
        d = {**a.__dict__, **changes, "version": a.version + 1, "updated_at": _now()}
        return Agent(**d)

    @staticmethod
    def _check_version(a: Agent, expected_version: int | None) -> None:
        if expected_version is not None and expected_version != a.version:
            raise DirectoryError(
                f"agent {a.id} is at version {a.version}, not {expected_version}; reload and retry")

    # --------------------------------------------------------------- create
    @_locked
    def create(self, *, actor: str, name: str, specialisation: str, division: str,
               description: str = "", responsibilities=None, capabilities=None,
               permitted_tools=None, proposal_scope=None, permission_level: str = "READ",
               communication_style: str = "formal", wave: int | None = None,
               model: str = "unassigned", source: str = "creator",
               _template_source: str | None = None) -> Result:
        self._require_creator(actor, "CREATE_AGENT", None)
        name = _clean_name(name)
        self._validate_division(division)
        level = OperationClass(permission_level)
        if level not in GRANTABLE_LEVELS:
            raise DirectoryError(f"{level.value} cannot be granted")
        if communication_style not in COMMUNICATION_STYLES:
            raise DirectoryError(f"unknown communication style {communication_style!r}")
        if wave is not None and (not isinstance(wave, int) or not 1 <= wave <= 4):
            raise DirectoryError("wave must be 1-4 or empty")
        scope = _str_list(proposal_scope, "proposal_scope")
        now = _now()
        agent = Agent(
            id="agt_" + uuid.uuid4().hex, name=name, specialisation=specialisation.strip(),
            division=division, responsibilities=_str_list(responsibilities, "responsibilities"),
            description=description.strip(), capabilities=_str_list(capabilities, "capabilities"),
            permitted_tools=_str_list(permitted_tools, "permitted_tools"), proposal_scope=scope,
            permission_level=level, communication_style=communication_style, wave=wave,
            model=model, version=1, status="DRAFT", organisational_role=None,
            template_source=_template_source, source=source, created_at=now, updated_at=now)
        warnings = self._duplicate_warnings(name)
        if scope and level is not OperationClass.PROPOSE:
            warnings.append("proposal scope has no effect below a PROPOSE ceiling")
        with self._tx():
            self._conn.execute(
                f"INSERT INTO agents({self._COLS}) VALUES ({','.join('?' * 20)})",
                (agent.id, agent.name, agent.specialisation, agent.division,
                 json.dumps(list(agent.responsibilities)), agent.description,
                 json.dumps(list(agent.capabilities)), json.dumps(list(agent.permitted_tools)),
                 json.dumps(list(scope)), agent.permission_level.value, communication_style,
                 wave, agent.model, agent.version, agent.status, None, agent.template_source,
                 source, now, now))
            self.ledger.append(actor=actor, action="CREATE_AGENT", subject_id=agent.id,
                               payload={"agent": agent.to_dict(), "warnings": warnings})
        return Result(agent, warnings)

    @_locked
    def create_from_template(self, *, actor: str, template_id: str, name: str) -> Result:
        """New agent with a new ID, copying only the template's role definition.

        Not copied: history, name suggestions, relationships, permitted tools,
        proposal scope, permission ceiling (reset to READ), status (DRAFT),
        organisational role, wave.
        """
        self._require_creator(actor, "CREATE_FROM_TEMPLATE", template_id)
        t = self.get(template_id)
        res = self.create(actor=actor, name=name, specialisation=t.specialisation,
                          division=t.division, description=t.description,
                          responsibilities=list(t.responsibilities),
                          capabilities=list(t.capabilities), permitted_tools=[],
                          permission_level="READ", communication_style=t.communication_style,
                          model=t.model, source=f"template:{t.id}", _template_source=t.id)
        res.warnings.append("permissions and tools were not copied; review them before activation")
        return res

    # --------------------------------------------------------------- change
    @_locked
    def rename(self, *, actor: str, agent_id: str, new_name: str,
               expected_version: int | None = None) -> Result:
        self._require_creator(actor, "RENAME", agent_id)
        new_name = _clean_name(new_name)
        with self._tx():
            a = self.get(agent_id)
            self._check_version(a, expected_version)
            if a.status == "ARCHIVED":
                raise DirectoryError("archived agents cannot be changed")
            warnings = self._duplicate_warnings(new_name, exclude_id=agent_id)
            b = self._bump(a, name=new_name)
            self._write(b)
            self.ledger.append(actor=actor, action="RENAME", subject_id=agent_id,
                               payload={"from": a.name, "to": new_name, "version": b.version})
        return Result(b, warnings)

    @_locked
    def configure(self, *, actor: str, agent_id: str, changes: dict,
                  expected_version: int | None = None) -> Result:
        self._require_creator(actor, "CONFIGURE", agent_id)
        unknown = set(changes) - set(CONFIGURABLE)
        if unknown:
            raise DirectoryError(f"not configurable here: {sorted(unknown)}")
        clean: dict = {}
        for k, v in changes.items():
            if k in ("responsibilities", "capabilities", "permitted_tools", "proposal_scope"):
                clean[k] = _str_list(v, k)
            elif k == "division":
                self._validate_division(v)
                clean[k] = v
            elif k == "wave":
                if v is not None and (not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 4):
                    raise DirectoryError("wave must be 1-4 or empty")
                clean[k] = v
            elif k == "communication_style":
                if v not in COMMUNICATION_STYLES:
                    raise DirectoryError(f"unknown communication style {v!r}")
                clean[k] = v
            else:
                if not isinstance(v, str):
                    raise DirectoryError(f"{k} must be a string")
                clean[k] = v.strip()
        with self._tx():
            a = self.get(agent_id)
            self._check_version(a, expected_version)
            if a.status == "ARCHIVED":
                raise DirectoryError("archived agents cannot be changed")
            before = {k: getattr(a, k) for k in clean}
            b = self._bump(a, **clean)
            self._write(b)
            self.ledger.append(actor=actor, action="CONFIGURE", subject_id=agent_id, payload={
                "before": {k: list(v) if isinstance(v, tuple) else v for k, v in before.items()},
                "after": {k: list(v) if isinstance(v, tuple) else v for k, v in clean.items()},
                "version": b.version})
        return Result(b)

    @_locked
    def set_permission_level(self, *, actor: str, agent_id: str, level: str,
                             expected_version: int | None = None) -> Result:
        self._require_creator(actor, "SET_PERMISSION", agent_id)
        new = OperationClass(level)
        if new not in GRANTABLE_LEVELS:
            raise DirectoryError(f"{new.value} cannot be granted")
        with self._tx():
            a = self.get(agent_id)
            self._check_version(a, expected_version)
            if a.status == "ARCHIVED":
                raise DirectoryError("archived agents cannot be changed")
            b = self._bump(a, permission_level=new)
            self._write(b)
            self.ledger.append(actor=actor, action="SET_PERMISSION", subject_id=agent_id,
                               payload={"from": a.permission_level.value, "to": new.value,
                                        "version": b.version})
        return Result(b)

    @_locked
    def set_status(self, *, actor: str, agent_id: str, status: str,
                   expected_version: int | None = None) -> Result:
        self._require_creator(actor, "SET_STATUS", agent_id)
        if status not in STATUSES:
            raise DirectoryError(f"unknown status {status!r}")
        with self._tx():
            a = self.get(agent_id)
            self._check_version(a, expected_version)
            if status not in _TRANSITIONS[a.status]:
                raise DirectoryError(f"cannot move from {a.status} to {status}")
            role = a.organisational_role
            warnings = []
            if status == "ARCHIVED" and role:
                warnings.append(f"{role} role released; assign it to another agent")
                role = None
            b = self._bump(a, status=status, organisational_role=role)
            self._write(b)
            self.ledger.append(actor=actor, action="SET_STATUS", subject_id=agent_id,
                               payload={"from": a.status, "to": status, "version": b.version})
        return Result(b, warnings)

    @_locked
    def assign_role(self, *, actor: str, agent_id: str, role: str) -> Result:
        """Give an organisational role to an agent, taking it from any current holder.

        This is how the coordinator is replaced: the old holder keeps its ID,
        name, history and permissions; only the role moves.
        """
        self._require_creator(actor, "ASSIGN_ROLE", agent_id)
        if role not in ORGANISATIONAL_ROLES:
            raise DirectoryError(f"unknown role {role!r}")
        with self._tx():
            a = self.get(agent_id)
            if a.status == "ARCHIVED":
                raise DirectoryError("archived agents cannot hold a role")
            prev = self._conn.execute("SELECT id FROM agents WHERE organisational_role = ?",
                                      (role,)).fetchone()
            if prev and prev[0] != agent_id:
                old = self.get(prev[0])
                self._write(self._bump(old, organisational_role=None))
            b = self._bump(a, organisational_role=role)
            self._write(b)
            self.ledger.append(actor=actor, action="ASSIGN_ROLE", subject_id=agent_id,
                               payload={"role": role, "previous_holder": prev[0] if prev else None})
        return Result(b)

    @_locked
    def role_holder(self, role: str) -> Agent | None:
        r = self._conn.execute(f"SELECT {self._COLS} FROM agents WHERE organisational_role = ?",
                               (role,)).fetchone()
        return self._row_to_agent(r) if r else None

    # ---------------------------------------------------------- suggestions
    @_locked
    def suggest_name(self, *, actor: str, agent_id: str, name: str) -> None:
        """Any agent (or the creator) may suggest a name. It is never applied automatically."""
        name = _clean_name(name)
        self.get(agent_id)
        with self._tx():
            self._conn.execute(
                "INSERT INTO name_suggestions(agent_id, suggested_by, name, created_at)"
                " VALUES (?,?,?,?)", (agent_id, actor, name, _now()))
            self.ledger.append(actor=actor, action="SUGGEST_NAME", subject_id=agent_id,
                               payload={"name": name})

    @_locked
    def name_suggestions(self, agent_id: str) -> list[dict]:
        return [{"suggested_by": r[0], "name": r[1], "created_at": r[2]}
                for r in self._conn.execute(
                    "SELECT suggested_by, name, created_at FROM name_suggestions"
                    " WHERE agent_id = ? ORDER BY seq", (agent_id,))]

    # -------------------------------------------------------- relationships
    @_locked
    def relate(self, *, actor: str, source_id: str, target_id: str, kind: str) -> None:
        self._require_creator(actor, "RELATE", source_id)
        if kind not in RELATIONSHIP_KINDS:
            raise DirectoryError(f"unknown relationship kind {kind!r}")
        if source_id == target_id:
            raise DirectoryError("an agent cannot relate to itself")
        self.get(source_id)
        self.get(target_id)
        with self._tx():
            self._conn.execute(
                "INSERT OR IGNORE INTO relationships(source_id, target_id, kind, created_at)"
                " VALUES (?,?,?,?)", (source_id, target_id, kind, _now()))
            self.ledger.append(actor=actor, action="RELATE", subject_id=source_id,
                               payload={"target": target_id, "kind": kind})

    @_locked
    def relationships(self) -> list[dict]:
        return [{"source": r[0], "target": r[1], "kind": r[2]} for r in self._conn.execute(
            "SELECT source_id, target_id, kind FROM relationships ORDER BY created_at")]

    # ------------------------------------------------------------- queries
    @_locked
    def check_permission(self, agent_id: str, operation: str,
                         action_type: str | None = None) -> PermissionDecision:
        a = self.get(agent_id)
        return evaluate(agent_status=a.status, permission_level=a.permission_level,
                        operation=OperationClass(operation), action_type=action_type,
                        proposal_scope=a.proposal_scope)

    @_locked
    def history(self, agent_id: str) -> list[dict]:
        return [{"seq": e.seq, "ts": e.ts, "actor": e.actor, "action": e.action,
                 "payload": e.payload} for e in self.ledger.entries(agent_id)]

    @_locked
    def summary(self, *, target: int = 250) -> dict:
        agents = self.list()
        by_status: dict[str, int] = {s: 0 for s in STATUSES}
        for a in agents:
            by_status[a.status] += 1
        configured = len(agents) - by_status["ARCHIVED"]
        return {
            "target": target,
            "configured": configured,
            "by_status": by_status,
            "by_wave": {str(w): sum(1 for a in agents if a.wave == w and a.status != "ARCHIVED")
                        for w in (1, 2, 3, 4)},
            "coordinator": (self.role_holder("COORDINATOR").id
                            if self.role_holder("COORDINATOR") else None),
            "audit": self.role_holder("AUDIT").id if self.role_holder("AUDIT") else None,
            "curator": self.role_holder("CURATOR").id if self.role_holder("CURATOR") else None,
            "capacity": target,
            # Filled in by the server when a runtime is attached (see runtime.Runtime.summary).
            "runtime": {"connected": False, "concurrent_agents": None,
                        "note": "no runtime attached: no live activity data"},
            "ledger": {"entries": len(self.ledger.entries()), "head": self.ledger.head()},
        }
