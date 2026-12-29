"""MASTER-14B, after a source was evaluated once. How many attack periods do the eight rules notice
when only the moment counts at which a rule spoke, and how many would they notice by chance?

    python -m research.ai.independent_after <id>

``independent_eval`` counts an alert for every attack that falls into the alert's evidence, and the
evidence of a beacon can be hours long. This describes the kept result and decides nothing: the
three methods are made again as the plan says, have to notice exactly what the kept result says, and
are then set beside the rules' moments. Written after the first source was seen (27 December 2026)
and before the second.
"""

import json
import random
import sys
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from typing import Any

from research.ai import deviation as first
from research.ai import independent_eval as single
from research.ai import three_models as models
from research.ai.independent import need

type Json = dict[str, Any]
SHIFTS, SEED = 1000, 20261227


def spoken(episode: Json, signal: Json) -> bool:
    """The rule spoke while the attack went on, or within a minute after it."""
    return bool(episode["from"] < signal["to"] <= episode["to"] + single.JOIN)


def evidence(episode: Json, signal: Json) -> bool:
    """The way of the evaluation: anywhere in the alert's evidence."""
    return bool(signal["from"] < episode["to"] and signal["to"] > episode["from"])


def noticed(episodes: Sequence[Json], signals: Sequence[Json],
            how: Callable[[Json, Json], bool]) -> list[bool]:  # fmt: skip
    return [any(how(e, s) for s in signals) for e in episodes]


def by_chance(episodes: Sequence[Json], signals: Sequence[Json], how: Callable[[Json, Json], bool],
              begin: float, length: float) -> Json:  # fmt: skip
    """The same alerts, all moved around the recording by one random time, again and again."""
    rng, got = random.Random(SEED), []  # noqa: S311 - repeatable, not a secret
    for _ in range(SHIFTS):
        by = rng.uniform(0, length)
        moved = []
        for s in signals:
            to = begin + (s["to"] - begin + by) % length
            moved.append({"from": to - (s["to"] - s["from"]), "to": to})
        got.append(sum(noticed(episodes, moved, how)))
    real = sum(noticed(episodes, signals, how))
    return {
        "noticed": real, "ofEpisodes": len(episodes),
        "byChanceMean": round(sum(got) / SHIFTS, 2),
        "shareOfShiftsAtLeastAsGood": round(sum(g >= real for g in got) / SHIFTS, 3),
    }  # fmt: skip


def again(rows: Sequence[Any], result: Json) -> Iterator[tuple[str, int, Any, single.Part, Json]]:
    """Every run of the three candidates, on the stretch its decision was made on."""
    train, test, _ = single.split(rows)
    whole, part = single.Part(rows), single.Part(test)
    kept = {(n, r["seed"]): r for n in single.CANDIDATES
            for r in result["metrics"]["methods"][n]["runs"]}  # fmt: skip
    for (name, seed), run in kept.items():
        if name == "lightgbm":
            table = models.read(single.opened(result["frozen"][str(seed)]))
            told = run.get("wholeRecording", run)["episodes"]
            yield name, seed, table, whole if "wholeRecording" in run else part, told
        else:
            yield name, seed, single.fitted(train, name, seed)[0], part, run["episodes"]


def beside(rows: Sequence[Any], result: Json, signals: Sequence[Json]) -> list[Json]:
    out = []
    for name, seed, table, part, kept in again(rows, result):
        scored = single.minutes(part.usable, table.score)
        told, seen = single.by_model(part, scored, table.threshold)
        need(single.as_json(told) == kept, "not_the_kept_result")
        rules = [{"noticed": hit} for hit in noticed(part.episodes, signals, spoken)]
        hits = [t for t, s in scored if s > table.threshold]
        out.append({"model": name, "seed": seed, "episodes": len(part.episodes),
                    **single.added(part, seen, rules, hits, [])["episodes"]})  # fmt: skip
    return out


def describe(name: str) -> Json:
    where = single.paths(name)["evidence"]
    need(where.exists(), "not_evaluated_yet")
    result, kept = json.loads(where.read_text("utf-8")), single.prepared(name)
    rows = single.rows_of(kept)
    part = single.Part(rows)
    begin = part.rows[0].start
    length = part.rows[-1].start + single.WINDOW - begin
    signals = [s for s in kept["signals"] if s["decision"] in single.trial.SPOKEN]
    kinds: dict[str, list[int]] = {}
    for e, hit in zip(part.episodes, noticed(part.episodes, signals, spoken), strict=True):
        row = kinds.setdefault(e["kind"], [0, 0])
        row[0] += hit
        row[1] += 1
    lasting = sorted(e["to"] - e["from"] for e in part.episodes)
    proof = sorted(s["to"] - s["from"] for s in signals)
    return {
        "schema": "agnobet-independent-after-v1", "id": name, "shifts": SHIFTS, "seed": SEED,
        "note": "Whole recording. Description only; the single result and its decisions stand.",
        "hours": round(length / 3600, 2), "alerts": len(signals),
        "alertsByDetector": dict(sorted(Counter(s["detector"] for s in signals).items())),
        "evidenceSeconds": {"median": round(proof[len(proof) // 2]), "longest": round(proof[-1])}
        if proof else None,
        "episodeSeconds": {"median": round(lasting[len(lasting) // 2]),
                           "longest": round(lasting[-1])} if lasting else None,
        "spokenDuringTheAttack": by_chance(part.episodes, signals, spoken, begin, length),
        "spokenByKind": kinds,
        "attackInsideTheEvidence": by_chance(part.episodes, signals, evidence, begin, length),
        "modelsBesideTheMoment": beside(rows, result, signals),
    }  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    if len(arguments) != 1:
        raise SystemExit(__doc__)
    told = describe(arguments[0])
    path = single.evidence() / f"independent-{arguments[0]}-after.json"
    path.write_text(first.text(told), encoding="utf-8", newline="\n")
    print(json.dumps(told, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
