"""MASTER-14D. What each of the three models does well and badly, and what they add to the rules.

    python -m research.ai.model_studies forest|boosted|reconstruction|together|again
    python -m research.ai.model_studies told      all of it as one file of evidence

Everything is development on recordings that were seen before (plan:
``docs/evidence/master-14d/model-studies-plan.json``). The frozen models of MASTER-13 are read and
never changed. An event is counted once, whoever saw it, and no scores are averaged."""

import itertools
import json
import math
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from statistics import median
from typing import Any

import numpy as np

from research.ai import deviation as first
from research.ai import deviation2 as second
from research.ai import deviation_mix as mix
from research.ai import explain_audit as audit
from research.ai import explain_core as core
from research.ai import three, three_data, three_models

trial: Any = three.trial
WORKERS = 6
NAMES, SEEDS = three_models.NAMES, three_models.SEEDS
GROUPS = {"development": three_data.DEVELOPMENT, "later": three_data.LATER}
LETTERS = "".join(GROUPS.values())
NOTICED = three.NOTICED
SHORT = {"isolation_forest": "forest", "lightgbm": "lightgbm", "autoencoder": "autoencoder"}
FAR = 5.0
type Json = dict[str, Any]
type Rows = Sequence[tuple[int, list[float]]]


def ratio(part: float, whole: float) -> float | None:
    return round(part / whole, 4) if whole else None


def frozen(name: str) -> tuple[Callable[[Rows], list[tuple[int, float]]], float]:
    """A kept model as (rows -> the product's minute scores, its own threshold)."""
    table = core.read((three_data.store() / "models" / f"{name}.json").read_bytes())
    fast = core.scorer(table)
    return lambda rows: minutes(rows, fast), float(table.threshold)


def minutes(rows: Rows, score: Callable[[Any], Any]) -> list[tuple[int, float]]:
    if not rows:
        return []
    return second.minute([t for t, _ in rows], [float(s) for s in score([v for _, v in rows])])


def calm(letter: str, scored: Iterable[tuple[int, float]]) -> list[tuple[int, float]]:
    return [(t, s) for t, s in scored if three.clean(t, letter)]


def hours(letter: str) -> float:
    begin, end = three.span_of(letter)
    return sum(three.clean(slot, letter) for slot in range(begin, end, 10)) / 360


type Line = Callable[[Rows], list[tuple[int, float]]]


def marks(case: mix.Case, line: Line, limit: float) -> set[int]:
    return {t for t, s in line(three.laid(case, False)) if t >= case[1] and s > limit}


def noticed_of(letter: str, line: Any, limit: float) -> Json:
    """The computer's mixtures; a half hour that is marked without malware counts for nobody."""
    seen = fair = twins = 0
    for start in mix.STARTS:
        twin = len(marks((letter, start, None, 0), line, limit)) >= NOTICED
        twins += twin
        for case in mix.cases(letter):
            if case[1] == start and case[2] is not None:
                fair += 1
                seen += not twin and len(marks(case, line, limit)) >= NOTICED
    return {"noticed": seen, "of": fair, "twinsMarked": twins, "twins": len(mix.STARTS)}


def beside(letter: str, line: Any, limit: float) -> Json:
    """One model on one computer's clean Friday and its mixtures."""
    told = calm(letter, line(three.usable("friday", letter)))
    hits = [t for t, s in told if s > limit]
    return {"scored": len(told), "marked": len(hits), "falseEvents": first.episodes(hits),
            "hours": hours(letter)} | noticed_of(letter, line, limit)  # fmt: skip


def summed(rows: Sequence[Json]) -> Json:
    t = {k: sum(r[k] for r in rows) for k in rows[0] if isinstance(rows[0][k], int | float)}
    return {
        "markedShare": ratio(t["marked"], t["scored"]),
        "worstComputer": max(ratio(r["marked"], r["scored"]) or 0 for r in rows),
        "falseEventsPerHour": ratio(t["falseEvents"], t["hours"]),
        "noticed": [t["noticed"], t["of"]],
        "twinsMarked": [t["twinsMarked"], t["twins"]],
    }


