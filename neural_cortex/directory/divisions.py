"""Divisions as defined in Document 4 (Agent Intelligence Map, revision 3).

Document 4 maps 3 shared roles and 38 specialists in 7 divisions (A–G).
The Directive's Part VII H areas are capabilities to evaluate, not divisions.
"""

DIVISIONS = [
    {"key": "SHARED", "letter": "", "name": "Ruoli condivisi", "color": "#f5f5f5",
     "description": "Coordinator, audit agent, knowledge curator: functions, no authority."},
    {"key": "SOFTWARE", "letter": "A", "name": "Software e sviluppo", "color": "#4fc3f7",
     "description": "Full software projects; code runs only in sandboxes; deploys are proposals."},
    {"key": "RESEARCH", "letter": "B", "name": "Ricerca", "color": "#ffd54f",
     "description": "Findings with sources and confidence; ANALYSE only (injection exposure)."},
    {"key": "SOCIAL", "letter": "C", "name": "Intelligenza sociale", "color": "#f06292",
     "description": "Aggregates only, minimum group size k; last wave, DPIA required."},
    {"key": "DATA", "letter": "D", "name": "Data science", "color": "#81c784",
     "description": "Statistics, forecasting, NLP, anomalies, visualisation."},
    {"key": "GEO", "letter": "E", "name": "Geospaziale", "color": "#4db6ac",
     "description": "Public geographic data; no locating or tracking individuals."},
    {"key": "SECURITY", "letter": "F", "name": "Cybersicurezza difensiva", "color": "#e57373",
     "description": "Defensive only; authorised-targets register; active tests are proposals."},
    {"key": "KNOWLEDGE", "letter": "G", "name": "Conoscenza", "color": "#b39ddb",
     "description": "Indexing, provenance and correction propagation."},
]

DIVISION_KEYS = frozenset(d["key"] for d in DIVISIONS)
