"""MASTER-09. Ordinary office traffic with an infected device's packets laid over it.

    python -m research.ai.deviation_mix prepare      cut the Friday segments of all computers (once)
    python -m research.ai.deviation_mix windows ACEGI   the extractor over every case of these
    python -m research.ai.deviation_mix rules ACEGI     the same cases through V1's rules

A score that flags little is only useful if it flags something. Two segments of each office
computer's Friday are kept as packets; the packets of a real infected device (IoT-23 development
scenarios) are given that computer's address and merged in, as if it had been infected at that
minute. The same segment without them is the control. Both go through the product's extractor.

Made up on purpose and only for development: the malware came from small Linux devices, not from
an office computer, and the recordings were seen in earlier work. No validation, no accuracy.
"""

import gzip
import heapq
import json
import sys
import time
from collections import Counter
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from ipaddress import ip_address
from pathlib import Path
from typing import Any

from research.ai import deviation_data as data
from research.ai import sensor
from research.ai.fast import FastWindows
from research.ai.features import Record

# Friday 11:30 and 14:30 (UTC-3): outside the publisher's bot hour.
STARTS = (1499437800, 1499448600)
BEFORE, LASTS = 900, 1800  # clean minutes that fill the ten-minute history, then the infection
FAMILIES = {
    "hakai": "192.168.100.113", "hide_and_seek": "192.168.100.103", "mirai": "192.168.1.195",
    "muhstik": "192.168.2.5", "torii": "192.168.100.103",
}  # fmt: skip
LATER = (0, 6 * 3600)  # which half hour of the infection, from the publisher's first bad flow


def store() -> Path:
    return data.store().parent / "master-09"


def raw(family: str) -> Path:
    found = sorted((data.store().parent / "ai-01b" / "raw" / family).glob("*.pcap"))
    if len(found) != 1:
        raise SystemExit(f"{family}: one recording expected, {len(found)} found")
    return found[0]


def segment(letter: str, start: int) -> Path:
    return store() / "segments" / f"friday-{letter}-{start}.pcap"


def infection(family: str, later: int) -> Path:
    return store() / "infections" / f"{family}-{later}.pcap"


def _segments(letters: tuple[str, ...]) -> dict[str, int]:
    sensor.capture_module()  # makes the product folder importable in this process
    names = {data.packed(x): x for x in letters}
    kept: dict[tuple[str, int], list[Record]] = {(x, s): [] for x in letters for s in STARTS}
    path = data.DATASET / "PCAPs" / data.DAYS["friday"]
    for a, b, record in data.frames(path, frozenset(names)):
        for start in STARTS:
            if start - BEFORE <= record[0] < start + LASTS:
                for end in {a, b} & names.keys():
                    kept[names[end], start].append(record)
        if record[0] > STARTS[-1] + LASTS + 60:
            break
    return {
        f"{x}-{s}": data.pcap(segment(x, s), data.ordered(rows, Counter()))
        for (x, s), rows in kept.items()
    }


def _infections(family: str) -> dict[str, int]:
    """Half an hour of the infected device, times counted from the start of that half hour."""
    own = ip_address(FAMILIES[family]).packed
    labels = raw(family).parent / "conn.log.labeled"
    with labels.open(encoding="utf-8") as lines:
        first = min(
            float(line.split("\t", 1)[0]) for line in lines if line[0] != "#" and "alicious" in line
        )
    kept: dict[int, list[Record]] = {k: [] for k in LATER}
    with sensor.open_recording(raw(family)) as stream:
        for stamp, wire, frame in sensor.records(stream):
            for later in LATER:
                at = stamp - first - later
                if 0 <= at < LASTS and own in (frame[26:30], frame[30:34]):
                    kept[later].append((at, wire, frame))
            if stamp > first + LATER[-1] + LASTS + 60:
                break
    return {
        f"{family}-{k}": data.pcap(infection(family, k), sorted(rows, key=lambda r: r[0]))
        for k, rows in kept.items()
    }


