"""Specialist divisions named in the master directive (Part VII A-G).

Part VII H lists capability areas *to evaluate*; they are not divisions yet
and are deliberately not included here. "Shared functions" holds the
organisational roles (coordinator, independent audit) that the directive
defines outside the specialist divisions. Whether these count towards the
250 target is an open creator decision (docs/STATUS.md).

The authoritative division list should come from Document 4 (Agent
Intelligence Map), which was not available when this file was written.
"""

DIVISIONS = [
    {"key": "SHARED", "name": "Funzioni condivise", "color": "#f5f5f5",
     "description": "Organisational functions: coordinator, independent audit."},
    {"key": "SOFTWARE", "name": "Software e sviluppo", "color": "#4fc3f7",
     "description": "Web, frontend, backend, mobile, APIs, databases, testing, UI/UX."},
    {"key": "RESEARCH", "name": "Ricerca", "color": "#ffd54f",
     "description": "Publications, documentation, technology comparison, source verification."},
    {"key": "SOCIAL", "name": "Intelligenza sociale", "color": "#f06292",
     "description": "Aggregate analysis of public discussion. No individual profiling."},
    {"key": "DATA", "name": "Data science", "color": "#81c784",
     "description": "Statistics, modelling, NLP, anomaly detection, time series."},
    {"key": "GEO", "name": "Geospaziale", "color": "#4db6ac",
     "description": "GIS, public satellite imagery, environment. No tracking of individuals."},
    {"key": "SECURITY", "name": "Cybersicurezza difensiva", "color": "#e57373",
     "description": "Vulnerability assessment, dependency audit, log analysis. Authorised systems only."},
    {"key": "KNOWLEDGE", "name": "Conoscenza", "color": "#b39ddb",
     "description": "Knowledge storage, semantic search, provenance, RAG."},
]

DIVISION_KEYS = frozenset(d["key"] for d in DIVISIONS)
