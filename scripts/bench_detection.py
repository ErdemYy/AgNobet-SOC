"""Detection engine benchmark (synthetic, deterministic; Phase 2B report).

    uv run python scripts/bench_detection.py [--events 200000] [--hosts 400]

Generates a reproducible mix of synthetic lab events (flows from many hosts,
DNS lookups, plus a few embedded scan/beacon/tunnel patterns), then measures
engine throughput, per-detector finalize cost, peak Python memory
(tracemalloc), checkpoint size and the number of signals. Nothing is
persisted. The numbers describe this machine and this synthetic mix only;
they are not a production throughput claim.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
import tracemalloc
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "detector"))

from agnobet_api.sensor_ids import NAMESPACE, offline_sensor_id
from agnobet_detector.config import DetectorSettings, load_config
from agnobet_detector.engine import Engine
from agnobet_schema import NetworkEvent

BASE = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
RUN = UUID("b0000000-0000-4000-8000-00000000be0c")


def make(
    i: int, kind: str, ts: float, src: str, dst: str, dport: int, attrs: dict[str, Any]
) -> NetworkEvent:
    t = BASE + timedelta(seconds=ts)
    return NetworkEvent.model_validate(
        {
            "id": uuid5(NAMESPACE, f"bench-{i}"),
            "kind": kind,
            "sensor_id": offline_sensor_id("zeek"),
            "observed_at": t,
            "ingested_at": t + timedelta(seconds=1),
            "provenance": {"origin": "lab_simulation", "producer": "bench", "produced_at": t},
            "src_ip": src,
            "dst_ip": dst,
            "src_port": 1024 + i % 60000,
            "dst_port": dport,
            "transport": "udp" if kind == "dns" else "tcp",
            "attributes": attrs,
            "source": {
                "engine": "zeek",
                "engine_version": "bench",
                "engine_event_type": kind,
                "run_id": RUN,
                "log_file": "conn.log",
                "line_number": i + 1,
                "record_sha256": f"{i:064x}",
                "pcap_sha256": "b" * 64,
            },
        }
    )


def generate(n: int, hosts: int) -> list[NetworkEvent]:
    rng = random.Random(20261115)  # noqa: S311 - deterministic benchmark data, not security
    out: list[NetworkEvent] = []
    duration = 6 * 3600
    for i in range(n):
        ts = rng.random() * duration
        src = f"10.40.{(i % hosts) // 250}.{(i % hosts) % 250 + 1}"
        if rng.random() < 0.3:
            name = f"{rng.choice(['www', 'api', 'cdn', 'mail'])}.site{rng.randrange(500)}.test"
            out.append(
                make(
                    i,
                    "dns",
                    ts,
                    src,
                    "10.40.255.53",
                    53,
                    {
                        "dns.query": name,
                        "dns.qtype_name": "A",
                        "dns.rcode_name": "NOERROR",
                        "dns.trans_id": i % 65536,
                    },
                )
            )
        else:
            dst = f"203.0.113.{rng.randrange(1, 255)}"
            out.append(
                make(
                    i,
                    "flow",
                    ts,
                    src,
                    dst,
                    rng.choice([80, 443, 443, 443, 8443]),
                    {
                        "conn.conn_state": rng.choice(["SF", "SF", "SF", "S0"]),
                        "conn.orig_bytes": rng.randrange(200, 20000),
                        "conn.resp_bytes": rng.randrange(500, 200000),
                    },
                )
            )
    j = n
    for p in range(1, 200):  # one embedded vertical scan
        out.append(
            make(
                j, "flow", 100 + p * 0.05, "10.40.9.9", "10.40.0.80", p, {"conn.conn_state": "REJ"}
            )
        )
        j += 1
    rng.shuffle(out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", type=int, default=200_000)
    ap.add_argument("--hosts", type=int, default=400)
    args = ap.parse_args()
    t0 = time.perf_counter()
    events = generate(args.events, args.hosts)
    gen_s = time.perf_counter() - t0

    loaded = load_config()
    engine = Engine(loaded, DetectorSettings(_env_file=None))
    tracemalloc.start()
    t1 = time.perf_counter()
    for e in events:
        engine.process(e)
    ingest_s = time.perf_counter() - t1
    _, peak_ingest = tracemalloc.get_traced_memory()

    per_det: dict[str, float] = {}
    name = f"run:{RUN}"
    for det in engine.detectors:
        t = time.perf_counter()
        drafts = det.finalize(name, None)
        per_det[det.detector_id] = round(time.perf_counter() - t, 4)
        engine._emit(name, det, drafts)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    t2 = time.perf_counter()
    state = json.dumps(engine.dump())
    dump_s = time.perf_counter() - t2
    signals, _ = engine.take()
    print(
        json.dumps(
            {
                "events": len(events),
                "hosts": args.hosts,
                "generate_s": round(gen_s, 2),
                "process_s": round(ingest_s, 2),
                "events_per_s": round(len(events) / ingest_s),
                "finalize_s_per_detector": per_det,
                "peak_traced_mib_after_process": round(peak_ingest / 1048576, 1),
                "peak_traced_mib_total": round(peak / 1048576, 1),
                "checkpoint_json_mib_after_finalize": round(len(state) / 1048576, 2),
                "checkpoint_dump_s": round(dump_s, 3),
                "signals": sorted({str(s.signal.rule_id) for s in signals}),
                "signal_count": len(signals),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
