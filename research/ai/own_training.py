"""MASTER-09. The second experiment's method on the traffic of your own computer.

    python -m research.ai.own_training prepare       summaries of every finished new recording
    python -m research.ai.own_training train         earlier days train, the last day tests
    python -m research.ai.own_training list
    python -m research.ai.own_training purge raw | all | <id>

``scripts/kendi_kaydim.ps1`` makes the recordings; this file starts none. ``prepare`` reads them
once and keeps numbers only: the v2 features of each ten-second window, why one is missing, the
quality of the window and on which day it was. Addresses, ports, names, payload and clock times
are not kept. ``purge raw`` then deletes the recordings already summarised. Summaries go after 14
days. The method, its threshold and its limits are those of ``deviation2``; nothing is tuned here.
A model from here stays research: the product neither reads nor needs it.
"""

import argparse
import gzip
import heapq
import json
import os
import re
import secrets
import shutil
import time
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from ipaddress import ip_address
from itertools import chain
from pathlib import Path
from typing import IO, Any

from research.ai import deviation as first
from research.ai import deviation2 as method
from research.ai import deviation_data as data
from research.ai import deviation_mix as mix
from research.ai import sensor
from research.ai.fast import FastWindows
from research.ai.features import Record
from research.ai.features2 import SCHEMA_SHA256

SCHEMA, KEEP_DAYS = "agnobet-own-training-v1", 14
NOTE, DONE, LOG = "beyan.json", "hazirlandi.json", "dumpcap.txt"
LOST = 0.001  # share of packets that may be missing; written before the third day was recorded
SETTLED = 90  # seconds without a write before a recording counts as finished
HALF_HOUR, REST = 1800, 600  # a last part shorter than REST belongs to the one before it
APART = 10**7  # seconds put between recordings, so that none is another one's surroundings
LEAST = {"train": 1000, "parts": 6, "test": 360}
SEGMENTS = 4
LIMITS = {
    "flaggedShare": 0.02, "episodesPerHour": 2.0,  # the median limits, here for one computer
    "cleanHalfHoursNoticed": 0.10, "silentRuleNoticed": 0.80,
}  # fmt: skip
RULES_MISS = ("hide_and_seek", "mirai")  # first half hour, in all 22 cases of deviation2


def recordings() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "kendi-kayit"


def store() -> Path:
    return data.store().parent / "own-training"


def entries() -> list[dict[str, Any]]:
    """What this tool made itself; any other folder is left alone."""
    out = []
    for path in sorted(store().glob("*/source.json")):
        about = json.loads(path.read_text(encoding="utf-8"))
        if about.get("schema") == SCHEMA and about.get("id") == path.parent.name:
            out.append(about)
    return sorted(out, key=lambda e: (e["day"], e["createdAt"]))


def runs() -> list[Path]:
    """Folders of the recorder; without its note a folder is not one."""
    return sorted(p.parent for p in recordings().glob(f"*/{NOTE}"))


def files(run: Path) -> list[Path]:
    return sorted(p for p in run.glob("kayit*.pcap") if p.stat().st_size > 24)


def read(stream: IO[bytes]) -> Iterator[Record]:
    broken = sensor.capture_module().CaptureError
    try:
        yield from sensor.records(stream)
    except broken:
        if stream.read(1):  # only a last packet cut off by a closed window is let go
            raise


def packets(paths: Iterable[Path]) -> Iterator[Record]:
    def one(path: Path) -> Iterator[Record]:
        with sensor.open_recording(path) as stream:
            yield from read(stream)

    yield from data.ordered(chain.from_iterable(map(one, paths)), Counter())


def closing(rows: Iterable[Record], host: str) -> Iterator[dict[str, Any]]:
    """Each ten-second window as soon as nothing can be added to it any more."""
    made = FastWindows([ip_address(host)], sensor.capture_module().endpoints)
    for _, vector in made.run(iter(rows)):
        yield json.loads(data.line(vector))
    for _, vector in made.finish_pairs():
        yield json.loads(data.line(vector))


