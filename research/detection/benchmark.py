"""Read only tracked lab logs and an anonymised historical ledger. No runtime sinks."""

import argparse
import hashlib
import json
import math
import platform
import statistics
import time
import tracemalloc
from collections import Counter
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any
from uuid import UUID

import numpy as np

from agnobet_detector.config import DetectorSettings, LoadedConfig, load_config
from agnobet_detector.engine import Engine
from agnobet_ingest.normalize import NormalizeContext, normalize_suricata, normalize_zeek
from agnobet_ml import features
from agnobet_schema import NetworkEvent, Origin
from agnobet_schema.models import NetworkEventKind

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "apps/ingest/tests/data/golden"
EVIDENCE = ROOT / "docs/evidence"
SECOND = EVIDENCE / "zeek-phase3c"
LEDGER = EVIDENCE / "live-ids-next-acceptance/wifi-30min-ledger.anonymised.json"
PCAP = "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c"
DDOS = "ddos_relative_window"
SCENARIO = ROOT / "data/e2e-test/runs/ed147e2d03dc43b58c31e93847e42f47"
SCENARIO_HASH = "05320489f23fea4919104649455234309b57808da97cb9ebf189aa80d3213cd4"
TRACKED_HASH = "7635db9d3c943aa256882c45bcfdeb1c2f0751c9f01e9eddac806f8a1a4eeb8c"
CONFIG_HASH = "202f77f0cc653b964ba6fe8bd114f477d0c7b6a5cb79afb636461a14cc20d023"
SCENARIO_RULES = {
    "port_scan.vertical",
    "port_scan.horizontal",
    "ssh_bruteforce.connection_burst",
    "beaconing.periodic",
    "dns_tunneling.encoded_queries",
    "dga.dga_like_burst",
    "outbound_transfer.unusual_upload",
}
WINDOWS = {
    "portscan_behavior": 10,
    "auth_abuse_rate": 60,
    "beacon_periodicity": 60,
    "dns_anomaly": 60,
    "outbound_volume": 60,
    "single_source_flood": 10,
    DDOS: 5,
}


def ledger_summary(data: dict[str, Any]) -> dict[str, Any]:
    """Validate this v1 ledger. Adjacent rows need not be adjacent in time."""
    seconds = data["observedSeconds"]
    flags = (
        "truncated",
        "containsAddresses",
        "containsPorts",
        "containsEndpointTags",
        "containsAdapterIdentifier",
        "rawPcapStored",
    )
    if (
        data["schema"] != "agnobet-benign-ledger-v1+anonymised-copy"
        or any(data.get(k) is not False for k in flags)
        or type(seconds) not in (int, float)
        or not math.isfinite(seconds)
        or seconds <= 0
        or type(data["packets"]) is not int
        or data["packets"] <= 0
        or data["detectors"].keys() != WINDOWS.keys()
        or data["summary"].keys() != WINDOWS.keys()
    ):
        raise ValueError("invalid exposure, scope or schema")
    out = {}
    for name, size in WINDOWS.items():
        block, original = data["detectors"][name], data["summary"][name]
        rows = block["rows"]
        if not rows or block["windowSeconds"] != size or original["windowSeconds"] != size:
            raise ValueError("invalid window series")
        hits = evaluated = activity = runs = 0
        previous = False
        for row in rows:
            if (
                set(row) != {"evaluated", "falseAlarm", "activity"}
                or type(row["evaluated"]) is not bool
                or type(row["falseAlarm"]) is not bool
                or type(row["activity"]) is not int
                or row["activity"] < 0
                or (row["falseAlarm"] and not row["evaluated"])
            ):
                raise ValueError("invalid window")
            activity += row["activity"]
            evaluated += row["evaluated"]
            hits += row["falseAlarm"]
            runs += row["falseAlarm"] and not previous
            previous = row["falseAlarm"]
        if (
            not evaluated
            or original["evaluatedWindows"] != evaluated
            or original["falseAlarms"] != hits
            or (name != DDOS and activity != data["packets"])
        ):
            raise ValueError("summary or activity mismatch")
        out[name] = {
            "evaluated": evaluated,
            "flagged_windows": hits,
            "adjacent_row_groups": runs,
            "flagged_per_observed_hour": round(hits * 3600 / seconds, 4),
            "flagged_per_recorded_window_hour": round(hits * 3600 / (size * len(rows)), 4),
            "published_per_hour": original["falseAlarmsPerHour"],
        }
    return {"label": "assumed_benign", "observed_seconds": seconds, "detectors": out}


