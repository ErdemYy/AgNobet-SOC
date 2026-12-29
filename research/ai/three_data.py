"""MASTER-13. What the three-model experiment needs beside the windows already kept.

    python -m research.ai.three_data prepare     every part below that is not there yet

* ``segments``: two 45-minute parts of the development computers' Wednesday, as packets.
* ``windows``: the product's windows of those parts with an infected device's packets laid over
  them. Only for training; the Friday mixtures of ``deviation_mix`` stay the test.
* ``marks``: in which seconds of an infection the publisher's log calls a flow malicious.
* ``friday``: V1's eight rules over each office computer's whole Friday, and in which windows a flow
  of the publisher's bot label had a packet.

Development data only, all of it seen before. Reserved recordings are neither opened nor listed.
"""

import csv
import gzip
import io
import json
import struct
import sys
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from ipaddress import ip_address
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from research.ai import deviation_data as data
from research.ai import deviation_mix as mix
from research.ai import iot23, sensor
from research.ai.features import Record
from research.ai.resources import require

DEVELOPMENT, LATER = "ACEGI", "BDFHJK"  # the split of the second experiment, kept
DAY = 86_400
STARTS = tuple(s - 2 * DAY for s in mix.STARTS)  # the same clock times, on Wednesday
WORKERS = 5
MIN_RAM, MIN_DISK = 3 * 2**29, 20 * 2**30
FLOWS = "Friday-WorkingHours-Morning.pcap_ISCX.csv"


def store() -> Path:
    return data.store().parent / "master-13"


def segment(letter: str, start: int) -> Path:
    return store() / "segments" / f"wednesday-{letter}-{start}.pcap"


def _segments(letter: str) -> None:
    if all(segment(letter, s).is_file() for s in STARTS):
        return
    kept: dict[int, list[Record]] = {s: [] for s in STARTS}
    path = data.DATASET / "PCAPs" / data.DAYS["wednesday"]
    for _, _, record in data.frames(path, frozenset({data.packed(letter)})):
        for start in STARTS:
            if start - mix.BEFORE <= record[0] < start + mix.LASTS:
                kept[start].append(record)
        if record[0] > STARTS[-1] + mix.LASTS + 60:
            break
    sensor.capture_module()
    for start, rows in kept.items():
        part = segment(letter, start).with_suffix(".partial")
        data.pcap(part, data.ordered(rows, Counter()))
        part.replace(segment(letter, start))


def cases(letters: str = DEVELOPMENT) -> list[mix.Case]:
    return [(x, s, f, k) for x in letters for s in STARTS for f in mix.FAMILIES for k in mix.LATER]


def _path(case: mix.Case) -> Path:
    letter, start, family, later = case
    return store() / "windows" / f"{letter}-{start}-{family}-{later}.json.gz"


def _windows(case: mix.Case) -> None:
    import heapq

    letter, start, family, later = case
    if _path(case).is_file() or family is None:
        return
    bad = mix.moved(mix.read(mix.infection(family, later)), family, letter, start)
    rows = heapq.merge(mix.read(segment(letter, start)), bad, key=lambda r: r[0])
    _write(_path(case), mix.windows(rows, letter))


def _write(path: Path, content: Any) -> None:
    part = path.with_suffix(".partial")
    with gzip.open(part, "wt", encoding="utf-8") as out:
        json.dump(content, out, allow_nan=False)
    part.replace(path)


def _marks(family: str) -> dict[str, list[int]]:
    """Seconds of each half hour with a packet of a flow the publisher calls malicious."""
    with (mix.raw(family).parent / "conn.log.labeled").open(encoding="utf-8") as lines:
        rows = [line for line in lines if line[0] != "#"]
    first = min(float(r.split("\t", 1)[0]) for r in rows if "alicious" in r)
    end = first + mix.LATER[-1] + mix.LASTS + 60
    near = (r for r in rows if float(r.split("\t", 1)[0]) <= end)
    labels = iot23.FlowLabels(near)
    decode = sensor.capture_module().endpoints
    out = {}
    for later in mix.LATER:
        seen: set[int] = set()
        for at, wire, frame in mix.read(mix.infection(family, later)):
            h = decode(frame, wire)
            if h is None:
                continue
            proto = "icmp" if h.protocol.startswith("ICMP") else h.protocol.lower()
            name = labels.find(
                iot23.flow_key(proto, h.src, h.sport, h.dst, h.dport), first + later + at
            )
            if name is not None and name.startswith("malicious"):
                seen.add(int(at))
        out[f"{family}-{later}"] = sorted(seen)
    return out


