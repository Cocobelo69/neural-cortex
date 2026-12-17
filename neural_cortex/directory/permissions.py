"""Deterministic permission model (Directive Part XII).

Permissions are enforced here, in plain code, never by a language model's
own judgement. Every decision is one of three outcomes:

* ALLOW            the agent may perform the operation on its own.
* NEEDS_APPROVAL   the operation is within the agent's ceiling, but a
                   specific, per-action creator approval is required.
* DENY             the operation is outside the agent's ceiling, the agent
                   is not active, or the operation is RESTRICTED.

Operation classes are ordered READ < ANALYSE < CREATE < PROPOSE < EXECUTE.
An agent's ``permission_level`` is the highest class it may reach.
RESTRICTED is not a level that can be granted: it classifies operations that
are always refused (unsafe, unlawful, privacy-invasive, out of scope).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class OperationClass(str, Enum):
    READ = "READ"
    ANALYSE = "ANALYSE"
    CREATE = "CREATE"
    PROPOSE = "PROPOSE"
    EXECUTE = "EXECUTE"
    RESTRICTED = "RESTRICTED"

    @property
    def rank(self) -> int:
        return _RANK[self]


_RANK = {
    OperationClass.READ: 1,
    OperationClass.ANALYSE: 2,
    OperationClass.CREATE: 3,
    OperationClass.PROPOSE: 4,
    OperationClass.EXECUTE: 5,
    OperationClass.RESTRICTED: 99,
}

#: Levels the creator may assign as an agent's ceiling.
GRANTABLE_LEVELS = (
    OperationClass.READ,
    OperationClass.ANALYSE,
    OperationClass.CREATE,
    OperationClass.PROPOSE,
    OperationClass.EXECUTE,
)


class Decision(str, Enum):
    ALLOW = "ALLOW"
    NEEDS_APPROVAL = "NEEDS_APPROVAL"
    DENY = "DENY"


@dataclass(frozen=True)
class PermissionDecision:
    decision: Decision
    reason: str


def evaluate(*, agent_status: str, permission_level: OperationClass,
             operation: OperationClass) -> PermissionDecision:
    """Decide whether an agent may perform an operation of a given class."""
    if operation is OperationClass.RESTRICTED:
        return PermissionDecision(Decision.DENY, "RESTRICTED operations are always refused")
    if agent_status != "ACTIVE":
        return PermissionDecision(Decision.DENY, f"agent status is {agent_status}, not ACTIVE")
    if permission_level not in GRANTABLE_LEVELS:
        return PermissionDecision(Decision.DENY, "agent has no valid permission level")
    if operation.rank > permission_level.rank:
        return PermissionDecision(
            Decision.DENY,
            f"{operation.value} exceeds the agent's ceiling {permission_level.value}",
        )
    if operation is OperationClass.EXECUTE:
        return PermissionDecision(
            Decision.NEEDS_APPROVAL,
            "consequential external operations need a specific creator approval",
        )
    return PermissionDecision(Decision.ALLOW, "within the agent's permission ceiling")
