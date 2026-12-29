"""MASTER-09. Second try at the deviation model: a fairer threshold and a one-minute score.

    python -m research.ai.deviation2 explore     the five development computers; prints only
    python -m research.ai.deviation2 plan        writes the plan (commit it before the next step)
    python -m research.ai.deviation2 confirm     the six other computers, once; writes evidence

What changed against ``m07-deviation-1`` (which stays as it is, plan, limits and result):

* No input looks back ten minutes, so a score starts after about one minute instead of ten; what a
  connection attempt met (no answer, refusal, a new address) is read directly.
* The threshold comes from the whole training day: the day is cut in blocks, each block is scored
  by a forest that did not see it or its surroundings, and all those scores set the threshold.
* What is judged is the mean of the last minute's scores, not one ten-second window.

A result here is still development: seen recordings of other people's computers in 2017 and malware
laid over them on purpose. It gives no permission for live use.
"""

import hashlib
import json
import math
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean, median
from typing import Any

from research.ai import deviation as first
from research.ai import deviation_data as data
from research.ai import deviation_mix as mix
from research.ai.features2 import FEATURES

product = first.product
EVIDENCE = first.ROOT / "docs" / "evidence" / "master-09"
PLAN, RESULT = EVIDENCE / "deviation-plan.json", EVIDENCE / "deviation-results.json"
ID = "m09-deviation-2"
DEVELOPMENT, CONFIRMATION = "ACEGI", "BDFHJK"

LONG_PAST = ("attempt_targets_10m", "log_packets_1m_vs_10m")
INPUTS = (
    *((name, scale) for name, scale in product.INPUTS if name not in LONG_PAST),
    ("attempts_out_unanswered_share", "as_is"),
    ("attempts_out_refused_share", "as_is"),
    ("syn_repeat_share", "as_is"),
    ("one_way_peer_share", "as_is"),
    ("attempt_targets_1m", "log1p"),
    ("long_flow_share", "as_is"),
    ("mean_ip_packet_bytes", "log1p"),
    ("top_remote_packet_share", "as_is"),
)
# Silence that is ordinary behaviour; any other missing value makes the window unusable.
QUIET = product.QUIET | {
    "attempts_out_unanswered_share": ("no_connection_attempt",),
    "attempts_out_refused_share": ("no_connection_attempt",),
    "syn_repeat_share": ("no_syn",),
    "long_flow_share": ("no_tcp_or_udp_flow",),
}
FOREST, SEEDS = first.FOREST, first.SEEDS
KEEP_SECONDS, KEEP_LEAST = 60, 3  # the score is a mean over a minute with at least three windows
BLOCKS, GUARD = 6, 610  # parts of the training day; distance between a block and its forest's rows
FLAG_SHARE = 0.01
SESSIONS, SESSION_SECONDS = 8, 1800
NOTICED = 3  # windows over the threshold in the infected half hour
SPREAD_TARGETS, SPREAD_ANSWERED = 86.0, 0.2  # the frozen research rule for slow scans
# K1 to K4 as in m07. K5 to K7 are new: a score that never speaks must not pass.
LIMITS = first.LIMITS | {
    "controlNoticedShare": 0.10, "silentRuleNoticed": 0.80, "silentRuleAlerts": 0.20,
}  # fmt: skip
type Rows = list[tuple[int, list[float]]]
type Scorer = Callable[[Sequence[list[float]]], list[float]]


def judge(rows: Iterable[dict[str, Any]]) -> tuple[Rows, Counter[str]]:
    """Usable windows as model inputs, and why the others are not usable."""
    out: Rows = []
    why: Counter[str] = Counter()
    for r in rows:
        bad = next((f for f in product.UNUSABLE if f in r["quality"]["flags"]), None)
        named, values = dict(zip(FEATURES, r["values"], strict=True)), []
        for name, scale in INPUTS:
            value = named[name]
            if value is None:
                reason = r["missing"].get(name)
                if reason not in QUIET.get(name, ()):
                    bad = bad or reason or "input_missing"
                    break
                values.append(math.nan)
            else:
                values.append(math.log1p(value) if scale == "log1p" else float(value))
        if bad:
            why[bad] += 1
        else:
            out.append((r["start"], values))
    return out, why


def minute(times: Sequence[int], scores: Sequence[float]) -> list[tuple[int, float]]:
    """(window start, mean of the scores of the last minute); nothing where too few were usable."""
    out, begin, total = [], 0, 0.0
    for i, (at, score) in enumerate(zip(times, scores, strict=True)):
        total += score
        while times[begin] <= at - KEEP_SECONDS:
            total -= scores[begin]
            begin += 1
        if i + 1 - begin >= KEEP_LEAST:
            out.append((at, total / (i + 1 - begin)))
    return out


