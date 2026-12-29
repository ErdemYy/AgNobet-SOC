"""Offline hypothesis: a host contacts unusually many new internal service peers.

One row per complete UTC hour for a single sensor, host and service. The caller
supplies distinct pseudonymous peers from established internal connections.
No packet input, state mutation, persistence or alert output.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median


@dataclass(frozen=True)
class PeerWindow:
    hour: int
    scope: tuple[str, str, str]
    peers: frozenset[str]
    complete: bool
    shared: bool
    approved_baseline: bool = False


@dataclass(frozen=True)
class Result:
    status: str
    new_peers: int | None = None
    z: float | None = None


def evaluate(history: Sequence[PeerWindow], current: PeerWindow) -> Result:
    """Compare only with prior approved hours. All thresholds are exploratory."""
    if len(history) < 12:
        return Result("insufficient_history")
    prior = history[-168:]
    if any(w.approved_baseline is not True for w in prior):
        return Result("untrusted_history")
    for expected, row in enumerate([*prior, current], start=current.hour - len(prior)):
        if row.hour != expected or row.scope != current.scope:
            return Result("time_or_scope_mismatch")
        if (
            row.shared is not False
            or row.complete is not True
            or not all(row.scope)
            or not isinstance(row.peers, frozenset)
            or any(not p for p in row.peers)
        ):
            return Result("insufficient_quality")
    counts = [math.log1p(len(w.peers)) for w in prior]
    center = median(counts)
    scale = max(0.25, median(abs(x - center) for x in counts))
    z = 0.6745 * (math.log1p(len(current.peers)) - center) / scale
    new = len(current.peers.difference(*(w.peers for w in prior)))
    return Result("review" if new >= 5 and z >= 3.5 else "quiet", new, z)
