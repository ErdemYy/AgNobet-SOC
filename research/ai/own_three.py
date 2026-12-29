"""MASTER-13. The candidates on your own computer's days, V1's rules beside them, and a frozen
candidate for a day that nobody has seen yet.

    python -m research.ai.own_three rules       V1's eight rules on the kept test day (reads the
                                                recording of that day once, keeps counts)
    python -m research.ai.own_three compare     every method: first day trains, second day tests
    python -m research.ai.own_three marks       what the forest marked on that day, to a local file
    python -m research.ai.own_three candidate   trains on both days and freezes model and threshold
    python -m research.ai.own_three check       what a new recording needs; starts none
    python -m research.ai.own_three evaluate    the frozen candidate on one new day, once

Everything personal stays under the folder of ``own_training`` and goes when its sources go. The
second day has been looked at before, so ``compare`` is development, not proof. Nothing here is
read by the product.
"""

import json
import os
import shutil
import sys
import time
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from heapq import merge
from importlib import import_module
from ipaddress import ip_address
from itertools import islice
from pathlib import Path
from typing import Any

from research.ai import deviation as first
from research.ai import deviation2 as method
from research.ai import deviation_mix as mix
from research.ai import own_training as own
from research.ai import sensor, three_data, three_models

ID = "m13-own-1"
VALID_HALVES, FULL = 10, 150  # half hours a new day needs; scores (of 180) a full one has
DISK, LONGEST = 6 * 2**30, 6  # bytes and hours one recording may take
trial: Any = import_module("ai_trial")


def folder() -> Path:
    return own.store() / "candidate"


def expire() -> None:
    """A model learned from a day is not kept longer than that day's summary."""
    own.purge("", expired=True)
    about = folder() / "about.json"
    if about.is_file() and time.time() >= json.loads(about.read_text("utf-8"))["deleteAfter"]:
        shutil.rmtree(folder())


def split() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The two days of the earlier experiment: training entries and test entries."""
    known = own.entries()
    days = sorted({e["day"] for e in known})
    if len(days) < 2:
        raise SystemExit("two days are needed")
    return [e for e in known if e["day"] == days[0]], [e for e in known if e["day"] == days[1]]


def training(chosen: Sequence[dict[str, Any]]) -> tuple[method.Rows, list[list[int]]]:
    rows: method.Rows = []
    parts: list[list[int]] = []
    for n, about in enumerate(chosen):
        mine, _ = method.judge(own.load(about["id"], "windows"))
        parts += [[len(rows) + i for i in p] for p in own.halves(mine, about["seconds"])]
        rows += [(n * own.APART + t, v) for t, v in mine]
    return rows, parts


# ------------------------------------------------------------------------------------- V1's rules
def recording(name: str) -> Path:
    for run in own.runs():
        done = run / own.DONE
        if done.is_file() and json.loads(done.read_text("utf-8"))["id"] == name:
            return run
    raise SystemExit("the recording of this summary is no longer there")


def _day(job: tuple[list[Path], str]) -> dict[str, Any]:
    paths, host = job
    sensor.capture_module()
    rules = trial.Rules(host)
    rows = [json.loads(first_line(v)) for v in trial.windows(own.packets(paths), host,
                                                             rules.observe)]  # fmt: skip
    zero = rows[0]["start"]
    for row in rows:
        row["start"] -= zero
    signals = [s | {"from": s["from"] - zero, "to": s["to"] - zero} for s in rules.finish()]
    return {"zero": zero, "windows": rows, "signals": signals, "errors": rules.errors}


def first_line(vector: Any) -> str:
    from research.ai import deviation_data as data

    return data.line(vector)


def _segment(job: tuple[list[Path], str, int, int, str | None]) -> list[dict[str, Any]]:
    """One part of the day alone, or with a malware's half hours laid over the same packets."""
    paths, host, zero, start, family = job
    sensor.capture_module()
    low, high = zero + start - mix.BEFORE, zero + start + mix.LASTS
    mine = []
    for record in own.packets(paths):
        if record[0] >= high + 60:
            break  # the packets come in time order, but for a moment
        if low <= record[0] < high:
            mine.append(record)
    out = []
    for later in mix.LATER if family else (0,):
        rules = trial.Rules(host)
        laid = own.laid(family, later, host, zero + start) if family else ()
        for record in merge(mine, laid, key=lambda r: r[0]):
            rules.observe(record)
        signals = rules.finish()
        out.append({
            "malware": family, "later": later, "start": start, "alerts": len(rules.book.alerts),
            "detectors": dict(Counter(s["detector"] for s in signals)),
        })  # fmt: skip
    return out


