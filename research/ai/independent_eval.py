"""MASTER-14B. Three frozen methods and V1's eight rules on one independent labelled source, once.

    python -m research.ai.independent_eval template        writes the conditions, before any data
    python -m research.ai.independent_eval prepare <id>    windows, labels, rules; tells no result
    python -m research.ai.independent_eval plan <id>       writes the plan of this source
    python -m research.ai.independent_eval evaluate <id>   once, only with the plan committed
    python -m research.ai.independent_eval report <id>     writes the table again from the result

What is asked and what counts as passed is in ``method()`` and was written before a source was
there. LightGBM is scored as it was frozen in MASTER-13. The isolation forest, the autoencoder and
their references learn the computer's own traffic, so they are fitted by the same recipe on its
earliest clean time; everything is then judged on what comes at least ``GUARD`` seconds later.

A number that cannot be measured is ``null`` with a reason. A source here is one computer: it can
refuse a method, and it can never accept one alone.
"""

import gzip
import hashlib
import json
import math
import random
import re
import sys
import time
from bisect import bisect_left
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from importlib import import_module
from pathlib import Path
from statistics import median
from typing import Any

from research.ai import acceptance, external, independent, iot23, three_data
from research.ai import deviation as first
from research.ai import deviation2 as second
from research.ai import independent_report as table_of
from research.ai import three_models as models
from research.ai.independent import Row, Unfit, need
from research.ai.resources import guarded

trial: Any = import_module("ai_trial")
SCHEMA, ID = "agnobet-independent-result-v1", "m14-independent-1"
GUARD, WINDOW, JOIN = second.GUARD, 10, first.EPISODE_GAP
HALF_HOUR, FULL = 1800, 150  # a clean half hour counts with at least 150 of its 180 scores
TRAIN_LEAST, TRAIN_MOST, TRAIN_SHARE = 1000, 8640, 1 / 3  # clean windows; 8640 are one day
NOTICED, SENSITIVITY = second.NOTICED, (1, 3, 6)
# Too few of something is "not measurable". These only make passing harder than in MASTER-13.
LEAST = {"windowsOfAClass": 30, "episodes": 5, "cleanHalfHours": 10, "episodesInAGroup": 5}
COVERAGE = 0.8  # share of malicious windows that must have a score
LIMITS = second.LIMITS
RESAMPLES, BLOCK = 1000, 1800
CANDIDATES = ("lightgbm", "isolation_forest", "autoencoder")
REFERENCE = {"lightgbm": "target_count", "isolation_forest": "robust", "autoencoder": "robust"}
OWN = ("isolation_forest", "autoencoder", "robust", "linear_reconstruction")
CODE = (
    "independent_eval.py", "independent.py", "three_models.py", "deviation2.py", "deviation.py",
    "iot23.py", "fast.py", "features2.py", "features.py", "sensor.py",
)  # fmt: skip
PRODUCT = ("ai_trial.py", "ai_trial_models.py", "ai_deviation.py", "ai_shadow_models.py",
           "live_ids.py", "live_alerts.py", "capture.py")  # fmt: skip
EXTRACTION = (
    ("independent.py", "deviation2.py", "iot23.py", "fast.py", "features2.py", "features.py",
     "sensor.py"),
    ("ai_trial.py", "live_ids.py", "live_alerts.py", "capture.py"),
)  # fmt: skip
type Json = dict[str, Any]
type Marks = list[tuple[int, float]]


def evidence() -> Path:
    return external.ROOT / "docs" / "evidence" / "master-14"


def template_path() -> Path:
    return evidence() / "independent-plan-template.json"


def paths(name: str) -> dict[str, Path]:
    need(bool(independent.ID.fullmatch(name)), "source_json_identity")
    local = independent.store().parent / "independent-results" / name
    return {
        "plan": evidence() / f"independent-{name}-plan.json",
        "evidence": evidence() / f"independent-{name}-result.json",
        "report": evidence() / f"independent-{name}-report.md",
        "prepared": local / "prepared.json.gz", "begun": local / "begun.json",
        "result": local / "result.json",
    }  # fmt: skip


# ------------------------------------------------------------------------------------ what is asked
def method() -> Json:
    """Everything that is fixed before a source is seen. It names no file and no computer."""
    return {
        "schema": "agnobet-independent-plan-v1", "id": ID,
        "candidates": list(CANDIDATES), "references": REFERENCE | {"allOwn": list(OWN[2:])},
        "seeds": list(models.SEEDS), "inputs": list(models.NAMES),
        "score": {"meanOverSeconds": second.KEEP_SECONDS, "leastWindows": second.KEEP_LEAST},
        "lightgbm": "frozen in MASTER-13 with all five families; no fit, no new threshold; judged "
                    "on the whole recording, compared on the test part of the others",
        "own": {
            "trainsOn": "the computer's earliest clean usable windows",
            "leastWindows": TRAIN_LEAST, "mostWindows": TRAIN_MOST,
            "shareOfCleanWindows": round(TRAIN_SHARE, 4), "guardSeconds": GUARD,
            "threshold": {"blocks": second.BLOCKS, "flagShare": second.FLAG_SHARE,
                          "from": "training part only, each block by a model that did not see it"},
            "forest": second.FOREST, "autoencoder": models.AUTOENCODER,
        },
        "labels": {
            "malicious": "a window with a packet of a flow the publisher calls malicious",
            "benign": "every labelled packet benign, none unknown, none without a label",
            "unknown": "counted, never benign, never judged",
            "aScoreIsBenign": "when every window of its minute is benign",
            "cleanTime": f"benign windows at least {GUARD} s away from a malicious one",
        },
        "episode": {"joinSeconds": JOIN, "noticedWindows": NOTICED, "sensitivity": SENSITIVITY},
        "rulesBeside": "an alert counts for an episode when its evidence overlaps it (kind to the "
                       "rules); shadow and kept-back signals do not count",
        "least": LEAST, "coverageOfMaliciousWindows": COVERAGE,
        "limits": {k: LIMITS[k] for k in ("devices", "medianShare", "medianEpisodesPerHour",
                                          "spearman", "controlNoticedShare", "silentRuleNoticed",
                                          "silentRuleAlerts")},
        "conditions": {
            "K1": "at least six independent computers; one source never meets it",
            "K2": "marked share of clean scores <= 2 % and false alarms <= 2 an hour of clean time",
            "K3": "rank agreement between seeds >= 0.90",
            "K4": "needs other computers of the same source; null with one",
            "K5": "at most 10 % of the clean half hours marked (K5b is the same here)",
            "K6": "a kind of attack that the rules meet in <= 20 % of its episodes, noticed in "
                  ">= 80 %",
            "K7": "more episodes noticed than by the plain reference",
            "A1": "autoencoder: more episodes than linear, not fewer than the forest",
            "A2": "autoencoder: not more marked clean half hours than the forest",
            "N1": "enough labelled windows, episodes and clean half hours (least)",
            "N2": "enough malicious windows with a score (coverage)",
        },
        "everySeedMustMeetThem": True,
        "evenIfItPasses": "no live use; more independent computers and the user's decision first",
    }  # fmt: skip