def recorded_inputs() -> dict[str, str]:
    paths = [
        LEDGER,
        SECOND / "run-manifest.json",
        GOLDEN / "suricata/eve.json",
        *GOLDEN.glob("zeek/*.log"),
        *SECOND.glob("zeek-9.0.2-logs/*.log"),
    ]
    return {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(paths)
    }


def digest(inputs: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def load_scenarios() -> list[NetworkEvent]:
    """Optional, ignored synthetic run. Refuse partial exports and changed labels."""
    files = [
        SCENARIO / "manifest.json",
        SCENARIO / "suricata/eve.json",
        *SCENARIO.glob("zeek/*.log"),
    ]
    hashes = {
        p.relative_to(SCENARIO).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in files
    }
    if digest(hashes) != SCENARIO_HASH:
        raise ValueError("scenario fixture mismatch")
    m = json.loads(files[0].read_bytes())
    if m["origin"] != "lab_simulation" or m["classification"] != "lab_fixture":
        raise ValueError("invalid scenario provenance")

    def context(engine: str) -> NormalizeContext:
        return NormalizeContext(
            UUID(m["run_id"]),
            m["pcap"]["sha256"],
            Origin.LAB_SIMULATION,
            datetime.fromisoformat(m["analyzed_at"]),
            m["engines"][engine]["version"],
            m["ruleset"],
        )

    eve = normalize_suricata(files[1], context("suricata"))
    zeek = normalize_zeek(SCENARIO / "zeek", context("zeek"))
    events = eve.events + zeek.events
    if (
        eve.rejections
        or zeek.rejections
        or eve.duplicates
        or zeek.duplicates
        or len(events) != m["published_events"]
    ):
        raise ValueError("scenario normalization mismatch")
    return events


def load_logs() -> tuple[list[NetworkEvent], list[NetworkEvent], dict[str, Any]]:
    manifest = json.loads((SECOND / "run-manifest.json").read_bytes())
    zeek = manifest["engines"]["zeek"]
    if (
        manifest["pcap"]["sha256"] != PCAP
        or manifest["origin"] != "lab_simulation"
        or zeek["version"] != "9.0.2"
        or zeek["status"] != "succeeded"
    ):
        raise ValueError("mismatched lab run")
    run = UUID("596049a4-2fd3-4173-b3c3-377437254190")
    stamp = datetime(2026, 11, 14, 15, 5, 35, tzinfo=UTC)
    origin = Origin.LAB_SIMULATION
    eve = normalize_suricata(
        GOLDEN / "suricata/eve.json",
        NormalizeContext(run, PCAP, origin, stamp, "8.0.8", "agnobet-local-fixture-v1"),
    )
    first = normalize_zeek(GOLDEN / "zeek", NormalizeContext(run, PCAP, origin, stamp, "9.0.1"))
    second = normalize_zeek(
        SECOND / "zeek-9.0.2-logs",
        NormalizeContext(
            UUID(manifest["run_id"]),
            PCAP,
            origin,
            datetime.fromisoformat(manifest["analyzed_at"]),
            zeek["version"],
        ),
    )
    counts = {}
    for key, batch in (("eve", eve), ("zeek901", first), ("zeek902", second)):
        if batch.rejections or batch.duplicates or not batch.events:
            raise ValueError(f"invalid batch: {key}")
        counts[key] = {
            "records": batch.records,
            "events": len(batch.events),
            "skipped": dict(batch.skipped),
        }
    return eve.events + first.events, second.events, counts


def flow_index(events: list[NetworkEvent]) -> dict[tuple[Any, ...], NetworkEvent]:
    index = {}
    for e in events:
        if e.kind != NetworkEventKind.FLOW or e.source is None or e.source.log_file != "conn.log":
            continue
        key = (e.observed_at, e.transport, e.src_ip, e.src_port, e.dst_ip, e.dst_port)
        if key in index:
            raise ValueError("ambiguous flow")
        index[key] = e
    return index


def compare_features(left: list[NetworkEvent], right: list[NetworkEvent]) -> dict[str, Any]:
    a, b = flow_index(left), flow_index(right)
    if not a or a.keys() != b.keys():
        raise ValueError("unpaired flows")
    matrices = []
    for index in (a, b):
        frame = features.from_zeek_conn([index[k].model_dump(mode="json") for k in a])
        if not features.scorable(frame).all():
            raise ValueError("required counter missing")
        matrices.append(features.build(frame))
    x, y = matrices
    # Two undefined values do not count as measured agreement.
    both = np.isfinite(x) & np.isfinite(y)
    return {
        "flows": len(a),
        "features": len(features.FEATURES),
        "jointly_defined": int(both.sum()),
        "equal_defined": int(((x == y) & both).sum()),
        "missingness_changes": int((np.isnan(x) != np.isnan(y)).sum()),
    }


def replay(
    events: list[NetworkEvent], config: LoadedConfig, settings: DetectorSettings
) -> dict[str, Any]:
    engine = Engine(config, settings)
    for event in events:
        engine.process(event)
    engine.finish()
    signals, late = engine.take()
    if late or engine.stats.late or engine.stats.events + engine.stats.duplicates != len(events):
        raise ValueError("incomplete replay")
    if any(s.signal.provenance.origin != Origin.LAB_SIMULATION for s in signals):
        raise ValueError("unexpected signal origin")
    return {
        "accepted": engine.stats.events,
        "duplicates": engine.stats.duplicates,
        "behavior": dict(Counter(s.signal.rule_id for s in signals)),
        "source_rule_digest": digest(
            {str(s.signal.id): f"{s.signal.rule_id}/{s.row['src_ip']}" for s in signals}
        ),
        "negative_host_hits": sum(
            str(s.row["src_ip"]) in {"10.30.0.20", "10.30.0.21", "10.30.0.56"} for s in signals
        ),
        "ids_alert_inputs": sum(e.kind == NetworkEventKind.IDS_ALERT for e in events),
    }


def benchmark(repeats: int = 0, *, scenarios: bool = False) -> dict[str, Any]:
    inputs = recorded_inputs()
    if digest(inputs) != TRACKED_HASH:
        raise ValueError("tracked evidence mismatch")
    events, other, counts = load_logs()
    cfg, settings = load_config(ROOT / "apps/detector/config/detectors.toml"), DetectorSettings()
    result: dict[str, Any] = {
        "scope": "offline_research",
        "inputs_sha256": inputs,
        "config_sha256": cfg.sha256,
        "normalization": counts,
        "zeek_fixture_comparison": compare_features(events, other),
        "lab": replay(events, cfg, settings),
        "historical_wifi": ledger_summary(json.loads(LEDGER.read_bytes())),
    }
    if (
        cfg.sha256 != CONFIG_HASH
        or result["lab"]["accepted"] != 24
        or result["lab"]["ids_alert_inputs"] != 1
        or result["lab"]["behavior"]
        or result["zeek_fixture_comparison"]
        != {
            "flows": 6,
            "features": 14,
            "jointly_defined": 84,
            "equal_defined": 84,
            "missingness_changes": 0,
        }
    ):
        raise ValueError("core regression mismatch")
    result["config_version"] = cfg.config.config_version
    if scenarios:
        events = load_scenarios()
        result["scenario_hash"] = SCENARIO_HASH
        original = replay(events, cfg, settings)
        if (
            original["accepted"] != 837
            or original["negative_host_hits"]
            or original["behavior"] != dict.fromkeys(SCENARIO_RULES, 1)
            or original["source_rule_digest"]
            != "4cc97fabbe29e782fe98fd76b2a24f54b6b11de5a0adc01e8b950fd3ec66556d"
            or replay(events + events, cfg, settings) != original | {"duplicates": 837}
            or replay(list(reversed(events)), cfg, settings) != original
        ):
            raise ValueError("scenario regression mismatch")
        result["scenarios"] = original
        result["redelivery_duplicates"] = 837
        result["reverse_order_equal"] = True
    batch = "scenarios" if scenarios else "lab"
    if repeats:
        timings = []
        cpu = time.process_time_ns()
        for _ in range(repeats):
            start = time.perf_counter_ns()
            current = replay(events, cfg, settings)
            timings.append((time.perf_counter_ns() - start) / 1e6)
            if current != result[batch]:
                raise ValueError("non-repeatable output")
        cpu_ms = (time.process_time_ns() - cpu) / 1e6
        tracemalloc.start()
        try:
            replay(events, cfg, settings)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        result["microbenchmark"] = {
            "scope": "in_memory_normalized_batch",
            "batch": batch,
            "batches": repeats,
            "batch_p50_ms": statistics.median(timings),
            "batch_p95_ms": sorted(timings)[math.ceil(0.95 * repeats) - 1],
            "cpu_total_ms": cpu_ms,
            "python_peak_bytes_separate_batch": peak,
        }
    return result


def run_report(*, scenarios: bool, timed: bool) -> dict[str, Any]:
    started = time.perf_counter_ns()
    report: dict[str, Any] = {
        "schema": "agnobet-offline-benchmark-v2",
        "scope": "offline_research",
        "started_at": datetime.now(UTC).isoformat(),
        "environment": {
            "python": platform.python_version(),
            "os": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "packages": {
                p: version(p) for p in ("agnobet-detector", "numpy", "pandas", "pydantic")
            },
        },
        "benchmark_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "sources": {
            "lab": {
                "origin": "lab_simulation",
                "pcap_sha256": PCAP,
                "suricata": "8.0.8",
                "zeek": ["9.0.1", "9.0.2"],
            },
            "historical_wifi": {
                "origin": "historical_physical",
                "labels": "assumed_benign",
                "schema": "agnobet-benign-ledger-v1+anonymised-copy",
            },
            "scenario": {
                "origin": "lab_simulation",
                "tracked": False,
                "expected_sha256": SCENARIO_HASH,
            },
        },
        "expected_inputs_sha256": TRACKED_HASH,
        "scenario_status": "requested" if scenarios else "skipped",
        "timing_requested": timed,
        "live_latency_ms": None,
    }
    if not scenarios:
        report["scenario_skip_reason"] = (
            "private_local_fixture_not_requested"
            if SCENARIO.is_dir()
            else "private_local_fixture_absent"
        )
    try:
        result = benchmark(100 if timed else 0, scenarios=scenarios)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        report["status"] = "failed"
        report["error"] = type(exc).__name__
        if isinstance(exc, OSError) and exc.filename:
            report["file"] = Path(exc.filename).name
        elif type(exc) is ValueError:
            report["reason"] = str(exc)
        if scenarios:
            report["scenario_status"] = "incomplete"
    else:
        report.update(result)
        report["status"] = "passed"
        if scenarios:
            report["scenario_status"] = "passed"
    report["elapsed_ms"] = (time.perf_counter_ns() - started) / 1e6
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--time", action="store_true", help="include 100 warm batch timings")
    parser.add_argument("--scenarios", action="store_true", help="require the local scenario run")
    args = parser.parse_args()
    output = run_report(scenarios=args.scenarios, timed=args.time)
    print(json.dumps(output, indent=2, sort_keys=True, allow_nan=False))
    raise SystemExit(0 if output["status"] == "passed" else 1)
