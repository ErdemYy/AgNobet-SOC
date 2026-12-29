"""MASTER-14D. Does the mean of a minute hide short events, and what would show them?

    python -m research.ai.short_events prepare            lays short pieces of malware over
                                                          office half hours, offline
    python -m research.ai.short_events measure <method>   isolation_forest, autoencoder or lightgbm
    python -m research.ai.short_events independent        the attacks of Windows7AD-1, again
    python -m research.ai.short_events told               the tables, also written as evidence

A model gives one score for ten seconds. What is compared is only what happens to these scores
afterwards; the models and their scores are the same in every column, and each way gets its own
threshold by the one rule of MASTER-09: at most 1 % of the scores of ordinary training traffic that
the scoring model had not seen. So no way may speak more often than another where nothing happens.

All of it is development on recordings that were seen before. The short events are pieces of real
infections (10, 30 and 60 seconds) laid over stored office traffic; nothing is sent to a network.
The ways are chosen by the five development computers; the six later ones only repeat the look."""

import gzip
import heapq
import json
import math
import sys
import time
from bisect import bisect_left
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median
from typing import Any

from research.ai import deviation as first
from research.ai import deviation2 as method
from research.ai import deviation_data as data
from research.ai import deviation_mix as mix
from research.ai import explain_audit as audit
from research.ai import own_three, sensor, three, three_data, three_models

trial: Any = three.trial
LASTING = (10, 30, 60)
# five events in a half hour, never beginning on a window's edge
EVENTS, APART, LATE = 5, 360, 3
LEAST_PACKETS, AFTER = 5, 60  # fewer packets are no event; a mark may come a minute late
WORKERS = 5
SEED = three_models.SEEDS[0]
HISTORY = 600
type Marks = list[tuple[int, float]]
type Json = dict[str, Any]


# --------------------------------------------------------------------------- what is done to scores
def kept(times: Sequence[int], scores: Sequence[float], seconds: int) -> Iterator[Sequence[float]]:
    """For every score those of the last ``seconds``, itself the last one."""
    low = 0
    for i, at in enumerate(times):
        while times[low] <= at - seconds:
            low += 1
        yield scores[low : i + 1]


def over(seconds: int, least: int) -> Callable[..., Marks]:
    def way(times: Sequence[int], scores: Sequence[float]) -> Marks:
        return [(t, math.fsum(k) / len(k))
                for t, k in zip(times, kept(times, scores, seconds), strict=True)
                if len(k) >= least]  # fmt: skip

    return way


def single(times: Sequence[int], scores: Sequence[float]) -> Marks:
    return list(zip(times, scores, strict=True))


def fading(times: Sequence[int], scores: Sequence[float], half: float = 20.0) -> Marks:
    """An exponentially weighted mean: a score counts half after 20 seconds."""
    out, weight, total, before = [], 0.0, 0.0, None
    for t, s in zip(times, scores, strict=True):
        fade = 0.0 if before is None else 0.5 ** ((t - before) / half)
        weight, total, before = weight * fade + 1, total * fade + s, t
        if weight >= 1.7:  # three windows in a row; the first ones alone are no mean
            out.append((t, total / weight))
    return out


def jump(times: Sequence[int], scores: Sequence[float]) -> Marks:
    """How far a window stands above the middle of the ten minutes before it."""
    return [
        (t, k[-1] - median(k[:-1]))
        for t, k in zip(times, kept(times, scores, HISTORY), strict=True)
        if len(k) > 12
    ]


def repeated(times: Sequence[int], scores: Sequence[float]) -> Marks:
    """Two of the last three windows are high: the second highest of them."""
    return [(t, sorted(k)[-2]) for t, k in zip(times, kept(times, scores, 30), strict=True)
            if len(k) == 3]  # fmt: skip