def as_json(value: Any) -> Any:
    return json.loads(first.text(value))


def committed_json(path: Path, code: str) -> tuple[Any, str]:
    """The file as Git's last commit holds it, unchanged in the folder, and its digest."""
    need(path.is_file() and external.committed(path), code)
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


# ------------------------------------------------------------------------------------ frozen models
def frozen() -> dict[int, Json]:
    """LightGBM of MASTER-13 by seed: the file's digest from the committed result, not from the
    folder in which the file lies, and the reference's threshold."""
    kept, _ = committed_json(
        external.ROOT / "docs/evidence/master-13/three-results.json", "frozen_models_not_committed"
    )
    rows = [r for r in kept["labelled"] if r["leftOutFamily"] is None]
    limit = next(r["threshold"] for r in rows if r["method"] == "target_count")
    return {r["seed"]: r["model"] | {"targetCountThreshold": limit}
            for r in rows if r["method"] == "lightgbm"}  # fmt: skip


def opened(pin: Json) -> bytes:
    path = three_data.store() / "models" / f"{pin['name']}.json"
    need(path.is_file(), "frozen_model_missing")
    raw = path.read_bytes()
    need(len(raw) == pin["bytes"] and models.digest(raw) == pin["sha256"], "frozen_model_changed")
    return raw


class TargetCount:
    """The reference without training: addresses tried in the last minute."""

    def __init__(self, threshold: float) -> None:
        self.threshold = threshold

    def score(self, values: Sequence[float]) -> float:
        return values[models.TARGETS]


# ------------------------------------------------------------------------------------------ leakage
def known_digests() -> set[str]:
    """Every digest this repository has written down, and the local list of the IoT-23 files."""
    folder = external.ROOT / "docs" / "evidence"
    texts = [p.read_text("utf-8", "replace") for p in sorted(folder.rglob("*.json"))
             if not p.name.startswith("independent-")]  # fmt: skip
    manifest = iot23.store() / "manifest.json"
    if manifest.is_file():
        texts.append(manifest.read_text("utf-8"))
    return {d for text in texts for d in re.findall(r"\b[0-9a-f]{64}\b", text)}


def trained_windows() -> set[tuple[float, ...]] | None:
    """The windows LightGBM was fitted on; None when that data is not on this computer."""
    from research.ai import deviation_mix, three

    try:
        rows = three.labelled(three_data.DEVELOPMENT, deviation_mix.FAMILIES)["x"]
    except OSError:
        return None
    return {fingerprint(v) for v in rows if busy(v)}


def busy(values: Sequence[float]) -> bool:
    """At least 20 packets: two such windows are not equal in 22 numbers by accident."""
    return values[0] >= math.log1p(2)


def fingerprint(values: Sequence[float]) -> tuple[float, ...]:
    return tuple(-1.0 if v != v else v for v in values)


def no_leak(train: Sequence[Row], test: Sequence[Row]) -> Json:
    """The two parts of one recording: refused, not reported, when they touch."""
    need(all(r.label == "benign" and r.values is not None for r in train), "training_not_clean")
    if train and test:
        gap = min(r.start for r in test) - max(r.start for r in train) - WINDOW
        need(gap >= GUARD, "training_not_before_test")
        need(not {r.start for r in train} & {r.start for r in test}, "window_in_both_parts")
    return {"trainWindows": len(train), "testWindows": len(test),
            "secondsBetween": gap if train and test else None}  # fmt: skip


def copied(test: Sequence[Row], known: set[tuple[float, ...]] | None) -> Json:
    if known is None:
        return {"copies": None, "why": "training_data_not_on_this_computer"}
    seen = [fingerprint(r.values) for r in test if r.values is not None and busy(r.values)]
    copies = sum(v in known for v in seen)
    need(copies <= 0.01 * len(seen), "test_windows_known_from_training")
    return {"compared": len(seen), "copies": copies, "why": None}


# --------------------------------------------------------------------------------------- the parts
def far_from(bad: Sequence[int], at: int) -> bool:
    i = bisect_left(bad, at)
    return all(abs(b - at) >= GUARD for b in bad[max(0, i - 1) : i + 1])


def split(rows: Sequence[Row]) -> tuple[list[Row], list[Row], str | None]:
    """(training part, test part, why there is no training). Decided by the labels and the clock
    alone; no score is known here."""
    bad = sorted(r.start for r in rows if r.label == "malicious")
    calm = [r for r in rows
            if r.label == "benign" and r.values is not None and far_from(bad, r.start)]  # fmt: skip
    count = min(TRAIN_MOST, max(TRAIN_LEAST, int(TRAIN_SHARE * len(calm))))
    if len(calm) <= count:
        return [], list(rows), "too_little_clean_time_to_train"
    train = calm[:count]
    edge = train[-1].start + WINDOW + GUARD
    test = [r for r in rows if r.start >= edge]
    return (train, test, None) if test else ([], list(rows), "nothing_left_to_test")


