"""MASTER-14D. Fast, exact copies of the product's scores, and the marked windows of a recording.

The product scores one window at a time in plain Python. Taking an explanation apart needs millions
of scores, so the same tables are read here into numpy. ``same`` compares the two and refuses a
difference: a fast number that is not the product's number explains nothing."""

import math
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from research.ai import shadow_offline as offline
from research.ai.features2 import SCHEMA_SHA256
from research.ai.independent import need

models: Any = offline.models
NAMES: tuple[str, ...] = models.NAMES
WIDTH, KEEP = len(NAMES), models.KEEP_SECONDS
CHUNK = 60_000
type Array = Any


def _walk(trees: Any, x: Array) -> Array:
    """Sum of the leaf values of all trees for each row, as the product's readers walk them."""
    total = np.zeros(len(x))
    silent = np.isnan(x)
    rows = np.arange(len(x))
    for f, t, left, right, missing, value in trees:
        f, t, left, right = (np.asarray(c) for c in (f, t, left, right))
        missing, value = np.asarray(missing, dtype=bool), np.asarray(value, dtype=float)
        at = np.zeros(len(x), dtype=np.int64)
        while True:
            k = f[at]
            inner = k >= 0
            if not inner.any():
                break
            k = np.where(inner, k, 0)
            go = np.where(silent[rows, k], missing[at], x[rows, k] <= t[at])
            at = np.where(inner, np.where(go, left[at], right[at]), at)
        total += value[at]
    return total


def _forest(table: Any) -> Callable[[Array], Array]:
    trees = table.trees
    return lambda x: 2.0 ** (-_walk(trees, x.astype(np.float32).astype(float)) / table.scale)


def _boosted(table: Any) -> Callable[[Array], Array]:
    inner = table.table

    def score(x: Array) -> Array:
        x = x.astype(np.float32).astype(float) if inner.float32 else x
        return 1.0 / (1.0 + np.exp(-(inner.base + _walk(inner.trees, x))))

    return score


def _network(table: Any) -> Callable[[Array], Array]:
    middle, spread = np.array(table.middle), np.array(table.spread)
    layers = [(np.array(w).T, np.array(b)) for w, b in table.layers]
    bend = np.tanh if table.family == "autoencoder" else (lambda v: v)

    def score(x: Array) -> Array:
        there = ~np.isnan(x)
        z = np.where(there, (np.nan_to_num(x) - middle) / spread, 0.0)
        out = z
        for i, (w, b) in enumerate(layers):
            out = out @ w + b
            if i < len(layers) - 1:
                out = bend(out)
        return np.where(there, (z - out) ** 2, 0.0).sum(axis=1) / there.sum(axis=1)

    return score


def _distance(table: Any) -> Callable[[Array], Array]:
    at = np.array([c[0] for c in table.centre])
    middle, spread = (np.array([c[i] for c in table.centre]) for i in (1, 2))

    def score(x: Array) -> Array:
        far = np.nan_to_num(np.abs(x[:, at] - middle) / spread, nan=-1.0)
        return np.sort(far, axis=1)[:, ::-1][:, : table.top].clip(0).sum(axis=1) / table.top

    return score


FAST = {"isolation_forest": _forest, "lightgbm": _boosted, "autoencoder": _network,
        "linear_reconstruction": _network, "robust": _distance}  # fmt: skip


def scorer(table: Any) -> Callable[[Array], Array]:
    """The table's score for many rows at once, in parts that fit into memory."""
    one = FAST[table.family](table)

    def score(x: Array) -> Array:
        x = np.asarray(x, dtype=float)
        parts = [one(x[i : i + CHUNK]) for i in range(0, len(x), CHUNK)]
        return np.concatenate(parts) if parts else np.zeros(0)

    return score


