"""MASTER-14A, after the single test. What the third day looked like, beside the rules and the days
before. It describes; the decision of ``own_three evaluate`` is read here and never changed.

    python -m research.ai.own_after rules      the eight rules on the same packets and mixtures
    python -m research.ai.own_after describe   the days side by side, and the model beside the rules

Written after the decision was known and before any number below was. The three office models are
secondary: they learned another network, their thresholds stay as they were, and nothing about
them is decided on one person's day. Only counts and shares are printed or kept."""

import json
import math
import shutil
import sys
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from ipaddress import ip_address
from typing import Any

from research.ai import deviation as first
from research.ai import deviation2 as method
from research.ai import deviation_mix as mix
from research.ai import own_three, three_data, three_models
from research.ai import own_training as own
from research.ai import shadow_offline as offline
from research.ai.features2 import FEATURES

type Json = dict[str, Any]


def tested() -> tuple[Json, Any, Json, list[Json]]:
    """The candidate, its one result and the day it was tested on."""
    kept = own_three.folder() / "result.json"
    if not kept.is_file():
        raise SystemExit("the single test comes first: python -m research.ai.own_three evaluate")
    result = json.loads(kept.read_text("utf-8"))
    if result["status"] != "TESTED_ONCE":
        raise SystemExit("the third day was not tested")
    about, table = own_three.frozen()
    chosen, _ = own_three.new_day(table, about["lastTrainingDay"])
    return about, table, result, chosen


def rules() -> Json:
    """As ``own_three.rules`` did for the second day; finished parts are kept if it is stopped."""
    out: Json = {}
    for about in tested()[3]:
        kept = own.store() / about["id"]
        if (kept / "rules.json.gz").is_file():
            out[f"part-{len(out) + 1}"] = "already there"
            continue
        run = own_three.recording(about["id"])
        note = json.loads((run / own.NOTE).read_text(encoding="utf-8-sig"))
        host, paths = str(ip_address(note["address"])), own.files(run)
        zero, parts = own_three.beginning(paths, host), kept / "rules-parts"
        parts.mkdir(exist_ok=True)
        todo: dict[str, tuple[Any, Any]] = {"day": (own_three._day, (paths, host))}
        for start in own.starts(0, about["seconds"]):
            for family in (None, *mix.FAMILIES):
                todo[f"{start}-{family}"] = (own_three._segment, (paths, host, zero, start, family))
        left = {n: j for n, j in todo.items() if not (parts / f"{n}.json.gz").is_file()}
        with ProcessPoolExecutor(own.workers(paths, about["seconds"])) as pool:
            running = {pool.submit(work, job): name for name, (work, job) in left.items()}
            for done in as_completed(running):
                three_data._write(parts / f"{running[done]}.json.gz", done.result())
                print(f"{running[done]} done", file=sys.stderr, flush=True)
        found = {n: own.load(about["id"], f"rules-parts/{n}") for n in todo}
        day: Any = found.pop("day")
        cases = [case for part in found.values() for case in part]
        same = day["windows"] == own.load(about["id"], "windows") and day["zero"] == zero
        three_data._write(kept / "rules.json.gz", {
            "signals": day["signals"], "cases": cases, "errors": day["errors"],
            "sameWindows": same})  # fmt: skip
        shutil.rmtree(parts)  # this run's own parts, now in one file
        alerted = Counter(s["detector"] for s in day["signals"] if s["decision"] == "alerted")
        out[f"part-{len(out) + 1}"] = {
            "sameWindowsAsSummary": same, "cases": len(cases), "errors": day["errors"],
            "alerts": dict(alerted)}  # fmt: skip
    return out


def middle(values: Sequence[float], q: float) -> float | None:
    ordered = sorted(v for v in values if v == v)
    return round(ordered[min(len(ordered) - 1, int(q * len(ordered)))], 4) if ordered else None


SHOWN = ("packets_per_second", "remote_hosts", "attempt_targets_1m", "active_flows")