def together(starts: Iterable[int]) -> list[tuple[int, int]]:
    """Windows at most a minute apart as periods (begin, end)."""
    out: list[tuple[int, int]] = []
    for at in sorted(starts):
        if out and at - (out[-1][1] - WINDOW) <= JOIN:
            out[-1] = (out[-1][0], at + WINDOW)
        else:
            out.append((at, at + WINDOW))
    return out


class Part:
    """One stretch of the recording with everything the labels say about it. No score is here."""

    def __init__(self, rows: Sequence[Row]) -> None:
        self.rows = list(rows)
        self.usable = [r for r in rows if r.values is not None]
        self.label = {r.start: r.label for r in rows}
        bad = sorted(r.start for r in rows if r.label == "malicious")
        self.bad = bad
        self.clean = {r.start for r in rows if r.label == "benign" and far_from(bad, r.start)}
        self.hours = len(self.clean) * WINDOW / 3600
        kinds = {r.start: safe(r.kind) for r in rows if r.label == "malicious"}
        self.episodes: list[Json] = [
            {"from": a, "to": b,
             "kind": Counter(kinds[t] for t in bad[bisect_left(bad, a) : bisect_left(bad, b)])
             .most_common(1)[0][0]}
            for a, b in together(bad)
        ]  # fmt: skip

    def counts(self) -> Json:
        every, used = Counter(self.label.values()), Counter(r.label for r in self.usable)
        why: dict[str, Counter[str]] = {}
        for r in self.rows:
            if r.why is not None:
                why.setdefault(r.label, Counter())[r.why] += 1
        return {
            "windows": dict(sorted(every.items())), "usable": dict(sorted(used.items())),
            "notUsable": {k: dict(sorted(v.items())) for k, v in sorted(why.items())},
            "cleanHours": round(self.hours, 3), "episodes": len(self.episodes),
            "episodesByKind": dict(sorted(Counter(e["kind"] for e in self.episodes).items())),
        }  # fmt: skip


def safe(kind: str | None) -> str:
    """The publisher's word for an attack, unless it could hold an address."""
    word = (kind or "malicious").strip()
    plain = re.fullmatch(r"[A-Za-z][\w .:/+-]{0,59}", word)
    return word if plain and not re.search(r"\d+\.\d+\.\d+", word) else "malicious"


# ------------------------------------------------------------------------------------------ numbers
class Told(dict[str, Any]):
    """Numbers, and for each one that is missing the reason in ``why``."""

    def put(self, name: str, value: Any, why: str | None = None) -> None:
        self[name] = None if why else value
        if why:
            self.setdefault("why", {})[name] = why


def ratio(part: float, whole: float) -> float:
    return round(part / whole, 5)


def minutes(rows: Sequence[Row], score: Callable[[Sequence[float]], float | None]) -> Marks:
    """The score a person would have seen: the product's own mean of the last minute."""
    kept, out = models.product.Minute(), []
    for r in rows:
        value = score(r.values or ())
        if value is None:
            continue
        need(math.isfinite(value), "score_not_finite")
        mean = kept.add(r.start, value)
        if mean is not None:
            out.append((r.start, mean))
    return out