def forest(rows: Sequence[list[float]], seed: int = SEEDS[0]) -> Scorer:
    from sklearn.ensemble import IsolationForest

    model = IsolationForest(**FOREST, random_state=seed, n_jobs=1).fit(rows)
    return lambda x: [float(-v) for v in model.score_samples(x)]


def robust(rows: Sequence[list[float]]) -> Scorer:
    """The reference: mean of the three largest distances from the median, in robust spreads."""
    centre = []
    for column in zip(*rows, strict=True):
        seen = [v for v in column if v == v]
        middle = median(seen) if seen else 0.0
        centre.append((middle, 1.4826 * median(abs(v - middle) for v in seen) if seen else 0.0))

    def score(x: Sequence[list[float]]) -> list[float]:
        return [
            mean(sorted((abs(v - m) / s if s > 0 and v == v else 0.0
                         for v, (m, s) in zip(row, centre, strict=True)), reverse=True)[:3])
            for row in x
        ]  # fmt: skip

    return score


METHODS: dict[str, Callable[[Sequence[list[float]]], Scorer]] = {
    "robust": robust, "isolation_forest": forest,
}  # fmt: skip


def day_blocks(rows: Rows) -> list[list[int]]:
    begin, end = rows[0][0], rows[-1][0] + 1
    width = (end - begin) / BLOCKS
    parts: list[list[int]] = [[] for _ in range(BLOCKS)]
    for i, (at, _) in enumerate(rows):
        parts[int((at - begin) / width)].append(i)
    return parts


def threshold(rows: Rows, make: Callable[..., Scorer], parts: list[list[int]]) -> float:
    """Every block scored by a model that saw neither it nor what lies within ``GUARD`` of it."""
    pooled: list[float] = []
    for part in parts:
        if len(part) < 60:
            continue
        low, high = rows[part[0]][0] - GUARD, rows[part[-1]][0] + GUARD
        away = [v for at, v in rows if at < low or at > high]
        if len(away) < 100:
            continue
        times = [rows[i][0] for i in part]
        pooled += [s for _, s in minute(times, make(away)([rows[i][1] for i in part]))]
    if len(pooled) < 100:
        raise ValueError("too few windows to set a threshold")
    return first.operating_point(pooled, FLAG_SHARE)


def sessions(rows: Rows) -> list[list[int]]:
    """Eight separate half hours spread over the day, as if collected in short live sessions."""
    begin, last = rows[0][0], rows[-1][0] - SESSION_SECONDS
    starts = [begin + (last - begin) * i / (SESSIONS - 1) for i in range(SESSIONS)]
    return [[i for i, (at, _) in enumerate(rows) if s <= at < s + SESSION_SECONDS] for s in starts]


def load(kept: list[tuple[int, float]], limit: float, span: float) -> dict[str, Any]:
    hits = [at for at, s in kept if s > limit]
    return {
        "scored": len(kept), "flagged": len(hits),
        "flaggedShare": round(len(hits) / len(kept), 5),
        "episodesPerHour": round(first.episodes(hits) / (span / 3600), 4),
    }  # fmt: skip


def spread_rule(rows: list[dict[str, Any]], start: int) -> int:
    a, b = FEATURES.index("attempt_targets_10m"), FEATURES.index("attempts_answered_share_1m")
    return sum(
        r["start"] >= start and (r["values"][a] or 0) > SPREAD_TARGETS
        and r["values"][b] is not None and r["values"][b] <= SPREAD_ANSWERED
        for r in rows
    )  # fmt: skip