def beginning(paths: list[Path], host: str) -> int:
    """The first window of the day, as the summary counted it."""
    return int(next(iter(trial.windows(islice(own.packets(paths), 200_000), host))).start)


def rules() -> dict[str, Any]:
    """Same packets, same times as the summary; it must also give the summary's windows again.
    Every part is kept when it is done (numbers only), so a stopped run goes on where it was."""
    out = {}
    for about in split()[1]:
        run = recording(about["id"])
        note = json.loads((run / own.NOTE).read_text(encoding="utf-8-sig"))
        host, paths = str(ip_address(note["address"])), own.files(run)
        sensor.capture_module()
        zero, parts = beginning(paths, host), own.store() / about["id"] / "rules-parts"
        parts.mkdir(exist_ok=True)
        todo: dict[str, tuple[Any, Any]] = {"day": (_day, (paths, host))}
        for start in own.starts(0, about["seconds"]):
            for family in (None, *mix.FAMILIES):
                todo[f"{start}-{family}"] = (_segment, (paths, host, zero, start, family))
        left = {n: j for n, j in todo.items() if not (parts / f"{n}.json.gz").is_file()}
        with ProcessPoolExecutor(own.workers(paths, about["seconds"])) as pool:
            running = {pool.submit(work, job): name for name, (work, job) in left.items()}
            for done in as_completed(running):
                three_data._write(parts / f"{running[done]}.json.gz", done.result())
                print(f"{running[done]} done", file=sys.stderr, flush=True)
        kept = {n: own.load(about["id"], f"rules-parts/{n}") for n in todo}
        day: Any = kept.pop("day")
        cases = [case for part in kept.values() for case in part]
        same = day["windows"] == own.load(about["id"], "windows") and day["zero"] == zero
        whole = {"signals": day["signals"], "cases": cases, "errors": day["errors"],
                 "sameWindows": same}  # fmt: skip
        three_data._write(own.store() / about["id"] / "rules.json.gz", whole)
        shutil.rmtree(parts)  # this run's own parts, now in one file
        out[f"day-{len(out) + 1}"] = {
            "sameWindowsAsSummary": same, "cases": len(cases), "errors": day["errors"],
            "alerts": sum(s["decision"] == "alerted" for s in day["signals"])}  # fmt: skip
    return out


