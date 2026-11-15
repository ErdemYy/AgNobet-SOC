"""Pure, explainable feature functions used by the detectors.

No learned models: every feature is a documented formula over the observed
values, so an analyst can recompute it by hand.
"""

from __future__ import annotations

import itertools
import math
import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

VOWELS = frozenset("aeiou")
LETTERS = frozenset("abcdefghijklmnopqrstuvwxyz")
DIGITS = frozenset("0123456789")

# Second-level labels under which a country-code TLD registers names
# (e.g. example.co.uk). No public-suffix list ships offline, so this
# heuristic is documented as a limitation (ADR-005).
_SECOND_LEVEL = frozenset({"co", "com", "net", "org", "gov", "ac", "edu", "ne", "or", "go"})


def shannon_entropy(text: str) -> float:
    """Shannon entropy in bits per character (0 for empty text)."""
    if not text:
        return 0.0
    counts = Counter(text)
    n = len(text)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


@dataclass(frozen=True, slots=True)
class DomainParts:
    registered: str
    """Registrable domain, e.g. ``example.com`` / ``example.co.uk``."""
    label: str
    """The registrable label itself, e.g. ``example``."""
    subdomain: str
    """Everything left of the registrable domain (may be empty)."""
    labels: int


def split_domain(name: str) -> DomainParts | None:
    labels = [p for p in name.split(".") if p]
    if len(labels) < 2:
        return None
    take = 2
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        take = 3
    registered = ".".join(labels[-take:])
    return DomainParts(
        registered=registered,
        label=labels[-take],
        subdomain=".".join(labels[:-take]),
        labels=len(labels),
    )


def matches_suffix(name: str, suffixes: Sequence[str]) -> bool:
    return any(name == s or name.endswith("." + s) for s in suffixes)


@dataclass(frozen=True, slots=True)
class LabelFeatures:
    length: int
    entropy: float
    vowel_ratio: float
    """Vowels / letters (1.0 if the label has no letters)."""
    digit_ratio: float
    max_consonant_run: int


def label_features(label: str) -> LabelFeatures:
    letters = [c for c in label if c in LETTERS]
    digits = sum(1 for c in label if c in DIGITS)
    run = best = 0
    for c in label:
        if c in LETTERS and c not in VOWELS:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return LabelFeatures(
        length=len(label),
        entropy=shannon_entropy(label),
        vowel_ratio=(sum(1 for c in letters if c in VOWELS) / len(letters)) if letters else 1.0,
        digit_ratio=digits / len(label) if label else 0.0,
        max_consonant_run=best,
    )


def mean(values: Sequence[float]) -> float:
    return statistics.fmean(values) if values else 0.0


def cv(values: Sequence[float]) -> float | None:
    """Coefficient of variation (population std / mean); None if undefined."""
    if len(values) < 2:
        return None
    m = statistics.fmean(values)
    if m <= 0:
        return None
    return statistics.pstdev(values) / m


def intervals(timestamps: Sequence[float]) -> list[float]:
    ordered = sorted(timestamps)
    return [b - a for a, b in itertools.pairwise(ordered)]


def zscore(value: float, history: Sequence[float]) -> float | None:
    if len(history) < 2:
        return None
    sd = statistics.pstdev(history)
    if sd == 0:
        return None
    return (value - statistics.fmean(history)) / sd


def ratio(part: float, whole: float) -> float:
    return part / whole if whole > 0 else 0.0


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))