def by_window(part: Part, scored: Marks, limit: float) -> Json:
    """Precision and its relatives over ten-second windows. A score is about one minute, so a
    benign window counts as a negative only when its whole minute is benign; the stricter reading,
    in which every benign window counts, stands beside it."""
    known = dict(scored)
    truth, at = {}, 0
    starts = [r.start for r in part.usable]
    for i, t in enumerate(starts):
        while starts[at] <= t - second.KEEP_SECONDS:
            at += 1
        around = {part.label[s] for s in starts[at : i + 1]}
        truth[t] = part.label[t] if part.label[t] != "benign" or around == {"benign"} else "mixed"
    bad = [known[t] for t in part.bad if t in known]
    good = [s for t, s in scored if truth[t] == "benign"]
    tp, fp = sum(s > limit for s in bad), sum(s > limit for s in good)
    fn, tn, silent = len(bad) - tp, len(good) - fp, len(part.bad) - len(bad)
    every = [s for t, s in scored if part.label[t] == "benign"]
    out = Told()
    out["confusion"] = {"tp": tp, "fn": fn, "fnWithoutScore": silent, "fp": fp, "tn": tn}
    out["leftOut"] = {
        "benignInAMixedMinute": sum(v == "mixed" for t, v in truth.items() if t in known),
        "unknown": sum(part.label[t] == "unknown" for t in known),
        "unknownMarked": sum(part.label[t] == "unknown" and s > limit for t, s in scored),
        "benignWithoutScore": sum(v == "benign" for v in part.label.values()) - len(every),
    }  # fmt: skip
    few = LEAST["windowsOfAClass"]
    no_bad = None if len(part.bad) >= few else (
        "too_few_malicious_windows" if part.bad else "no_malicious_window")  # fmt: skip
    no_good = None if len(good) >= few else (
        "too_few_benign_windows" if good else "no_benign_window")  # fmt: skip
    unranked = no_bad or no_good or (
        None if len(bad) >= few else "too_few_malicious_windows_with_a_score")  # fmt: skip
    out.put("precision", ratio(tp, max(1, tp + fp)),
            no_bad or no_good or (None if tp + fp else "nothing_marked"))  # fmt: skip
    out.put("recall", ratio(tp, max(1, len(part.bad))), no_bad)
    out.put("recallOfScored", ratio(tp, max(1, len(bad))),
            no_bad or (None if bad else "too_few_malicious_windows_with_a_score"))  # fmt: skip
    out.put("coverage", ratio(len(bad), max(1, len(part.bad))), no_bad)
    out.put("f1", ratio(2 * tp, max(1, 2 * tp + fp + fn + silent)), no_bad or no_good)
    out.put("falsePositiveRate", ratio(fp, max(1, len(good))), no_good)
    out.put("falsePositiveRateStrict", ratio(sum(s > limit for s in every), max(1, len(every))),
            no_good)  # fmt: skip
    out.put("rocAuc", None if unranked else round(first.auc(good, bad), 5), unranked)
    out.put("prAuc", None if unranked else round(acceptance.average_precision(bad, good), 5),
            unranked)  # fmt: skip
    out.put("maliciousShare", ratio(len(bad), max(1, len(bad) + len(good))), no_bad or no_good)
    cells: dict[int, list[int]] = {}
    for t in part.bad:
        cell = cells.setdefault(t // BLOCK, [0, 0, 0, 0])
        cell[0 if known.get(t, -math.inf) > limit else 1] += 1
    for t, s in scored:
        if truth[t] == "benign":
            cells.setdefault(t // BLOCK, [0, 0, 0, 0])[2 if s > limit else 3] += 1
    why = no_bad or no_good
    blocks = [cells[k] for k in sorted(cells)]
    out["interval95"] = {"value": None, "why": why} if why else intervals(blocks)
    return dict(out)


def intervals(blocks: Sequence[Sequence[int]]) -> Json:
    """Half hours drawn again with replacement, since windows next to each other are alike. It says
    how much this recording varies; it says nothing about other computers."""
    if len(blocks) < 10 or sum(b[0] + b[1] > 0 for b in blocks) < 5:
        return {"value": None, "why": "too_few_half_hours"}
    draw = random.Random(models.SEEDS[0])  # noqa: S311 - repeatable, not a secret
    found: dict[str, list[float]] = {"precision": [], "recall": [], "falsePositiveRate": []}
    for _ in range(RESAMPLES):
        tp, fn, fp, tn = map(sum, zip(*draw.choices(blocks, k=len(blocks)), strict=True))
        for name, part, whole in (("precision", tp, tp + fp), ("recall", tp, tp + fn),
                                  ("falsePositiveRate", fp, fp + tn)):  # fmt: skip
            if whole:
                found[name].append(part / whole)
    out: Json = {"halfHours": len(blocks), "resamples": RESAMPLES}
    for name, values in found.items():
        values.sort()
        enough = len(values) >= 0.95 * RESAMPLES
        out[name] = [round(values[int(q * (len(values) - 1))], 4)
                     for q in (0.025, 0.975)] if enough else None  # fmt: skip
    return out


def clean_time(part: Part, scored: Marks, limit: float) -> Json:
    """Load on time that is far from every malicious window, as in MASTER-13."""
    calm = [(t, s) for t, s in scored if t in part.clean]
    hits = [t for t, s in calm if s > limit]
    halves: dict[int, int] = {}
    size: Counter[int] = Counter()
    for t, s in calm:
        size[t // HALF_HOUR] += 1
        halves[t // HALF_HOUR] = halves.get(t // HALF_HOUR, 0) + (s > limit)
    full = [n for h, n in halves.items() if size[h] >= FULL]
    enough = None if len(calm) >= LEAST["windowsOfAClass"] else "too_little_clean_time"
    out = Told({"hours": round(part.hours, 3), "scored": len(calm), "marked": len(hits),
                "falseAlarms": first.episodes(hits), "halfHours": len(full)})  # fmt: skip
    out.put("markedShare", ratio(len(hits), max(1, len(calm))), enough)
    out.put("falseAlarmsPerHour",
            None if enough else round(first.episodes(hits) / part.hours, 4), enough)  # fmt: skip
    out.put("halfHoursMarked", {str(n): sum(h >= n for h in full) for n in SENSITIVITY},
            None if len(full) >= LEAST["cleanHalfHours"]
            else "too_few_clean_half_hours")  # fmt: skip
    return dict(out)


def wilson(hit: int, of: int) -> list[float]:
    z = 1.96
    middle = (hit + z * z / 2) / (of + z * z)
    half = z / (of + z * z) * math.sqrt(hit * (of - hit) / of + z * z / 4)
    return [round(max(0.0, middle - half), 4), round(min(1.0, middle + half), 4)]


def over_episodes(seen: Sequence[Json], total: int) -> Json:
    """Told for a model and for the rules alike. ``seen``: one entry for each malicious episode."""
    fresh = [e for e in seen if not e["before"]]
    noticed = [e for e in fresh if e["noticed"]]
    out = Told({"episodes": total, "alreadyMarkedBefore": total - len(fresh),
                "noticed": len(noticed), "missed": len(fresh) - len(noticed)})  # fmt: skip
    why = None if len(fresh) >= LEAST["episodes"] else (
        "too_few_episodes" if fresh else "no_episode")  # fmt: skip
    out.put("recall", ratio(len(noticed), max(1, len(fresh))), why)
    out.put("recallInterval95", None if why else wilson(len(noticed), len(fresh)), why)
    delays = sorted(e["delay"] for e in noticed)
    out.put("delaySeconds",
            {"median": median(delays), "p90": delays[int(0.9 * (len(delays) - 1))],
             "longest": delays[-1]} if delays else None,
            None if delays else "nothing_noticed")  # fmt: skip
    return dict(out)


def precise(out: Json, true: int, false: int) -> Json:
    """Alarms instead of windows: how many of them belong to a malicious episode."""
    told = Told(out | {"trueAlarms": true, "falseAlarms": false})
    told.put("precision", ratio(true, max(1, true + false)), None if true + false else "no_alarm")
    recall, why = out["recall"], (out.get("why") or {}).get("recall")
    p = told["precision"]
    why = why or ("no_alarm" if p is None else None if p + recall else "nothing_noticed")
    told.put("f1", None if why else round(2 * p * recall / (p + recall), 5), why)
    return dict(told)


def by_model(part: Part, scored: Marks, limit: float) -> tuple[Json, list[Json]]:
    hits = [t for t, s in scored if s > limit]
    seen: list[Json] = []
    for e in part.episodes:
        at = bisect_left(hits, e["from"])
        inside = hits[at : bisect_left(hits, e["to"] - WINDOW + second.KEEP_SECONDS)]
        seen.append({
            "kind": e["kind"], "noticed": len(inside) >= NOTICED, "marks": len(inside),
            "delay": inside[0] + WINDOW - e["from"] if inside else None,
            "before": at > bisect_left(hits, e["from"] - second.KEEP_SECONDS),
        })  # fmt: skip
    out = over_episodes(seen, len(seen))
    fresh = [e for e in seen if not e["before"]]
    out["noticedAt"] = {str(n): sum(e["marks"] >= n for e in fresh) for n in SENSITIVITY}
    true = sum(any(a < e["to"] - WINDOW + second.KEEP_SECONDS and e["from"] < b
                   for e in part.episodes) for a, b in together(hits))  # fmt: skip
    return precise(out, true, first.episodes([t for t in hits if t in part.clean])), seen


def by_rules(part: Part, signals: Sequence[Json]) -> tuple[Json, list[Json], list[Json]]:
    """V1's alerts against the same episodes and the same clean time."""
    begin, end = part.rows[0].start, part.rows[-1].start + WINDOW
    spoken = [
        s for s in signals if s["decision"] in trial.SPOKEN and begin <= s["to"] <= end + JOIN
    ]
    seen = []
    for e in part.episodes:
        mine = [s for s in spoken if s["from"] < e["to"] and s["to"] > e["from"]]
        seen.append({
            "kind": e["kind"], "noticed": bool(mine), "before": False,
            "delay": round(min(s["to"] for s in mine) - e["from"], 1) if mine else None,
            "detectors": sorted({s["detector"] for s in mine}),
        })  # fmt: skip
    out = over_episodes(seen, len(seen))
    periods = trial.rule_periods([dict(s) for s in spoken], begin, end - begin)
    for p in periods:
        p["from"], p["to"], p["since"] = (p[k] + begin for k in ("from", "to", "since"))
    true = [p for p in periods if any(p["since"] < e["to"] and p["to"] > e["from"]
                                      for e in part.episodes)]  # fmt: skip
    false = [p for p in periods if p not in true and _slot(p["to"]) in part.clean]
    out = precise(out, len(true), len(false))
    out["undecidedAlarms"] = len(periods) - len(true) - len(false)
    out["byDetector"] = dict(sorted(Counter(p["detector"] for p in periods).items()))
    enough = None if part.hours * 360 >= LEAST["windowsOfAClass"] else "too_little_clean_time"
    told = Told(out)
    told.put("falseAlarmsPerHour", None if enough else round(len(false) / part.hours, 4), enough)
    return dict(told), seen, false


def _slot(at: float) -> int:
    """The window in which a rule spoke; a signal at a window's end belongs to that window."""
    return max(0, math.ceil(at) - 1) // WINDOW * WINDOW


def added(part: Part, mine: Sequence[Json], rules: Sequence[Json], hits: Sequence[int],
          false: Sequence[Json]) -> Json:  # fmt: skip
    """What the model says and the rules do not, on attacks and on clean time."""
    table = Counter(dict.fromkeys(("both", "onlyModel", "onlyRules", "neither"), 0))
    apart = 0
    for m, r in zip(mine, rules, strict=True):
        if m["before"]:
            apart += 1
            continue
        table[("both" if r["noticed"] else "onlyModel") if m["noticed"]
              else ("onlyRules" if r["noticed"] else "neither")] += 1  # fmt: skip
    clean = [{"from": a, "to": b} for a, b in together(t for t in hits if t in part.clean)]
    beside = trial.compare(clean, false)
    out = Told({"episodes": dict(table), "alreadyMarkedBefore": apart, "falseAlarms": beside})
    enough = None if part.hours * 360 >= LEAST["windowsOfAClass"] else "too_little_clean_time"
    out.put("extraFalseAlarmsPerHour",
            None if enough else round(beside["onlyModel"] / part.hours, 4), enough)  # fmt: skip
    return dict(out)


# ----------------------------------------------------------------------------------- the comparison
def fitted(train: Sequence[Row], name: str, seed: int) -> tuple[Any, bytes]:
    """The recipe of MASTER-13 on this computer's own clean time, read back by the product."""
    from threadpoolctl import threadpool_limits  # type: ignore[import-untyped]

    rows: second.Rows = [(r.start, r.values or []) for r in train]
    make = models.OWN[name]
    with threadpool_limits(1):
        limit = second.threshold(rows, lambda x: make(x, seed).score, second.day_blocks(rows))
        lines = [v for _, v in rows]
        raw = models.export(make(lines, seed), lines, name=f"{name}-{seed}", version=ID,
                            threshold=limit)  # fmt: skip
    return models.read(raw), raw


def one(part: Part, table: Any, signals: Json) -> tuple[Json, list[float]]:
    scored = minutes(part.usable, table.score)
    limit = table.threshold
    episodes, seen = by_model(part, scored, limit)
    out = {
        "threshold": limit, "windows": by_window(part, scored, limit),
        "cleanTime": clean_time(part, scored, limit), "episodes": episodes,
        "besideRules": added(part, seen, signals["seen"], [t for t, s in scored if s > limit],
                             signals["false"]),
        "kinds": kinds(seen, signals["seen"]),
    }  # fmt: skip
    return out, [s for _, s in scored]


def kinds(mine: Sequence[Json], rules: Sequence[Json]) -> Json:
    out: Json = {}
    for m, r in zip(mine, rules, strict=True):
        if not m["before"]:
            row = out.setdefault(m["kind"], {"episodes": 0, "model": 0, "rules": 0})
            row["episodes"] += 1
            row["model"] += m["noticed"]
            row["rules"] += r["noticed"]
    return dict(sorted(out.items()))


def compare(rows: Sequence[Row], signals: Sequence[Json], pins: dict[int, Json],
            files: dict[int, bytes], keep: Callable[[str, int, bytes], None] | None = None,
            ) -> Json:  # fmt: skip
    """Every number that depends only on the data, the plan and the code: the same bytes give the
    same bytes. Nothing of the test part is used before its scores are made."""
    train, test, why = split(rows)
    out: Json = {"leakage": no_leak(train, test), "noTraining": why}
    parts = {"test": Part(test)} | ({"whole": Part(rows)} if train else {})
    out["parts"] = {k: p.counts() for k, p in parts.items()}
    out["training"] = {"windows": len(train), "maliciousWindowsLeftOutBefore": sum(
        r.label == "malicious" for r in rows if test and r.start < test[0].start)}  # fmt: skip
    beside: Json = {}
    for where, part in parts.items():
        told, seen, false = by_rules(part, signals)
        beside[where] = {"told": told, "seen": seen, "false": false}
    out["rules"] = beside["test"]["told"] | {
        "windows": None, "rocAuc": None, "prAuc": None,
        "whyNull": "the_rules_speak_in_alerts_and_have_no_score",
    }  # fmt: skip
    runs: dict[str, list[Json]] = {n: [] for n in (*CANDIDATES, *OWN[2:], "target_count")}
    ranks: dict[str, list[list[float]]] = {n: [] for n in runs}

    def add(name: str, seed: int, table: Any, elsewhere: bool = False) -> None:
        run, scores = one(parts["test"], table, beside["test"])
        if elsewhere and train:  # for a model from elsewhere the time before the test is new too
            run["wholeRecording"], scores = one(parts["whole"], table, beside["whole"])
        runs[name].append({"seed": seed} | run)
        ranks[name].append(scores)

    for seed, pin in sorted(pins.items()):
        add("lightgbm", seed, models.read(files[seed]), True)
        if seed == min(pins):
            add("target_count", seed, TargetCount(pin["targetCountThreshold"]), True)
    for name in OWN if train else ():
        seeds = models.SEEDS if name in CANDIDATES else models.SEEDS[:1]
        for seed in seeds:
            table, raw = fitted(train, name, seed)
            if keep is not None:
                keep(name, seed, raw)
            add(name, seed, table)
    out["methods"] = {n: {"runs": r, "whyNone": None if r else why} for n, r in runs.items()}
    for name in CANDIDATES:
        mine = ranks[name]
        out["methods"][name]["seedAgreement"] = [
            round(first.spearman(mine[0], other), 4) if len(set(mine[0])) > 1
            and len(set(other)) > 1 else None for other in mine[1:]
        ]  # fmt: skip
    out["decisions"] = {name: decide(name, out) for name in CANDIDATES}
    return as_json(out)  # type: ignore[no-any-return]


# --------------------------------------------------------------------------------------- conditions
def condition(met: bool | None, **about: Any) -> Json:
    return {"met": met, **about}


def judged(name: str, run: Json, whole: Json, at: int) -> Json:
    """One seed against the conditions. ``None`` is "could not be measured", never "met".

    What was trained elsewhere is judged on the whole recording, the others on the test part."""
    where = "whole" if "wholeRecording" in run else "test"
    part, run = whole["parts"][where], run.get("wholeRecording", run)
    clean, episodes = run["cleanTime"], run["episodes"]
    share, hourly, halves = (clean[k] for k in ("markedShare", "falseAlarmsPerHour",
                                                "halfHoursMarked"))  # fmt: skip
    marked = None if halves is None else halves[str(NOTICED)]
    enough = (
        min(part["windows"].get(k, 0) for k in ("malicious", "benign")) >= LEAST["windowsOfAClass"]
        and part["episodes"] >= LEAST["episodes"] and marked is not None
    )  # fmt: skip
    coverage = run["windows"]["coverage"]
    agreement = whole["methods"][name]["seedAgreement"]
    groups = {k: g for k, g in run["kinds"].items() if g["episodes"] >= LEAST["episodesInAGroup"]}
    silent = [k for k, g in groups.items()
              if g["rules"] <= LIMITS["silentRuleAlerts"] * g["episodes"]]  # fmt: skip
    useful = [k for k in silent if groups[k]["model"]
              >= LIMITS["silentRuleNoticed"] * groups[k]["episodes"]]  # fmt: skip
    plain = whole["methods"][REFERENCE[name]]["runs"]
    base = plain[0].get("wholeRecording", plain[0])["episodes"]["noticed"] if plain else None
    out = {
        "K1": condition(False, computers=1, needed=LIMITS["devices"]),
        "K2": condition(None if marked is None else share <= LIMITS["medianShare"]
                        and hourly <= LIMITS["medianEpisodesPerHour"],
                        markedShare=share, falseAlarmsPerHour=hourly),
        "K3": condition(None if None in agreement or not agreement
                        else min(agreement) >= LIMITS["spearman"], agreement=agreement),
        "K4": condition(None, why="needs_other_computers"),
        "K5": condition(None if marked is None else
                        marked <= LIMITS["controlNoticedShare"] * clean["halfHours"],
                        marked=marked, of=clean["halfHours"]),
        "K6": condition(bool(useful) if groups else None, rulesSilent=silent, noticed=useful,
                        **({} if groups else {"why": "too_few_episodes_of_one_kind"})),
        "K7": condition(None if base is None else episodes["noticed"] > base,
                        noticed=episodes["noticed"], reference=base),
        "N1": condition(enough),
        "N2": condition(None if coverage is None else coverage >= COVERAGE, coverage=coverage),
    }  # fmt: skip
    if name == "autoencoder":
        forest = whole["methods"]["isolation_forest"]["runs"][at]
        linear = whole["methods"]["linear_reconstruction"]["runs"][0]["episodes"]["noticed"]
        trees, others = forest["episodes"]["noticed"], forest["cleanTime"]["halfHoursMarked"]
        out["A1"] = condition(episodes["noticed"] > linear and episodes["noticed"] >= trees,
                              noticed=episodes["noticed"], linear=linear, forest=trees)  # fmt: skip
        out["A2"] = condition(None if marked is None or others is None
                              else marked <= others[str(NOTICED)])  # fmt: skip
    return out


def decide(name: str, whole: Json) -> Json:
    """Every seed has to meet every condition. One computer can refuse; it can not accept."""
    runs = whole["methods"][name]["runs"]
    if not runs:
        return {"status": "NOT_TRAINED", "why": whole["noTraining"], "accepted": False}
    seeds = [judged(name, run, whole, i) for i, run in enumerate(runs)]

    def all_met(key: str) -> bool | None:
        said = [s[key]["met"] for s in seeds]
        return False if False in said else None if None in said else True

    met = {key: all_met(key) for key in seeds[0]}
    rest = {k: v for k, v in met.items() if k not in ("K1", "K4")}
    if met["K2"] is False:  # enough clean time alone can show this
        status = "REJECTED_LOAD"
    elif met["N1"] is not True:
        status = "NOT_ENOUGH_LABELLED_TIME"
    elif met["N2"] is False:
        status = "REJECTED_COVERAGE"
    elif met["K3"] is False:
        status = "REJECTED_UNSTABLE"
    elif False in rest.values():
        status = "NO_ADDED_VALUE"
    elif None in rest.values():
        status = "NOT_MEASURABLE"
    else:
        status = "PASSED_ON_ONE_COMPUTER"
    return {
        "status": status, "accepted": False, "met": met, "seeds": seeds,
        "stillMissing": ["K1", "K4", "user_decision"],
    }  # fmt: skip


# --------------------------------------------------------------------------------------------- cost
def cost(raw: bytes, lines: Sequence[list[float]]) -> Json:
    """Time of the product's own reader and scorer for one window each, without the extractor."""
    table, kept = models.read(raw), models.product.Minute()
    spent, busy_since = [], time.process_time()
    for i, values in enumerate(lines):
        begun = time.perf_counter()
        kept.add(i * WINDOW, table.score(values))
        spent.append((time.perf_counter() - begun) * 1000)
    cpu = time.process_time() - busy_since
    return {
        "windows": len(lines), "scoreMs": {"p50": trial.middle(spent, 0.5),
                                           "p95": trial.middle(spent, 0.95)},
        "cpuMsPerWindow": round(cpu * 1000 / max(1, len(lines)), 4), "bytes": len(raw),
    }  # fmt: skip


def costs(files: dict[str, bytes], rows: Sequence[Row]) -> Json:
    """Each model alone in a process of its own, so its memory is its own."""
    lines = [r.values for r in rows if r.values is not None][:5000]
    out: Json = {}
    for name, raw in files.items():
        told, process = guarded(cost, raw, lines, ram=2 << 30, max_seconds=300)
        out[name] = told | {"addedMiB": round(process["peakRssMiB"] - process["startRssMiB"], 1),
                            "peakRssMiB": process["peakRssMiB"]}  # fmt: skip
    return out | {"rules": None, "whyNull": {"rules": "measured_in_master_07_shadow_cost"},
                  "note": "without the extractor; other load is not known"}  # fmt: skip


# ------------------------------------------------------------------------------------- the commands
def prepared(name: str) -> Json:
    path = paths(name)["prepared"]
    need(path.is_file(), "not_prepared")
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return json.loads(stream.read())  # type: ignore[no-any-return]


def rows_of(kept: Json) -> list[Row]:
    return [Row(t, label, kind,
                None if v is None else [math.nan if x is None else x for x in v], why)
            for t, label, kind, v, why in kept["rows"]]  # fmt: skip


def extraction() -> str:
    """Digest of the code that turns packets into windows, labels and rule signals."""
    return hashlib.sha256(json.dumps(code_files(*EXTRACTION)).encode()).hexdigest()


def code_files(research: Sequence[str] = CODE, product: Sequence[str] = PRODUCT) -> Json:
    folders = [(Path(__file__).parent, n) for n in research]
    folders += [(Path(trial.__file__).parent, n) for n in product]
    return {n: hashlib.sha256((f / n).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for f, n in folders}  # fmt: skip


def source_of(name: str) -> tuple[Path, Json, str]:
    folder = independent.store() / name
    told = independent.about(folder)
    return folder, told, independent.digest(folder / "source.json")


def data_of(told: Json) -> list[Json]:
    labels = [told["labels"]] if told["labels"]["kind"] == "zeek" else []
    return [{"name": f.get("name", f.get("file")), "bytes": f["bytes"], "sha256": f["sha256"]}
            for f in (*told["files"], *labels)]  # fmt: skip


def unmet(told: Json) -> None:
    """No file of this source was used before, and none was judged under another name."""
    mine = {f["sha256"] for f in data_of(told)}
    need(not mine & known_digests(), "file_known_from_earlier_work")
    for path in sorted(independent.store().parent.glob("independent-results/*/result.json")):
        old = json.loads(path.read_text("utf-8"))
        need(not mine & {f["sha256"] for f in old["data"]}, "already_evaluated")


def prepare(name: str) -> Json:
    """One pass over the packets. It keeps numbers on this computer and says only whether the
    source fits; neither a rule's alert nor a score is told."""
    where = paths(name)
    folder, told, source = source_of(name)
    files = independent.digests(folder, told)
    unmet(told)
    rules = trial.Rules(told["host"])
    rows, fits = independent.survey(folder, told, files, rules.observe)
    signals = rules.finish()
    need(bool(rows), "recording_has_no_window")
    zero = rows[0].start
    kept = {
        "source": source, "extraction": extraction(), "check": fits, "ruleErrors": rules.errors,
        "rows": [[r.start - zero, r.label, r.kind,
                  None if r.values is None else [None if v != v else v for v in r.values], r.why]
                 for r in rows],
        "signals": [s | {"from": s["from"] - zero, "to": s["to"] - zero} for s in signals],
    }  # fmt: skip
    where["prepared"].parent.mkdir(parents=True, exist_ok=True)
    three_data._write(where["prepared"], kept)
    return fits | {"ruleErrors": rules.errors}


def plan_of(name: str) -> Json:
    """The conditions, this source's files, the frozen models and the code, all by digest."""
    _, told, source = source_of(name)
    kept = prepared(name)
    need(kept["source"] == source, "prepared_from_another_source_file")
    need(kept["extraction"] == extraction(), "prepared_by_other_code")
    need(kept["check"]["verdict"] == "COMPATIBLE", "source_not_compatible")
    template, digest = committed_json(template_path(), "template_not_committed")
    need(template == as_json(method()), "template_differs_from_the_code")
    public = {k: told[k] for k in ("id", "title", "publisher", "url", "accessed", "licence",
                                   "publisherFamilies", "vantage")}  # fmt: skip
    return as_json(method() | {  # type: ignore[no-any-return]
        "templateSha256": digest, "source": public | {"sourceJsonSha256": source},
        "data": data_of(told), "check": kept["check"], "code": code_files(),
        "frozen": {str(k): v for k, v in frozen().items()},
    })  # fmt: skip


def write_new(path: Path, text: str) -> None:
    """Complete or absent, and never over an earlier one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".tmp")
    part.write_text(text, encoding="utf-8", newline="\n")
    try:
        need(not path.exists(), "already_evaluated")
        part.rename(path)
    finally:
        part.unlink(missing_ok=True)


def gate(name: str) -> tuple[Json, str]:
    """Everything that must hold before one score is made."""
    where = paths(name)
    need(not where["result"].exists() and not where["evidence"].exists(), "already_evaluated")
    plan, digest = committed_json(where["plan"], "plan_not_committed")
    folder, told, _ = source_of(name)
    need(plan == plan_of(name), "plan_differs_from_source_or_code")
    unmet(told)
    independent.digests(folder, told)  # the bytes on the disk are still those of the plan
    if where["begun"].exists():
        old = json.loads(where["begun"].read_text("utf-8"))
        need(old["planSha256"] == digest, "begun_with_another_plan")
    else:
        write_new(where["begun"], first.text({"planSha256": digest}))
    return plan, digest


def evaluate(name: str) -> Json:
    plan, digest = gate(name)
    kept = prepared(name)
    rows, pins = rows_of(kept), {int(k): v for k, v in plan["frozen"].items()}
    files = {seed: opened(pin) for seed, pin in pins.items()}
    fresh = split(rows)[1]
    copies = copied(rows, trained_windows())  # LightGBM is asked about the whole recording
    made: dict[str, bytes] = {"lightgbm": files[min(files)]}

    def keep(method_name: str, seed: int, raw: bytes) -> None:
        if seed == models.SEEDS[0]:
            made[method_name] = raw

    begun = time.perf_counter()
    metrics = compare(rows, kept["signals"], pins, files, keep)
    metrics["leakage"]["copiesOfTrainingWindows"] = copies
    body = first.text(metrics)
    import sklearn

    result = {
        "schema": SCHEMA, "id": ID, "planSha256": digest, "source": plan["source"],
        "data": plan["data"], "check": plan["check"], "code": plan["code"],
        "frozen": plan["frozen"], "metricsSha256": hashlib.sha256(body.encode()).hexdigest(),
        "metrics": metrics, "cost": costs(made, fresh),
        "library": {"scikit-learn": sklearn.__version__, "python": sys.version.split()[0]},
        "wallSeconds": round(time.perf_counter() - begun, 1),
        "guardSeconds": GUARD,
        "holdsFor": "one computer of one source; precision depends on how much of this recording "
                    "is malicious and is not the precision of another network",
        "activation": "BLOCKED",
    }  # fmt: skip
    where = paths(name)
    write_new(where["result"], first.text(result))
    write_new(where["evidence"], first.text(result))
    where["report"].write_text(table_of.text(as_json(result)), encoding="utf-8", newline="\n")
    return result


# ---------------------------------------------------------------------------------------- the files
def committed_template_matches() -> bool | None:
    """Do the committed conditions still say what this code does? None before the first commit."""
    path = template_path()
    if not path.is_file() or not external.committed(path):
        return None
    return bool(json.loads(path.read_text("utf-8")) == as_json(method()))


def write_template() -> Json:
    evidence().mkdir(parents=True, exist_ok=True)
    template_path().write_text(first.text(method()), encoding="utf-8", newline="\n")
    return {"written": template_path().name, "next": "commit it before any source is prepared"}


def write_plan(name: str) -> Json:
    where = paths(name)
    need(not where["begun"].exists(), "already_begun")
    where["plan"].write_text(first.text(plan_of(name)), encoding="utf-8", newline="\n")
    return {"written": where["plan"].name, "next": "commit it, then evaluate"}


def write_report(name: str) -> Json:
    where = paths(name)
    need(where["result"].is_file(), "not_evaluated")
    kept = json.loads(where["result"].read_text("utf-8"))
    where["report"].write_text(table_of.text(kept), encoding="utf-8", newline="\n")
    return {"written": where["report"].name}


def told_once(name: str) -> Json:
    result = evaluate(name)
    return {k: v["status"] for k, v in result["metrics"]["decisions"].items()}


COMMANDS: dict[str, Callable[[str], Json]] = {
    "prepare": prepare, "plan": write_plan, "evaluate": told_once, "report": write_report,
}  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    try:
        if list(arguments) == ["template"]:
            print(json.dumps(write_template(), indent=1))
            return
        if len(arguments) != 2 or arguments[0] not in COMMANDS:
            raise SystemExit(__doc__)
        print(json.dumps(COMMANDS[arguments[0]](arguments[1]), indent=1))
    except Unfit as why:
        raise SystemExit(f"REFUSED: {why}") from why


if __name__ == "__main__":
    main(sys.argv[1:])