def device(letter: str) -> dict[str, Any]:
    days = [data.load(day, letter) for day in ("wednesday", "friday")]
    (train, why_train), (test, why_test) = (judge(d) for d in days)
    out: dict[str, Any] = {
        "device": letter,
        "windows": {"train": len(train), "test": len(test)},
        "notUsable": {"wednesday": dict(why_train), "friday": dict(why_test)},
    }
    if len(train) < first.MINIMUM["train"] or len(test) < first.MINIMUM["test"]:
        return out | {"status": "INSUFFICIENT_DATA"}
    span = days[1][-1]["start"] - days[1][0]["start"] + 10
    group = DEVELOPMENT if letter in DEVELOPMENT else CONFIRMATION
    others = [v for x in group if x != letter for _, v in judge(data.load("friday", x))[0]]
    x_train, x_test = [v for _, v in train], [v for _, v in test]
    cases = {c: mix.load(c) for c in mix.cases(letter)}
    usable = {c: judge(rows)[0] for c, rows in cases.items()}
    alerts = {c: mix.load(c, "rules")["alerts"] for c in cases}
    out |= {"status": "EVALUATED", "methods": {}, "cases": [
        {"segment": s, "malware": f, "later": k,
         "ruleAlertsAdded": alerts[_, s, f, k] - alerts[letter, s, None, 0],
         "spreadRuleWindows": spread_rule(cases[_, s, f, k], s)}
        for _, s, f, k in cases
    ]}  # fmt: skip

    def measure(name: str, make: Callable[..., Scorer], rows: Rows, parts: list[list[int]],
                more: bool) -> list[float]:  # fmt: skip
        score, limit = make([v for _, v in rows]), threshold(rows, make, parts)
        plain = score(x_test)
        about = load(minute([at for at, _ in test], plain), limit, span) | {
            "trainWindows": len(rows),
            "threshold": limit,
        }
        if more:
            about["aucOwnAgainstOtherDevices"] = round(first.auc(plain, score(others)), 5)
        for told, case in zip(out["cases"], cases, strict=True):
            seen = usable[case]
            kept = minute([at for at, _ in seen], score([v for _, v in seen])) if seen else []
            after = [(at, s > limit) for at, s in kept if at >= case[1]]
            hits = [at for at, hit in after if hit]
            told[name] = {"scored": len(after), "flagged": len(hits),
                          "firstSeconds": hits[0] + 10 - case[1] if hits else None}  # fmt: skip
        out["methods"][name] = about
        return plain

    for name, make in METHODS.items():
        plain = measure(name, make, train, day_blocks(train), True)
    again = [forest(x_train, seed)(x_test) for seed in SEEDS[1:]]
    out["methods"]["isolation_forest"]["seedSpearman"] = [
        round(first.spearman(plain, v), 4) for v in again
    ]
    parts = [p for p in sessions(train) if p]
    chosen = sorted({i for p in parts for i in p})
    place = {i: n for n, i in enumerate(chosen)}
    measure("forest_from_sessions", forest, [train[i] for i in chosen],
            [[place[i] for i in p] for p in parts], False)  # fmt: skip
    return out


def noticed(rows: Sequence[dict[str, Any]], name: str) -> dict[str, list[int]]:
    """Per malware and half hour: in how many cases it was noticed, and of how many."""
    out: dict[str, list[int]] = {}
    for r in rows:
        for c in r["cases"]:
            hit = {
                "rules": c["ruleAlertsAdded"] > 0, "spread_rule": c["spreadRuleWindows"] >= NOTICED,
            }.get(name)  # fmt: skip
            if hit is None:
                hit = c[name]["flagged"] >= NOTICED
            count = out.setdefault(f"{c['malware'] or 'control'}+{c['later'] // 3600}h", [0, 0])
            count[0] += hit
            count[1] += 1
    return out