# ------------------------------------------------------------------------------- isolation forest
def drift(letter: str) -> dict[str, float]:
    """Share of clean Friday windows outside what 98 % of the training day's windows held."""
    train = np.array([v for _, v in three.usable("wednesday", letter)])
    test = np.array([v for t, v in three.usable("friday", letter) if three.clean(t, letter)])
    out = {}
    for i, name in enumerate(NAMES):
        a, b = train[:, i][~np.isnan(train[:, i])], test[:, i][~np.isnan(test[:, i])]
        if len(a) < 100 or len(b) < 100:
            continue
        low, high = np.quantile(a, [0.01, 0.99])
        out[name] = float(((b < low - 1e-9) | (b > high + 1e-9)).mean())
    return out


def forest(letter: str) -> Json:
    from threadpoolctl import threadpool_limits

    with threadpool_limits(1):
        train = three.usable("wednesday", letter)
        moved = drift(letter)
        blocks: list[list[float]] = []
        for part in second.day_blocks(train):  # as the threshold is made, kept apart by block
            if len(part) < 60:
                continue
            low, high = train[part[0]][0] - second.GUARD, train[part[-1]][0] + second.GUARD
            away = [v for t, v in train if t < low or t > high]
            model = three_models.Forest(away, SEEDS[0])
            blocks.append([s for _, s in minutes([train[i] for i in part], model.score)])
        every = [s for b in blocks for s in b]
        line, limit = frozen(f"isolation_forest-{letter}-{SEEDS[0]}")
        told = [s for _, s in calm(letter, line(three.usable("friday", letter)))]
        without = [
            first.operating_point(
                [s for j, b in enumerate(blocks) if j != i for s in b], second.FLAG_SHARE
            )
            for i in range(len(blocks))
        ]
        half = three_models.Forest([v for _, v in train[: len(train) // 2]], SEEDS[0])
        whole = three_models.Forest([v for _, v in train], SEEDS[0])
        plain = [v for _, v in three.usable("friday", letter)]
        return {
            "device": letter, "drift": moved, "trainWindows": len(train), "limit": limit,
            "markedShare": ratio(sum(s > limit for s in told), len(told)),
            "blockLimits": [round(first.operating_point(b, second.FLAG_SHARE), 4) for b in blocks],
            "markedWithoutOneBlock": [ratio(sum(s > x for s in told), len(told)) for x in without],
            "markedAtShare": {str(q): ratio(sum(s > first.operating_point(every, q) for s in told),
                                            len(told)) for q in (0.002, 0.005, 0.01, 0.02)},
            "bySeed": [beside(letter, *frozen(f"isolation_forest-{letter}-{x}")) for x in SEEDS],
            "robust": beside(letter, *frozen(f"robust-{letter}-{SEEDS[0]}")),
            "halfDaySpearman": round(first.spearman(half.score(plain), whole.score(plain)), 4),
        }  # fmt: skip


def forests(rows: Sequence[Json]) -> Json:
    moved = {n: round(median([r["drift"][n] for r in rows if n in r["drift"]]), 4)
             for n in NAMES if any(n in r["drift"] for r in rows)}  # fmt: skip
    whole = [float(np.mean(list(r["drift"].values()))) for r in rows]
    out: Json = {
        "medianShareOutsideTraining": dict(sorted(moved.items(), key=lambda p: -p[1])),
        "expectedOutside": 0.02,
        "byComputer": {r["device"]: {
            "outside": round(w, 4), **{k: r[k] for k in (
                "trainWindows", "markedShare", "limit", "blockLimits", "markedWithoutOneBlock",
                "markedAtShare", "halfDaySpearman")}} for r, w in zip(rows, whole, strict=True)},
        "driftAgainstMarkedSpearman": round(
            first.spearman(whole, [r["markedShare"] for r in rows]), 3),
    }  # fmt: skip
    for group, letters in GROUPS.items():
        mine = [r for r in rows if r["device"] in letters]
        out[group] = {"seeds": [summed([r["bySeed"][i] for r in mine]) for i in range(len(SEEDS))],
                      "robust": summed([r["robust"] for r in mine])}  # fmt: skip
    return out


# --------------------------------------------------------------------------------------- lightgbm
CHANGES: dict[str, Json] = {
    "as_before": {}, "no_weights": {}, "small_trees": {"num_leaves": 7, "min_child_samples": 200},
    "shuffled": {},
}  # fmt: skip


def boosted(job: tuple[str, str]) -> Json:
    """One left-out malware, one way of training: five folds for the threshold, then all."""
    from threadpoolctl import threadpool_limits

    change, family = job
    three_models.LIGHTGBM = three_models.LIGHTGBM | CHANGES[change]  # this process only
    families = [f for f in mix.FAMILIES if f != family]
    kept = json.loads((three.EVIDENCE / "three-results.json").read_text("utf-8"))["labelled"]
    rounds = int(
        median(
            next(
                r["rounds"]
                for r in kept
                if r["method"] == "lightgbm"
                and r["leftOutFamily"] == family
                and r["seed"] == SEEDS[0]
            )
        )
    )

    def fit(letters: str) -> tuple[Any, Json]:
        rows = three.labelled(letters, families)
        y, w = list(rows["y"]), rows["w"]
        if change == "shuffled":
            np.random.default_rng(1).shuffle(y)
        if change in ("no_weights", "shuffled"):
            w = [1.0] * len(y)
        return three_models.Boosted(rows["x"], y, w, SEEDS[0], rounds=rounds), rows

    with threadpool_limits(1):
        pooled: list[float] = []
        ring = three_data.DEVELOPMENT
        for i, letter in enumerate(ring):  # as before: neither it nor its neighbour in training
            model, _ = fit("".join(x for x in ring if x not in (letter, ring[(i + 1) % 5])))
            pooled += [s for _, s in minutes(three.usable("wednesday", letter), model.score)]
        limit = first.operating_point(pooled, second.FLAG_SHARE)
        model, rows = fit(ring)

        def line(x: Rows) -> list[tuple[int, float]]:
            return minutes(x, model.score)

        good, bad, devices = [], [], []
        spans = three_data.marks()
        for letter in three_data.LATER:
            told = calm(letter, line(three.usable("friday", letter)))
            good += [s for _, s in told]
            hits = [t for t, s in told if s > limit]
            seen = fair = twins = windows = marked = 0
            for start in mix.STARTS:
                twin = len(marks((letter, start, None, 0), line, limit)) >= NOTICED
                twins += twin
                for case in mix.cases(letter):
                    if case[1] != start or case[2] != family:
                        continue
                    truth = {start + s // 10 * 10 for s in spans[f"{family}-{case[3]}"]}
                    scored = dict(line(three.laid(case, False)))
                    here = [scored[t] for t in truth if t in scored]
                    bad += here
                    windows, marked = windows + len(here), marked + sum(s > limit for s in here)
                    fair += 1
                    seen += not twin and len(marks(case, line, limit)) >= NOTICED
            devices.append({"scored": len(told), "marked": len(hits), "noticed": seen, "of": fair,
                            "falseEvents": first.episodes(hits), "hours": hours(letter),
                            "twinsMarked": twins, "twins": len(mix.STARTS), "badWindows": windows,
                            "badMarked": marked, "device": letter})  # fmt: skip
        gain = model.model.booster_.feature_importance("gain")
        return {"change": change, "family": family, "rounds": rounds, "limit": limit,
                "classes": rows["counts"], "devices": devices,
                "trainAuc": round(first.auc([s for s, y in zip(model.score(rows["x"]), rows["y"],
                                                               strict=True) if not y][::5],
                                            [s for s, y in zip(model.score(rows["x"]), rows["y"],
                                                               strict=True) if y][::5]), 4),
                "newMalwareAuc": round(first.auc(good[::3], bad[::3]), 4),
                "gain": dict(zip(NAMES, (gain / max(1e-9, gain.sum())).round(4).tolist(),
                                 strict=True))}  # fmt: skip


def boosteds(rows: Sequence[Json]) -> Json:
    out: Json = {"classWindows": {r["family"]: r["classes"] for r in rows
                                  if r["change"] == "as_before"}}  # fmt: skip
    for change in CHANGES:
        mine = [r for r in rows if r["change"] == change]
        flat = [d for r in mine for d in r["devices"]]
        gain = {n: round(float(np.mean([r["gain"][n] for r in mine])), 4) for n in NAMES}
        out[change] = summed(flat) | {
            "windowRecall": ratio(sum(d["badMarked"] for d in flat),
                                  sum(d["badWindows"] for d in flat)),
            "eventShare": ratio(sum(d["noticed"] for d in flat), sum(d["of"] for d in flat)),
            "byFamily": {r["family"]: {
                "events": [sum(d["noticed"] for d in r["devices"]),
                           sum(d["of"] for d in r["devices"])],
                "windowRecall": ratio(sum(d["badMarked"] for d in r["devices"]),
                                      sum(d["badWindows"] for d in r["devices"])),
                "trainAuc": r["trainAuc"], "newMalwareAuc": r["newMalwareAuc"]} for r in mine},
            "markedShareByComputer": {x: ratio(
                sum(d["marked"] for d in flat if d["device"] == x),
                sum(d["scored"] for d in flat if d["device"] == x)) for x in three_data.LATER},
            "gain": dict(sorted(gain.items(), key=lambda p: -p[1])[:8]),
        }  # fmt: skip
    return out


# ------------------------------------------------------------------------------------ autoencoder
class Cut(three_models.Autoencoder):
    """No standardised value counts further away than five."""

    def scaled(self, x: Any) -> Any:
        return np.clip(super().scaled(x), -FAR, FAR)


class Quartiles(Cut):
    """Median and quartile spread, so a few busy windows do not decide what is ordinary."""

    def fit(self, x: Any, held: Any, seed: int) -> Any:
        return super().fit(x, held, seed)

    def __init__(self, rows: Any, seed: int = SEEDS[0]) -> None:
        self.table_ = np.array(rows, dtype=float)
        super().__init__(rows, seed)

    def scaled(self, x: Any) -> Any:
        fitted, _ = self.parts(self.table_)
        low, mid, high = np.nan_to_num(np.nanquantile(fitted, [0.25, 0.5, 0.75], axis=0))
        plain = np.nan_to_num(np.nanstd(fitted, axis=0))
        wide = np.where(high - low > 1e-9, (high - low) / 1.349, plain)
        self.middle, self.spread = mid, np.where(wide > 1e-9, wide, 1.0)
        return np.clip(np.nan_to_num((x - self.middle) / self.spread), -FAR, FAR)


class Small(Cut):
    def fit(self, x: Any, held: Any, seed: int) -> Any:
        before, three_models.HIDDEN = three_models.HIDDEN, (6, 2, 6)
        try:
            return super().fit(x, held, seed)
        finally:
            three_models.HIDDEN = before


VARIANTS: dict[str, Any] = {"cut": Cut, "quartiles": Quartiles, "small": Small}


def reconstruction(job: tuple[str, str]) -> Json:
    from threadpoolctl import threadpool_limits

    letter, name = job
    with threadpool_limits(1):
        if name in ("autoencoder", "linear_reconstruction", "robust"):
            line, limit = frozen(f"{name}-{letter}-{SEEDS[0]}")
            out: Json = {"device": letter, "variant": name, **beside(letter, line, limit)}
            if name == "autoencoder":
                out["why"] = why(letter, line, limit)
            return out
        train, make = three.usable("wednesday", letter), VARIANTS[name]
        limit = second.threshold(train, lambda r: make(r, SEEDS[0]).score, second.day_blocks(train))
        model = make([v for _, v in train], SEEDS[0])
        return {"device": letter, "variant": name,
                **beside(letter, lambda r: minutes(r, model.score), limit)}  # fmt: skip


def why(letter: str, line: Any, limit: float) -> Json:
    """Where the miss of falsely marked windows sits: which inputs, and how far from training."""
    raw = (three_data.store() / "models" / f"autoencoder-{letter}-{SEEDS[0]}.json").read_bytes()
    table = core.read(raw)
    rows = [(t, v) for t, v in three.usable("friday", letter)]
    hits = {t for t, s in calm(letter, line(rows)) if s > limit}
    x = np.array([v for t, v in rows if t in hits])
    if not len(x):
        return {"windows": 0}
    middle, spread = np.array(table.middle), np.array(table.spread)
    there = ~np.isnan(x)
    z = np.where(there, (np.nan_to_num(x) - middle) / spread, 0.0)
    out = z
    for i, (w, b) in enumerate(table.layers):
        out = out @ np.array(w).T + np.array(b)
        if i < len(table.layers) - 1:
            out = np.tanh(out)
    miss = np.where(there, (z - out) ** 2, 0.0)
    total = miss.sum()
    return {"windows": len(x), "fromFar": float(miss[np.abs(z) > FAR].sum() / total),
            "byInput": dict(zip(NAMES, (miss.sum(axis=0) / total).round(4).tolist(), strict=True)),
            "largestInput": float(np.median(miss.max(axis=1) / miss.sum(axis=1)))}  # fmt: skip


def reconstructions(rows: Sequence[Json]) -> Json:
    out: Json = {}
    for group, letters in GROUPS.items():
        out[group] = {
            n: summed([r for r in rows if r["device"] in letters and r["variant"] == n])
            for n in ("robust", "linear_reconstruction", "autoencoder", *VARIANTS)
        }
    found = [r["why"] for r in rows if r.get("why", {}).get("windows")]
    many = sum(f["windows"] for f in found)
    shares = {n: round(sum(f["byInput"][n] * f["windows"] for f in found) / many, 4) for n in NAMES}
    return out | {"whyFalse": {
        "windows": many,
        "missFromValuesFurtherThanFive": round(
            sum(f["fromFar"] * f["windows"] for f in found) / many, 4),
        "medianShareOfTheLargestInput": round(median([f["largestInput"] for f in found]), 4),
        "byInput": dict(sorted(shares.items(), key=lambda p: -p[1])[:8]),
    }}  # fmt: skip


# --------------------------------------------------------------------------- rules and models
MEMBERS = ("rules", "forest", "lightgbm", "autoencoder")
TWO = "rules+two_agree"


def companies() -> list[tuple[str, ...]]:
    return [c for n in range(1, 5) for c in itertools.combinations(MEMBERS, n)]


def spoken_slots(letter: str, words: Sequence[str] = trial.SPOKEN) -> set[int]:
    """Clean ten-second slots in which a rule spoke; it speaks at the end of its evidence."""
    return {(math.ceil(s["to"]) - 1) // 10 * 10 for s in three_data.friday(letter)["signals"]
            if s["decision"] in words
            and three.clean(s["from"], letter) and three.clean(s["to"], letter)}  # fmt: skip


def together(job: tuple[str, int]) -> Json:
    """Who saw what on one later computer, before anybody is put together."""
    letter, seed = job
    own = {"forest": frozen(f"isolation_forest-{letter}-{seed}"),
           "autoencoder": frozen(f"autoencoder-{letter}-{seed}")}  # fmt: skip
    boost = {f: frozen(f"lightgbm-without-{f or 'none'}-{seed}") for f in (None, *mix.FAMILIES)}
    clean: dict[str, list[int]] = {"rules": sorted(spoken_slots(letter))}
    for name, (line, limit) in (own | {"lightgbm": boost[None]}).items():
        clean[name] = [t for t, s in calm(letter, line(three.usable("friday", letter)))
                       if s > limit]  # fmt: skip
    cases = []
    for case in mix.cases(letter):
        _, start, family, later = case
        if family is None:
            continue
        twin = (letter, start, None, 0)
        row: Json = {"family": family, "later": later, "start": start, "marks": {}, "twin": {}}
        for name, (line, limit) in (own | {"lightgbm": boost[family]}).items():
            row["marks"][name] = sorted(marks(case, line, limit))
            row["twin"][name] = sorted(marks(twin, line, limit))
        row["rules"] = mix.load(case, "rules")["alerts"] > mix.load(twin, "rules")["alerts"]
        cases.append(row)
    return {"device": letter, "seed": seed, "hours": hours(letter), "clean": clean, "cases": cases,
            "newAlerts": sorted(spoken_slots(letter, ("alerted",)))}  # fmt: skip


def agreed(marked: dict[str, list[int]]) -> list[int]:
    count = Counter(t for name, times in marked.items() if name != "rules" for t in times)
    return sorted(t for t, n in count.items() if n >= 2)


def company(rows: Sequence[Json], members: Sequence[str], pair: bool = False) -> Json:
    """Members beside each other. ``pair``: the rules, or two models over their limits at once."""
    false = strict = seen = fair = twins = 0
    delays = []
    for r in rows:
        clean = [set(r["clean"][m]) for m in members]
        clean += [set(agreed(r["clean"]))] if pair else []
        false += first.episodes(sorted(set().union(*clean)))
        if "rules" in members:  # stricter: only new alerts of a rule, not each repeated word
            clean[list(members).index("rules")] = set(r["newAlerts"])
        strict += first.episodes(sorted(set().union(*clean)))
        for c in r["cases"]:
            fair += 1
            sides = [(c["marks"][m], c["twin"][m]) for m in members if m != "rules"]
            sides += [(agreed(c["marks"]), agreed(c["twin"]))] if pair else []
            fresh = [m for m, t in sides if len(m) >= NOTICED > len(t)]
            twins += any(len(t) >= NOTICED for _, t in sides)
            seen += bool(fresh) or ("rules" in members and c["rules"])
            if fresh:
                delays.append(min(m[0] for m in fresh) + 10 - c["start"])
    length = sum(r["hours"] for r in rows)
    return {"noticed": seen, "of": fair, "falseEventsPerHour": round(false / length, 3),
            "besideNewAlertsPerHour": round(strict / length, 3),
            "twinsMarkedShare": ratio(twins, fair),
            "medianModelDelay": median(delays) if delays else None}  # fmt: skip


def togethers(rows: Sequence[Json]) -> Json:
    out: Json = {"seeds": {}}
    for seed in SEEDS:
        mine = [r for r in rows if r["seed"] == seed]
        side = {"+".join(c): company(mine, c) for c in companies()}
        side[TWO] = company(mine, ("rules",), pair=True)
        side["two_agree"] = company(mine, (), pair=True)
        who = Counter("+".join(m for m in MEMBERS if (
            c["rules"] if m == "rules" else
            len(c["marks"][m]) >= NOTICED > len(c["twin"][m]))) or "nobody"
            for r in mine for c in r["cases"])  # fmt: skip
        out["seeds"][str(seed)] = {"companies": side, "whoNoticed": dict(who.most_common())}
    sides = [s["companies"] for s in out["seeds"].values()]
    out["worthwhile"] = {n: all(
        s[n]["noticed"] - s["rules"]["noticed"] >= 12
        and max(s[n][k] - s["rules"][k]
                for k in ("falseEventsPerHour", "besideNewAlertsPerHour")) <= 1.0
        and (s[n]["twinsMarkedShare"] or 0) <= 0.10 for s in sides)
        for n in sides[0] if n.startswith("rules+")}  # fmt: skip
    return out


# ------------------------------------------------------------------ the independent recording again
def again(seed: int, name: str = "ctu-sme-11-win7ad-1") -> Json:
    """Real attacks: windows against events, and the same companies. Its one result stands."""
    from research.ai import independent_eval as one

    kept = one.prepared(name)
    rows = one.rows_of(kept)
    train, test, _ = one.split(rows)
    part = one.Part(test)
    told, spoke, false = one.by_rules(part, kept["signals"])
    models = {"lightgbm": core.read(one.opened(one.frozen()[seed]))}
    for member, method in (("forest", "isolation_forest"), ("autoencoder", "autoencoder")):
        models[member], _ = one.fitted(train, method, seed)
    one.RESAMPLES = 1  # the intervals stand in the one result; here they only cost time
    marked: dict[str, list[int]] = {}
    seen = {"rules": [e["noticed"] for e in spoke]}
    clean = {"rules": {one._slot(p["to"]) for p in false}}
    out: Json = {"seed": seed, "events": len(part.episodes), "hours": round(part.hours, 2),
                 "windowsOfEvent": sorted((sum(e["from"] <= t < e["to"] for t in part.bad)
                                           for e in part.episodes), reverse=True),
                 "rules": told, "models": {}}  # fmt: skip
    lines = [(r.start, list(r.values or [])) for r in part.usable]
    for member, table in models.items():
        scored = minutes(lines, core.scorer(table))
        hits = [t for t, s in scored if s > table.threshold]
        _, mine = one.by_model(part, scored, table.threshold)
        marked[member] = hits
        seen[member] = [e["noticed"] and not e["before"] for e in mine]
        clean[member] = {t for t in hits if t in part.clean}
        window = one.by_window(part, scored, table.threshold)
        out["models"][member] = {
            "windowRecall": window["recall"],
            "windowPrecision": window["precision"],
            "eventsNoticed": sum(seen[member]),
            "alreadyMarked": sum(e["before"] for e in mine),
        }
    out["companies"] = {"+".join(c): {
        "noticed": sum(map(any, zip(*(seen[m] for m in c), strict=True))),
        "falseEventsPerHour": round(first.episodes(sorted(set().union(*(clean[m] for m in c))))
                                    / part.hours, 3)} for c in companies()}  # fmt: skip
    pair = agreed(marked)
    _, both = one.by_model(part, [(t, 1.0) for t in pair], 0.5)
    calm_ = {t for t in pair if t in part.clean} | clean["rules"]
    out["companies"][TWO] = {
        "noticed": sum(a or b["noticed"] for a, b in zip(seen["rules"], both, strict=True)),
        "falseEventsPerHour": round(first.episodes(sorted(calm_)) / part.hours, 3)}  # fmt: skip
    return out


# --------------------------------------------------------------------------------------- the runs
JOBS: dict[str, tuple[Callable[[Any], Json], list[Any], Callable[[Any], Any]]] = {
    "forest": (forest, list(LETTERS), forests),
    "boosted": (boosted, list(itertools.product(CHANGES, mix.FAMILIES)), boosteds),
    "reconstruction": (reconstruction, list(itertools.product(LETTERS, (
        "autoencoder", "linear_reconstruction", "robust", *VARIANTS))), reconstructions),
    "together": (together, list(itertools.product(three_data.LATER, SEEDS)), togethers),
    "again": (again, list(SEEDS), list),
}  # fmt: skip


def place(name: str) -> Any:
    folder = three_data.store().parent / "master-14d"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"study-{name}.json"


def run(name: str) -> Any:
    work, jobs, tell = JOBS[name]
    begun = time.perf_counter()
    with ProcessPoolExecutor(min(WORKERS, len(jobs))) as pool:
        rows = list(pool.map(work, jobs))
    place(name).write_text(json.dumps(tell(rows)), encoding="utf-8")
    return {"study": name, "jobs": len(jobs), "seconds": round(time.perf_counter() - begun)}


def told() -> Json:
    found: Json = {
        "schema": "agnobet-model-studies-v1",
        "seeds": list(SEEDS),
        "note": "Development on seen recordings; frozen models of MASTER-13.",
    }
    found |= {n: json.loads(place(n).read_text("utf-8")) for n in JOBS if place(n).is_file()}
    audit.keep("model-studies.json", found)
    return {n: n in found for n in JOBS}


def main(arguments: Sequence[str]) -> None:
    if len(arguments) != 1 or arguments[0] not in (*JOBS, "told"):
        raise SystemExit(__doc__)
    print(json.dumps(told() if arguments[0] == "told" else run(arguments[0]), indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
