"""Seed data.

``seed_foundation`` creates only the two organisational functions that the
master directive itself defines (coordinator, independent audit). It does not
invent specialist agents: the real roster belongs to Document 4 and to the
creator's decisions.

``seed_demo`` creates clearly marked DEMONSTRATION agents (demo=True, names
prefixed "DEMO") so the visualisation can be reviewed. They are not a
proposed roster and can be archived at any time.
"""

from __future__ import annotations

from .directory import CREATOR, AgentDirectory


def seed_foundation(d: AgentDirectory) -> dict:
    coord = d.create(
        actor=CREATOR, name="Coordinatore", specialisation="Orchestration",
        division="SHARED", permission_level="PROPOSE",
        description="Organisational function that routes work between agents. "
                    "Holds no superior status and is replaceable (Part IV).",
        responsibilities=["Route tasks", "Present disagreements with evidence",
                          "Enter safe state on failure"],
        capabilities=["task routing", "disagreement reporting"]).agent
    d.assign_role(actor=CREATOR, agent_id=coord.id, role="COORDINATOR")
    audit = d.create(
        actor=CREATOR, name="Revisore indipendente", specialisation="Independent audit",
        division="SHARED", permission_level="ANALYSE",
        description="Inspects other agents' activity and reports findings to the ledger "
                    "and the creator. Cannot execute, change permissions or control agents (Part XI).",
        responsibilities=["Detect permission violations", "Flag unsupported claims",
                          "Check compliance with the Five Laws"],
        capabilities=["ledger review", "finding reports"]).agent
    d.assign_role(actor=CREATOR, agent_id=audit.id, role="AUDIT")
    d.relate(actor=CREATOR, source_id=audit.id, target_id=coord.id, kind="AUDITS")
    return {"coordinator": coord.id, "audit": audit.id}


_DEMO = {
    "SOFTWARE": ["Frontend", "Backend", "Database", "Testing", "Code review", "UI/UX",
                 "Accessibility", "Mobile", "API", "Documentation"],
    "RESEARCH": ["Scientific publications", "Technical documentation", "Source verification",
                 "Technology comparison", "Repository analysis"],
    "SOCIAL": ["Topic trends", "Aggregate sentiment", "Campaign detection"],
    "DATA": ["Statistical modelling", "Time series", "Anomaly detection", "NLP",
             "Visualisation"],
    "GEO": ["GIS analysis", "Environmental monitoring", "Disaster monitoring"],
    "SECURITY": ["Dependency audit", "Log analysis", "Configuration review",
                 "Backup verification"],
    "KNOWLEDGE": ["Semantic search", "Knowledge graph", "Provenance tracking"],
}


def seed_demo(d: AgentDirectory, foundation: dict) -> int:
    ids_by_div: dict[str, list[str]] = {}
    n = 0
    for div, specs in _DEMO.items():
        for i, spec in enumerate(specs):
            a = d.create(actor=CREATOR, name=f"DEMO {spec}", specialisation=spec, division=div,
                         permission_level="CREATE" if div == "SOFTWARE" else "ANALYSE",
                         description="Demonstration agent for reviewing the interface. "
                                     "Not part of an approved roster.", demo=True).agent
            if i % 3 != 2:
                d.set_status(actor=CREATOR, agent_id=a.id, status="ACTIVE")
            if i % 7 == 4:  # only an ACTIVE agent can be suspended
                d.set_status(actor=CREATOR, agent_id=a.id, status="SUSPENDED")
            ids_by_div.setdefault(div, []).append(a.id)
            n += 1
    for div, ids in ids_by_div.items():
        for a, b in zip(ids, ids[1:]):
            d.relate(actor=CREATOR, source_id=a, target_id=b, kind="COLLABORATES")
        d.relate(actor=CREATOR, source_id=foundation["coordinator"], target_id=ids[0],
                 kind="HANDS_OFF_TO")
    cross = [("RESEARCH", "SOFTWARE"), ("DATA", "SOCIAL"), ("SECURITY", "SOFTWARE"),
             ("KNOWLEDGE", "RESEARCH"), ("GEO", "DATA")]
    for x, y in cross:
        d.relate(actor=CREATOR, source_id=ids_by_div[x][-1], target_id=ids_by_div[y][1],
                 kind="CONSULTS")
    for ids in ids_by_div.values():
        d.relate(actor=CREATOR, source_id=foundation["audit"], target_id=ids[0], kind="AUDITS")
    return n
