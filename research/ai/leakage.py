"""AI-01. Checks that must pass before any model may be fitted. Nothing is fitted here."""

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from research.ai.features import FEATURES, SCHEMA_SHA256, WindowVector

# Name parts that would carry identity, time or the label into a model.
FORBIDDEN = (
    "address", "mac", "src", "dst", "user", "account", "hostname", "label", "attack", "class",
    "dataset", "scenario", "file", "capture", "utc", "epoch", "date", "hour", "weekday",
    "port_number", "quality", "snaplen",
)  # fmt: skip
SEPARABLE = 0.9  # rank AUC in either direction; a prompt for review, not an acceptance limit


@dataclass(frozen=True)
class Sample:
    """One labelled window with the facts needed to split it. Only ``vector.row()`` is an input."""

    vector: WindowVector
    positive: bool | None  # None: unlabelled
    dataset: str
    group: str  # network and day (or attack session): never on both sides of a split


def schema_problems(names: Sequence[str] = FEATURES) -> list[str]:
    out = [f"forbidden_name:{n}" for n in names if any(part in n for part in FORBIDDEN)]
    return out + (["duplicate_name"] if len(set(names)) != len(names) else [])


def vector_problems(vector: WindowVector) -> list[str]:
    """Contract of one vector: pinned schema, every gap explained, no filled or impossible value."""
    if vector.schema_sha256 != SCHEMA_SHA256 or len(vector.values) != len(FEATURES):
        return ["schema_mismatch"]
    out = []
    for name, value in vector.named().items():
        if (value is None) != (name in vector.missing):
            out.append(f"unexplained_missing:{name}")
        elif value is not None and not math.isfinite(value):
            out.append(f"not_finite:{name}")
        elif value is not None and name.endswith("_share") and not 0 <= value <= 1:
            out.append(f"share_out_of_range:{name}")
    return out


def split_problems(parts: Mapping[str, Sequence[Sample]]) -> list[str]:
    """Same network and day, or the same vector, on both sides of a split."""
    groups: dict[str, set[str]] = defaultdict(set)
    vectors: dict[tuple[float | None, ...], set[str]] = defaultdict(set)
    for part, samples in parts.items():
        for s in samples:
            groups[s.group].add(part)
            vectors[s.vector.values].add(part)
    out = [f"group_in_several_parts:{g}" for g, where in sorted(groups.items()) if len(where) > 1]
    shared = sum(len(where) > 1 for where in vectors.values())
    return out + ([f"identical_vectors_across_parts:{shared}"] if shared else [])


def rank_auc(positive: Sequence[float], negative: Sequence[float]) -> float | None:
    """Mann-Whitney AUC with ties counted half; no model involved."""
    if not positive or not negative:
        return None
    ranked = sorted([(v, 1) for v in positive] + [(v, 0) for v in negative])
    total, at = 0.0, 0
    while at < len(ranked):
        stop = at
        while stop < len(ranked) and ranked[stop][0] == ranked[at][0]:
            stop += 1
        total += (at + 1 + stop) / 2 * sum(side for _, side in ranked[at:stop])
        at = stop
    n, m = len(positive), len(negative)
    return (total - n * (n + 1) / 2) / (n * m)


def separability(a: Iterable[WindowVector], b: Iterable[WindowVector]) -> dict[str, dict[str, Any]]:
    """How well each single feature, or its mere absence, tells two sets apart.

    On benign windows of two data sets a high value means the feature carries the network's
    identity. Between classes a value near 1 asks whether the feature restates the label.
    """
    left, right = [v.named() for v in a], [v.named() for v in b]
    out: dict[str, dict[str, Any]] = {}
    for name in FEATURES:
        x = [v[name] for v in left]
        y = [v[name] for v in right]
        auc = rank_auc([v for v in x if v is not None], [v for v in y if v is not None])
        gap = abs(x.count(None) / len(x) - y.count(None) / len(y)) if x and y else None
        strength = None if auc is None else max(auc, 1 - auc)
        out[name] = {
            "auc": None if auc is None else round(auc, 4),
            "missingShareDifference": None if gap is None else round(gap, 4),
            "review": (strength or 0) >= SEPARABLE or (gap or 0) >= SEPARABLE,
        }
    return out