# ---------------------------------------------------------------------------------- one split, all
def beside(score: method.Scorer, limit: float, chosen: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The clean day and the laid-over cases, next to what the rules said about the same packets."""
    table = Counter(dict.fromkeys(("both", "onlyRules", "onlyModel", "neither"), 0))
    apart = Counter(table)
    periods, alerts, full = Counter[str](), 0, [0, 0]
    seconds = 0
    for about in chosen:
        spoken = own.load(about["id"], "rules")
        seconds += about["seconds"]
        rows, _ = method.judge(own.load(about["id"], "windows"))
        day = method.minute([t for t, _ in rows], score([v for _, v in rows]))
        hits = [t for t, s in day if s > limit]
        mine = [{"from": a, "to": b} for a, b, _ in trial.together([(t, t + 10, t) for t in hits])]
        periods.update(trial.compare(
            mine, trial.rule_periods(spoken["signals"], 0, about["seconds"])))  # fmt: skip
        alerts += sum(s["decision"] == "alerted" for s in spoken["signals"])
        for part in valid(day):
            full[0] += sum(s > limit for s in part) >= method.NOTICED
            full[1] += 1
        known = {(c["malware"], c["later"], c["start"]): c["alerts"] for c in spoken["cases"]}
        for case in own.load(about["id"], "mixtures"):
            begin = case["start"]
            rows, _ = method.judge(case["windows"])
            kept = method.minute([t for t, _ in rows], score([v for _, v in rows]))
            noticed = sum(t >= begin and s > limit for t, s in kept) >= method.NOTICED
            added = known[case["malware"], case["later"], begin] > known[None, 0, begin]
            twin = sum(begin <= t < begin + mix.LASTS for t in hits) >= method.NOTICED
            kind = (("both" if noticed else "onlyRules") if added
                    else ("onlyModel" if noticed else "neither"))  # fmt: skip
            (apart if twin else table)[kind] += 1
    hours = seconds / 3600
    return {
        "hours": round(hours, 2), "periods": dict(periods), "ruleAlerts": alerts,
        "ruleAlertsPerHour": round(alerts / hours, 3), "fullHalfHoursNoticed": full,
        "cases": dict(table), "casesWhoseCleanTwinWasMarked": dict(apart),
    }  # fmt: skip


def valid(scored: Sequence[tuple[int, float]]) -> list[list[float]]:
    """Half hours of the recording, side by side, with enough scores to say anything."""
    halves: dict[int, list[float]] = {}
    for t, s in scored:
        halves.setdefault(t // own.HALF_HOUR, []).append(s)
    return [h for h in halves.values() if len(h) >= FULL]


def compare() -> dict[str, Any]:
    train, test = split()
    rows, parts = training(train)
    x = [v for _, v in rows]
    out: dict[str, Any] = {
        "id": ID, "windows": {"train": len(rows), "test": sum(e["usable"] for e in test)},
        "independent": False, "limits": own.LIMITS, "own": [], "office": [],
    }  # fmt: skip
    for name, make in three_models.OWN.items():
        seeded = name in ("isolation_forest", "autoencoder")
        for seed in three_models.SEEDS if seeded else three_models.SEEDS[:1]:
            limit = method.threshold(rows, lambda r, m=make, s=seed: m(r, s).score, parts)
            score = make(x, seed).score
            result = own.measure(score, limit, test)
            out["own"].append({"method": name, "seed": seed, "measured": result,
                               "decision": own.decide(result),
                               "beside": beside(score, limit, test)})  # fmt: skip
    # Models fitted on the office computers only, on a network and a year they never saw.
    for path in sorted((three_data.store() / "models").glob("lightgbm-without-*.json")):
        family = path.stem.split("-")[2]
        table = three_models.read(path.read_bytes())

        def score(lines: Sequence[list[float]], t: Any = table) -> list[float]:
            return [t.score(v) for v in lines]

        for day, chosen in (("first", train), ("second", test)):
            m = own.measure(score, table.threshold, chosen)
            unseen = {k: v for k, v in m["noticed"].items() if k.startswith(f"{family}+")}
            out["office"].append({
                "model": path.stem, "day": day, "flaggedShare": m["flaggedShare"],
                "episodesPerHour": m["episodesPerHour"],
                "cleanHalfHoursNoticed": m["cleanHalfHoursNoticed"],
                "unseenFamilyNoticed": unseen})  # fmt: skip
    (own.store() / "result-m13.json").write_text(first.text(out), encoding="utf-8", newline="\n")
    return out


# --------------------------------------------------------------------------------- the known marks
def marks() -> dict[str, Any]:
    """Which inputs stood away from their usual level where the forest marked the test day. The
    values go to a local file; what is printed names inputs and directions only."""
    train, test = split()
    rows, parts = training(train)
    x = [v for _, v in rows]
    model = three_models.Forest(x)
    limit = method.threshold(rows, method.forest, parts)
    table = three_models.read(three_models.export(model, x, name="day", version=ID,
                                                  threshold=limit))  # fmt: skip
    title = "# İşaretlenen dakikalar (yalnız bu bilgisayarda)"  # noqa: RUF001 - Turkish
    lines, told = [title, ""], []
    for about in test:
        raw = own.load(about["id"], "windows")
        mine, _ = method.judge(raw)
        values = dict(mine)
        day = method.minute([t for t, _ in mine], model.score([v for _, v in mine]))
        high = sorted((s / limit for _, s in day), reverse=True)
        spoken = own.load(about["id"], "rules")["signals"]
        marked = [(t, t + 10, (t, s)) for t, s in day if s > limit]
        for begin, end, items in trial.together(marked):
            around = [t for t, _ in day if begin - 300 <= t < end + 300]
            strongest = max(items, key=lambda i: i[1])[0]
            drivers = three_models.product.drivers(table, values[strongest], 6)
            seen = [d for d in drivers if d["usual"] is not None]
            told.append({
                "minute": begin // 60, "seconds": end - begin, "markedWindows": len(items),
                "peakOverThreshold": round(max(s for _, s in items) / limit, 4),
                "coverageAround": round(len(around) / ((end - begin + 600) / 10), 3),
                "rulesAtTheSameTime": sorted({s["detector"] for s in spoken
                                              if begin - 60 <= s["to"] and s["from"] <= end + 60}),
                "inputs": [(d["name"], "above" if d["value"] > d["usual"] else "below")
                           for d in seen],
            })  # fmt: skip
            lines += [f"## Dakika {begin // 60}, {end - begin} saniye", "",
                      "| Ölçüm | Görülen | Olağan | Uzaklık |",  # noqa: RUF001 - Turkish
                      "|---|---|---|---|"]  # fmt: skip
            lines += [f"| {d['name']} | {d['value']:.4g} | {d['usual']:.4g} | "
                      f"{d['distance']:.3g} |" for d in seen] + [""]  # fmt: skip
        told.append({"highestScoresOverThreshold": [round(v, 4) for v in high[:12]],
                     "scoresWithinFivePercent": sum(0.95 < v <= 1 for v in high),
                     "scored": len(day), "windows": len(raw)})  # fmt: skip
    path = own.store() / "isaretler.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return {"marks": told, "file": path.name}


# -------------------------------------------------------------------------- the candidate, frozen
def candidate() -> dict[str, Any]:
    if folder().exists():
        raise SystemExit("a frozen candidate exists; it is not trained again")
    train = [e for part in split() for e in part]
    rows, parts = training(train)
    x = [v for _, v in rows]
    limit = method.threshold(rows, method.forest, parts)
    raw = three_models.export(three_models.Forest(x), x, name="own", version=ID, threshold=limit)
    three_models.read(raw)
    about = {
        "id": ID, "method": method.ID, "modelSha256": three_models.digest(raw),
        "trainWindows": len(rows), "lastTrainingDay": max(e["day"] for e in train),
        "needs": {"fullHalfHours": VALID_HALVES, "scoresInOne": FULL}, "limits": own.LIMITS,
        "deleteAfter": min(e["deleteAfter"] for e in train), "status": "WAITS_FOR_A_NEW_DAY",
    }  # fmt: skip
    folder().mkdir()
    (folder() / "model.json").write_bytes(raw)
    (folder() / "about.json").write_text(first.text(about), encoding="utf-8", newline="\n")
    return about


def frozen() -> tuple[dict[str, Any], Any]:
    if not (folder() / "about.json").is_file():
        raise SystemExit("there is no frozen candidate; run 'candidate' first")
    about = json.loads((folder() / "about.json").read_text("utf-8"))
    raw = (folder() / "model.json").read_bytes()
    if three_models.digest(raw) != about["modelSha256"]:
        raise SystemExit("the candidate's file has changed; it is not used")
    return about, three_models.read(raw)


def new_day(table: Any, after: int) -> tuple[list[dict[str, Any]], int]:
    """The first later day with enough valid time, else the one with most. The choice looks at
    valid time only, never at a mark, so nobody can go on recording until a day passes."""
    best: tuple[list[dict[str, Any]], int] = ([], 0)
    for day in sorted({e["day"] for e in own.entries() if e["day"] > after}):
        chosen = [e for e in own.entries() if e["day"] == day]
        have = valid_time(table, chosen)
        if have >= VALID_HALVES:
            return chosen, have
        best = max(best, (chosen, have), key=lambda b: b[1])
    return best


def valid_time(table: Any, chosen: Sequence[dict[str, Any]]) -> int:
    count = 0
    for about in chosen:
        rows, _ = method.judge(own.load(about["id"], "windows"))
        count += len(valid(method.minute([t for t, _ in rows], [table.score(v) for _, v in rows])))
    return count


def evaluate() -> dict[str, Any]:
    about, table = frozen()
    kept = folder() / "result.json"
    if kept.is_file():
        return json.loads(kept.read_text("utf-8"))  # type: ignore[no-any-return]
    chosen, have = new_day(table, about["lastTrainingDay"])
    out: dict[str, Any] = {"id": ID, "fullHalfHours": have, "needed": VALID_HALVES}
    if have < VALID_HALVES:
        # Only the valid time is told: a result seen too early could decide when to stop.
        return out | {"status": "MORE_VALID_TIME_NEEDED"}

    def score(lines: Sequence[list[float]]) -> list[float]:
        return [table.score(v) for v in lines]

    result = own.measure(score, table.threshold, chosen)
    noisy = 0
    for e in chosen:
        rows, _ = method.judge(own.load(e["id"], "windows"))
        day = method.minute([t for t, _ in rows], score([v for _, v in rows]))
        noisy += sum(sum(s > table.threshold for s in h) >= method.NOTICED for h in valid(day))
    result["cleanHalfHoursNoticed"] = [noisy, have]
    out |= {"status": "TESTED_ONCE", "measured": result, "decision": own.decide(result),
            "says": "false marks on one normal day; nothing about real attacks"}  # fmt: skip
    kept.write_text(first.text(out), encoding="utf-8", newline="\n")
    return out


def check() -> dict[str, Any]:
    """Looks only; no recording is started and no packet is read."""
    from datetime import date

    recorder = Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Wireshark/dumpcap.exe"
    free = shutil.disk_usage(own.store()).free
    known = own.entries()
    today = date.today().toordinal()
    out: dict[str, Any] = {
        "recorderInstalled": recorder.is_file(), "diskEnough": free >= DISK,
        "newDay": not known or today > max(e["day"] for e in known),
        "needed": {"fullHalfHours": VALID_HALVES, "adviceHours": LONGEST},
        "startsARecording": False,
    }  # fmt: skip
    try:
        about, table = frozen()
    except SystemExit as why:
        return out | {"ready": False, "candidate": str(why)}
    left = int((about["deleteAfter"] - time.time()) // 86_400)
    out |= {
        "candidate": about["status"],
        "daysUntilItIsDeleted": left,
        "fullHalfHoursSoFar": new_day(table, about["lastTrainingDay"])[1],
    }
    return out | {"ready": bool(out["recorderInstalled"] and out["diskEnough"] and out["newDay"]
                                and left >= 0)}  # fmt: skip


COMMANDS = {"rules": rules, "compare": compare, "marks": marks, "candidate": candidate,
            "check": check, "evaluate": evaluate}  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    if len(arguments) != 1 or arguments[0] not in COMMANDS:
        raise SystemExit(__doc__)
    expire()
    print(json.dumps(COMMANDS[arguments[0]](), indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
