"""Agent Directory: identity and configuration service (Directive Part VIII).

Design rules enforced here, each covered by tests:

* Every agent gets an immutable internal ID at creation. Nothing can change it.
* Names are separate from IDs. Renaming never touches relationships,
  permissions or the audit history, which all reference the ID.
* Only the creator may create, rename, reconfigure, re-permission,
  (de)activate or archive agents. An agent may *suggest* a name, which is
  recorded, but never applied by the agent.
* Agents created from a template get a new ID, no history, no tools and the
  lowest permission level until the creator reviews them.
* Duplicate names are allowed but produce a warning.
* Every change and every refused attempt is written to the audit ledger.
* The coordinator is an ordinary agent holding an organisational role. The
  role grants no extra permission and can be moved to another agent.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .divisions import DIVISION_KEYS
from .ledger import AuditLedger
from .permissions import GRANTABLE_LEVELS, OperationClass, PermissionDecision, evaluate

CREATOR = "creator"

STATUSES = ("INACTIVE", "ACTIVE", "SUSPENDED", "ARCHIVED")
_TRANSITIONS = {
    "INACTIVE": {"ACTIVE", "ARCHIVED"},
    "ACTIVE": {"INACTIVE", "SUSPENDED", "ARCHIVED"},
    "SUSPENDED": {"ACTIVE", "INACTIVE", "ARCHIVED"},
    "ARCHIVED": set(),
}
ORGANISATIONAL_ROLES = ("COORDINATOR", "AUDIT")
RELATIONSHIP_KINDS = ("COLLABORATES", "CONSULTS", "REVIEWS", "AUDITS", "HANDS_OFF_TO")

# Fields the creator may edit through ``configure``.
CONFIGURABLE = ("specialisation", "division", "responsibilities", "description",
                "capabilities", "permitted_tools", "model")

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
    permission_level    TEXT NOT NULL,
    model               TEXT NOT NULL,
    version             INTEGER NOT NULL,
    status              TEXT NOT NULL,
    organisational_role TEXT,
    template_source     TEXT,
    demo                INTEGER NOT NULL DEFAULT 0,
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
    permission_level: OperationClass
    model: str
    version: int
    status: str
    organisational_role: str | None
    template_source: str | None
    demo: bool
    created_at: str
    updated_at: str

    def to_dict(self) -> dict:
        d = asdict(self)
        d["permission_level"] = self.permission_level.value
        for k in ("responsibilities", "capabilities", "permitted_tools"):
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


def _str_list(value, field_name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str) or not all(isinstance(v, str) for v in value):
        raise DirectoryError(f"{field_name} must be a list of strings")
    return tuple(v.strip() for v in value if v.strip())


class AgentDirectory:
    def __init__(self, path: str | Path = ":memory:"):
        self._conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self.ledger = AuditLedger(self._conn)

    def close(self) -> None:
        self._conn.close()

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
            permission_level=OperationClass(r[8]), model=r[9], version=r[10], status=r[11],
            organisational_role=r[12], template_source=r[13], demo=bool(r[14]),
            created_at=r[15], updated_at=r[16])

    _COLS = ("id, name, specialisation, division, responsibilities, description, capabilities,"
             " permitted_tools, permission_level, model, version, status, organisational_role,"
             " template_source, demo, created_at, updated_at")

    def get(self, agent_id: str) -> Agent:
        r = self._conn.execute(f"SELECT {self._COLS} FROM agents WHERE id = ?", (agent_id,)).fetchone()
        if r is None:
            raise DirectoryError(f"unknown agent {agent_id}")
        return self._row_to_agent(r)

    def list(self, *, include_archived: bool = True) -> list[Agent]:
        q = f"SELECT {self._COLS} FROM agents"
        if not include_archived:
            q += " WHERE status != 'ARCHIVED'"
        q += " ORDER BY created_at, id"
        return [self._row_to_agent(r) for r in self._conn.execute(q)]

    def _duplicate_warnings(self, name: str, exclude_id: str | None = None) -> list[str]:
        rows = self._conn.execute(
            "SELECT id FROM agents WHERE lower(name) = lower(?) AND status != 'ARCHIVED'"
            " AND id IS NOT ?", (name, exclude_id)).fetchall()
        if rows:
            ids = ", ".join(r[0] for r in rows)
            return [f"name '{name}' is already used by {ids}"]
        return []

    def _validate_division(self, division: str) -> None:
        if division not in DIVISION_KEYS:
            raise DirectoryError(f"unknown division {division!r}")

    def _write(self, a: Agent) -> None:
        self._conn.execute(
            "UPDATE agents SET name=?, specialisation=?, division=?, responsibilities=?,"
            " description=?, capabilities=?, permitted_tools=?, permission_level=?, model=?,"
            " version=?, status=?, organisational_role=?, updated_at=? WHERE id=?",
            (a.name, a.specialisation, a.division, json.dumps(list(a.responsibilities)),
             a.description, json.dumps(list(a.capabilities)), json.dumps(list(a.permitted_tools)),
             a.permission_level.value, a.model, a.version, a.status, a.organisational_role,
             a.updated_at, a.id))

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
    def create(self, *, actor: str, name: str, specialisation: str, division: str,
               description: str = "", responsibilities=None, capabilities=None,
               permitted_tools=None, permission_level: str = "READ", model: str = "unassigned",
               demo: bool = False, _template_source: str | None = None) -> Result:
        self._require_creator(actor, "CREATE_AGENT", None)
        name = _clean_name(name)
        self._validate_division(division)
        level = OperationClass(permission_level)
        if level not in GRANTABLE_LEVELS:
            raise DirectoryError(f"{level.value} cannot be granted")
        now = _now()
        agent = Agent(
            id="agt_" + uuid.uuid4().hex, name=name, specialisation=specialisation.strip(),
            division=division, responsibilities=_str_list(responsibilities, "responsibilities"),
            description=description.strip(), capabilities=_str_list(capabilities, "capabilities"),
            permitted_tools=_str_list(permitted_tools, "permitted_tools"), permission_level=level,
            model=model, version=1, status="INACTIVE", organisational_role=None,
            template_source=_template_source, demo=demo, created_at=now, updated_at=now)
        warnings = self._duplicate_warnings(name)
        with self._tx():
            self._conn.execute(
                f"INSERT INTO agents({self._COLS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (agent.id, agent.name, agent.specialisation, agent.division,
                 json.dumps(list(agent.responsibilities)), agent.description,
                 json.dumps(list(agent.capabilities)), json.dumps(list(agent.permitted_tools)),
                 agent.permission_level.value, agent.model, agent.version, agent.status,
                 None, agent.template_source, int(demo), now, now))
            self.ledger.append(actor=actor, action="CREATE_AGENT", subject_id=agent.id,
                               payload={"agent": agent.to_dict(), "warnings": warnings})
        return Result(agent, warnings)

    def create_from_template(self, *, actor: str, template_id: str, name: str) -> Result:
        """New agent with a new ID, copying only the template's role definition.

        Not copied: history, name suggestions, relationships, permitted tools,
        permission level (reset to READ), status (INACTIVE), organisational role.
        """
        self._require_creator(actor, "CREATE_FROM_TEMPLATE", template_id)
        t = self.get(template_id)
        res = self.create(actor=actor, name=name, specialisation=t.specialisation,
                          division=t.division, description=t.description,
                          responsibilities=list(t.responsibilities),
                          capabilities=list(t.capabilities), permitted_tools=[],
                          permission_level="READ", model=t.model, demo=t.demo,
                          _template_source=t.id)
        res.warnings.append("permissions and tools were not copied; review them before activation")
        return res

    # --------------------------------------------------------------- change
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

    def configure(self, *, actor: str, agent_id: str, changes: dict,
                  expected_version: int | None = None) -> Result:
        self._require_creator(actor, "CONFIGURE", agent_id)
        unknown = set(changes) - set(CONFIGURABLE)
        if unknown:
            raise DirectoryError(f"not configurable here: {sorted(unknown)}")
        clean: dict = {}
        for k, v in changes.items():
            if k in ("responsibilities", "capabilities", "permitted_tools"):
                clean[k] = _str_list(v, k)
            elif k == "division":
                self._validate_division(v)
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

    def role_holder(self, role: str) -> Agent | None:
        r = self._conn.execute(f"SELECT {self._COLS} FROM agents WHERE organisational_role = ?",
                               (role,)).fetchone()
        return self._row_to_agent(r) if r else None

    # ---------------------------------------------------------- suggestions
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

    def name_suggestions(self, agent_id: str) -> list[dict]:
        return [{"suggested_by": r[0], "name": r[1], "created_at": r[2]}
                for r in self._conn.execute(
                    "SELECT suggested_by, name, created_at FROM name_suggestions"
                    " WHERE agent_id = ? ORDER BY seq", (agent_id,))]

    # -------------------------------------------------------- relationships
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

    def relationships(self) -> list[dict]:
        return [{"source": r[0], "target": r[1], "kind": r[2]} for r in self._conn.execute(
            "SELECT source_id, target_id, kind FROM relationships ORDER BY created_at")]

    # ------------------------------------------------------------- queries
    def check_permission(self, agent_id: str, operation: str) -> PermissionDecision:
        a = self.get(agent_id)
        return evaluate(agent_status=a.status, permission_level=a.permission_level,
                        operation=OperationClass(operation))

    def history(self, agent_id: str) -> list[dict]:
        return [{"seq": e.seq, "ts": e.ts, "actor": e.actor, "action": e.action,
                 "payload": e.payload} for e in self.ledger.entries(agent_id)]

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
            "demo_agents": sum(1 for a in agents if a.demo and a.status != "ARCHIVED"),
            "coordinator": (self.role_holder("COORDINATOR").id
                            if self.role_holder("COORDINATOR") else None),
            "audit": self.role_holder("AUDIT").id if self.role_holder("AUDIT") else None,
            # No runtime exists yet, so there is no live activity to report.
            "runtime": {"connected": False, "concurrent_agents": None,
                        "note": "runtime/orchestrator not built yet: no live activity data"},
            "ledger": {"entries": len(self.ledger.entries()), "head": self.ledger.head()},
        }
