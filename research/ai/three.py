"""MASTER-13. Three candidates on the same splits: isolation forest, autoencoder, LightGBM.

    python -m research.ai.three plan       writes the plan (commit it before the next step)
    python -m research.ai.three run        once; writes docs/evidence/master-13/three-results.json
    python -m research.ai.three told       prints the kept result

Two protocols, because the candidates answer two questions:

* own behaviour (isolation forest, autoencoder; references: median distance, linear
  reconstruction): each office computer's Wednesday trains, its Friday tests;
* labelled windows (LightGBM; references: logistic regression, count of tried addresses): the
  Wednesdays of five computers with four malware families laid over them train, the Fridays of six
  other computers with the fifth family test. Every family is left out once.

All of it is development data that earlier work has looked at, and the mixtures are made up on
purpose. Whatever passes is at most a development candidate and never goes live from here.
"""

import json
import math
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from importlib import import_module
from pathlib import Path
from statistics import median
from typing import Any

from research.ai import deviation as first
from research.ai import deviation2 as second
from research.ai import deviation_data as data
from research.ai import deviation_mix as mix
from research.ai import three_data as kept
from research.ai import three_models as models
from research.ai.resources import peak_rss, require

trial: Any = import_module("ai_trial")
ID = "m13-three-1"
EVIDENCE = first.ROOT / "docs" / "evidence" / "master-13"
PLAN, RESULT = EVIDENCE / "three-plan.json", EVIDENCE / "three-results.json"
CODE = ("three.py", "three_models.py", "three_data.py", "deviation2.py", "deviation_mix.py")
WORKERS = 5
NOTICED = second.NOTICED
SENSITIVITY = (1, 3, 6)  # marked windows that count as "noticed"; the middle one decides
HALF_HOUR, FULL = 1800, 150  # a clean half hour counts with at least 150 of its 180 scores
GUARD = second.GUARD  # seconds kept between the scheduled bot hour and anything called clean
OWN_REFERENCE, GENERAL_REFERENCE = "robust", "target_count"
LIMITS = second.LIMITS
type Rows = second.Rows


@cache
def usable(day: str, letter: str) -> Rows:
    """One computer's day through the shared contract; kept, for the folds read it many times."""
    return second.judge(data.load(day, letter))[0]


@cache
def laid(case: mix.Case, training: bool) -> Rows:
    return second.judge((kept if training else mix).load(case))[0]


# ----------------------------------------------------------------------------- what one score says
def span_of(letter: str) -> tuple[int, int]:
    day = data.load("friday", letter)
    return day[0]["start"], day[-1]["start"] + 10


