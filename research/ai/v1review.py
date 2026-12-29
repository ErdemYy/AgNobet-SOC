"""AI-02A. How the product's V1 rules behave when their memory fills up. Read only.

    python -m research.ai.v1review <recording>

The rules run unchanged on a recording already on this computer; a watched copy of one dictionary
counts what is pushed out of it. No product file, threshold or alarm is touched and no address is
written.
"""

import json
import sys
from collections import Counter, OrderedDict
from importlib import import_module
from ipaddress import ip_address
from itertools import count
from typing import Any

from research.ai import iot23, sensor
from research.ai.extract2 import store, until_cut
from research.ai.features import SNAPLEN


class Watched(OrderedDict[Any, Any]):
    """The beacon history, with a memory of what the size limit removed."""

    def __init__(self) -> None:
        super().__init__()
        self.lost: dict[Any, int] = {}
        self.evicted_starts: Counter[int] = Counter()
        self.returned = 0

    def popitem(self, last: bool = True) -> tuple[Any, Any]:
        key, starts = super().popitem(last)
        self.evicted_starts[len(starts)] += 1
        self.lost[key] = len(starts)
        return key, starts

    def __setitem__(self, key: Any, value: Any) -> None:
        if key not in self and self.lost.pop(key, None) is not None:
            self.returned += 1  # the peer was still active: its interval history started again
        super().__setitem__(key, value)


def pipeline(address: str, window_sink: Any = None) -> tuple[Any, Any]:
    sensor.capture_module()  # makes the sensor folder importable
    live_ids: Any = import_module("live_ids")
    pipe = live_ids.LiveIdsPipeline(
        source="offline_replay", mask=live_ids.hmac_mask(b"ai-02a-offline-research-only-key"),
        evidence={}, local=[address], window_sink=window_sink,
    )  # fmt: skip
    return live_ids, pipe


def review(name: str) -> dict[str, Any]:
    entry = iot23.load_manifest()["scenarios"][name]
    windows: dict[str, Counter[str]] = {}

    def sink(detector: str, start: float, ok: bool) -> None:
        windows.setdefault(detector, Counter())["ok" if ok else "degraded"] += 1

    live_ids, pipe = pipeline(entry["device"], sink)
    beacon = next(d for d in pipe.detectors if d.name == "beacon_periodicity")
    beacon.history = Watched()
    note: list[str] = []
    path = iot23.store() / "raw" / name / entry["files"]["recording"]["name"]
    with iot23.recording(path) as stream:
        for record in until_cut(sensor.records(stream, snaplen=SNAPLEN), note):
            pipe.observe(record)
    pipe.finish()
    evictions = sum(beacon.history.evicted_starts.values())
    signals: dict[str, Counter[str]] = {}
    periodic: list[dict[str, Any]] = []
    for s in pipe.signals:
        cell = signals.setdefault(s["detector"], Counter())
        ok = s["dataQuality"]["status"] == "ok"
        cell["signals"] += 1
        cell["wouldAbstain"] += not ok
        cell["onlyBecauseOfCapacity"] += s["dataQuality"]["flags"] == ["capacity_exceeded"]
        if s["detector"] == "beacon_periodicity" and len(periodic) < 40:
            periodic.append(s["metrics"] | {
                "port": s["destinationPort"], "quality": s["dataQuality"]["status"],
                "spanSeconds": s["window"]["seconds"], "destination": s["destinationEndpoint"],
            })  # fmt: skip
    alias = dict(zip(dict.fromkeys(p["destination"] for p in periodic), count(1), strict=False))
    for p in periodic:
        p["destination"] = f"peer-{alias[p['destination']]}"
    return {
        "recording": name, "packets": pipe.packets, "readStopped": note[0] if note else None,
        "capacityEvents": pipe.capacity_events, "fromBeaconHistory": evictions,
        "fromSharedStateBudget": pipe.capacity_events - evictions,
        "beaconKeyLimit": live_ids.MAX_BEACON_KEYS, "stateBudget": live_ids.MAX_STATE_ITEMS,
        "evictedByNumberOfStarts": {str(k): v for k, v in
                                    sorted(beacon.history.evicted_starts.items())},
        "evictedThenSeenAgain": beacon.history.returned,
        "windowsByDetector": {k: dict(v) for k, v in sorted(windows.items())},
        "signals": {k: dict(v) for k, v in sorted(signals.items())},
        "periodicSignals": periodic if len(periodic) < 40 else periodic[:5],
    }  # fmt: skip


def growth(starts: int = 200_000) -> dict[str, Any]:
    """Made-up headers in memory: do the scan tables stop growing when the budget is spent?"""
    _, pipe = pipeline("192.168.50.2")
    scan = next(d for d in pipe.detectors if d.name == "portscan_behavior")
    from research.ai.tests.test_ai_fast import SYN, frame  # the test helper builds the bytes

    checks = {}
    for i in range(starts):
        peer = str(ip_address((93 << 24) + i + 1))
        pipe.observe((1000 + i * 9 / starts, 54, frame("192.168.50.2", peer, 3000, 23, flags=SYN)))
        if (i + 1) % (starts // 5) == 0:
            state = next(iter(scan.windows.values()))[0]
            checks[str(i + 1)] = {
                "stateItems": pipe.state_items,
                "scanTableEntries": sum(len(state[k]) for k in ("vertical", "horizontal", "last")),
                "capacityEvents": pipe.capacity_events,
            }
    return {"recording": "synthetic_in_memory", "afterConnectionStarts": checks}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    result = growth() if sys.argv[1] == "growth" else review(sys.argv[1])
    folder = store() / "v1"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{sys.argv[1]}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result)[:3000])