WAYS: dict[str, Callable[..., Marks]] = {
    "single_10s": single, "mean_30s": over(30, 2), "mean_60s": over(60, 3), "fading_mean": fading,
    "sudden_change": jump, "two_of_three": repeated,
}  # fmt: skip
SCALES = ("single_10s", "mean_30s", "mean_60s")
PRODUCT = "mean_60s"


def marks(
    times: Sequence[int], scores: Sequence[float], limits: dict[str, float]
) -> dict[str, Marks]:
    """Every way over one stretch. ``several_scales``: the largest of three means, each over its
    own limit; it is known only once those limits are."""
    out = {n: way(times, scores) for n, way in WAYS.items()}
    if all(n in limits for n in SCALES):
        parts = [dict(out[n]) for n in SCALES]
        out["several_scales"] = [
            (t, max(p[t] / limits[n] for p, n in zip(parts, SCALES, strict=True) if t in p))
            for t in times]  # fmt: skip
    return out


def limits_of(stretches: Sequence[tuple[Sequence[int], Sequence[float]]]) -> dict[str, float]:
    found: dict[str, float] = {}
    for names in (tuple(WAYS), ("several_scales",)):  # the last one needs the limits of the others
        pooled: dict[str, list[float]] = {n: [] for n in names}
        for times, scores in stretches:
            told = marks(times, scores, found)
            for n in names:
                pooled[n] += [s for _, s in told[n]]
        found |= {n: first.operating_point(v, method.FLAG_SHARE) for n, v in pooled.items()}
    return found


# ------------------------------------------------------------------------------------ short events
def store() -> Path:
    return data.store().parent / "master-14d" / "short"


type Case = tuple[str, int, str | None, int]


def cases() -> list[Case]:
    return [(x, s, f, d) for x in data.DEVICES for s in mix.STARTS
            for f, d in ((None, 0), *((f, d) for f in mix.FAMILIES for d in LASTING))]  # fmt: skip


def path(case: Case) -> Path:
    letter, start, family, lasts = case
    return store() / f"{letter}-{start}-{family or 'control'}-{lasts}.json.gz"


def pieces(family: str, lasts: int) -> list[tuple[int, list[Any]]]:
    """(when it begins after the start, packets) of the five pieces of the first half hour."""
    rows = list(mix.read(mix.infection(family, 0)))
    out = []
    for n in range(EVENTS):
        cut = [(n * APART + LATE + at - n * 300, wire, frame) for at, wire, frame in rows
               if n * 300 <= at < n * 300 + lasts]  # fmt: skip
        out.append((n * APART + LATE, cut))
    return out


def lay(case: Case) -> None:
    letter, start, family, lasts = case
    if path(case).is_file():
        return
    sensor.capture_module()
    own = mix.read(mix.segment(letter, start))
    events, rows = [], own
    if family is not None:
        laid = pieces(family, lasts)
        events = [[start + at, start + at + lasts, len(cut)] for at, cut in laid]
        bad = mix.moved((r for _, cut in laid for r in cut), family, letter, start)
        rows = heapq.merge(own, bad, key=lambda r: r[0])
    host = data.DEVICES[letter]
    rules = trial.Rules(host)
    seen = trial.windows(rows, host, rules.observe)
    windows = [json.loads(own_three.first_line(v)) for v in seen]
    signals = [s for s in rules.finish() if s["decision"] in trial.SPOKEN]
    three_data._write(path(case), {"events": events, "windows": windows, "signals": signals})


def prepare() -> Json:
    store().mkdir(parents=True, exist_ok=True)
    todo = [c for c in cases() if not path(c).is_file()]
    begun = time.perf_counter()
    with ProcessPoolExecutor(WORKERS) as pool:
        for _ in pool.map(lay, todo):
            if time.perf_counter() - begun > 100:  # goes on where it was at the next call
                pool.shutdown(cancel_futures=True)
                break
    return {"cases": len(cases()), "ready": sum(path(c).is_file() for c in cases())}


def load(case: Case) -> Json:
    with gzip.open(path(case), "rt", encoding="utf-8") as lines:
        return json.load(lines)  # type: ignore[no-any-return]


