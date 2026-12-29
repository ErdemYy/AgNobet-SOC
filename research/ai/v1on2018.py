"""AI-02B. V1's signals on the CSE-CIC-IDS2018 blocks, which AI-01A never needed.

    python -m research.ai.v1on2018

The pipeline and its options are those AI-01B used on IoT-23 (``iot23.extract``). A block with a
flood and no benign window after it is read only up to the flood: later packets cannot change an
earlier window, and none of the later windows is used.
"""

import json
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from itertools import dropwhile, takewhile
from pathlib import Path
from typing import Any

from research.ai import dataset2018, iot23, sensor
from research.ai.features import SNAPLEN
from research.ai.resources import guarded

RAM = 3 * 2**29


def folder() -> Path:
    return iot23.store().with_name("ai-02b") / "v1"


def _build(name: str) -> dict[str, Any]:
    block = next(b for b in dataset2018.BLOCKS if b.name == name)
    lo, hi = dataset2018._utc(block.begin), dataset2018._utc(block.end)
    if block.attack is not None:
        flood = dataset2018._utc(block.attack[0])
        rows = dataset2018.load(block)
        if not any(r["label"] == "benign" and r["start"] >= flood for r in rows):
            hi = flood
    sensor.capture_module()
    live_ids: Any = import_module("live_ids")
    pipe = live_ids.LiveIdsPipeline(
        source="offline_replay", mask=live_ids.hmac_mask(b"ai-01b-offline-research-only-key"),
        evidence={}, local=[block.host],
    )  # fmt: skip
    begun, packets = time.perf_counter(), 0
    later = dropwhile(lambda r: r[0] < lo, dataset2018._chain(block))
    for stamp, wire, frame in takewhile(lambda r: r[0] < hi, later):
        if stamp >= lo:
            packets += 1
            pipe.observe((stamp, wire, frame[:SNAPLEN]))
    found: dict[int, set[str]] = {}
    signals = pipe.finish()
    for signal in signals:
        for at in iot23._overlapped(signal["window"]["start"], signal["window"]["end"]):
            found.setdefault(at, set()).add(signal["detector"])
    out = {
        "block": name, "readUntil": hi, "packets": packets,
        "signals": dict(Counter(s["detector"] for s in signals)),
        "windows": {str(at): sorted(names) for at, names in sorted(found.items())},
    }  # fmt: skip
    path = folder() / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    return {k: out[k] for k in ("block", "packets", "signals")} | {
        "seconds": round(time.perf_counter() - begun, 1)
    }


def load(name: str) -> tuple[dict[int, list[str]], float]:
    """Detectors by window start, and the time up to which V1 really read."""
    row = json.loads((folder() / f"{name}.json").read_text(encoding="utf-8"))
    return {int(k): v for k, v in row["windows"].items()}, float(row["readUntil"])


def build() -> None:
    names = sorted(
        (b.name for b in dataset2018.BLOCKS), key=lambda n: n not in ("hoic", "loic_udp")
    )
    with ThreadPoolExecutor(4) as pool:
        for row, cost in pool.map(lambda n: guarded(_build, n, ram=RAM, max_seconds=1800), names):
            print(row, cost["peakRssMiB"], flush=True)


if __name__ == "__main__":
    build()
