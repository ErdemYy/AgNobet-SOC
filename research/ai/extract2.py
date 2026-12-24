"""AI-02A. v2 windows of the recordings already on this computer. Research only, no training.

    python -m research.ai.extract2 build

Every v1 vector the fast extractor produces is compared with the one stored by AI-01A or AI-01B.
A single difference stops the build. The older files are read, never written.
"""

import gzip
import json
import os
import sys
import time
from collections import Counter
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from ipaddress import ip_address
from itertools import dropwhile, takewhile
from pathlib import Path
from typing import Any

from research.ai import dataset2018, iot23, sensor
from research.ai.fast import FastWindows
from research.ai.features import SNAPLEN, Record, WindowVector
from research.ai.features2 import ADDED, SCHEMA_SHA256, WindowVector2
from research.ai.resources import guarded, peak_rss, require

MIN_FREE_RAM, MIN_FREE_DISK = 2 * 2**30, 20 * 2**30
# What the comparison rules are; written before any v2 value was looked at.
PROTOCOL: dict[str, Any] = {
    "use": "development; choices made here are not validation",
    "featureSelection": {
        "usesAttackLabels": False,
        "dropIfBenignNetworksSeparateAtLeast": 0.9,
        "dropIfAbsoluteSpearmanWithAnotherFeatureAtLeast": 0.95,
        "unprovenIfMeasuredInFewerBenignWindowsOfEitherNetworkThan": 100,
    },
    "spreadRule": {
        "candidate": "attempt_targets_10m > limit and attempts_answered_share_1m <= 0.2",
        "limit": "larger of 20 (V1's sweep limit) and the 1% point of 2018 benign calibration",
        "answeredShare": 0.2,
        "floor": 20,
        "abstainsWhen": "a needed value is missing, except when nothing was attempted in 1 minute",
    },
    "episodeGapSeconds": 60,
}


def store() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "ai-research" / "ai-02a"


def until_cut(rows: Iterable[Record], note: list[str]) -> Iterator[Record]:
    """A cut-off last record ends the recording, as in AI-01B, and is reported."""
    try:
        yield from rows
    except (EOFError, ValueError, RuntimeError) as exc:
        note.append(f"{type(exc).__name__}:{exc}")


def differences(old: list[dict[str, Any]], pairs: list[tuple[WindowVector, WindowVector2]]) -> int:
    if len(old) != len(pairs):
        return max(len(old), len(pairs))
    return sum(
        r["start"] != v.start
        or tuple(r["values"]) != v.values
        or r["missing"] != v.missing
        or r["quality"] != v.quality
        for r, (v, _) in zip(old, pairs, strict=True)
    )


def _source(name: str) -> tuple[str, Iterator[Record], list[dict[str, Any]]]:
    block = next((b for b in dataset2018.BLOCKS if b.name == name), None)
    if block is not None:
        lo, hi = dataset2018._utc(block.begin), dataset2018._utc(block.end)
        later = dropwhile(lambda r: r[0] < lo, dataset2018._chain(block))
        inside = (r for r in takewhile(lambda r: r[0] < hi, later) if r[0] >= lo)
        return block.host, inside, dataset2018.load(block)
    entry = iot23.load_manifest()["scenarios"][name]
    path = iot23.store() / "raw" / name / entry["files"]["recording"]["name"]

    def whole() -> Iterator[Record]:
        with iot23.recording(path) as stream:
            yield from sensor.records(stream, snaplen=SNAPLEN)

    return entry["device"], whole(), iot23.load(name)


def _build(name: str) -> dict[str, Any]:
    begun, note = time.perf_counter(), []  # type: ignore[var-annotated]
    host, rows, old = _source(name)
    windows = FastWindows([ip_address(host)], sensor.capture_module().endpoints)
    pairs = list(windows.run(until_cut(rows, note))) + windows.finish_pairs()
    wrong = differences(old, pairs)
    if wrong:
        raise RuntimeError(f"{name}: {wrong} v1 vectors differ from the stored ones")
    path = store() / "windows" / f"{name}.jsonl.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as out:
        for _, v in pairs:
            row = {"start": v.start, "values": v.values, "missing": v.missing}
            out.write(json.dumps(row, allow_nan=False) + "\n")
    return {
        "recording": name, "windows": len(pairs), "v1VectorsEqual": len(pairs),
        "packets": windows.count, "readStopped": note[0] if note else None,
        "schema": SCHEMA_SHA256, "seconds": round(time.perf_counter() - begun, 1),
        "peakRssMiB": round(peak_rss() / 2**20),
        "missing": dict(Counter(f"{k}:{w}" for _, v in pairs for k, w in v.missing.items()
                                if k in ADDED)),
    }  # fmt: skip


def build(workers: int = 6) -> list[dict[str, Any]]:
    require(iot23.store(), MIN_FREE_RAM, MIN_FREE_DISK)
    (store() / "windows").mkdir(parents=True, exist_ok=True)
    first = ["loic_udp", "hide_and_seek", "hoic", "muhstik"]  # the long ones
    names = first + [n for n in RECORDINGS if n not in first]

    def one(name: str) -> dict[str, Any]:
        row, cost = guarded(_build, name, ram=MIN_FREE_RAM, max_seconds=1500)
        print(name, row["windows"], row["packets"], row["seconds"], row["readStopped"], flush=True)
        return dict(row) | {"process": cost}

    with ThreadPoolExecutor(workers) as pool:
        done = sorted(pool.map(one, names), key=lambda r: str(r["recording"]))
    (store() / "build.json").write_text(json.dumps(done, indent=1) + "\n", encoding="utf-8")
    return done


def load(name: str) -> list[dict[str, Any]]:
    """The older row (label, V1, v1 values) with the v2 values beside it, under their own key."""
    old = (
        dataset2018.load(next(b for b in dataset2018.BLOCKS if b.name == name))
        if name in {b.name for b in dataset2018.BLOCKS}
        else iot23.load(name)
    )
    with gzip.open(store() / "windows" / f"{name}.jsonl.gz", "rt", encoding="utf-8") as lines:
        new = [json.loads(line) for line in lines]
    if [r["start"] for r in old] != [r["start"] for r in new]:
        raise RuntimeError(f"{name}: windows do not line up")
    return [
        a | {"v2": b["values"], "v2missing": b["missing"]} for a, b in zip(old, new, strict=True)
    ]


RECORDINGS = [b.name for b in dataset2018.BLOCKS] + [s.key for s in iot23.SCENARIOS]

if __name__ == "__main__":
    if sys.argv[1:] != ["build"]:
        raise SystemExit(__doc__)
    build()