def same(table: Any, fast: Callable[[Array], Array], rows: Array, most: int = 400) -> float:
    """The largest difference to the product's own score on some of these rows."""
    some = rows[:: max(1, len(rows) // most)]
    worst = max((abs(table.score(list(map(float, v))) - s)
                 for v, s in zip(some, fast(some), strict=True)), default=0.0)  # fmt: skip
    need(worst < 1e-9, "the_fast_score_is_not_the_products")
    return float(worst)


@dataclass
class Case:
    """One window whose minute mean lies over the threshold, with that minute's windows."""

    where: str
    at: int
    minute: Array  # rows x inputs; the last row is the window itself
    malicious: bool | None = None

    @property
    def window(self) -> Array:
        return self.minute[-1]


@dataclass
class Scored:
    where: str
    times: Array
    rows: Array
    scores: Array
    means: Array  # nan while fewer than three windows were usable

    def minute(self, i: int) -> Array:
        low = i
        while low and self.times[low - 1] > self.times[i] - KEEP:
            low -= 1
        return self.rows[low : i + 1]


def stretch(where: str, rows: Sequence[tuple[int, Sequence[float]]],
            fast: Callable[[Array], Array]) -> Scored:  # fmt: skip
    """Usable windows in time order with the product's minute mean."""
    x = np.array([v for _, v in rows], dtype=float).reshape(len(rows), WIDTH)
    scores, minute = fast(x), models.Minute()
    means = [minute.add(t, float(s)) for (t, _), s in zip(rows, scores, strict=True)]
    return Scored(where, np.array([t for t, _ in rows]), x, scores,
                  np.array([math.nan if m is None else m for m in means]))  # fmt: skip


def marked(part: Scored, limit: float) -> Iterator[Case]:
    for i in np.flatnonzero(part.means > limit):
        yield Case(part.where, int(part.times[i]), part.minute(int(i)))


def recording(name: str) -> list[tuple[int, list[float]]]:
    """The usable windows of one sample recording, exactly as the trial reads them."""
    item, out = offline.catalog.RECORDINGS[name], []
    rows = offline.worker.records(offline.catalog.opened("recordings", item))
    for vector in offline.trial.windows(rows, item["host"]):
        values, _ = models.row(vector.named(), vector.missing, vector.quality["flags"])
        if values is not None:
            out.append((vector.start, values))
    return out


def level(table: Any) -> Array:
    """The product's reference: the median of each input; nan where the training never had one."""
    return np.array([table.usual.get(n, (math.nan,))[0] for n in NAMES], dtype=float)


def put_back(rows: Array, names: Array, usual: Array) -> Array:
    """``rows`` with the inputs of ``names`` (a mask) at their usual level. An input that is
    silent, or that has no usual level, is treated as the product does: the level is put there."""
    return np.where(names & ~np.isnan(usual), usual, rows)


def read(raw: bytes) -> Any:
    return models.read(raw, schema_sha256=SCHEMA_SHA256)


# ---------------------------------------------------------------- every mix of own and usual inputs
class Mixes:
    """One window against one reference window, for a sum of trees.

    A leaf is reached by a mix of the two exactly when its ``own`` inputs keep their value and its
    ``other`` inputs take the reference's. With both sets as bits, the score of any mix is one sum;
    the leaves are found by the product's own way of walking (``ai_explain.tree_shares``)."""

    def __init__(self, table: Any, values: Array, usual: Array) -> None:
        self.table = table
        forest = table.family == "isolation_forest"
        trees = table.trees if forest else table.table.trees
        single = forest or table.table.float32
        own, ref = ([float(np.float32(v)) if single else float(v) for v in side]
                    for side in (values, usual))  # fmt: skip
        kept: dict[tuple[int, int], float] = {}
        for f, t, left, right, missing, value in trees:
            stack = [(0, 0, 0)]
            while stack:
                i, a, b = stack.pop()
                k = f[i]
                if k < 0:
                    kept[a, b] = kept.get((a, b), 0.0) + value[i]
                    continue
                mine, other = (
                    left[i] if (missing[i] if x != x else x <= t[i]) else right[i]
                    for x in (own[k], ref[k])
                )
                bit = 1 << k
                if mine == other or a & bit:
                    stack.append((mine, a, b))
                elif b & bit:
                    stack.append((other, a, b))
                else:
                    stack.append((mine, a | bit, b))
                    stack.append((other, a, b | bit))
        self.own = np.array([a for a, _ in kept], dtype=np.int64)
        self.other = np.array([b for _, b in kept], dtype=np.int64)
        self.value = np.array(list(kept.values()))

    def score(self, usual: Array) -> Array:
        """``usual``: for each mix the bits of the inputs that take the reference's value."""
        usual = np.asarray(usual, dtype=np.int64)
        out = np.empty(len(usual))
        for i in range(0, len(usual), 512):
            some = usual[i : i + 512, None]
            reached = ((self.own & some) == 0) & ((self.other & ~some) == 0)
            out[i : i + 512] = reached @ self.value
        if self.table.family == "isolation_forest":
            return 2.0 ** (-out / self.table.scale)
        return 1.0 / (1.0 + np.exp(-(self.table.table.base + out)))


class Plain:
    """The same question for tables that are no trees: the rows are made and scored."""

    def __init__(self, fast: Callable[[Array], Array], values: Array, usual: Array) -> None:
        self.fast, self.values, self.usual = fast, np.asarray(values), np.asarray(usual)

    def score(self, usual: Array) -> Array:
        bits = np.asarray(usual, dtype=np.int64)[:, None] >> np.arange(WIDTH) & 1
        return self.fast(np.where(bits == 1, self.usual, self.values))


def mixes(table: Any, values: Array, usual: Array) -> Any:
    usual = np.where(np.isnan(usual), values, usual)
    if table.family in ("isolation_forest", "lightgbm"):
        return Mixes(table, values, usual)
    return Plain(scorer(table), values, usual)


def bits(inputs: Sequence[int]) -> int:
    out = 0
    for i in inputs:
        out |= 1 << int(i)
    return out


ALL = (1 << WIDTH) - 1


class Rise:
    """What the screen shows: the mean score of a minute, and how it falls when inputs of all its
    windows go back to their usual level."""

    def __init__(self, table: Any, minute: Array, usual: Array) -> None:
        self.parts = [mixes(table, w, usual) for w in minute]
        self.mean = float(self.at([0])[0])
        self.usual = float(self.at([ALL])[0])
        self.whole = self.mean - self.usual

    def at(self, usual: Array) -> Array:
        return np.mean([m.score(usual) for m in self.parts], axis=0)

    def gone(self, usual: Array) -> Array:
        """Share of the rise above the reference that disappears."""
        return (self.mean - self.at(usual)) / self.whole