def bot_flows(letters: str) -> dict[str, set[tuple[bytes, bytes]]]:
    """Both ends (address and port) of the flows the publisher labels as bot traffic."""
    own = {str(data.DEVICES[x]): x for x in letters}
    out: dict[str, set[tuple[bytes, bytes]]] = {x: set() for x in letters}
    with ZipFile(data.DATASET / "CSVs" / "GeneratedLabelledFlows.zip") as archive:
        name = next(n for n in archive.namelist() if n.endswith(FLOWS))
        with archive.open(name) as raw:
            rows = csv.reader(io.TextIOWrapper(raw, encoding="cp1252", newline=""))
            head = [h.strip() for h in next(rows)]
            at = [head.index(k) for k in ("Source IP", "Source Port", "Destination IP",
                                          "Destination Port", "Label")]  # fmt: skip
            for r in rows:
                if len(r) <= at[-1] or r[at[4]].strip().lower() != "bot":
                    continue
                ends = [ip_address(r[at[i]].strip()).packed + struct.pack(">H", int(r[at[i + 1]]))
                        for i in (0, 2)]  # fmt: skip
                for i in (0, 2):
                    if (letter := own.get(r[at[i]].strip())) is not None:
                        a, b = sorted(ends)
                        out[letter].add((a, b))
    return out


def _friday(job: tuple[str, set[tuple[bytes, bytes]]]) -> None:
    letter, flows = job
    path = store() / "friday" / f"{letter}.json.gz"
    if path.is_file():
        return
    sensor.capture_module()
    trial: Any = import_module("ai_trial")
    rules = trial.Rules(data.DEVICES[letter])
    bot: set[int] = set()
    whole = data.DATASET / "PCAPs" / data.DAYS["friday"]
    stream = (r for _, _, r in data.frames(whole, frozenset({data.packed(letter)})))
    count = 0
    first = last = 0.0
    for record in data.ordered(stream, Counter()):
        first, last, count = first or record[0], record[0], count + 1
        rules.observe(record)
        if flows:
            frame = record[2]
            at = 14 + (frame[14] & 15) * 4
            ends = (frame[26:30] + frame[at : at + 2], frame[30:34] + frame[at + 2 : at + 4])
            if (min(ends), max(ends)) in flows:
                bot.add(int(record[0]) // 10 * 10)
    _write(path, {
        "packets": count, "first": first, "last": last, "signals": rules.finish(),
        "alerts": len(rules.book.alerts), "errors": rules.errors, "botWindows": sorted(bot),
        "botFlows": len(flows),
    })  # fmt: skip


def load(case: mix.Case) -> list[dict[str, Any]]:
    return _read(_path(case))  # type: ignore[no-any-return]


def friday(letter: str) -> dict[str, Any]:
    return _read(store() / "friday" / f"{letter}.json.gz")  # type: ignore[no-any-return]


def marks() -> dict[str, list[int]]:
    return json.loads((store() / "marks.json").read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def _read(path: Path) -> Any:
    with gzip.open(path, "rt", encoding="utf-8") as lines:
        return json.load(lines)


def prepare() -> Iterator[str]:
    require(store(), MIN_RAM, MIN_DISK)
    for name in ("segments", "windows", "friday"):
        (store() / name).mkdir(exist_ok=True)
    begun = time.perf_counter()

    def told(what: str) -> str:
        return f"{what}: {time.perf_counter() - begun:.0f} s"

    with ProcessPoolExecutor(WORKERS) as pool:
        if not (store() / "marks.json").is_file():
            found = {k: v for part in pool.map(_marks, mix.FAMILIES) for k, v in part.items()}
            (store() / "marks.json").write_text(json.dumps(found), encoding="utf-8")
        yield told("marks")
        list(pool.map(_segments, DEVELOPMENT))
        yield told("segments")
        list(pool.map(_windows, cases(), chunksize=2))
        yield told("windows")
        letters = "GABCDEFHIJK"  # the busiest first
        flows = bot_flows(letters)
        list(pool.map(_friday, [(x, flows[x]) for x in letters]))
        yield told("friday")


if __name__ == "__main__":
    if sys.argv[1:] != ["prepare"]:
        raise SystemExit(__doc__)
    for line in prepare():
        print(line, flush=True)
