"""MASTER-13. Counted again after the results were known; nothing is fitted or chosen here.

    python -m research.ai.three_after       writes docs/evidence/master-13/three-after.json

The experiment called a model's mark "also said by the rules" when it fell anywhere inside a rule's
evidence. The evidence of the rule for regular connections reaches back for hours, so false marks
of a model looked shared with a rule that said nothing at that time. Here only the moment in which
a rule spoke counts (60 s on both sides). The files the experiment kept are scored again with the
product's own reader, which also checks them against the kept results.
"""

import json
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from typing import Any

from research.ai import deviation as first
from research.ai import deviation2 as second
from research.ai import deviation_mix as mix
from research.ai import three, three_data, three_models
from research.ai.resources import require

RESULT = three.EVIDENCE / "three-after.json"
METHODS = ("isolation_forest", "autoencoder", "robust", "linear_reconstruction")


def files() -> Iterator[tuple[str, int, str, str]]:
    """(method, seed, computer, file) of every model whose clean Friday is counted."""
    for letter in three_data.LATER:
        for name in METHODS:
            seeds = three_models.SEEDS if name in METHODS[:2] else three_models.SEEDS[:1]
            for seed in seeds:
                yield name, seed, letter, f"{name}-{letter}-{seed}"
        for family in (*mix.FAMILIES, "none"):
            for seed in three_models.SEEDS:
                yield f"lightgbm/{family}", seed, letter, f"lightgbm-without-{family}-{seed}"


def count(job: tuple[str, int, str, str]) -> dict[str, Any]:
    name, seed, letter, file = job
    table = three_models.read((three_data.store() / "models" / f"{file}.json").read_bytes())
    rows = three.usable("friday", letter)
    spent, scores = [], []
    for _, values in rows:
        begun = time.perf_counter()
        scores.append(table.score(values))
        spent.append((time.perf_counter() - begun) * 1000)
    scored = second.minute([t for t, _ in rows], scores)
    calm = [t for t, s in scored if s > table.threshold and three.clean(t, letter)]
    begin, end = three.span_of(letter)
    signals = [s for s in three_data.friday(letter)["signals"]
               if three.clean(s["to"], letter)]  # fmt: skip
    spoken = three.trial.rule_periods(signals, begin, end - begin)
    marks = three.periods(calm, begin)
    ordered = sorted(spent)
    return {
        "method": name, "seed": seed, "device": letter, "flagged": len(calm),
        "beside": three.trial.compare(marks, spoken),
        "scoreMs": [round(ordered[int(q * len(ordered))], 4) for q in (0.5, 0.95)],
        "bytes": (three_data.store() / "models" / f"{file}.json").stat().st_size,
    }  # fmt: skip


def controls(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Every control half hour of the six later computers: who marked it, and what lies beneath."""
    out = []
    for r in result["own"]:
        if r["device"] in three_data.LATER:
            for run in r["runs"]:
                name = {"method": r["method"], "seed": run["seed"]}
                out += [c | name for c in run["cases"] if c["malware"] is None]
    for r in result["labelled"]:
        name = {"method": f"{r['method']}/{r['leftOutFamily'] or 'none'}", "seed": r["seed"]}
        for d in r["devices"].values():
            out += [c | name for c in d["cases"] if c["malware"] is None]
    keep = ("method", "seed", "device", "segment", "flagged", "botWindowsBeneath")
    return [{k: c[k] for k in keep} for c in out if c["flagged"] >= three.NOTICED]


def bots(result: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Publisher-labelled bot windows against clean windows, all computers and seeds together."""
    out: dict[str, Counter[str]] = {}
    for r in result["own"]:
        for run in r["runs"]:
            if run["bot"] and r["device"] in three_data.LATER:
                out.setdefault(r["method"], Counter()).update(run["bot"]["confusion"])
    for r in result["labelled"]:
        if r["leftOutFamily"] is None:
            for d in r["devices"].values():
                if d["bot"]:
                    out.setdefault(r["method"], Counter()).update(d["bot"]["confusion"])
    return {k: dict(v) for k, v in out.items()}


def main() -> None:
    require(three_data.store(), three_data.MIN_RAM, three_data.MIN_DISK)
    result = json.loads(three.RESULT.read_text(encoding="utf-8"))
    kept = {(r["method"], run["seed"], r["device"]): run["clean"]["flagged"]
            for r in result["own"] for run in r["runs"]}  # fmt: skip
    kept |= {(f"lightgbm/{r['leftOutFamily'] or 'none'}", r["seed"], x): d["clean"]["flagged"]
             for r in result["labelled"] if r["method"] == "lightgbm"
             for x, d in r["devices"].items()}  # fmt: skip
    with ProcessPoolExecutor(three.WORKERS) as pool:
        rows = list(pool.map(count, files(), chunksize=4))
    wrong = [r for r in rows if kept[r["method"], r["seed"], r["device"]] != r["flagged"]]
    if wrong:
        raise SystemExit(f"{len(wrong)} files do not give the kept result")
    totals: dict[str, Counter[str]] = {}
    for r in rows:
        totals.setdefault(f"{r['method']} {r['seed']}", Counter()).update(r["beside"])
    hours = result["decision"]["own"]["later"]["robust"][0]["summary"]["cleanHours"]
    out = {
        "schema": "agnobet-three-after-v1", "id": three.ID, "after": "the results were known",
        "cleanHours": hours, "filesGiveTheKeptResult": len(rows),
        "beside": {k: dict(v) | {"onlyModelPerHour": round(v["onlyModel"] / hours, 4)}
                   for k, v in totals.items()},
        "markedControls": controls(result), "botWindows": bots(result),
        "cost": {m: {"p50ms": max(r["scoreMs"][0] for r in rows if r["method"] == m),
                     "p95ms": max(r["scoreMs"][1] for r in rows if r["method"] == m),
                     "largestFileBytes": max(r["bytes"] for r in rows if r["method"] == m)}
                 for m in dict.fromkeys(r["method"] for r in rows)},
    }  # fmt: skip
    RESULT.write_text(first.text(out), encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k != "markedControls"}, indent=1))
    print(Counter((c["method"].split("/")[0], c["device"], c["segment"], c["botWindowsBeneath"])
                  for c in out["markedControls"]))  # fmt: skip


if __name__ == "__main__":
    main()
