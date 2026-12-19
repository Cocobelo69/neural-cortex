"""Statistics of the creator's own use, from the audit ledger (G0 register D21).

The creator chose not to fix weekly hours; instead the system measures actual use.
Only actions the ledger records are counted (creator changes, approvals, tasks,
budget decisions), so reading the console without acting is invisible here.
Active time is an estimate: actions closer than ``gap_minutes`` form one session,
and each session counts at least ``min_session_minutes``.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

CREATOR = "creator"


def creator_usage(entries, *, gap_minutes: int = 30, min_session_minutes: int = 5) -> dict:
    times, actions, days = [], Counter(), Counter()
    for e in entries:
        if e.actor != CREATOR or e.action.startswith("DENIED:"):
            continue
        t = datetime.fromisoformat(e.ts)
        times.append(t)
        actions[e.action] += 1
        days[t.date().isoformat()] += 1
    times.sort()
    sessions, start, last = [], None, None
    for t in times:
        if start is None or t - last > timedelta(minutes=gap_minutes):
            if start is not None:
                sessions.append((start, last))
            start = t
        last = t
    if start is not None:
        sessions.append((start, last))
    minutes = sum(max((b - a).total_seconds() / 60, min_session_minutes) for a, b in sessions)
    weeks = {}
    for t in times:
        y, w, _ = t.isocalendar()
        weeks.setdefault(f"{y}-W{w:02d}", 0)
    for a, b in sessions:
        y, w, _ = a.isocalendar()
        weeks[f"{y}-W{w:02d}"] += max((b - a).total_seconds() / 60, min_session_minutes)
    return {
        "actions": len(times),
        "active_days": len(days),
        "sessions": len(sessions),
        "estimated_active_hours": round(minutes / 60, 2),
        "estimated_hours_by_week": {k: round(v / 60, 2) for k, v in sorted(weeks.items())},
        "actions_by_day": dict(sorted(days.items())),
        "actions_by_type": dict(actions.most_common()),
        "label": "estimate: counts only actions recorded in the audit ledger",
        "method": f"sessions split at gaps over {gap_minutes} min; each session at least "
                  f"{min_session_minutes} min",
    }
