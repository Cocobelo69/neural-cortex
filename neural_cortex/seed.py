"""Seed the Agent Directory with the roster of Document 4 (revision 3).

41 roles: 3 shared roles and 38 specialists in divisions A–G, with the
permission ceilings, proposal scopes, waves and tools Document 4 assigns.
Names are Document 4's functional placeholders: the creator names every
agent. Every agent starts as DRAFT, because none has been built or tested.

Relationships are only the "works most with" pairs Document 4 names between
specific roles. Generic entries ("all engineers", "Cybersecurity") are not
turned into edges, so nothing is invented.

The Directive's target is 250 agents; Document 4 maps 41. The remaining 209
are not invented here (Directive Part V: "Do not invent agents merely to fill
numerical positions").
"""

from __future__ import annotations

from .directory import CREATOR, AgentDirectory

SOURCE = "Document 4 rev 3"

# (key, division, name, ceiling, proposal scope, wave, tools, responsibilities, role)
ROSTER = [
    ("coord", "SHARED", "Coordinator", "CREATE", [], 1,
     ["message bus", "task store", "registry (read)"],
     "Break tasks down, route by registry capability and scorecard, track deadlines, "
     "collect results and objections, assemble disagreement reports.", "COORDINATOR"),
    ("audit", "SHARED", "Audit agent", "READ", [], 1,
     ["ledger and bus (read)", "Langfuse traces", "OPA decision logs", "signed findings interface"],
     "Check results for sources and test evidence; detect permission misuse, rank language, "
     "suppressed objections, excess data collection; verify the ledger chain.", "AUDIT"),
    ("curator", "SHARED", "Knowledge curator", "CREATE", [], 1,
     ["knowledge service", "graph (AGE)", "vector index (pgvector)"],
     "Review proposed claims, de-duplicate, check provenance, route for creator approval, "
     "trigger correction propagation.", "CURATOR"),
    # Division A
    ("backend", "SOFTWARE", "Backend engineer", "CREATE", [], 1,
     ["code sandbox", "Git (local)", "language runtimes"], "Services, business logic, integrations.", None),
    ("test", "SOFTWARE", "Test engineer", "CREATE", [], 1,
     ["test runners", "coverage tools"], "Unit, integration and end-to-end tests; test evidence "
     "for every 'it works' claim.", None),
    ("review", "SOFTWARE", "Code reviewer", "ANALYSE", [], 1,
     ["Semgrep", "Gitleaks", "diff tools"], "Correctness, security and style review; blocks merges "
     "without evidence.", None),
    ("deploy", "SOFTWARE", "Deployment planner", "PROPOSE", ["deployment", "production migration"], 1,
     ["IaC linters", "Grype"], "Release and rollback plans, infrastructure-as-code drafts; files "
     "deployment proposals.", None),
    ("frontend", "SOFTWARE", "Frontend engineer", "CREATE", [], 2,
     ["code sandbox", "local preview (no internet)"], "Web UI components and state.", None),
    ("api", "SOFTWARE", "API engineer", "CREATE", [], 2,
     ["OpenAPI tooling", "mock servers"], "API design, contracts, versioning.", None),
    ("db", "SOFTWARE", "Database architect", "CREATE", [], 2,
     ["Postgres sandbox instance"], "Schemas, migrations, query performance; production "
     "migrations go through the Deployment planner.", None),
    ("debug", "SOFTWARE", "Debugger", "CREATE", [], 2,
     ["debuggers", "log access (project only)"], "Reproduce, isolate and explain faults.", None),
    ("docs", "SOFTWARE", "Documentation writer", "CREATE", [], 2,
     ["docs generators"], "READMEs, API docs, user guides, change notes.", None),
    ("website", "SOFTWARE", "Website developer", "PROPOSE", ["publishing"], 3,
     ["static-site tooling", "sandbox preview"], "Content sites, static sites.", None),
    ("uiux", "SOFTWARE", "UI/UX designer", "CREATE", [], 3,
     ["design and prototyping tools"], "Flows, wireframes, design systems.", None),
    ("a11y", "SOFTWARE", "Accessibility specialist", "ANALYSE", [], 3,
     ["axe-style checkers", "screen-reader emulation"], "WCAG review, assistive-tech testing.", None),
    ("mobile", "SOFTWARE", "Mobile developer", "CREATE", [], 3,
     ["simulators/emulators in sandbox"], "iOS/Android apps.", None),
    ("desktop", "SOFTWARE", "Desktop developer", "CREATE", [], 3,
     ["cross-platform toolchains"], "Desktop apps.", None),
    # Division B
    ("techdoc", "RESEARCH", "Technical documentation researcher", "ANALYSE", [], 1,
     ["web reader via egress proxy (allow-listed)"], "Read official docs, changelogs, standards.", None),
    ("repo", "RESEARCH", "Repository analyst", "ANALYSE", [], 2,
     ["GitHub API", "Scorecard API", "OSV API"], "Assess projects: activity, licence, Scorecard, "
     "advisories; compare alternatives.", None),
    ("verify", "RESEARCH", "Source verifier", "ANALYSE", [], 2,
     ["web reader", "document store"], "Check each cited source exists, says what is claimed, "
     "and is current.", None),
    ("lit", "RESEARCH", "Literature researcher", "ANALYSE", [], 3,
     ["scholarly search APIs (to be evaluated)"], "Scientific papers and preprints.", None),
    ("contra", "RESEARCH", "Contradiction finder", "ANALYSE", [], 3,
     ["knowledge graph queries"], "Find conflicting claims; open disagreement reports.", None),
    ("tracker", "RESEARCH", "Technology tracker", "ANALYSE", [], 3,
     ["registry feeds", "GitHub API"], "Watch releases, deprecations, licence changes.", None),
    # Division G
    ("indexer", "KNOWLEDGE", "Indexer", "CREATE", [], 2,
     ["pgvector", "embedding model"], "Chunk, embed and index approved documents.", None),
    ("prov", "KNOWLEDGE", "Provenance and corrections keeper", "CREATE", [], 2,
     ["AGE graph"], "Maintain provenance edges; propagate retractions to dependent claims.", None),
    # Division D
    ("stat", "DATA", "Statistician", "ANALYSE", [], 3, ["pandas/Polars", "statsmodels"],
     "Modelling, hypothesis tests, uncertainty; must flag correlation vs causation.", None),
    ("forecast", "DATA", "Forecaster", "ANALYSE", [], 3, ["scikit-learn", "statsmodels"],
     "Time-series and predictive models; reports error ranges.", None),
    ("nlp", "DATA", "NLP analyst", "ANALYSE", [], 3, ["NLP libraries", "local models"],
     "Topic models, classification, extraction.", None),
    ("anomaly", "DATA", "Anomaly detector", "ANALYSE", [], 3, ["statistical/ML detectors"],
     "Outliers in data and system metrics.", None),
    ("viz", "DATA", "Visualisation analyst", "CREATE", [], 3, ["plotting libraries"],
     "Charts and dashboards; aggregates only for Division C data.", None),
    # Division E
    ("gis", "GEO", "GIS and cartography analyst", "ANALYSE", [], 4,
     ["QGIS", "GDAL", "GeoPandas", "PostGIS (to be evaluated)"],
     "Maps, spatial joins, public datasets; no mapping of individuals.", None),
    ("eo", "GEO", "Earth observation analyst", "ANALYSE", [], 4,
     ["public imagery APIs (to be evaluated)"], "Public satellite imagery, environment, disasters.", None),
    ("infra", "GEO", "Infrastructure analyst", "ANALYSE", [], 4, ["open data portals"],
     "Public infrastructure datasets and maps; no IP-to-person inference.", None),
    # Division C
    ("trend", "SOCIAL", "Trend and topic analyst", "ANALYSE", [], 4,
     ["official platform APIs or licensed datasets only"],
     "Emerging topics, discussion volume; minimum group size k; no per-person records.", None),
    ("sentiment", "SOCIAL", "Aggregate sentiment analyst", "ANALYSE", [], 4,
     ["NLP analyst outputs"], "Sentiment across topics and events; aggregates only; "
     "no sensitive-trait inference.", None),
    ("campaign", "SOCIAL", "Coordinated-campaign analyst", "ANALYSE", [], 4,
     ["graph analytics on pseudonymised data"], "Detect coordinated public campaigns as network "
     "patterns; no deanonymisation; findings reviewed by the creator.", None),
    # Division F
    ("depaudit", "SECURITY", "Dependency auditor", "ANALYSE", [], 1,
     ["OSV-Scanner", "Syft", "Grype", "cosign v3", "Scorecard"],
     "Runs the Document 3 admission gate on every new or updated dependency.", None),
    ("config", "SECURITY", "Configuration and access auditor", "PROPOSE", ["authorised scan"], 2,
     ["OPA policy tests", "OpenBao audit logs"], "Configs, permission profiles, secrets handling, "
     "least privilege; proposes scans of registered targets only.", None),
    ("logmon", "SECURITY", "Log and network monitor", "PROPOSE", ["incident response"], 2,
     ["Prometheus", "OTel", "egress-proxy logs"], "Watch logs and egress for anomalies; draft "
     "incident reports.", None),
    ("backup", "SECURITY", "Backup verifier", "CREATE", [], 2, ["restic", "ledger hash checks"],
     "Restore backups to a scratch environment and verify integrity.", None),
    ("malware", "SECURITY", "Malware and artefact scanner", "ANALYSE", [], 3,
     ["Grype/Trivy", "YARA-style rules (to be evaluated)"],
     "Scan downloaded artefacts, models and images in isolation.", None),
]