def windows(rows: Iterable[Record], host: str) -> list[dict[str, Any]]:
    return list(closing(rows, host))


def loss(run: Path) -> tuple[int, int] | None:
    """Packets received and dropped, from the recorder's own last words; None if it said none."""
    try:
        told = (run / LOG).read_text("utf-8", errors="replace")
    except OSError:
        return None
    found = re.findall(r"received/dropped on interface .*: (\d+)/(\d+) \(pcap:", told)
    return (int(found[-1][0]), int(found[-1][1])) if found else None


def whole(run: Path) -> bool:
    """Few enough packets are missing. The first two days left no such record; a recording that
    should have one and has none was not closed properly and is not used."""
    if not (run / LOG).exists():
        return True
    seen = loss(run)
    return seen is not None and seen[1] <= LOST * (seen[0] + seen[1])


def near(paths: Sequence[Path], low: float, high: float) -> list[Path]:
    """The files that can hold a packet between two times; a file is up to half an hour long."""
    begins = [next(iter(packets([p])))[0] for p in paths]
    ends = [*begins[1:], float("inf")]
    return [p for p, a, b in zip(paths, begins, ends, strict=True) if a < high + 2 and b > low - 2]


def laid(family: str, later: int, host: str, start: int) -> Iterator[Record]:
    """An infected device's half hour under the own address, from ``start`` on."""
    old, new = ip_address(mix.FAMILIES[family]).packed, ip_address(host).packed
    for at, wire, frame in mix.read(mix.infection(family, later)):
        ends = b"".join(new if a == old else a for a in (frame[26:30], frame[30:34]))
        yield start + at, wire, frame[:26] + ends + frame[34:]


def mixtures(job: tuple[list[Path], str, int]) -> list[dict[str, Any]]:
    paths, host, start = job
    sensor.capture_module()  # makes the product folder importable in this process
    span = (start - mix.BEFORE, start + mix.LASTS)
    close = near(paths, *span)

    def own() -> Iterator[Record]:  # read again for each case: 45 busy minutes are a gigabyte
        return (r for r in packets(close) if span[0] <= r[0] < span[1])

    return [
        {"malware": f, "later": k, "start": start,
         "windows": windows(heapq.merge(own(), laid(f, k, host, start), key=lambda r: r[0]), host)}
        for f in mix.FAMILIES for k in mix.LATER
    ]  # fmt: skip


