"""MASTER-08. Where the shadow path spends its time under load, one figure per layer. Offline only.

    python -m research.ai.shadow_layers

Constructed packets at a fixed pace through the product's queue and its real process with the two
trained (not approved) tables, while a second thread asks for the page's answer four times a
second, as open pages do. Nothing is captured or sent. The layers:

    handOver    the capture thread's part, per packet          queue       waiting packets, and lost
    extraction  features, inside the process, per batch        transport   the pipe and its answers
    evaluation  both tables, per window                        store       keeping one result
    query       the page's answer as JSON, while all this runs

What the shadow did not judge is never what V1 did not see: V1 is not part of this run.
"""

import json
import sys
import threading
import time
from collections import deque
from typing import Any

from research.ai import bench3, sensor
from research.ai import deviation as dv
from research.ai import deviation_data as data
from research.ai.deviation_matrix import pins
from research.ai.external import ROOT

SECONDS, TICK = 14, 0.02
RATES = (500, 2_000, 8_000, 20_000)
SHAPES = {"few_peers": 40, "new_targets": 0}  # 0: every packet goes to an address not seen before
HOST = "10.9.7.20"
OUT = ROOT / "docs/evidence/master-08/shadow-layers.json"


def frame(number: int, peers: int) -> bytes:
    n = number % peers if peers else number
    target = bytes((10, 32 + (n >> 16) % 200, n >> 8 & 255, n & 255))
    ip = b"\x45\0\0\x28\0\1\x40\0\x40\x06\0\0" + bytes((10, 9, 7, 20)) + target
    ports = (40_000 + number % 20_000).to_bytes(2, "big") + b"\x01\xbb"
    return bytes(12) + b"\x08\0" + ip + ports + bytes(8) + b"\x50\x02\x20\0" + bytes(4)


class Answers(deque[Any]):
    """The process's own time for each batch, as it reports it."""

    def __init__(self) -> None:
        super().__init__()
        self.ms: list[float] = []

    def append(self, message: Any) -> None:
        if message is not None and message.get("ack") == "P":
            self.ms.append(message["ms"])
        super().append(message)


def measured() -> Any:
    tap = bench3.shadow(HOST, pins(), data.store() / "models")
    tap.answers, tap.trips, tap.stores = Answers(), [], []
    send, store = tap._send, tap._store

    def timed_send(kind: bytes, body: bytes, *more: Any) -> None:
        begun = time.perf_counter()
        send(kind, body, *more)
        if kind == b"P":
            tap.trips.append((time.perf_counter() - begun) * 1000)

    def timed_store(row: Any) -> None:
        begun = time.perf_counter()
        store(row)
        tap.stores.append((time.perf_counter() - begun) * 1000)

    tap._send, tap._store = timed_send, timed_store
    return tap


def one(shape: str, rate: int) -> dict[str, Any]:
    decode = sensor.capture_module().endpoints
    tap, over = measured(), threading.Event()
    asked: list[float] = []
    depths: list[int] = []

    def page() -> None:
        while not over.wait(0.25):
            depths.append(len(tap.queue))
            begun = time.perf_counter()
            json.dumps(tap.view(), default=str)
            asked.append((time.perf_counter() - begun) * 1000)

    tap.start()
    while tap.state == "starting":
        time.sleep(0.01)
    viewer = threading.Thread(target=page, daemon=True)
    viewer.start()
    hand, number, zero = [], 0, time.monotonic()
    step = int(rate * TICK)
    for turn in range(int(SECONDS / TICK)):
        rows = [(f := frame(number + i, SHAPES[shape]), decode(f, 1_500)) for i in range(step)]
        number += step
        now = time.monotonic()
        begun = time.perf_counter()
        for kept, row in rows:
            tap.offer(1_800_000_000 + now, now, kept, row)
        hand.append((time.perf_counter() - begun) * 1e6 / step)
        time.sleep(max(0.0, zero + (turn + 1) * TICK - time.monotonic()))
    fed = time.monotonic() - zero
    tap.finish()
    begun = time.perf_counter()
    tap.join(40)
    over.set()
    viewer.join()
    view = tap.view()
    judged = [r["evaluationMs"] for r in tap.kept]
    # A batch's time in the process holds the judging of the windows that ended in it.
    ms = tap.answers.ms
    return {
        "shape": shape, "packetsPerSecond": round(number / fed), "packets": number,
        "state": view["state"], "reason": view["reason"],
        "handOverMicrosecondsPerPacket": bench3.spread(hand),
        "queue": {"capacity": view["queue"]["capacity"], "high": tap.high,
                  "waiting": bench3.spread([float(d) for d in depths]),
                  "notHandedOver": dict(tap.skipped), "gapMarks": dict(tap.gaps)},
        "process": {"batches": len(ms), "extractionMsPerBatch": bench3.spread(ms),
                    "extractionMicrosecondsPerPacket":
                        round((sum(ms) - sum(judged)) * 1000 / max(1, tap.taken), 2),
                    "transportMsPerBatch": bench3.spread(
                        [max(0.0, a - b) for a, b in zip(tap.trips, ms, strict=False)]),
                    "peakCommitMiB": tap.peak},
        "windows": len(judged),
        "evaluationMsPerWindow": bench3.spread(judged) if len(judged) > 1 else judged,
        "storeMsPerWindow": bench3.spread(tap.stores) if len(tap.stores) > 1 else tap.stores,
        "query": {"answers": len(asked), "ms": bench3.spread(asked)},
        "closeSeconds": round(time.perf_counter() - begun, 2),
    }  # fmt: skip


def main() -> int:
    runs = [one(shape, rate) for shape in SHAPES for rate in RATES]
    out = {
        "schema": "agnobet-shadow-layers-v1",
        "note": "Constructed packets, one computer, no capture. Neither accuracy nor V1.",
        "secondsPerRun": SECONDS, "runs": runs,
    }  # fmt: skip
    OUT.write_text(dv.text(out), encoding="utf-8", newline="\n")
    for r in runs:
        print(r["shape"], r["packetsPerSecond"], r["state"], "high", r["queue"]["high"],
              r["queue"]["notHandedOver"], r["process"]["extractionMicrosecondsPerPacket"], "us",
              "query", r["query"]["ms"]["p95"], r["process"]["peakCommitMiB"], "MiB")  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