# ------------------------------------------------------------------------------- one model's look
def scored(rows: method.Rows, score: method.Scorer) -> tuple[list[int], list[float]]:
    return [t for t, _ in rows], (score([v for _, v in rows]) if rows else [])


def crossed(rows: method.Rows, make: Callable[..., method.Scorer]) -> list[Any]:
    """The training day in blocks, each scored by a model that saw neither it nor its surroundings,
    as ``deviation2.threshold`` does it."""
    out = []
    for part in method.day_blocks(rows):
        if len(part) < 60:
            continue
        low, high = rows[part[0]][0] - method.GUARD, rows[part[-1]][0] + method.GUARD
        away = [v for at, v in rows if at < low or at > high]
        out.append(scored([rows[i] for i in part], make(away)))
    return out


def clean_day(letter: str, score: method.Scorer, limits: dict[str, float]) -> dict[str, Json]:
    """The computer's Friday without the publisher's bot hour."""
    rows = three.usable("friday", letter)
    begin, end = three.span_of(letter)
    hours = sum(three.clean(slot, letter) for slot in range(begin, end, 10)) / 360
    windows = sum(three.clean(slot, letter) for slot in range(begin, end, 10))
    out = {}
    for name, told in marks(*scored(rows, score), limits).items():
        calm = [(t, s) for t, s in told if three.clean(t, letter)]
        hits = [t for t, s in calm if s > limits[name]]
        out[name] = {"scored": len(calm), "marked": len(hits), "falseEvents": first.episodes(hits),
                     "hours": hours, "windows": windows}  # fmt: skip
    return out