def traffic(chosen: Sequence[Json], table: Any) -> Json:
    """How busy a day was, and how near the candidate's score came to its limit."""
    seen: dict[str, list[float]] = {name: [] for name in SHOWN}
    ratio: list[float] = []
    for about in chosen:
        raw = own.load(about["id"], "windows")
        for row in raw:
            for name in SHOWN:
                value = row["values"][FEATURES.index(name)]
                if type(value) in (int, float) and math.isfinite(value):
                    seen[name].append(float(value))
        rows, _ = method.judge(raw)
        day = method.minute([t for t, _ in rows], [table.score(v) for _, v in rows])
        ratio += [s / table.threshold for _, s in day]
    return {
        "hours": round(sum(e["seconds"] for e in chosen) / 3600, 2),
        "windows": sum(e["windows"] for e in chosen), "usable": sum(e["usable"] for e in chosen),
        "median": {k: middle(v, 0.5) for k, v in seen.items()},
        "p95": {k: middle(v, 0.95) for k, v in seen.items()},
        "scoreOverLimit": {"median": middle(ratio, 0.5), "p99": middle(ratio, 0.99),
                           "highest": round(max(ratio), 4)},
        "marked": sum(r > 1 for r in ratio), "scored": len(ratio),
        "withinTenPercentOfTheLimit": sum(0.9 < r <= 1 for r in ratio),
    }  # fmt: skip


def upper(marked: int, of: int) -> float:
    """One-sided 95 % upper bound of a share (Clopper-Pearson), by halving."""
    low, high = marked / of, 1.0
    for _ in range(60):
        p = (low + high) / 2
        at_most = sum(math.comb(of, k) * p**k * (1 - p) ** (of - k) for k in range(marked + 1))
        low, high = (p, high) if at_most > 0.05 else (low, p)
    return round(high, 4)


def by_rules(chosen: Sequence[Json]) -> Json:
    """For each laid-over malware: half hours in which the eight rules added an alert, of all."""
    out: dict[str, list[int]] = {}
    for about in chosen:
        cases = own.load(about["id"], "rules")["cases"]
        alone = {c["start"]: c["alerts"] for c in cases if c["malware"] is None}
        for case in (c for c in cases if c["malware"] is not None):
            kept = out.setdefault(f"{case['malware']}+{case['later'] // 3600}h", [0, 0])
            kept[0] += case["alerts"] > alone[case["start"]]
            kept[1] += 1
    return dict(sorted(out.items()))


def describe() -> Json:
    about, table, result, chosen = tested()

    def own_score(lines: Sequence[list[float]]) -> list[float]:
        return [table.score(v) for v in lines]

    days = sorted({e["day"] for e in own.entries()})
    by = {d: [e for e in own.entries() if e["day"] == d] for d in days}
    out: Json = {
        "id": about["id"], "decision": result["decision"]["result"],
        "days": {f"day-{n}": {"trained": d <= about["lastTrainingDay"], **traffic(by[d], table)}
                 for n, d in enumerate(days, 1)},
        "upperBoundOfCleanHalfHoursMarked": upper(*result["measured"]["cleanHalfHoursNoticed"]),
        "noticedByTheModel": dict(sorted(result["measured"]["noticed"].items())),
        "noticedByTheRules": by_rules(chosen),
        "besideTheRules": own_three.beside(own_score, table.threshold, chosen),
        "office": [],
    }  # fmt: skip
    for name, item in offline.catalog.MODELS.items():
        other = three_models.read(offline.catalog.opened("models", item))

        def score(lines: Sequence[list[float]], t: Any = other) -> list[float]:
            return [t.score(v) for v in lines]

        m = own.measure(score, other.threshold, chosen)
        out["office"].append({
            "model": name, **{k: m[k] for k in ("flaggedShare", "episodesPerHour",
                                                "cleanHalfHoursNoticed", "noticed")},
            "besideTheRules": own_three.beside(score, other.threshold, chosen)})  # fmt: skip
    path = own.store() / "result-m14.json"
    path.write_text(first.text(out), encoding="utf-8", newline="\n")
    return out


def main(arguments: Sequence[str]) -> None:
    jobs = {"rules": rules, "describe": describe}
    if len(arguments) != 1 or arguments[0] not in jobs:
        raise SystemExit(__doc__)
    print(json.dumps(jobs[arguments[0]](), indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