def prepare() -> dict[str, Any]:
    for name in ("segments", "infections"):
        (store() / name).mkdir(parents=True, exist_ok=True)
    letters, begun = list(data.DEVICES), time.perf_counter()
    with ProcessPoolExecutor(data.WORKERS) as pool:
        bad = pool.map(_infections, FAMILIES)
        good = pool.map(_segments, [tuple(letters[i::4]) for i in range(4)])
        out: dict[str, Any] = {
            "infections": {k: v for part in bad for k, v in part.items()},
            "segments": dict(sorted((k, v) for part in good for k, v in part.items())),
        }
    out["seconds"] = round(time.perf_counter() - begun, 1)
    (store() / "prepare.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


def read(path: Path) -> Iterator[Record]:
    with sensor.open_recording(path) as stream:
        yield from sensor.records(stream)


def moved(rows: Iterable[Record], family: str, letter: str, start: int) -> Iterator[Record]:
    """The infected device's packets under the office computer's address, from ``start`` on."""
    old, new = ip_address(FAMILIES[family]).packed, data.packed(letter)
    for at, wire, frame in rows:
        a, b = frame[26:30], frame[30:34]
        ends = (new if a == old else a) + (new if b == old else b)
        yield start + at, wire, frame[:26] + ends + frame[34:]


def mixed(letter: str, start: int, family: str | None = None, later: int = 0) -> Iterator[Record]:
    own = read(segment(letter, start))
    if family is None:
        return own
    bad = moved(read(infection(family, later)), family, letter, start)
    return heapq.merge(own, bad, key=lambda r: r[0])


def windows(rows: Iterable[Record], letter: str) -> list[dict[str, Any]]:
    """As ``deviation_data.load`` gives them."""
    made = FastWindows([ip_address(data.DEVICES[letter])], sensor.capture_module().endpoints)
    pairs = [*made.run(iter(rows)), *made.finish_pairs()]
    return [json.loads(data.line(v)) for _, v in pairs]


type Case = tuple[str, int, str | None, int]


def cases(letters: Iterable[str]) -> list[Case]:
    """(computer, segment, malware or None for the control, half hour of the infection)"""
    return [
        (x, s, f, k)
        for x in letters
        for s in STARTS
        for f, k in [(None, 0), *((f, k) for f in FAMILIES for k in LATER)]
    ]


def _kept(case: Case, kind: str) -> Path:
    letter, start, family, later = case
    return store() / kind / f"{letter}-{start}-{family or 'control'}-{later}.json.gz"


def _windows(case: Case) -> None:
    letter, start, family, later = case
    path = _kept(case, "windows")
    if not path.is_file():
        rows = windows(mixed(letter, start, family, later), letter)
        with gzip.open(path, "wt", encoding="utf-8") as out:
            json.dump(rows, out, allow_nan=False)


def _rules(case: Case) -> None:
    from research.ai.deviation_check import through_capture

    letter, start, family, later = case
    path = _kept(case, "rules")
    if not path.is_file():
        seen = through_capture(mixed(letter, start, family, later), data.DEVICES[letter])
        with gzip.open(path, "wt", encoding="utf-8") as out:
            json.dump({k: seen[k] for k in ("packets", "signals", "alerts", "byDetector")}, out)


def replay(letters: str, kind: str) -> int:
    (store() / kind).mkdir(parents=True, exist_ok=True)
    todo = cases(letters)
    with ProcessPoolExecutor(data.WORKERS) as pool:
        list(pool.map({"windows": _windows, "rules": _rules}[kind], todo))
    return len(todo)


def load(case: Case, kind: str = "windows") -> Any:
    with gzip.open(_kept(case, kind), "rt", encoding="utf-8") as lines:
        return json.load(lines)


if __name__ == "__main__":
    if sys.argv[1:] == ["prepare"]:
        print(json.dumps(prepare(), indent=1))
    elif len(sys.argv) == 3 and sys.argv[1] in ("windows", "rules"):
        print(replay(sys.argv[2], sys.argv[1]))
    else:
        raise SystemExit(__doc__)