def noticed(told: Marks, limit: float, begin: float, end: float) -> float | None:
    """Seconds until the first mark; None when nothing within a minute after the event is marked."""
    at = bisect_left(told, (int(begin) // 10 * 10, -math.inf))
    for t, s in told[at:]:
        if t >= end + AFTER:
            return None
        if s > limit:
            return t + 10 - begin
    return None


def events(letter: str, score: method.Scorer, limits: dict[str, float],
           families: Sequence[str]) -> list[Json]:  # fmt: skip
    out = []
    for start in mix.STARTS:
        twin = load((letter, start, None, 0))
        quiet = marks(*scored(method.judge(twin["windows"])[0], score), limits)
        for family in families:
            for lasts in LASTING:
                case = load((letter, start, family, lasts))
                told = marks(*scored(method.judge(case["windows"])[0], score), limits)
                for begin, end, packets in case["events"]:
                    if packets < LEAST_PACKETS:
                        continue
                    spoke = [any(begin < s["to"] <= end + AFTER for s in side["signals"])
                             for side in (case, twin)]  # fmt: skip
                    seen = {}
                    for name in told:
                        seen[name] = [
                            noticed(told[name], limits[name], begin, end),
                            noticed(quiet[name], limits[name], begin, end) is not None,
                        ]
                    out.append({"family": family, "lasts": lasts, "packets": packets,
                                "rules": spoke, "seen": seen})  # fmt: skip
    return out


def own(job: tuple[str, str]) -> Json:
    from threadpoolctl import threadpool_limits

    letter, name = job
    make = three_models.OWN[name]
    with threadpool_limits(1):
        train = three.usable("wednesday", letter)
        limits = limits_of(crossed(train, lambda rows: make(rows, SEED).score))
        score = make([v for _, v in train], SEED).score
        return {"device": letter, "limits": limits, "clean": clean_day(letter, score, limits),
                "events": events(letter, score, limits, tuple(mix.FAMILIES))}  # fmt: skip


def labelled(job: tuple[str, str]) -> Json:
    """The frozen LightGBM that never saw this malware, on a computer it never saw. Its limits come
    from the Wednesdays of the later computers, which are not in its training either."""
    letter, family = job
    raw = three_data.store() / "models" / f"lightgbm-without-{family}-{SEED}.json"
    from research.ai import explain_core as core

    fast = core.scorer(core.read(raw.read_bytes()))

    def score(rows: Sequence[list[float]]) -> list[float]:
        return [float(s) for s in fast(rows)]

    limits = limits_of([scored(three.usable("wednesday", x), score) for x in three_data.LATER])
    return {"device": letter, "without": family, "limits": limits,
            "clean": clean_day(letter, score, limits),
            "events": events(letter, score, limits, (family,))}  # fmt: skip


def result(name: str) -> Path:
    return store().parent / f"short-{name}.json"


def measure(name: str) -> Json:
    if name == "lightgbm":
        jobs, work = [(x, f) for x in three_data.LATER for f in mix.FAMILIES], labelled
    else:
        jobs, work = [(x, name) for x in data.DEVICES], own
    begun = time.perf_counter()
    with ProcessPoolExecutor(WORKERS) as pool:
        rows = list(pool.map(work, jobs))
    result(name).write_text(json.dumps(rows), encoding="utf-8")
    return {"method": name, "parts": len(rows), "seconds": round(time.perf_counter() - begun)}


# ------------------------------------------------------------------------------------- the tables
def share(part: float, whole: float) -> float | None:
    return round(part / whole, 4) if whole else None


def table(rows: Sequence[Json]) -> Json:
    out: Json = {}
    every = [e for r in rows for e in r["events"]]
    for name in rows[0]["clean"]:
        clean = [r["clean"][name] for r in rows]
        about: Json = {
            "markedShare": share(sum(c["marked"] for c in clean), sum(c["scored"] for c in clean)),
            "falseEventsPerHour": share(sum(c["falseEvents"] for c in clean),
                                        sum(c["hours"] for c in clean)),
            "coverage": share(sum(c["scored"] for c in clean), sum(c["windows"] for c in clean)),
        }  # fmt: skip
        for lasts in LASTING:
            kind = [e["seen"][name] for e in every if e["lasts"] == lasts]
            fair = [seen for seen in kind if not seen[1]]
            delays = sorted(d for d, _ in fair if d is not None)
            about[f"{lasts}s"] = {
                "events": len(fair),
                "noticed": share(len(delays), len(fair)),
                "medianDelay": delays[len(delays) // 2] if delays else None,
            }
        out[name] = about
    out["eight_rules"] = {f"{d}s": {
        "events": len(fair := [e["rules"] for e in every if e["lasts"] == d and not e["rules"][1]]),
        "noticed": share(sum(a for a, _ in fair), len(fair))} for d in LASTING}  # fmt: skip
    return out


def together(name: str) -> Json:
    rows = json.loads(result(name).read_text("utf-8"))
    groups = {"later": three_data.LATER} if name == "lightgbm" else {
        "development": three_data.DEVELOPMENT, "later": three_data.LATER}  # fmt: skip
    return {g: table([r for r in rows if r["device"] in letters]) for g, letters in groups.items()}


def better(groups: Json) -> Json:
    """The plan's own sentence: on every group at least 0.10 more of the ten-second events, and at
    most one false event an hour more than the product's minute."""
    ways = [w for w in next(iter(groups.values())) if w not in (PRODUCT, "eight_rules")]
    return {"groups": len(groups), **{w: all(
        g[w]["10s"]["noticed"] - g[PRODUCT]["10s"]["noticed"] >= 0.10
        and g[w]["falseEventsPerHour"] - g[PRODUCT]["falseEventsPerHour"] <= 1.0
        for g in groups.values()) for w in ways}}  # fmt: skip


def by_family(name: str) -> Json:
    """Ten-second events noticed by the product's minute and by a single window, by malware."""
    rows = json.loads(result(name).read_text("utf-8"))
    out: Json = {}
    for e in (e for r in rows for e in r["events"] if e["lasts"] == 10):
        row = out.setdefault(e["family"], {"events": 0, PRODUCT: 0, "single_10s": 0, "rules": 0})
        row["events"] += 1
        for way in (PRODUCT, "single_10s"):
            row[way] += e["seen"][way][0] is not None and not e["seen"][way][1]
        row["rules"] += e["rules"][0] and not e["rules"][1]
    return out


def independent(name: str = "ctu-sme-11-win7ad-1") -> Json:
    """The kept independent source once more, for description. Its one result and decision stand."""
    from research.ai import explain_core as core
    from research.ai import independent_eval as one

    kept = one.prepared(name)
    rows = one.rows_of(kept)
    train, test, _ = one.split(rows)
    whole, part = one.Part(rows), one.Part(test)
    fit = [(r.start, list(r.values or [])) for r in train]
    out: Json = {}
    for model in ("lightgbm", "isolation_forest", "autoencoder"):
        if model == "lightgbm":
            pin = one.frozen()[SEED]
            fast, side = core.scorer(core.read(one.opened(pin))), whole
            score = lambda x, f=fast: [float(s) for s in f(x)]  # noqa: E731
            stretches = [scored(fit, score)]
        else:
            make, side = three_models.OWN[model], part
            score = make([v for _, v in fit], SEED).score
            stretches = crossed(fit, lambda x, m=make: m(x, SEED).score)
        limits = limits_of(stretches)
        told = marks(*scored([(r.start, list(r.values or [])) for r in side.usable], score), limits)
        out[model] = {"attacks": len(side.episodes), "ways": {}}
        for way, line in told.items():
            hits = [t for t, s in line if s > limits[way] and t in side.clean]
            delays = [noticed(line, limits[way], e["from"], e["to"]) for e in side.episodes]
            seen = sorted(d for d in delays if d is not None)
            out[model]["ways"][way] = {
                "noticed": len(seen), "medianDelay": seen[len(seen) // 2] if seen else None,
                "falseEventsPerHour": share(first.episodes(hits), side.hours),
                "markedShare": share(len(hits), sum(t in side.clean for t, _ in line)),
            }  # fmt: skip
    path_ = result("independent")
    path_.write_text(json.dumps(out), encoding="utf-8")
    return out


# Scores that have to stay in memory for the next one; a number is 8 bytes.
KEPT = {"single_10s": 0, "mean_30s": 3, "mean_60s": 6, "fading_mean": 3, "sudden_change": 60,
        "two_of_three": 3, "several_scales": 6}  # fmt: skip


def cost() -> Json:
    """Microseconds for one more score, one way at a time."""
    times = list(range(0, 36_000, 10))
    scores = [0.5 + 0.1 * math.sin(i) for i in range(len(times))]
    out = {}
    for name, way in WAYS.items():
        begun = time.perf_counter()
        way(times, scores)
        out[name] = round((time.perf_counter() - begun) / len(times) * 1e6, 2)
    return out


def told() -> Json:
    names = [n for n in ("isolation_forest", "autoencoder", "lightgbm") if result(n).is_file()]
    found = {
        "schema": "agnobet-short-events-v1", "seed": SEED, "product": PRODUCT,
        "note": "Development on seen recordings. Same scores in every column, one threshold rule: "
                "1 % of unseen ordinary training scores.",
        "methods": {n: together(n) for n in names},
        "tenSecondsByMalware": {n: by_family(n) for n in names},
        "independentAgain": json.loads(result("independent").read_text("utf-8"))
        if result("independent").is_file() else None,
        "microsecondsPerScore": cost(), "scoresKeptInMemory": KEPT,
        "better": {n: better(together(n)) for n in names},
    }  # fmt: skip
    audit.keep("short-events.json", found)
    return found


def main(arguments: Sequence[str]) -> None:
    match list(arguments):
        case ["prepare"]:
            found = prepare()
        case ["measure", ("isolation_forest" | "autoencoder" | "lightgbm") as name]:
            found = measure(name)
        case ["independent"]:
            found = independent()
        case ["told"]:
            found = told()
        case _:
            raise SystemExit(__doc__)
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
