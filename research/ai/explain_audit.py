"""MASTER-14D. Why the sixth check failed: the explanation, its test, or the model?

    python -m research.ai.explain_audit run      writes docs/evidence/master-14d/explain-audit.json

Everything here has been looked at before (the five sample recordings, the user's first two days)
and is taken apart to understand a kept result. It judges no candidate and changes no check: the
sixth check of MASTER-14C stays failed with 34.7 %. The third day is not opened by this file; what
is planned for it is written down first, in ``explain_eval``. Of the user's own days only shares
and counts are printed or kept."""

import itertools
import json
import math
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np

from research.ai import deviation as first
from research.ai import deviation2 as method
from research.ai import explain_core as core
from research.ai import own_three
from research.ai import own_training as own

offline, explain = core.offline, core.offline.explain
EVIDENCE = first.ROOT / "docs" / "evidence" / "master-14d"
WORKERS, SEED = 6, 20261228
OFFICE = tuple(offline.catalog.RECORDINGS)
THREE = np.array([core.bits(t) for t in itertools.combinations(range(core.WIDTH), 3)])
MOST = 700  # windows of one set for the exhaustive search, evenly spaced
type Json = dict[str, Any]


@cache
def personal() -> Any:
    return core.read((own_three.folder() / "model.json").read_bytes())


def tables() -> dict[str, Any]:
    return offline.tables()


@cache
def office(name: str) -> list[tuple[int, list[float]]]:
    return core.recording(name)


def day(number: int) -> list[Json]:
    """The entries of the user's day 1, 2 or 3."""
    known = own.entries()
    wanted = sorted({e["day"] for e in known})[number - 1]
    return [e for e in known if e["day"] == wanted]


def spread(cases: Sequence[Any], most: int = MOST) -> list[Any]:
    if len(cases) <= most:
        return list(cases)
    return [cases[int(i * len(cases) / most)] for i in range(most)]


def mixture_cases(table: Any, number: int) -> list[core.Case]:
    """Marked windows of a day's artificial mixtures, from the moment the malware is laid over."""
    fast, out = core.scorer(table), []
    for about in day(number):
        for case in own.load(about["id"], "mixtures"):
            rows, _ = method.judge(case["windows"])
            where = f"{case['malware']}+{case['later'] // 3600}h/{case['start']}"
            out += [c for c in core.marked(core.stretch(where, rows, fast), table.threshold)
                    if c.at >= case["start"]]  # fmt: skip
    return out


def office_cases(table: Any, names: Sequence[str] = OFFICE) -> list[core.Case]:
    fast = core.scorer(table)
    return [c for n in names
            for c in core.marked(core.stretch(n, office(n), fast), table.threshold)]  # fmt: skip


# ------------------------------------------------------------------------------- one marked window
def chosen(table: Any, rows: Any) -> tuple[list[int], list[tuple[list[float], list[float]]]]:
    seen = [(v, explain.parts(table, v)) for v in ([float(x) for x in w] for w in rows)]
    return [core.NAMES.index(c["name"]) for c in explain.tell(table, seen)], seen


def one(job: tuple[Any, core.Case, bool]) -> Json | None:
    """The explanation of a single window, as the old check tested it, and that of the minute, as
    the screen shows it; beside each the best that any choice of three inputs could reach."""
    table, case, search = job
    usual, out = core.level(table), {}
    for name, rows in (("window", case.minute[-1:]), ("minute", case.minute)):
        rise = core.Rise(table, rows, usual)
        if not rise.whole > 0:
            return None
        told, seen = chosen(table, rows)
        rng = np.random.default_rng((SEED, case.at % 2**31, len(case.where)))
        there = np.flatnonzero(~np.isnan(case.window))
        tries = np.array([core.bits(rng.choice(there, 3, replace=False)) for _ in range(20)])
        out[name] = {
            "named": float(rise.gone([core.bits(told)])[0]),
            "random": float(rise.gone(tries).mean()),
            "whole": rise.whole, "mean": rise.mean,
            "silentNamed": sum(all(math.isnan(v[i]) for v, _ in seen) for i in told),
        }  # fmt: skip
        if search:
            out[name]["best"] = float(rise.gone(THREE).max())
    return out


def mean(values: Sequence[float]) -> float | None:
    return round(float(np.mean(values)), 4) if len(values) else None


def over(table: Any, cases: Sequence[core.Case], pool: Any, search: bool = True) -> Json:
    some = spread(cases)
    found = [f for f in pool.map(one, [(table, c, search) for c in some], chunksize=8) if f]
    typical = float(np.median(ordinary(table)))
    out: Json = {"marked": len(cases), "looked": len(some), "usable": len(found)}
    for name in ("window", "minute"):
        rows = [f[name] for f in found]
        out[name] = {k: mean([r[k] for r in rows]) for k in ("named", "random")}
        if search:
            out[name]["best"] = mean([r["best"] for r in rows])
            out[name]["windowsWhereAnyThreeReachForty"] = mean([r["best"] >= 0.4 for r in rows])
        # How much of the rise is there in every ordinary window as well.
        out[name]["ordinaryPartOfTheRise"] = mean(
            [min(1.0, max(0.0, (typical - (r["mean"] - r["whole"])) / r["whole"])) for r in rows]
        )
        out[name]["silentInputNamed"] = sum(r["silentNamed"] for r in rows)
    out["windowItselfUnderTheThreshold"] = mean(
        [f["window"]["mean"] <= table.threshold for f in found])  # fmt: skip
    return out


