"""Deterministic permission model (Document 1, "Permission model"; Δ1.06).

Permissions are enforced here, in plain code, never by a language model's
own judgement. Every decision is one of three outcomes:

* ALLOW            the agent may perform the operation on its own.
* NEEDS_APPROVAL   the agent may file a proposal; only a creator-signed,
                   single-use approval token lets the execution service act.
* DENY             outside the agent's ceiling or proposal scope, agent not
                   ACTIVE, or the operation is RESTRICTED / EXECUTE.

The ceiling ladder is READ < ANALYSE < CREATE < PROPOSE. No agent holds
EXECUTE (Document 4): consequential external operations are performed only
by the execution service with an approval token, so an agent asking to
EXECUTE directly is always denied. RESTRICTED is always denied and is not
approvable.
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

#: Ceilings the creator may assign to an agent (Document 1 Δ1.06, Document 4).
GRANTABLE_LEVELS = (
    OperationClass.READ,
    OperationClass.ANALYSE,
    OperationClass.CREATE,
    OperationClass.PROPOSE,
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
             operation: OperationClass, action_type: str | None = None,
             proposal_scope: tuple[str, ...] = ()) -> PermissionDecision:
    """Decide whether an agent may perform an operation of a given class.

    ``action_type`` names what a PROPOSE is for (e.g. "deployment"); it must be
    in the agent's ``proposal_scope``.
    """
    if operation is OperationClass.RESTRICTED:
        return PermissionDecision(Decision.DENY, "RESTRICTED operations are always refused")
    if operation is OperationClass.EXECUTE:
        return PermissionDecision(
            Decision.DENY,
            "no agent holds EXECUTE: file a proposal; only the execution service acts, "
            "with a creator-signed single-use token")
    if agent_status != "ACTIVE":
        return PermissionDecision(Decision.DENY, f"agent status is {agent_status}, not ACTIVE")
    if permission_level not in GRANTABLE_LEVELS:
        return PermissionDecision(Decision.DENY, "agent has no valid permission ceiling")
    if operation.rank > permission_level.rank:
        return PermissionDecision(
            Decision.DENY, f"{operation.value} exceeds the agent's ceiling {permission_level.value}")
    if operation is OperationClass.PROPOSE:
        if not action_type or action_type not in proposal_scope:
            return PermissionDecision(
                Decision.DENY, f"action type {action_type!r} is outside the agent's proposal scope")
        return PermissionDecision(
            Decision.NEEDS_APPROVAL,
            "proposal goes to the creator; execution needs a signed single-use approval token")
    return PermissionDecision(Decision.ALLOW, "within the agent's permission ceiling")
