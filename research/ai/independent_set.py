"""MASTER-14B. The decision over several independent computers together, fixed before any data.

    python -m research.ai.independent_set template   writes the conditions, before any data
    python -m research.ai.independent_set state      which computers are measured; tells no number
    python -m research.ai.independent_set evaluate   once, after every named computer was looked at

``independent_eval`` judges one computer and can only refuse. Here K1 to K7 are applied as MASTER-13
applied them to eleven computers: medians and the worst computer for the load, sums for the rest.
Nothing is loosened. W1 is new and only tightens: the Windows computers must also carry the load
limits alone, so that a quiet Mac or Linux computer cannot hide a loud Windows one.

The six computers stood in one network in one week and come from one publisher. Passing here says
"passed on one network" and never opens live use.
"""

import json
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from statistics import median
from typing import Any

from research.ai import deviation as first
from research.ai import independent_eval as single
from research.ai import three_models as models
from research.ai.independent import Row, Unfit, need

SCHEMA, ID = "agnobet-independent-set-v1", "m14-independent-set-1"
# Named before the first download, in the order of the request. None is replaced by another later.
COMPUTERS = {
    "ctu-sme-11-win7ad-1": "windows", "ctu-sme-11-win7full-1": "windows",
    "ctu-sme-11-win7full-2": "windows", "ctu-sme-11-win7full-3": "windows",
    "ctu-sme-11-ubuntu2204-1": "linux", "ctu-sme-11-macbook-1": "macos",
}  # fmt: skip
OWN = ("isolation_forest", "autoencoder")  # only these have a score "against other computers"
LIMITS, LEAST, NOTICED = single.LIMITS, single.LEAST, str(single.NOTICED)
MISSING = ["another_publisher", "windows_10_or_11", "six_windows_computers", "user_decision"]
type Json = dict[str, Any]


def method() -> Json:
    return {
        "schema": SCHEMA, "id": ID, "computers": COMPUTERS, "networks": 1, "publishers": 1,
        "single": single.ID, "limits": {k: LIMITS[k] for k in sorted(LIMITS)}, "least": LEAST,
        "coverageOfMaliciousWindows": single.COVERAGE,
        "whoCounts": {
            "K1": "computers with enough labelled time (N1); operating system does not matter, as "
                  "in MASTER-13",
            "load": "every computer with measurable clean time, also one that K1 does not count",
            "detection": "every computer with a labelled episode",
        },
        "conditions": {
            "K1": "at least six computers",
            "K2": "marked share of clean scores: median <= 2 %, worst <= 5 %; median of false "
                  "alarms an hour <= 2",
            "K3": "worst rank agreement between seeds >= 0.90",
            "K4": "own behaviour only: better than the plain reference on >= 2/3 of the computers, "
                  "median gain >= 0.02",
            "K5": "at most 10 % of all clean half hours marked",
            "K6": "a kind of attack that the rules meet in <= 20 % of its episodes, noticed in "
                  ">= 80 %",
            "K7": "more episodes noticed than by the plain reference",
            "A1": "autoencoder: more episodes than linear, not fewer than the forest",
            "A2": "autoencoder: not more marked clean half hours than the forest",
            "N2": "enough malicious windows with a score (coverage), over all computers",
            "W1": "K2 and K5 once more on the Windows computers alone; new, only tightens",
        },
        "everySeedMustMeetThem": True, "accepted": False, "stillMissing": MISSING,
        "sameNetwork": "one event can reach several of these computers: they are six computers, "
                       "but not six independent networks",
    }  # fmt: skip


# -------------------------------------------------------------------------------------- the numbers
def taken(result: Json, name: str, at: int) -> Json | None:
    """One seed of one method on one computer, on the part it is judged on."""
    runs = result["metrics"]["methods"][name]["runs"]
    if not runs:
        return None
    run: Json = runs[min(at, len(runs) - 1)]
    return run.get("wholeRecording", run)  # type: ignore[no-any-return]


def load(runs: Sequence[Json]) -> Json:
    """K2 and K5 over computers. Without a number there is no "met"."""
    clean = [r["cleanTime"] for r in runs if r["cleanTime"]["markedShare"] is not None]
    halves = [c for c in clean if c["halfHoursMarked"] is not None]
    if not clean:
        return {"K2": {"met": None}, "K5": {"met": None}}
    shares = [c["markedShare"] for c in clean]
    hourly = median(c["falseAlarmsPerHour"] for c in clean)
    marked, of = sum(c["halfHoursMarked"][NOTICED] for c in halves), sum(
        c["halfHours"] for c in halves)  # fmt: skip
    return {
        "K2": {"met": median(shares) <= LIMITS["medianShare"]
               and max(shares) <= LIMITS["worstShare"]
               and hourly <= LIMITS["medianEpisodesPerHour"],
               "computers": len(clean), "medianShare": round(median(shares), 5),
               "worstShare": round(max(shares), 5), "medianFalseAlarmsPerHour": round(hourly, 4)},
        "K5": {"met": marked <= LIMITS["controlNoticedShare"] * of if halves else None,
               "computers": len(halves), "marked": marked, "of": of},
    }  # fmt: skip