@cache
def unclean(letter: str) -> frozenset[int]:
    """Ten-second slots within the guard of the publisher's bot hour or of a flow it labels bot."""
    spans = [(w, w + 10) for w in kept.friday(letter)["botWindows"]]
    if letter in data.SCHEDULED_BOT:
        spans.append(first.BOT_SCHEDULE)
    return frozenset(slot for low, high in spans
                     for slot in range((low - GUARD) // 10 * 10, high + GUARD, 10))  # fmt: skip


def clean(at: float, letter: str) -> bool:
    return int(at) // 10 * 10 not in unclean(letter)


def periods(times: Sequence[int], zero: int) -> list[dict[str, Any]]:
    marks = trial.together([(t - zero, t - zero + 10, t) for t in times])
    return [{"from": a, "to": b} for a, b, _ in marks]


def day_load(letter: str, scored: list[tuple[int, float]], limit: float) -> dict[str, Any]:
    """The whole Friday as in the second experiment, and its clean part beside V1's rules."""
    begin, end = span_of(letter)
    out = second.load(scored, limit, end - begin)
    calm = [(t, s) for t, s in scored if clean(t, letter)]
    hours = sum(clean(slot, letter) for slot in range(begin, end, 10)) / 360
    hits = [t for t, s in calm if s > limit]
    halves: dict[int, list[bool]] = {}
    for t, s in calm:
        halves.setdefault((t - begin) // HALF_HOUR, []).append(s > limit)
    full = [h for h in halves.values() if len(h) >= FULL]
    rules = kept.friday(letter)
    spoken = trial.rule_periods([s for s in rules["signals"] if clean(s["to"], letter)
                                 and clean(s["from"], letter)], begin, end - begin)  # fmt: skip
    alerts = [s["to"] for s in rules["signals"]
              if s["decision"] == "alerted" and clean(s["to"], letter)]  # fmt: skip
    return out | {"clean": {
        "hours": round(hours, 3), "scored": len(calm), "flagged": len(hits),
        "flaggedShare": round(len(hits) / len(calm), 5),
        "episodes": first.episodes(hits), "episodesPerHour": round(first.episodes(hits) / hours, 4),
        "halfHours": len(full),
        "halfHoursNoticed": {str(n): sum(sum(h) >= n for h in full) for n in SENSITIVITY},
        "ruleAlerts": len(alerts), "ruleAlertsPerHour": round(len(alerts) / hours, 4),
        "beside": trial.compare(periods(hits, begin), spoken),
    }}  # fmt: skip


def case_result(case: mix.Case, scored: list[tuple[int, float]], limit: float) -> dict[str, Any]:
    letter, start, family, later = case
    after = [(t, s) for t, s in scored if t >= start]
    hits = [t for t, s in after if s > limit]
    alerts = mix.load(case, "rules")["alerts"] - mix.load((letter, start, None, 0), "rules")[
        "alerts"]  # fmt: skip
    return {
        "device": letter, "segment": start, "malware": family, "later": later,
        "ruleAlertsAdded": alerts, "scored": len(after), "flagged": len(hits),
        "botWindowsBeneath": sum(
            start <= t < start + mix.LASTS for t in kept.friday(letter)["botWindows"]),
        "firstSeconds": hits[0] + 10 - start if hits else None,
    }  # fmt: skip


def bot_hour(letter: str, scored: list[tuple[int, float]], limit: float) -> dict[str, Any] | None:
    """Real, not laid-over traffic: windows with a packet of a flow the publisher labels bot."""
    rules = kept.friday(letter)
    bad = set(rules["botWindows"])
    if not bad:
        return None
    known = dict(scored)
    low, high = min(bad), max(bad) + 10
    normal = [s for t, s in scored if clean(t, letter)]
    seen = [known[t] for t in sorted(bad) if t in known]
    hits = [t for t in sorted(bad) if known.get(t, -math.inf) > limit]
    spoke = [s for s in rules["signals"]
             if s["decision"] == "alerted" and low <= s["to"] <= high + 60]  # fmt: skip
    return {
        "device": letter, "botWindows": len(bad), "scoredBotWindows": len(seen),
        "confusion": {"tp": len(hits), "fn": len(bad) - len(hits),
                      "fp": sum(s > limit for s in normal),
                      "tn": sum(s <= limit for s in normal)},
        "rankAuc": round(first.auc(normal, seen), 4) if seen and normal else None,
        "noticed": len(hits) >= NOTICED,
        "firstSeconds": hits[0] + 10 - low if hits else None,
        "ruleAlerts": dict(Counter(s["detector"] for s in spoke)),
    }  # fmt: skip


def minutes(model: Any, rows: Rows) -> list[tuple[int, float]]:
    return second.minute([t for t, _ in rows], model.score([v for _, v in rows])) if rows else []


def measured(letter: str, model: Any, limit: float, families: Iterable[str]) -> dict[str, Any]:
    """One fitted model with its threshold on one computer's Friday and that day's mixtures."""

    wanted = {None, *families}
    day = minutes(model, usable("friday", letter))
    return day_load(letter, day, limit) | {
        "cases": [case_result(c, minutes(model, laid(c, False)), limit)
                  for c in mix.cases(letter) if c[2] in wanted],
        "bot": bot_hour(letter, day, limit),
    }  # fmt: skip


def keep(model: Any, normal: Sequence[list[float]], name: str, limit: float) -> dict[str, Any]:
    """The fitted model as a file in the product's form, outside the repository. The product reads
    it back here once, so a file it would refuse stops the run."""
    raw = models.export(model, normal, name=name, version=ID, threshold=limit)
    models.read(raw)
    path = kept.store() / "models" / f"{name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(raw)
    return {"name": name, "sha256": models.digest(raw), "bytes": len(raw)}


# --------------------------------------------------------------------------------- own behaviour
def own(job: tuple[str, str]) -> dict[str, Any]:
    """One computer, one method, every seed."""
    from threadpoolctl import threadpool_limits

    letter, name = job
    with threadpool_limits(1):
        train, test = usable("wednesday", letter), usable("friday", letter)
        x_test = [v for _, v in test]
        group = kept.DEVELOPMENT if letter in kept.DEVELOPMENT else kept.LATER
        others = [v for x in group if x != letter for _, v in usable("friday", x)]
        make, parts = models.OWN[name], second.day_blocks(train)
        seeds = models.SEEDS if name in ("isolation_forest", "autoencoder") else models.SEEDS[:1]
        runs, plain = [], []
        for seed in seeds:
            begun, spent = time.perf_counter(), time.process_time()
            model = make([v for _, v in train], seed)
            fitted = time.perf_counter() - begun
            limit = second.threshold(train, lambda rows, s=seed: make(rows, s).score, parts)
            scores = model.score(x_test)
            plain.append(scores)
            runs.append({
                "seed": seed, "threshold": limit, "fitSeconds": round(fitted, 3),
                "allFitsCpuSeconds": round(time.process_time() - spent, 2),
                "epochs": getattr(model, "epochs", None),
                "model": keep(model, [v for _, v in train], f"{name}-{letter}-{seed}", limit),
                "aucOwnAgainstOtherDevices": round(first.auc(scores, model.score(others)), 5),
            } | measured(letter, model, limit, mix.FAMILIES))  # fmt: skip
        return {
            "device": letter, "method": name, "windows": {"train": len(train), "test": len(test)},
            "seedSpearman": [round(first.spearman(plain[0], v), 4) for v in plain[1:]],
            "runs": runs, "peakRssMiB": round(peak_rss() / 2**20),
        }  # fmt: skip


# -------------------------------------------------------------------------------- labelled windows
def labelled(letters: str, families: Iterable[str]) -> dict[str, Any]:
    """Wednesday windows: clean days, and mixture windows with a packet of a malicious flow.

    A mixture window without one is left out: it is neither proven normal nor malicious."""
    seconds = kept.marks()
    x, y, who, left = [], [], [], 0
    for letter in letters:
        for _, v in usable("wednesday", letter):
            x.append(v)
            y.append(0)
            who.append("clean")
    for case in kept.cases(letters):
        _, start, family, later = case
        if family not in families:
            continue
        bad = {start + s // 10 * 10 for s in seconds[f"{family}-{later}"]}
        for t, v in laid(case, True):
            if t in bad:
                x.append(v)
                y.append(1)
                who.append(family)
            else:
                left += t >= start
    groups = Counter(who)
    kinds = len(groups) - 1
    # Both sides weigh the same, and so does every malware family.
    weight = [0.5 / groups[w] if w == "clean" else 0.5 / kinds / groups[w] for w in who]
    return {"x": x, "y": y, "w": [w * len(x) for w in weight], "counts": dict(groups),
            "leftOut": left}  # fmt: skip


def general(job: tuple[str | None, str, int]) -> dict[str, Any]:
    """One left-out family (or none), one method, one seed. The threshold comes from the clean
    Wednesdays of training computers, each scored by a model that saw neither that computer nor,
    for its own stopping, any computer but a third one."""
    from threadpoolctl import threadpool_limits

    family, name, seed = job
    families = [f for f in mix.FAMILIES if f != family]
    make, ring = models.GENERAL[name], kept.DEVELOPMENT
    with threadpool_limits(1):
        begun, spent = time.perf_counter(), time.process_time()
        pooled: list[float] = []
        rounds, found = [], []
        for i, letter in enumerate(ring):
            stop = ring[(i + 1) % len(ring)]
            rest = "".join(x for x in ring if x not in (letter, stop))
            fit, held = labelled(rest, families), labelled(stop, families)
            model = make(fit["x"], fit["y"], fit["w"], seed, (held["x"], held["y"], held["w"]))
            rounds.append(model.rounds)
            pooled += [s for _, s in minutes(model, usable("wednesday", letter))]
            found.append((letter, model))
        limit = first.operating_point(pooled, second.FLAG_SHARE)
        inside = [0, 0]  # training-side check: mixtures of the computer that was left out
        for letter, model in found:
            for case in kept.cases(letter):
                if case[2] not in families:
                    continue
                scored = minutes(model, laid(case, True))
                inside[0] += sum(t >= case[1] and s > limit for t, s in scored) >= NOTICED
                inside[1] += 1
        whole = labelled(ring, families)
        final = make(whole["x"], whole["y"], whole["w"], seed, rounds=max(1, int(median(rounds))))
        test = {x: measured(x, final, limit, [family] if family else []) for x in kept.LATER}
        normal = [v for v, y in zip(whole["x"], whole["y"], strict=True) if not y]
        file = (keep(final, normal, f"{name}-without-{family or 'none'}-{seed}", limit)
                if name in models.product.SCHEMAS else None)  # fmt: skip
        friday = [v for x in kept.LATER for _, v in usable("friday", x)]
        return {
            "leftOutFamily": family, "method": name, "seed": seed, "threshold": limit,
            "rounds": rounds, "trainWindows": whole["counts"], "leftOutWindows": whole["leftOut"],
            "noticedOnTrainingSide": inside, "devices": test,
            "model": file, "seconds": round(time.perf_counter() - begun, 1),
            "cpuSeconds": round(time.process_time() - spent, 1),
            "peakRssMiB": round(peak_rss() / 2**20),
            "sample": final.score(friday[:: max(1, len(friday) // 2000)]),
        }  # fmt: skip


# ----------------------------------------------------------------------------------------- gates
def told_cases(cases: Sequence[dict[str, Any]], least: int = NOTICED) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for c in cases:
        count = out.setdefault(f"{c['malware'] or 'control'}+{c['later'] // 3600}h", [0, 0])
        count[0] += c["flagged"] >= least
        count[1] += 1
    return dict(sorted(out.items()))


def table(cases: Sequence[dict[str, Any]], least: int = NOTICED) -> dict[str, int]:
    """Laid-over cases by who noticed them. A case whose clean twin was already marked says
    nothing about the malware and stands apart."""
    noisy = {(c["device"], c["segment"]) for c in cases
             if c["malware"] is None and c["flagged"] >= least}  # fmt: skip
    out = Counter(dict.fromkeys(("both", "onlyRules", "onlyModel", "neither"), 0))
    apart = Counter(dict.fromkeys(("both", "onlyRules", "onlyModel", "neither"), 0))
    for c in cases:
        if c["malware"] is None:
            continue
        rule, model = c["ruleAlertsAdded"] > 0, c["flagged"] >= least
        kind = ("both" if model else "onlyRules") if rule else ("onlyModel" if model else "neither")
        (apart if (c["device"], c["segment"]) in noisy else out)[kind] += 1
    return dict(out) | {"cleanTwinAlreadyMarked": dict(apart)}  # type: ignore[dict-item]


def gates(
    runs: Sequence[dict[str, Any]],
    reference: Sequence[dict[str, Any]],
    spearman: Sequence[float],
    gains: Sequence[float] | None,
) -> dict[str, Any]:
    """K1 to K7 as the second experiment defines them. ``runs`` and ``reference`` hold one entry for
    each computer. K4 needs a score against other computers, so only own behaviour has it."""
    shares = [r["flaggedShare"] for r in runs]
    hourly = [r["episodesPerHour"] for r in runs]
    cases = [c for r in runs for c in r["cases"]]
    seen, plain = told_cases(cases), told_cases([c for r in reference for c in r["cases"]])
    silent = [k for k in seen if k != "control+0h" and sum(
        c["ruleAlertsAdded"] > 0 for c in cases
        if f"{c['malware'] or 'control'}+{c['later'] // 3600}h" == k
    ) <= LIMITS["silentRuleAlerts"] * seen[k][1]]  # fmt: skip
    useful = [k for k in silent if seen[k][0] >= LIMITS["silentRuleNoticed"] * seen[k][1]]
    control = seen["control+0h"]
    # The publisher labels bot flows in some of the "clean" half hours: those say nothing.
    calm = [c["flagged"] >= NOTICED for c in cases
            if c["malware"] is None and not c["botWindowsBeneath"]]  # fmt: skip
    total = [sum(a for k, (a, _) in t.items() if k != "control+0h") for t in (seen, plain)]
    out: dict[str, Any] = {
        "K1": {"met": len(runs) >= LIMITS["devices"], "computers": len(runs)},
        "K2": {"met": median(shares) <= LIMITS["medianShare"]
               and max(shares) <= LIMITS["worstShare"]
               and median(hourly) <= LIMITS["medianEpisodesPerHour"],
               "medianShare": median(shares), "worstShare": max(shares),
               "medianEpisodesPerHour": median(hourly), "worstEpisodesPerHour": max(hourly)},
        "K3": {"met": min(spearman, default=1.0) >= LIMITS["spearman"],
               "worstSpearman": min(spearman, default=None)},
        "K5": {"met": control[0] <= LIMITS["controlNoticedShare"] * control[1],
               "controlNoticed": control},
        "K5b": {"met": bool(calm) and sum(calm) <= LIMITS["controlNoticedShare"] * len(calm),
                "controlNoticed": [sum(calm), len(calm)]},
        "K6": {"met": bool(useful), "rulesSilent": silent, "noticed": useful},
        "K7": {"met": total[0] > total[1], "noticed": total[0], "reference": total[1],
               "of": sum(n for k, (_, n) in seen.items() if k != "control+0h")},
    }  # fmt: skip
    if gains is not None:
        wins = sum(g > 0 for g in gains)
        out["K4"] = {"met": wins >= LIMITS["winShare"] * len(gains)
                     and median(gains) >= LIMITS["medianAucGain"],
                     "wins": wins, "medianAucGain": round(median(gains), 5)}  # fmt: skip
    if not out["K1"]["met"]:
        out["status"] = "INSUFFICIENT_DATA"
    elif not out["K2"]["met"]:
        out["status"] = "REJECTED_LOAD"
    elif not out["K3"]["met"]:
        out["status"] = "REJECTED_UNSTABLE"
    else:
        rest = all(v["met"] for k, v in out.items() if k in ("K4", "K5", "K5b", "K6", "K7"))
        out["status"] = "DEVELOPMENT_CANDIDATE" if rest else "NO_ADDED_VALUE"
    return dict(sorted(out.items())) | {"noticed": seen}


def summary(runs: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Clean time of all computers together, next to the rules, and every laid-over case."""
    calm = [r["clean"] for r in runs]
    cases = [c for r in runs for c in r["cases"]]
    hours = sum(c["hours"] for c in calm)
    beside = Counter[str]()
    for c in calm:
        beside.update(c["beside"])
    bots = [r["bot"] for r in runs if r["bot"]]
    return {
        "cleanHours": round(hours, 2), "episodes": sum(c["episodes"] for c in calm),
        "episodesPerHour": round(sum(c["episodes"] for c in calm) / hours, 4),
        "worstComputerPerHour": max(c["episodesPerHour"] for c in calm),
        "flaggedShare": round(sum(c["flagged"] for c in calm) / sum(c["scored"] for c in calm), 5),
        "worstComputerShare": max(c["flaggedShare"] for c in calm),
        "ruleAlerts": sum(c["ruleAlerts"] for c in calm),
        "ruleAlertsPerHour": round(sum(c["ruleAlerts"] for c in calm) / hours, 4),
        "besideRules": dict(beside),
        "halfHours": sum(c["halfHours"] for c in calm),
        "halfHoursNoticed": {str(n): sum(c["halfHoursNoticed"][str(n)] for c in calm)
                             for n in SENSITIVITY},
        "laidOver": {str(n): table(cases, n) for n in SENSITIVITY},
        "botHour": bots,
    }  # fmt: skip


def decide(owned: Sequence[dict[str, Any]], pooled: Sequence[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {"own": {}, "labelled": {}}
    for group, letters in (("development", kept.DEVELOPMENT), ("later", kept.LATER)):
        by = {(r["device"], r["method"]): r for r in owned if r["device"] in letters}
        side: dict[str, Any] = {}
        for name in models.OWN:
            rows = [by[x, name] for x in letters]
            reference = [by[x, OWN_REFERENCE]["runs"][0] for x in letters]
            seeds = []
            for i in range(len(rows[0]["runs"])):
                runs = [r["runs"][i] for r in rows]
                gains = [a["aucOwnAgainstOtherDevices"] - b["aucOwnAgainstOtherDevices"]
                         for a, b in zip(runs, reference, strict=True)]  # fmt: skip
                spearman = [v for r in rows for v in r["seedSpearman"]]
                judged = gates(runs, reference, spearman, gains)
                seeds.append({"seed": runs[0]["seed"], "gates": judged, "summary": summary(runs)})
            side[name] = seeds
        out["own"][group] = side
    for name in models.GENERAL:
        out["labelled"][name] = []
        for seed in sorted({r["seed"] for r in pooled if r["method"] == name}):
            folds = [r for r in pooled if r["method"] == name and r["seed"] == seed]
            left = [r for r in folds if r["leftOutFamily"] is not None]
            others = {r["leftOutFamily"]: r for r in pooled if r["method"] == GENERAL_REFERENCE}
            first_seed = {r["leftOutFamily"]: r for r in pooled
                          if r["method"] == name and r["seed"] == models.SEEDS[0]}  # fmt: skip
            spearman = [] if seed == models.SEEDS[0] else [
                round(first.spearman(first_seed[r["leftOutFamily"]]["sample"], r["sample"]), 4)
                for r in folds]  # fmt: skip
            # One entry for each fold and computer: a fold's model never saw the malware it meets.
            runs = [d for r in left for d in r["devices"].values()]
            plain = [d for r in left for d in others[r["leftOutFamily"]]["devices"].values()]
            whole = next(r for r in folds if r["leftOutFamily"] is None)
            out["labelled"][name].append({
                "seed": seed, "gates": gates(runs, plain, spearman, None),
                "summaryOfFolds": {r["leftOutFamily"]: summary(list(r["devices"].values()))
                                   for r in left},
                "allFamilies": summary(list(whole["devices"].values())),
                "noticedOnTrainingSide": {str(r["leftOutFamily"]): r["noticedOnTrainingSide"]
                                          for r in folds},
            })  # fmt: skip
    return out | {"extra": added_value(out)}


def added_value(out: dict[str, Any]) -> dict[str, Any]:
    """The autoencoder also has to earn its place beside the simpler methods (plan, A1 and A2)."""
    later = out["own"]["later"]
    mine = [s["gates"]["K7"]["noticed"] for s in later["autoencoder"]]
    noisy = [s["summary"]["halfHoursNoticed"]["3"] for s in later["autoencoder"]]
    linear = later["linear_reconstruction"][0]
    trees = later["isolation_forest"][0]
    return {
        "A1": {"met": min(mine) > linear["gates"]["K7"]["noticed"]
               and min(mine) >= trees["gates"]["K7"]["noticed"],
               "autoencoder": mine, "linear": linear["gates"]["K7"]["noticed"],
               "isolationForest": trees["gates"]["K7"]["noticed"]},
        "A2": {"met": max(noisy) <= trees["summary"]["halfHoursNoticed"]["3"],
               "autoencoder": noisy,
               "isolationForest": trees["summary"]["halfHoursNoticed"]["3"]},
    }  # fmt: skip


# ------------------------------------------------------------------------------------------ plan
def plan() -> dict[str, Any]:
    return {
        "schema": "agnobet-three-plan-v1", "id": ID, "follows": [first.ID, second.ID],
        "use": "development; every recording was seen before; mixtures are made up on purpose",
        "contract": models.product.CONTRACT, "contractSha256": models.product.CONTRACT_SHA256,
        "inputs": models.product.INPUTS, "seeds": models.SEEDS,
        "own": {"methods": list(models.OWN), "train": "wednesday", "test": "friday",
                "groups": {"development": kept.DEVELOPMENT, "later": kept.LATER},
                "threshold": {"blocks": second.BLOCKS, "guardSeconds": GUARD,
                              "flagShare": second.FLAG_SHARE},
                "forest": second.FOREST, "autoencoder": models.AUTOENCODER,
                "linearComponents": models.COMPONENTS},
        "labelled": {"methods": list(models.GENERAL), "trainComputers": kept.DEVELOPMENT,
                     "trainDay": "wednesday", "testComputers": kept.LATER, "testDay": "friday",
                     "leftOutFamilies": list(mix.FAMILIES), "trainStarts": kept.STARTS,
                     "testStarts": mix.STARTS, "halfHoursAfterSeconds": mix.LATER,
                     "positive": "a window with a packet of a flow the publisher calls malicious",
                     "lightgbm": models.LIGHTGBM, "earlyStopping": models.EARLY_STOP,
                     "logistic": models.LOGISTIC,
                     "multiClass": "not done: one recording for each family"},
        "score": {"meanOverSeconds": second.KEEP_SECONDS, "leastWindows": second.KEEP_LEAST},
        "noticed": {"windows": NOTICED, "sensitivity": SENSITIVITY},
        "clean": {"halfHourSeconds": HALF_HOUR, "leastScores": FULL,
                  "botSchedule": first.BOT_SCHEDULE, "botComputers": data.SCHEDULED_BOT},
        "references": {"own": OWN_REFERENCE, "labelled": GENERAL_REFERENCE},
        "limits": LIMITS,
        "extra": {"K5b": "K5 again, over the control half hours without a flow labelled bot",
                  "A1": "autoencoder notices more than the linear reference and no less than the "
                        "forest, with every seed",
                  "A2": "autoencoder marks no more clean half hours than the forest, any seed"},
        "attempts": "one setting for each method, one run; every seed is reported",
        "independentMetrics": None,
        "whyNull": "no independent labels: publisher labels on seen data, or made-up mixtures",
        "evenIfItPasses": "no live use without independent labelled data and the user's decision",
        "code": {n: second.source(n) for n in CODE},
        "productCode": {n: _product(n) for n in ("ai_trial.py", "ai_trial_models.py")},
    }  # fmt: skip


def _product(name: str) -> str:
    import hashlib

    body = (first.ROOT / "deploy" / "professional-live" / name).read_bytes()
    return hashlib.sha256(body.replace(b"\r\n", b"\n")).hexdigest()


def committed() -> str:
    raw = PLAN.read_bytes().replace(b"\r\n", b"\n")
    name = PLAN.relative_to(first.ROOT).as_posix()
    held = subprocess.run(  # noqa: S603 - fixed arguments
        ["git", "show", f"HEAD:{name}"],  # noqa: S607
        cwd=first.ROOT, capture_output=True, check=False,
    )  # fmt: skip
    if held.returncode or held.stdout.replace(b"\r\n", b"\n") != raw:
        raise SystemExit("commit the plan first")
    if json.loads(raw) != json.loads(first.text(plan())):
        raise SystemExit("the plan does not describe this code")
    return models.digest(raw)


def run() -> dict[str, Any]:
    digest = committed()
    if RESULT.exists():
        raise SystemExit("this experiment was already run; it is run once")
    at_start = require(kept.store(), kept.MIN_RAM, kept.MIN_DISK)
    begun = time.perf_counter()
    slow = [(x, n) for n in ("autoencoder", "isolation_forest", "linear_reconstruction", "robust")
            for x in data.DEVICES]  # fmt: skip
    wide = [(f, n, s) for n in models.GENERAL for f in (*mix.FAMILIES, None)
            for s in (models.SEEDS if n == "lightgbm" else models.SEEDS[:1])]  # fmt: skip
    with ProcessPoolExecutor(WORKERS) as pool:
        a = [pool.submit(own, j) for j in slow]
        b = [pool.submit(general, j) for j in wide]
        owned = [f.result() for f in a]
        print("own", round(time.perf_counter() - begun), flush=True)
        pooled = [f.result() for f in b]
    decision = decide(owned, pooled)
    for r in pooled:
        del r["sample"]
    import lightgbm
    import sklearn

    result = {
        "schema": "agnobet-three-result-v1", "id": ID, "planSha256": digest,
        "use": plan()["use"], "atStart": at_start,
        "library": {"scikit-learn": sklearn.__version__, "lightgbm": lightgbm.__version__,
                    "python": sys.version.split()[0]},
        "independentMetrics": dict.fromkeys(("precision", "recall", "f1", "prAuc", "rocAuc")),
        "whyNull": plan()["whyNull"], "decision": decision, "own": owned, "labelled": pooled,
        "activation": {"status": "BLOCKED", "reasons": [
            "no_independent_validation", "no_user_approval"]},
        "wallSeconds": round(time.perf_counter() - begun, 1),
    }  # fmt: skip
    RESULT.write_text(json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n",
                      encoding="utf-8", newline="\n")  # fmt: skip
    return result


def told(result: dict[str, Any]) -> str:
    lines = []
    d = result["decision"]
    sides = [(f"{g}:{n}", s) for g, side in d["own"].items() for n, s in side.items()]
    sides += [(f"labelled:{n}", s) for n, s in d["labelled"].items()]
    for name, seeds in sides:
        for s in seeds:
            g = s["gates"]
            met = " ".join(f"{k}{'+' if v['met'] else '-'}" for k, v in g.items()
                           if k[0] == "K")  # fmt: skip
            c = s.get("summary") or s["allFamilies"]
            lines.append(f"{name:36}{g['status']:22}{met}  share {100 * g['K2']['medianShare']:.2f}"
                         f"/{100 * g['K2']['worstShare']:.2f} %  ep/h {c['episodesPerHour']}  "
                         f"control {g['K5']['controlNoticed']}  half hours "
                         f"{c['halfHoursNoticed']['3']}/{c['halfHours']}  noticed "
                         f"{g['K7']['noticed']}/{g['K7']['of']}")  # fmt: skip
    return "\n".join([*lines, json.dumps(d["extra"])])


def main(arguments: Sequence[str]) -> None:
    if arguments == ["plan"]:
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        PLAN.write_text(first.text(plan()), encoding="utf-8", newline="\n")
    elif arguments == ["run"]:
        print(told(run()))
    elif arguments == ["told"]:
        print(told(json.loads(Path(RESULT).read_text(encoding="utf-8"))))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