# ------------------------------------------------------------------------------- the usual level
def training_rows() -> Any:
    return np.array([v for n in (1, 2) for e in day(n)
                     for _, v in method.judge(own.load(e["id"], "windows"))[0]])  # fmt: skip


@cache
def _ordinary(sha: str) -> Any:
    return core.scorer(personal())(training_rows())


def ordinary(table: Any) -> Any:
    """Single-window scores of ordinary traffic: the user's days, or the clean office recordings."""
    if table is personal() or table.id == "own":
        return _ordinary(table.id)
    fast = core.scorer(table)
    return np.concatenate([fast(np.array([v for _, v in office(n)])) for n in OFFICE[:2]])


def reference() -> Json:
    """Is a window with every input at its median an ordinary window?"""
    table = personal()
    level = float(core.scorer(table)(core.level(table)[None])[0])
    scores = ordinary(table)
    limit = table.threshold
    return {
        "scoreOfAllMediansOverTheThreshold": round(level / limit, 4),
        "ordinaryWindows": len(scores),
        "lowestMedianHighestOverTheThreshold": [
            round(float(np.quantile(scores, q)) / limit, 4) for q in (0, 0.5, 1)],
        "ordinaryWindowsBelowTheReference": round(float((scores < level).mean()), 4),
    }  # fmt: skip


def related() -> Json:
    """Rank agreement of the inputs over the user's first two days."""
    rows = training_rows()
    strong = []
    partner = [0.0] * core.WIDTH
    for i, j in itertools.combinations(range(core.WIDTH), 2):
        there = ~np.isnan(rows[:, i]) & ~np.isnan(rows[:, j])
        a, b = rows[there, i], rows[there, j]
        if len(a) < 200 or np.ptp(a) == 0 or np.ptp(b) == 0:
            continue
        rho = first.spearman(a.tolist(), b.tolist())
        for k in (i, j):
            partner[k] = max(partner[k], abs(rho))
        if abs(rho) >= 0.7:
            strong.append([core.NAMES[i], core.NAMES[j], round(rho, 2)])
    return {"pairsOverSeventy": sorted(strong, key=lambda p: -abs(p[2])),
            "inputsWithSuchAPartner": sum(p >= 0.7 for p in partner), "of": core.WIDTH}  # fmt: skip


def foreign() -> Json:
    """How far the clean office recordings lie outside what the personal model has seen."""
    rows = training_rows()
    low, high = np.nanquantile(rows, 0.01, axis=0), np.nanquantile(rows, 0.99, axis=0)

    def outside(x: Any) -> Any:
        return (x < low) | (x > high)  # a silent input is not outside

    clean = np.array([v for n in OFFICE[:2] for _, v in office(n)])
    third = {n: float(outside(clean)[:, i].mean()) for i, n in enumerate(core.NAMES)}
    middle = {n: [round(float(np.nanmedian(x[:, i])), 3) for x in (rows, clean)]
              for i, n in enumerate(core.NAMES)}  # fmt: skip
    top = sorted(third, key=lambda n: -third[n])[:8]
    return {
        "inputsOutsideTheOwnRangePerWindow": {
            "ownTraining": round(float(outside(rows).sum(1).mean()), 2),
            "cleanOffice": round(float(outside(clean).sum(1).mean()), 2)},
        "mostForeign": [{"input": n, "shareOutside": round(third[n], 3),
                         "medianOwnAndOffice": middle[n]} for n in top],
    }  # fmt: skip


def run() -> Json:
    table = personal()
    fast = core.scorer(table)
    cases = office_cases(table)
    with ProcessPoolExecutor(WORKERS) as pool:
        sets: Json = {
            "personalOnOffice": over(table, cases, pool),
            "personalOnOwnSecondDay": over(table, mixture_cases(table, 2), pool),
        }
        for name, other in tables().items():
            sets[f"office-{name}"] = over(other, office_cases(other), pool,
                                          search=other.family == "isolation_forest")  # fmt: skip
    clean = {n: core.stretch(n, office(n), fast) for n in OFFICE[:2]}
    return {
        "schema": "agnobet-explain-audit-v1",
        "note": "Seen data, taken apart to understand a kept result. The sixth check of MASTER-14C "
                "stays failed; nothing here is a test.",
        "fastScoreDiffersAtMost": max(core.same(table, fast, s.rows) for s in clean.values()),
        "sixthCheckAgain": offline_again(), "sets": sets, "reference": reference(),
        "relatedInputs": related(), "officeIsForeign": foreign(),
        "cleanOfficeMarked": {n: [int((s.means > table.threshold).sum()),
                                  int((~np.isnan(s.means)).sum())] for n, s in clean.items()},
    }  # fmt: skip


def offline_again() -> Json:
    """The kept numbers of the sixth check, from the kept code, not from the fast copy."""
    from research.ai import research_permit

    return research_permit.explanation((own_three.folder() / "model.json").read_bytes())


def keep(name: str, value: Json) -> Path:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    path: Path = EVIDENCE / name
    path.write_text(first.text(value), encoding="utf-8", newline="\n")
    return path


JOBS: dict[str, tuple[str, Callable[[], Json]]] = {"run": ("explain-audit.json", run)}


def main(arguments: Sequence[str]) -> None:
    if len(arguments) != 1 or arguments[0] not in JOBS:
        raise SystemExit(__doc__)
    name, job = JOBS[arguments[0]]
    found = job()
    keep(name, found)
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