def noticed(runs: Sequence[Json]) -> int:
    return sum(r["episodes"]["noticed"] for r in runs)


def labelled(decision: Json) -> bool:
    """Enough labelled time in every seed (N1); a method that was not trained has none."""
    seeds = decision.get("seeds", [])
    return bool(seeds) and all(s["N1"]["met"] is True for s in seeds)


def seed(results: dict[str, Json], gains: dict[str, Json] | None, name: str, at: int) -> Json:
    """One seed of one method over all computers."""

    def of(which: str, i: int = at) -> list[Json]:
        return [r for r in (taken(v, which, i) for v in results.values()) if r is not None]

    runs = of(name)
    enough = [k for k, v in results.items() if labelled(v["metrics"]["decisions"][name])]
    out: Json = {"K1": {"met": len(enough) >= LIMITS["devices"], "computers": len(enough)}}
    out |= load(runs)
    said = [a for v in results.values() for a in v["metrics"]["methods"][name]["seedAgreement"]]
    out["K3"] = {"met": None if not said or None in said else min(said) >= LIMITS["spearman"],
                 "worst": None if not said or None in said else min(said)}  # fmt: skip
    if name in OWN:
        won = [g[name][at] - g["robust"][0] for g in (gains or {}).values()]
        out["K4"] = {"met": sum(w > 0 for w in won) >= LIMITS["winShare"] * len(won)
                     and median(won) >= LIMITS["medianAucGain"] if len(won) > 1 else None,
                     "computers": len(won), "wins": sum(w > 0 for w in won),
                     "medianGain": round(median(won), 5) if won else None}  # fmt: skip
    kinds: dict[str, Json] = {}
    for r in runs:
        for kind, row in r["kinds"].items():
            mine = kinds.setdefault(kind, {"episodes": 0, "model": 0, "rules": 0})
            for k in mine:
                mine[k] += row[k]
    groups = {k: g for k, g in kinds.items() if g["episodes"] >= LEAST["episodesInAGroup"]}
    silent = [k for k, g in groups.items()
              if g["rules"] <= LIMITS["silentRuleAlerts"] * g["episodes"]]  # fmt: skip
    least = LIMITS["silentRuleNoticed"]
    useful = [k for k in silent if groups[k]["model"] >= least * groups[k]["episodes"]]
    out["K6"] = {"met": bool(useful) if groups else None, "rulesSilent": sorted(silent),
                 "noticed": sorted(useful)}  # fmt: skip
    seen, plain = noticed(runs), noticed(of(single.REFERENCE[name], 0))
    out["K7"] = {"met": seen > plain if runs else None, "noticed": seen, "reference": plain}
    cells = [r["windows"]["confusion"] for r in runs if r["windows"]["confusion"]]
    judged = sum(c["tp"] + c["fn"] for c in cells)
    every = judged + sum(c["fnWithoutScore"] for c in cells)
    out["N2"] = {"met": judged >= single.COVERAGE * every if every else None,
                 "coverage": round(judged / every, 5) if every else None}  # fmt: skip
    windows = load([r for r in (taken(v, name, at) for k, v in results.items()
                                if COMPUTERS[k] == "windows") if r is not None])  # fmt: skip
    both = [windows["K2"]["met"], windows["K5"]["met"]]
    out["W1"] = {"met": False if False in both else None if None in both else True} | windows
    if name == "autoencoder":
        trees, line = of("isolation_forest"), noticed(of("linear_reconstruction", 0))
        out["A1"] = {"met": seen > line and seen >= noticed(trees) if runs else None,
                     "noticed": seen, "linear": line, "forest": noticed(trees)}  # fmt: skip
        a, b = out["K5"].get("marked"), load(trees)["K5"].get("marked")
        out["A2"] = {"met": None if a is None or b is None else a <= b, "marked": a, "forest": b}
    return out


