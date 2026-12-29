"""MASTER-14D. Ways to explain a marked minute, side by side, on data that has been seen before.

    python -m research.ai.explain_methods run    writes explain-methods.json (master-14d)

Every way names something; the question is always the same: if what it names had been at its usual
level in the whole minute, how much of the score's rise would be gone (``gone``), and would the
minute still have been marked (``unmarked``)? The minute is what the screen explains.

* ``shapley``: the product's three inputs, exact Shapley shares against the usual level.
* ``counterfactual``: the three inputs that take away most, out of all 1,540 choices. No choice of
  three can do better, so it is the ceiling for every way of naming three inputs.
* ``shapley_background``: the same shares against ordinary windows drawn from the ordinary traffic,
  not against one made-up window of medians.
* ``nearest``: against the most similar ordinary window, so that inputs that move together keep
  company. Its rise is another one, so it is told apart from the others.
* ``distance``: the three inputs furthest from usual, whatever the model did with them.
* ``behaviours``: up to two of the six behaviours of ``ai_explain``; beside them just as many inputs
  drawn at random and, stricter, two whole behaviours drawn at random.
* a local linear stand-in for the model (LIME) is not needed: for these models the exact shares can
  be calculated, and a stand-in could only be a rougher guess of the same thing."""

import json
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import numpy as np

from research.ai import explain_audit as audit
from research.ai import explain_core as core

explain, models = core.offline.explain, core.models
GROUPS = [core.bits([core.NAMES.index(i) for i in inputs]) for _, inputs in explain.BEHAVIOURS]
PLACE = {name: i for i, (name, _) in enumerate(explain.BEHAVIOURS)}
BACKGROUND, LOOKED = 12, 360
WAYS = ("shapley", "counterfactual", "shapley_background", "distance", "random_three",
        "behaviours", "random_inputs_as_many", "random_behaviours", "nearest")  # fmt: skip
type Json = dict[str, Any]


def top(shares: Any, most: int = 3) -> int:
    return core.bits([i for i in np.argsort(-shares, kind="stable")[:most] if shares[i] > 0])


def shares(table: Any, rows: Any, usual: Any) -> Any:
    """Shapley shares of a minute against another reference than the product's."""
    kept = table.usual
    table.usual = {n: (float(u), kept.get(n, (0.0, 0.0))[1])
                   for n, u in zip(core.NAMES, usual, strict=True) if u == u}  # fmt: skip
    try:
        return np.sum([explain.parts(table, [float(v) for v in w]) for w in rows], axis=0)
    finally:
        table.usual = kept


def nearest(rows: Any, ordinary: Any, spread: Any) -> Any:
    """The ordinary window most like the middle of this minute, by the inputs both have."""
    here = np.nanmedian(np.where(np.isnan(rows).all(0), 0.0, rows), axis=0)
    gap = np.abs(ordinary - here) / spread
    return ordinary[int(np.argmin(np.nanmean(np.minimum(gap, 5.0), axis=1)))]


def used(table: Any) -> list[int]:
    """The inputs the model looks at. Chance has to be drawn from these alone: naming an input that
    a model never reads takes nothing away and would make any explanation look good beside it."""
    if table.family in ("isolation_forest", "lightgbm"):
        trees = table.trees if table.family == "isolation_forest" else table.table.trees
        return sorted({k for tree in trees for k in tree[0] if k >= 0})
    if table.family == "robust":
        return [c[0] for c in table.centre]
    return list(range(core.WIDTH))


def counted(rng: Any, inputs: int, among: Sequence[int]) -> int:
    return core.bits(rng.choice(among, min(inputs, len(among)), replace=False))