def starts(begin: int, end: int) -> list[int]:
    low, high = begin + mix.BEFORE, end - mix.LASTS
    if high < low:
        return []
    count = min(SEGMENTS, 1 + (high - low) // HALF_HOUR)
    return [low + (high - low) * i // max(1, count - 1) for i in range(count)]


def workers(paths: Iterable[Path], seconds: int) -> int:
    """Each process keeps 45 minutes of packets in memory; all of them together about 2 GB."""
    rate = sum(p.stat().st_size for p in paths) / 80 / max(seconds, 1)  # 80: mostly short packets
    held = rate * (mix.BEFORE + mix.LASTS) * 240
    return max(1, min(SEGMENTS, int(2 * 1024**3 / max(held, 1))))


def prepare(run: Path) -> dict[str, Any]:
    note = json.loads((run / NOTE).read_text(encoding="utf-8-sig"))
    if note.get("ownComputer") is not True or note.get("ownNetwork") is not True:
        raise SystemExit("the recording does not state that computer and network are your own")
    if not whole(run):
        raise SystemExit("too many packets are missing, or the recorder did not say how many")
    host, paths = str(ip_address(note["address"])), files(run)
    sensor.capture_module()
    rows = windows(packets(paths), host) if paths else []
    if not rows:
        raise SystemExit("no packet of this computer in the recording; nothing kept")
    zero, last = rows[0]["start"], rows[-1]["start"] + 10
    day = date.fromisoformat(run.name[:8]).toordinal()
    # The first day can only ever train, and mixtures are only for testing.
    may_test = any(e["day"] < day for e in entries())
    jobs = [(paths, host, s) for s in starts(zero, last)] if may_test else []
    with ProcessPoolExecutor(max(1, len(jobs))) as pool:
        mixed = [case for part in pool.map(mixtures, jobs) for case in part]
    for case in mixed:
        case["start"] -= zero
    for row in chain(rows, *(case["windows"] for case in mixed)):
        row["start"] -= zero
    name, now = secrets.token_hex(6), time.time()
    about = {
        "schema": SCHEMA, "id": name, "day": day,
        "featureSchemaSha256": SCHEMA_SHA256, "windows": len(rows), "seconds": last - zero,
        "usable": len(method.judge(rows)[0]), "mixtures": len(mixed),
        "packetsReceivedAndDropped": loss(run),
        "createdAt": now, "deleteAfter": now + KEEP_DAYS * 86_400,
    }  # fmt: skip
    part = store() / f"{name}.partial"
    part.mkdir(parents=True)
    try:
        for file, content in (("windows", rows), ("mixtures", mixed)):
            with gzip.open(part / f"{file}.json.gz", "wt", encoding="utf-8") as out:
                json.dump(content, out, allow_nan=False)
        (part / "source.json").write_text(first.text(about), encoding="utf-8", newline="\n")
        part.rename(store() / name)
    finally:
        if part.is_dir():  # stopped or failed: nothing half-made stays
            shutil.rmtree(part)
    (run / DONE).write_text(json.dumps({"id": name}), encoding="utf-8")
    return about


def prepare_all() -> dict[str, Any]:
    out: dict[str, Any] = {"prepared": [], "stillRecording": 0, "unusable": []}
    for run in runs():
        if (run / DONE).exists():
            continue
        if any(time.time() - p.stat().st_mtime < SETTLED for p in run.glob("kayit*")):
            out["stillRecording"] += 1
            continue
        try:
            out["prepared"].append(prepare(run))
        except (SystemExit, ValueError) as why:  # a damaged part does not stop the others
            out["unusable"].append(str(why))
    return out


def load(name: str, kind: str) -> list[dict[str, Any]]:
    with gzip.open(store() / name / f"{kind}.json.gz", "rt", encoding="utf-8") as lines:
        content: list[dict[str, Any]] = json.load(lines)
    return content


def halves(rows: method.Rows, seconds: int) -> list[list[int]]:
    """Positions of a recording's windows by half hour of the recording."""
    count = max(1, (seconds - REST) // HALF_HOUR + 1)
    parts: list[list[int]] = [[] for _ in range(count)]
    for i, (at, _) in enumerate(rows):
        parts[min(at // HALF_HOUR, count - 1)].append(i)
    return [p for p in parts if p]


def measure(score: method.Scorer, limit: float, chosen: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Load on clean traffic, and what is noticed when malware is laid over the same traffic."""
    scored = flagged = marks = clean = noisy = 0
    seconds = 0.0
    seen: dict[str, list[int]] = {}
    for about in chosen:
        rows, _ = method.judge(load(about["id"], "windows"))
        seconds += about["seconds"]
        kept = method.minute([t for t, _ in rows], score([v for _, v in rows])) if rows else []
        hits = [t for t, s in kept if s > limit]
        scored, flagged = scored + len(kept), flagged + len(hits)
        marks += first.episodes(hits)
        for part in halves([(t, []) for t, _ in kept], about["seconds"]):
            clean += 1
            noisy += sum(kept[i][1] > limit for i in part) >= method.NOTICED
        for case in load(about["id"], "mixtures"):
            rows, _ = method.judge(case["windows"])
            kept = method.minute([t for t, _ in rows], score([v for _, v in rows])) if rows else []
            hit = sum(t >= case["start"] and s > limit for t, s in kept) >= method.NOTICED
            count = seen.setdefault(f"{case['malware']}+{case['later'] // 3600}h", [0, 0])
            count[0], count[1] = count[0] + hit, count[1] + 1
    return {
        "scored": scored, "hours": round(seconds / 3600, 2),
        "flaggedShare": round(flagged / scored, 5) if scored else None,
        "episodesPerHour": round(marks / (seconds / 3600), 3),
        "cleanHalfHoursNoticed": [noisy, clean], "noticed": seen,
    }  # fmt: skip


def decide(m: dict[str, Any]) -> dict[str, Any]:
    noisy, clean = m["cleanHalfHoursNoticed"]
    missed = [m["noticed"].get(f"{f}+0h", [0, 0]) for f in RULES_MISS]
    out = {
        "load": m["flaggedShare"] <= LIMITS["flaggedShare"]
        and m["episodesPerHour"] <= LIMITS["episodesPerHour"],
        "quiet": noisy <= LIMITS["cleanHalfHoursNoticed"] * clean,
        "useful": any(n and a >= LIMITS["silentRuleNoticed"] * n for a, n in missed),  # K6
    }
    return out | {"result": "RESEARCH_CANDIDATE" if all(out.values()) else "REJECTED"}


def train() -> dict[str, Any]:
    """The last recorded day only tests; every earlier day only trains."""
    known = entries()
    days = sorted({e["day"] for e in known})
    waiting = store() / "candidate" / "about.json"  # MASTER-13: measured once, on enough valid time
    if days and waiting.is_file():
        last = json.loads(waiting.read_text("utf-8"))["lastTrainingDay"]
        if days[-1] > last:
            raise SystemExit(
                "a frozen candidate waits for this day; this command would show a result too early."
                " Use 'python -m research.ai.own_three check' and 'evaluate'."
            )
    test = [e for e in known if len(days) > 1 and e["day"] == days[-1]]
    rows: method.Rows = []
    parts: list[list[int]] = []
    for n, about in enumerate(e for e in known if e not in test):
        own, _ = method.judge(load(about["id"], "windows"))
        parts += [[len(rows) + i for i in p] for p in halves(own, about["seconds"])]
        rows += [(n * APART + t, v) for t, v in own]
    full = [p for p in parts if len(p) >= 60]
    have = {"train": len(rows), "parts": len(full), "test": sum(e["usable"] for e in test)}
    out: dict[str, Any] = {"method": method.ID, "have": have, "needed": LEAST, "shadow": "BLOCKED"}
    if have["train"] < LEAST["train"] or have["parts"] < LEAST["parts"]:
        return out | {"status": "MORE_TRAINING_TRAFFIC_NEEDED"}
    score = method.forest([v for _, v in rows])
    limit = method.threshold(rows, method.forest, parts)
    out |= {"status": "TRAINED_NOT_TESTED", "threshold": limit}
    if have["test"] < LEAST["test"]:
        return out
    tested = measure(score, limit, test)
    out |= {"status": "TESTED", "test": tested, "limits": LIMITS, "decision": decide(tested)}
    (store() / "result.json").write_text(first.text(out), encoding="utf-8", newline="\n")
    return out


def purge(what: str, *, expired: bool = False) -> int:
    gone = 0
    if what == "raw":
        for run in runs():
            if (run / DONE).exists():
                shutil.rmtree(run)
                gone += 1
        return gone
    for about in entries():
        if what in ("all", about["id"]) or (expired and time.time() >= about["deleteAfter"]):
            shutil.rmtree(store() / about["id"])
            gone += 1
    return gone


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "train", "list"):
        commands.add_parser(name)
    commands.add_parser("purge").add_argument("what")
    given = parser.parse_args(arguments)
    purge("", expired=True)
    out: Any
    if given.command == "purge":
        out = {"deleted": purge(given.what)}
    else:
        out = {"prepare": prepare_all, "train": train, "list": entries}[given.command]()
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