def decide(results: dict[str, Json], gains: dict[str, Json] | None, name: str) -> Json:
    """Every seed has to meet every condition, and even then nothing is accepted."""
    seeds = [seed(results, gains, name, i) for i in range(len(models.SEEDS))]

    def met(key: str) -> bool | None:
        said = [s[key]["met"] for s in seeds]
        return False if False in said else None if None in said else True

    every = {key: met(key) for key in seeds[0]}
    if every["K1"] is not True:
        status = "INSUFFICIENT_DATA"
    elif every["K2"] is False or every["W1"] is False:
        status = "REJECTED_LOAD"
    elif every["N2"] is False:
        status = "REJECTED_COVERAGE"
    elif every["K3"] is False:
        status = "REJECTED_UNSTABLE"
    elif False in every.values():
        status = "NO_ADDED_VALUE"
    elif None in every.values():
        status = "NOT_MEASURABLE"
    else:
        status = "PASSED_ON_ONE_NETWORK"
    return {"status": status, "accepted": False, "met": every, "seeds": seeds,
            "stillMissing": MISSING}  # fmt: skip


def cross(kept: Mapping[str, Sequence[Row]]) -> dict[str, Json]:
    """K4: does a computer's own model find other computers' clean traffic more unusual than its
    own? The models are fitted once more by the same recipe and seeds; no attack is used."""
    parts = {k: single.split(rows) for k, rows in kept.items()}
    parts = {k: p for k, p in parts.items() if p[0]}
    calm = {}
    for k, (_, test, _) in parts.items():
        clean = single.Part(test).clean
        calm[k] = [r.values for r in test if r.values is not None and r.start in clean]
    out: dict[str, Json] = {}
    for k, (train, _, _) in parts.items():
        others = [v for x, rows in calm.items() if x != k for v in rows]
        if not calm[k] or not others:
            continue
        out[k] = {}
        for name in ("robust", *OWN):
            seeds = models.SEEDS if name in OWN else models.SEEDS[:1]
            out[k][name] = []
            for s in seeds:
                table = single.fitted(train, name, s)[0]
                mine, far = ([v for v in map(table.score, rows) if v is not None]
                             for rows in (calm[k], others))  # fmt: skip
                out[k][name].append(round(first.auc(mine, far), 5))
    return out


# ------------------------------------------------------------------------------------ the one look
def template_path() -> Path:
    return single.evidence() / "independent-set-template.json"


def result_path() -> Path:
    return single.evidence() / "independent-set-result.json"


def state() -> Json:
    """Measured, refused by the compatibility check, or not looked at yet. No number of a model."""
    out = {}
    for name, system in COMPUTERS.items():
        where, told = single.paths(name), "not_looked_at"
        if where["evidence"].is_file():
            told = "measured"
        elif where["prepared"].is_file():
            fits = single.prepared(name)["check"]["verdict"] == "COMPATIBLE"
            told = "prepared" if fits else "not_usable"
        out[name] = {"system": system, "state": told}
    return out


def evaluate() -> Json:
    template, digest = single.committed_json(template_path(), "template_not_committed")
    need(template == single.as_json(method()), "template_differs_from_the_code")
    need(not result_path().exists(), "already_evaluated")
    now = state()
    need(all(v["state"] in ("measured", "not_usable") for v in now.values()), "computers_missing")
    results, rows = {}, {}
    for name in (k for k, v in now.items() if v["state"] == "measured"):
        results[name], _ = single.committed_json(single.paths(name)["evidence"],
                                                 "result_not_committed")  # fmt: skip
        kept = single.prepared(name)
        need(kept["source"] == results[name]["source"]["sourceJsonSha256"], "prepared_changed")
        rows[name] = single.rows_of(kept)
    gains = cross(rows)
    out = single.as_json({
        "schema": SCHEMA, "id": ID, "templateSha256": digest, "computers": now,
        "ownAgainstOthers": gains,
        "decisions": {n: decide(results, gains, n) for n in single.CANDIDATES},
        "activation": "BLOCKED",
    })  # fmt: skip
    single.write_new(result_path(), first.text(out))
    return {k: v["status"] for k, v in out["decisions"].items()}


def write_template() -> Json:
    template_path().parent.mkdir(parents=True, exist_ok=True)
    template_path().write_text(first.text(method()), encoding="utf-8", newline="\n")
    return {"written": template_path().name, "next": "commit it before any source is evaluated"}


COMMANDS: dict[str, Callable[[], Json]] = {
    "template": write_template, "state": state, "evaluate": evaluate,
}  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    if len(arguments) != 1 or arguments[0] not in COMMANDS:
        raise SystemExit(__doc__)
    try:
        print(json.dumps(COMMANDS[arguments[0]](), indent=1))
    except Unfit as why:
        raise SystemExit(f"REFUSED: {why}") from why


if __name__ == "__main__":
    main(sys.argv[1:])
