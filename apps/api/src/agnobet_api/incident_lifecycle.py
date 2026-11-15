"""Incident lifecycle state machine and per-object authorization (ADR-006 §7).

States: ``new → triaged → investigating → resolved → closed``.

There is deliberately **no** ``contained`` state: AgNobet performs no
containment, so no state may suggest that a host was isolated or traffic was
blocked. Containment done outside AgNobet is documented in a note.

=================  =======================================  ==========================
from               allowed targets                          extra requirement
=================  =======================================  ==========================
new                triaged, investigating, resolved         resolved: disposition set
triaged            investigating, resolved                  resolved: disposition set
investigating      triaged, resolved                        resolved: disposition set
resolved           closed, investigating (reopen)           closed / reopen: reason
closed             investigating (reopen)                   admin only; reason
=================  =======================================  ==========================

Who may act:

* any user who can *see* the incident (sensor scope) may read it and add notes;
* status, disposition and severity changes: an admin, or the assigned analyst;
* assignment: admins assign anyone (active users); analysts may only claim an
  unassigned incident for themselves or release their own;
* resolved/closed incidents cannot be reassigned or re-dispositioned without
  reopening first; reopening a *closed* incident is admin-only.
"""

from __future__ import annotations

from typing import Literal

Status = Literal["new", "triaged", "investigating", "resolved", "closed"]
OPEN: frozenset[str] = frozenset({"new", "triaged", "investigating"})
TRANSITIONS: dict[str, frozenset[str]] = {
    "new": frozenset({"triaged", "investigating", "resolved"}),
    "triaged": frozenset({"investigating", "resolved"}),
    "investigating": frozenset({"triaged", "resolved"}),
    "resolved": frozenset({"closed", "investigating"}),
    "closed": frozenset({"investigating"}),
}
REASON_REQUIRED: frozenset[tuple[str, str]] = frozenset(
    {
        ("new", "resolved"),
        ("triaged", "resolved"),
        ("investigating", "resolved"),
        ("resolved", "closed"),
        ("resolved", "investigating"),
        ("closed", "investigating"),
    }
)


def is_reopen(current: str, target: str) -> bool:
    return current in {"resolved", "closed"} and target in OPEN


def check_transition(
    current: str,
    target: str,
    *,
    is_admin: bool,
    is_assignee: bool,
    has_disposition: bool,
    has_reason: bool,
) -> str | None:
    """``None`` when allowed, else the error code."""
    if target not in TRANSITIONS.get(current, frozenset()):
        return "invalid_transition"
    if current == "closed" and not is_admin:
        return "forbidden"
    if not (is_admin or is_assignee):
        return "not_assignee"
    if target == "resolved" and not has_disposition:
        return "disposition_required"
    if (current, target) in REASON_REQUIRED and not has_reason:
        return "reason_required"
    return None


def check_assign(
    status: str,
    *,
    actor_is_admin: bool,
    actor_id: str,
    current: str | None,
    new: str | None,
) -> str | None:
    if status not in OPEN:
        return "incident_closed"
    if current == new:
        return "no_changes"
    if actor_is_admin:
        return None
    claim = current is None and new == actor_id
    release = current == actor_id and new is None
    return None if claim or release else "not_assignee"


def can_work(status: str, *, is_admin: bool, is_assignee: bool) -> str | None:
    """Disposition and severity changes."""
    if status not in OPEN:
        return "incident_closed"
    if not (is_admin or is_assignee):
        return "not_assignee"
    return None


def allowed_actions(
    status: str, *, is_admin: bool, actor_id: str, assignee: str | None, has_disposition: bool
) -> dict[str, object]:
    """What the UI may offer this user (the server re-checks every request)."""
    mine = assignee == actor_id
    transitions = sorted(
        t
        for t in TRANSITIONS.get(status, frozenset())
        if check_transition(
            status,
            t,
            is_admin=is_admin,
            is_assignee=mine,
            has_disposition=True,
            has_reason=True,
        )
        is None
    )
    assign: str | None = None
    if status in OPEN:
        if is_admin:
            assign = "any"
        elif assignee is None:
            assign = "claim"
        elif mine:
            assign = "release"
    work = can_work(status, is_admin=is_admin, is_assignee=mine) is None
    return {
        "transitions": transitions,
        "resolve_requires_disposition": not has_disposition,
        "assign": assign,
        "disposition": work,
        "severity": work,
        "note": True,
    }