# "Works most with" pairs between specifically named roles in Document 4.
WORKS_WITH = [
    ("backend", "api"), ("backend", "db"), ("backend", "test"), ("test", "review"),
    ("review", "depaudit"), ("deploy", "test"), ("frontend", "uiux"), ("frontend", "a11y"),
    ("frontend", "test"), ("api", "frontend"), ("db", "deploy"), ("debug", "test"),
    ("debug", "backend"), ("website", "uiux"), ("website", "frontend"), ("uiux", "a11y"),
    ("mobile", "api"), ("mobile", "uiux"), ("desktop", "api"), ("desktop", "uiux"),
    ("repo", "depaudit"), ("repo", "curator"), ("verify", "audit"), ("lit", "verify"),
    ("contra", "coord"), ("contra", "curator"), ("tracker", "repo"), ("indexer", "curator"),
    ("prov", "curator"), ("prov", "contra"), ("config", "audit"), ("logmon", "anomaly"),
    ("logmon", "audit"), ("backup", "config"), ("malware", "depaudit"),
]
CONSULTS = [("sentiment", "nlp")]  # sentiment analyst uses NLP analyst outputs


def seed_roster(d: AgentDirectory) -> dict[str, str]:
    ids: dict[str, str] = {}
    for key, div, name, ceiling, scope, wave, tools, resp, role in ROSTER:
        a = d.create(actor=CREATOR, name=name, specialisation=name, division=div,
                     description=resp, responsibilities=[resp], capabilities=[],
                     permitted_tools=tools, proposal_scope=scope, permission_level=ceiling,
                     communication_style="formal", wave=wave, source=SOURCE).agent
        ids[key] = a.id
        if role:
            d.assign_role(actor=CREATOR, agent_id=a.id, role=role)
    for a, b in WORKS_WITH:
        d.relate(actor=CREATOR, source_id=ids[a], target_id=ids[b], kind="COLLABORATES")
    for a, b in CONSULTS:
        d.relate(actor=CREATOR, source_id=ids[a], target_id=ids[b], kind="CONSULTS")
    return ids