def decide(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """K1 to K4 are judged by the code of the first experiment, unchanged."""
    done = [r for r in rows if r["status"] == "EVALUATED"]
    out = first.decide(rows)
    if not out["K1"]:
        return out
    told = {n: noticed(done, n)
            for n in ("rules", "spread_rule", *METHODS, "forest_from_sessions")}  # fmt: skip
    share = {n: {k: a / b for k, (a, b) in t.items()} for n, t in told.items()}
    control = "control+0h"
    quiet = [k for k, v in share["rules"].items()
             if k != control and v <= LIMITS["silentRuleAlerts"]]  # fmt: skip
    seen = [k for k in quiet if share["isolation_forest"][k] >= LIMITS["silentRuleNoticed"]]
    total = {n: sum(a for k, (a, _) in t.items() if k != control) for n, t in told.items()}
    out["K5"] = {"met": share["isolation_forest"][control] <= LIMITS["controlNoticedShare"],
                 "controlNoticed": told["isolation_forest"][control]}  # fmt: skip
    out["K6"] = {"met": bool(seen), "rulesSilent": quiet, "noticedByForest": seen}
    out["K7"] = {"met": total["isolation_forest"] > total["robust"], "noticedTotals": total}
    out["noticed"] = told
    extra = all(out[k]["met"] for k in ("K5", "K6", "K7"))
    if out["isolation_forest"] == "RESEARCH_CANDIDATE" and not extra:
        out["isolation_forest"] = "NO_ADDED_VALUE"
    short = [r["methods"]["forest_from_sessions"] for r in done]
    out["secondary_sessions"] = {
        "medianShare": median(m["flaggedShare"] for m in short),
        "worstShare": max(m["flaggedShare"] for m in short),
        "medianEpisodesPerHour": median(m["episodesPerHour"] for m in short),
        "note": "reported only; decides nothing",
    }
    return out


def source(name: str) -> str:
    body = (Path(__file__).parent / name).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(body).hexdigest()


def plan() -> dict[str, Any]:
    return {
        "schema": "agnobet-deviation-plan-v2", "id": ID, "follows": first.ID,
        "development": list(DEVELOPMENT), "confirmation": list(CONFIRMATION),
        "trainDay": "wednesday", "testDay": "friday",
        "inputs": INPUTS, "quiet": QUIET, "unusable": product.UNUSABLE,
        "forest": FOREST, "seeds": SEEDS, "reference": "robust: mean of the three largest",
        "score": {"meanOverSeconds": KEEP_SECONDS, "leastWindows": KEEP_LEAST},
        "threshold": {"blocks": BLOCKS, "guardSeconds": GUARD, "flagShare": FLAG_SHARE},
        "secondary": {"sessions": SESSIONS, "sessionSeconds": SESSION_SECONDS},
        "malware": {"families": list(mix.FAMILIES), "halfHoursAfterSeconds": mix.LATER,
                    "segmentStarts": mix.STARTS, "noticedWindows": NOTICED,
                    "spreadRule": [SPREAD_TARGETS, SPREAD_ANSWERED]},
        "minimum": first.MINIMUM, "limits": LIMITS,
        "code": {n: source(n) for n in ("deviation2.py", "deviation_mix.py", "deviation.py")},
        "evenIfItPasses": "no live use without independent labelled data and the user's decision",
    }  # fmt: skip


def committed_plan() -> str:
    """The plan must be in the last commit and must describe this code."""
    raw = PLAN.read_bytes()
    name = PLAN.relative_to(first.ROOT).as_posix()
    kept = subprocess.run(  # noqa: S603 - fixed arguments
        ["git", "show", f"HEAD:{name}"],  # noqa: S607
        cwd=first.ROOT, capture_output=True, check=False,
    )  # fmt: skip
    same = kept.stdout.replace(b"\r\n", b"\n") == raw.replace(b"\r\n", b"\n")
    if kept.returncode or not same or json.loads(raw) != json.loads(first.text(plan())):
        raise SystemExit("commit the current plan first")
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def run(letters: str) -> list[dict[str, Any]]:
    with ProcessPoolExecutor(6) as pool:
        return list(pool.map(device, letters))


def confirm() -> dict[str, Any]:
    digest = committed_plan()
    if RESULT.exists():
        raise SystemExit("this experiment was already run; it is run once")
    import sklearn

    begun = time.perf_counter()
    rows = run(CONFIRMATION)
    result = {
        "schema": "agnobet-deviation-result-v2", "id": ID, "planSha256": digest,
        "use": "development; seen recordings, malware laid over them; no validation",
        "library": {"scikit-learn": sklearn.__version__, "python": sys.version.split()[0]},
        "decision": decide(rows), "devices": rows,
        "precision": None, "recall": None, "f1": None, "prAuc": None,
        "whyNull": "made-up mixtures have no natural rate of attacks",
        "activation": {"status": "BLOCKED", "reasons": [
            "trained_on_other_computers", "no_independent_validation", "no_user_approval",
        ]},
        "wallSeconds": round(time.perf_counter() - begun, 1),
    }  # fmt: skip
    RESULT.write_text(first.text(result), encoding="utf-8", newline="\n")
    return result


def told(decision: dict[str, Any], rows: Sequence[dict[str, Any]]) -> str:
    lines = [json.dumps({k: v for k, v in decision.items() if k != "noticed"}, indent=1)]
    for name, table in decision.get("noticed", {}).items():
        lines.append(f"{name:22}" + "  ".join(f"{k} {a}/{b}" for k, (a, b) in table.items()))
    for r in rows:
        for name, m in r.get("methods", {}).items():
            share, hourly = 100 * m["flaggedShare"], m["episodesPerHour"]
            contrast = m.get("aucOwnAgainstOtherDevices")
            lines.append(f"{r['device']} {name:22}{share:6.2f} % {hourly:5.2f}/h  {contrast}")
    return "\n".join(lines)


def main(arguments: Sequence[str]) -> None:
    if arguments == ["explore"]:
        limits = dict(first.LIMITS)
        first.LIMITS["devices"] = len(DEVELOPMENT)  # five computers here; printed, never kept
        rows = run(DEVELOPMENT)
        print(told(decide(rows), rows))
        first.LIMITS.update(limits)
    elif arguments == ["plan"]:
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        PLAN.write_text(first.text(plan()), encoding="utf-8", newline="\n")
    elif arguments == ["confirm"]:
        result = confirm()
        print(told(result["decision"], result["devices"]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