def explained(job: tuple[Any, core.Case, Any, Any]) -> Json | None:
    table, case, ordinary, spread = job
    rows, usual = case.minute, core.level(table)
    rise = core.Rise(table, rows, usual)
    if not rise.whole > 0:
        return None
    rng = np.random.default_rng((audit.SEED, case.at % 2**31, len(case.where)))
    three, seen = audit.chosen(table, rows)
    named: dict[str, int] = {"shapley": core.bits(three)}
    named["counterfactual"] = int(audit.THREE[int(np.argmax(rise.gone(audit.THREE)))])
    far = [d["name"] for d in models.drivers(table, [float(v) for v in case.window])]
    named["distance"] = core.bits([core.NAMES.index(n) for n in far])
    background = ordinary[rng.choice(len(ordinary), BACKGROUND, replace=False)]
    if table.family in ("isolation_forest", "lightgbm"):
        named["shapley_background"] = top(sum(shares(table, rows, b) for b in background))
    told = explain.behaviours(table, seen)
    groups = [PLACE[b["id"]] for b in told]
    named["behaviours"] = sum(GROUPS[g] for g in groups)
    among = used(table)
    readable = core.bits(among)
    size = (named["behaviours"] & readable).bit_count()
    alive = [g for g in GROUPS if g & readable]

    def look(mask: int) -> tuple[float, bool]:
        return float(rise.gone([mask])[0]), bool(rise.at([mask])[0] <= table.threshold)

    out: Json = {n: look(m) for n, m in named.items()}
    chance = {
        "random_three": [counted(rng, 3, among) for _ in range(20)],
        "random_inputs_as_many": [counted(rng, size, among) for _ in range(20)],
        "random_behaviours": [
            sum(alive[g] for g in rng.choice(len(alive), max(1, len(groups)), replace=False))
            for _ in range(15)
        ],
    }  # fmt: skip
    for name, tries in chance.items():
        found = [look(m) for m in tries]
        out[name] = float(np.mean([g for g, _ in found])), float(np.mean([u for _, u in found]))
    out["behaviourInputs"] = size
    out["clear"] = any(b["clear"] for b in told), any(
        c["clear"] for c in explain.tell(table, seen))  # fmt: skip
    like = nearest(rows, ordinary, spread)
    other = core.Rise(table, rows, like)
    if other.whole > 0 and table.family in ("isolation_forest", "lightgbm"):
        mask = top(shares(table, rows, like))
        out["nearest"] = float(other.gone([mask])[0]), bool(other.at([mask])[0] <= table.threshold)
    out["same"] = named["shapley"] == named["counterfactual"]
    out["groups"] = [explain.BEHAVIOURS[g][0] for g in groups]
    return out


def side(table: Any, cases: Sequence[core.Case], ordinary: Any, pool: Any,
         most: int = LOOKED) -> Json:  # fmt: skip
    spread = np.nanstd(ordinary, axis=0)
    spread = np.where(spread > 1e-9, spread, 1.0)
    jobs = [(table, c, ordinary, spread) for c in audit.spread(cases, most)]
    found = [f for f in pool.map(explained, jobs, chunksize=6) if f]
    ways: Json = {}
    for name in WAYS:
        kept = [f[name] for f in found if name in f]
        if kept:
            gone, unmarked = zip(*kept, strict=True)
            ways[name] = {"gone": audit.mean(gone), "unmarked": audit.mean(unmarked),
                          "minutes": len(kept)}  # fmt: skip
    groups: dict[str, int] = {}
    for f in found:
        for g in f["groups"]:
            groups[g] = groups.get(g, 0) + 1
    return {
        "marked": len(cases), "looked": len(found), "ways": ways,
        "inputsBehindTheBehaviours": audit.mean([f["behaviourInputs"] for f in found]),
        "aClearSentence": {"behaviours": audit.mean([f["clear"][0] for f in found]),
                           "threeInputs": audit.mean([f["clear"][1] for f in found])},
        "shapleyIsTheBestThree": audit.mean([f["same"] for f in found]),
        "behavioursNamed": dict(sorted(groups.items(), key=lambda g: -g[1])),
    }  # fmt: skip


def clean_office() -> Any:
    return np.array([v for n in audit.OFFICE[:2] for _, v in audit.office(n)])


def run() -> Json:
    table, sets = audit.personal(), {}
    with ProcessPoolExecutor(audit.WORKERS) as pool:
        rows = audit.training_rows()
        sets["personalOnOwnSecondDay"] = side(table, audit.mixture_cases(table, 2), rows, pool)
        sets["personalOnOffice"] = side(table, audit.office_cases(table), rows, pool)
        for name, other in audit.tables().items():
            sets[f"office-{name}"] = side(other, audit.office_cases(other), clean_office(), pool)
    return {"schema": "agnobet-explain-methods-v1", "seed": audit.SEED, "sets": sets,
            "note": "Seen data, to choose a way. No check is decided here."}  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    if list(arguments) != ["run"]:
        raise SystemExit(__doc__)
    found = run()
    audit.keep("explain-methods.json", found)
    for name, told in found["sets"].items():
        print(name, {k: v for k, v in told.items() if k != "ways"})
        for way, seen in told["ways"].items():
            print("   ", way.ljust(24), json.dumps(seen))


if __name__ == "__main__":
    main(sys.argv[1:])
