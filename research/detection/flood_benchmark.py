"""DETECT-01A. Offline DoS/DDoS comparison of V1 and the research shadow review.

Unit: one target and one 10-second V1 window. Synthetic scenarios carry labels by construction
and are conformance checks, not a performance sample. Optional private CICIDS2017 excerpts carry
excerpt-level labels. Precision, recall and F1 are reported only when the preregistered gate on
independent labels passes. Offline decision latency is CPU wall time on stored packets, never live
detection latency. Writes nothing, sends nothing, captures nothing.
"""

import argparse
import hashlib
import json
import os
import statistics
import sys
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from importlib import import_module
from io import BytesIO
from pathlib import Path
from types import ModuleType
from typing import Any, Literal

from research.detection.flood_shadow import (
    Attribution,
    Coverage,
    Thresholds,
    WindowReview,
    review_floods,
)

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / "deploy/professional-live"
T0 = 1_700_000_000.0
TARGET = "10.20.0.5"
type Label = Literal["dos", "ddos", "benign", "ambiguous"]
type Rows = list[tuple[float, bytes]]
POSITIVE = ("dos", "ddos")
# Preregistered before any run: the smallest evidence for which rates are printed at all.
METRIC_GATE: dict[str, Any] = {
    "label_source": "independent",
    "min_positive_units": 30,
    "min_negative_units": 30,
    "min_independent_captures": 2,
}
RECORDED: dict[str, dict[str, Any]] = {
    "dos": {
        "sha256": "8fa08805822298763fb07480c454f75cb08f65715cdd89ece6a5a441c7f3acf4",
        "size": 27574,
        "interval": (1499259180.0, 1499259195.0),
        "label": "dos",
    },
    "ddos": {
        "sha256": "c9890ffa24ffe7e19416d174db556947e86eb69ad957011de0ae589534e7d974",
        "size": 1224534,
        "interval": (1499453820.0, 1499453835.0),
        "label": "ddos",
    },
}
RECORDED_TARGET = "192.168.10.50"  # prepare_showcase.TARGET; excerpts keep only its packets.


def replay_inputs() -> Path:
    return (
        Path(os.environ.get("LOCALAPPDATA", ""))
        / "AgNobet/professional-soc-live/windows-claude-full-soc-20261208/replay-inputs"
    )


def load_live() -> dict[str, ModuleType]:
    if str(LIVE) not in sys.path:
        sys.path.insert(0, str(LIVE))
    return {name: import_module(name) for name in ("capture", "live_ids", "ids_testkit")}


@dataclass(frozen=True)
class Scenario:
    name: str
    label: Label
    rows: Rows
    coverage: Coverage
    attribution: Attribution
    interval: tuple[float, float]
    note: str


def scenarios(kit: Any) -> list[Scenario]:
    """Constructed fixtures. Each labels only the window starting at T0."""
    syn, ack, psh = kit.SYN, kit.ACK, kit.PSH

    def tcp(src: str, sport: int, flags: int = syn, dport: int = 80, payload: bytes = b"") -> bytes:
        return bytes(kit.frame(src, TARGET, sport, dport, flags=flags, payload=payload))

    def peer(i: int) -> str:
        return f"198.51.{i // 200}.{i % 200 + 1}"

    def spread(count: int, seconds: float = 9.0) -> list[float]:
        return [T0 + seconds * i / count for i in range(count)]

    def udp_download(requested: bool, request_port: int) -> Rows:
        rows: Rows = []
        for i in range(32):
            src = f"198.51.0.{i + 1}"
            if requested:
                rows.append((T0 - 1, kit.frame(TARGET, src, 5000 + i, request_port, proto=17)))
            data = kit.frame(src, TARGET, 443, 5000 + i, proto=17, payload=b"D" * 40)
            rows.extend((T0 + j * 0.07 + i * 1e-4, data) for j in range(100))
        return sorted(rows, key=lambda r: r[0])

    def flash_crowd() -> Rows:
        rows: Rows = []
        for c in range(300):
            src = peer(c)
            for k in range(12):
                at = T0 + (c * 12 + k) * 9.0 / 3600
                sport = 20000 + k
                rows.append((at, tcp(src, sport, syn, 443)))
                rows.append(
                    (at + 1e-4, kit.frame(TARGET, src, 443, sport, flags=syn | ack, proto=6))
                )
                rows.append((at + 2e-4, tcp(src, sport, ack, 443)))
                rows.append((at + 3e-4, tcp(src, sport, psh | ack, 443, b"x" * 64)))
        return sorted(rows, key=lambda r: r[0])

    window = (T0 - 1, T0 + 10)
    one = "198.51.0.1"
    distinct = [(at, tcp(one, 1024 + i)) for i, at in enumerate(spread(2400))]
    repeated = [(at, tcp(one, 1024)) for at in spread(2400)]
    many_syn = sorted(
        (
            (at + s * 1e-4, tcp(peer(s), 40000 + i))
            for s in range(32)
            for i, at in enumerate(spread(120))
        ),
        key=lambda r: r[0],
    )
    many_udp = sorted(
        (
            (
                at + s * 1e-4,
                kit.frame(peer(s), TARGET, 40000 + i, 53000, proto=17, payload=b"u" * 32),
            )
            for s in range(32)
            for i, at in enumerate(spread(120))
        ),
        key=lambda r: r[0],
    )
    nat = [(at, tcp(one, 1024 + i)) for i, at in enumerate(spread(3200))]
    bulk = [(T0 - 0.5, tcp(one, 50000, syn, 443))] + [
        (at, tcp(one, 50000, psh | ack, 443, b"b" * 512)) for at in spread(6000)
    ]
    icmp = [(at, kit.frame(one, TARGET, 0, 0, proto=1, payload=b"i" * 32)) for at in spread(12000)]
    # Sparse unrelated history so V1's 30 s conversation warm-up has elapsed before T0.
    history = [(T0 - 40 + 2 * k, tcp("203.0.113.9", 30000 + k, ack, 443, b"h")) for k in range(20)]
    short = [(at, tcp(one, 1024 + i)) for i, at in enumerate(spread(700, 2.9))]
    return [
        Scenario(
            "dos_syn_distinct",
            "dos",
            distinct,
            "both_directions",
            "declared_independent",
            window,
            "One declared sender, 2,400 SYN with distinct source ports.",
        ),
        Scenario(
            "dos_syn_repeated",
            "dos",
            repeated,
            "both_directions",
            "declared_independent",
            window,
            "One declared sender repeats one SYN tuple 2,400 times.",
        ),
        Scenario(
            "ddos_syn_32",
            "ddos",
            many_syn,
            "both_directions",
            "unverified",
            window,
            "32 visible sources, 3,840 SYN.",
        ),
        Scenario(
            "ddos_udp_unsolicited",
            "ddos",
            many_udp,
            "both_directions",
            "unverified",
            window,
            "32 visible sources, 3,840 UDP, no request in a declared two-way record.",
        ),
        Scenario(
            "udp_replies_missing_requests",
            "ambiguous",
            udp_download(False, 443),
            "incomplete",
            "unverified",
            window,
            "3,200 UDP replies whose requests were removed. Cannot be labelled.",
        ),
        Scenario(
            "udp_download_requested",
            "benign",
            udp_download(True, 443),
            "both_directions",
            "unverified",
            window,
            "3,200 UDP replies after matching requests.",
        ),
        Scenario(
            "udp_unrelated_reverse_port",
            "ddos",
            udp_download(True, 444),
            "both_directions",
            "unverified",
            window,
            "Earlier contact on another port. The inbound tuples were never requested.",
        ),
        Scenario(
            "ddos_behind_nat",
            "ddos",
            nat,
            "both_directions",
            "unverified",
            window,
            "32 senders by construction, one visible address after NAT.",
        ),
        Scenario(
            "tcp_bulk_transfer",
            "benign",
            bulk,
            "both_directions",
            "declared_independent",
            window,
            "One established connection carries 6,000 data segments.",
        ),
        Scenario(
            "flash_crowd_answered",
            "benign",
            flash_crowd(),
            "both_directions",
            "unverified",
            window,
            "300 clients, 3,600 answered handshakes followed by data.",
        ),
        Scenario(
            "icmp_single_source",
            "dos",
            icmp,
            "both_directions",
            "declared_independent",
            window,
            "One declared sender, 12,000 ICMP packets. Record starts 1 s earlier.",
        ),
        Scenario(
            "icmp_single_source_warm",
            "dos",
            history + icmp,
            "both_directions",
            "declared_independent",
            (T0 - 40, T0 + 10),
            "Same 12,000 ICMP packets after 40 s of unrelated history.",
        ),
        Scenario(
            "dos_truncated_record",
            "dos",
            short,
            "both_directions",
            "declared_independent",
            (T0 - 1, T0 + 3),
            "Recording stops 3 s into a 700-SYN burst.",
        ),
    ]


def _start(signal: dict[str, Any]) -> float:
    return datetime.fromisoformat(signal["window"]["start"].replace("Z", "+00:00")).timestamp()


def v1_outcome(pipe: Any, start: float) -> dict[str, Any]:
    """Existing engine result for one window. Signals and V1 abstentions only, no alarm engine."""
    names = {
        "single_source_flood": "dos",
        "distributed_flood": "ddos",
        "udp_icmp_flood": "flood_unattributed",
    }
    found = [s for s in pipe.signals if s["detector"] in names and _start(s) == start]
    rate = next(d for d in pipe.detectors if d.name == "udp_icmp_flood")
    abstained = [a for a in rate.abstentions if a[0] == start]
    if found:
        detectors = sorted({s["detector"] for s in found})
        classes = {names[d] for d in detectors}
        flood_class = (
            "ddos" if "ddos" in classes else "dos" if "dos" in classes else "flood_unattributed"
        )
        return {
            "disposition": "candidate",
            "flood_class": flood_class,
            "detectors": detectors,
            "qualityOk": all(s["dataQuality"]["status"] == "ok" for s in found),
        }
    if abstained:
        return {
            "disposition": "abstain",
            "flood_class": "none",
            "detectors": [],
            "reasons": sorted({r for a in abstained for r in a[2]}),
        }
    return {"disposition": "no_candidate", "flood_class": "none", "detectors": []}


def _review(mods: dict[str, ModuleType], rows: Rows, scenario: Scenario) -> list[WindowReview]:
    return review_floods(
        mods["ids_testkit"].records(rows),
        target=TARGET,
        endpoints=mods["capture"].endpoints,
        thresholds=Thresholds.from_v1(mods["live_ids"]),
        interval=scenario.interval,
        coverage=scenario.coverage,
        attribution=scenario.attribution,
    )


def run_scenario(mods: dict[str, ModuleType], scenario: Scenario) -> dict[str, Any]:
    raw = mods["ids_testkit"].pcap_bytes(scenario.rows)
    digest = hashlib.sha256(raw).hexdigest()
    pipe = mods["live_ids"].run_replay(
        BytesIO(raw), mask=str, evidence={"inputSha256": digest, "fixture": "synthetic"}
    )
    shadow = next(r for r in _review(mods, scenario.rows, scenario) if r.start == T0)
    return {
        "unit": "synthetic_target_window",
        "name": scenario.name,
        "label": scenario.label,
        "labelSource": "constructed",
        "inputSha256": digest,
        "coverage": scenario.coverage,
        "attribution": scenario.attribution,
        "note": scenario.note,
        "v1": v1_outcome(pipe, T0),
        "shadow": _public(shadow),
    }


def _public(review: WindowReview) -> dict[str, Any]:
    data = asdict(review)
    data["reasons"] = list(review.reasons)
    return data


def run_recorded(mods: dict[str, ModuleType], directory: Path) -> list[dict[str, Any]]:
    """Hash-verified private excerpts. Missing files are reported, never substituted."""
    ids = mods["live_ids"]
    out: list[dict[str, Any]] = []
    for case, spec in RECORDED.items():
        path = directory / f"{case}.pcap"
        if not path.is_file():
            out.append({"case": case, "status": "unavailable"})
            continue
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != spec["sha256"] or len(data) != spec["size"]:
            raise ValueError(f"{case} excerpt does not match its pinned digest")
        pipe = ids.run_replay(
            BytesIO(data), mask=ids.hmac_mask(b"detect01a"), evidence={"inputSha256": digest}
        )
        records = list(ids.replay_records(BytesIO(data)))
        reviews = review_floods(
            records,
            target=RECORDED_TARGET,
            endpoints=mods["capture"].endpoints,
            thresholds=Thresholds.from_v1(ids),
            interval=spec["interval"],
            coverage="unknown",
            attribution="unverified",
        )
        for review in reviews:
            out.append(
                {
                    "unit": "recorded_target_window",
                    "case": case,
                    "status": "evaluated",
                    "label": spec["label"],
                    "labelSource": "excerpt_level_cicids2017_schedule",
                    "inputSha256": digest,
                    "v1": v1_outcome(pipe, review.start),
                    "shadow": _public(review),
                }
            )
    return out


def descriptive_extended(directory: Path) -> dict[str, Any]:
    """Unlabelled window aggregates of the Friday DDoS context. Counts only, no metrics."""
    path = directory / "ddos_friday_extended.json"
    if not path.is_file():
        return {"status": "unavailable"}
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data["evaluationWindows"]
    sources = [r["visibly_distinct_sources"] for r in rows]
    return {
        "status": "descriptive_only",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "schema": data["schema"],
        "windowSeconds": data["windowSeconds"],
        "evaluationWindows": len(rows),
        "labels": "none_per_window",
        "maxVisiblyDistinctSources": max(sources),
        "windowsWithAtLeast20VisibleSources": sum(s >= 20 for s in sources),
        "maxPackets": max(r["packets"] for r in rows),
    }


def score(rows: list[dict[str, Any]], mechanism: str, label_source: str) -> dict[str, Any]:
    """Detection and class tallies for one mechanism. Rates only behind METRIC_GATE."""
    labelled = [r for r in rows if r.get("status", "evaluated") == "evaluated"]
    tally = dict.fromkeys(
        (
            "tp",
            "fp",
            "tn",
            "fn",
            "abstainedPositive",
            "abstainedNegative",
            "abstainedAmbiguous",
            "confidentAmbiguous",
            "classCorrect",
            "classWrong",
            "classUndetermined",
        ),
        0,
    )
    for r in labelled:
        out, label = r[mechanism], r["label"]
        flagged = out["disposition"] == "candidate"
        if label == "ambiguous":
            key = "abstainedAmbiguous" if out["disposition"] == "abstain" else "confidentAmbiguous"
            tally[key] += 1
            continue
        positive = label in POSITIVE
        if out["disposition"] == "abstain":
            tally["abstainedPositive" if positive else "abstainedNegative"] += 1
        tally[("tp" if flagged else "fn") if positive else ("fp" if flagged else "tn")] += 1
        if positive and flagged:
            if out["flood_class"] == label:
                tally["classCorrect"] += 1
            elif out["flood_class"] == "flood_unattributed":
                tally["classUndetermined"] += 1
            else:
                tally["classWrong"] += 1
    positives = tally["tp"] + tally["fn"]
    negatives = tally["tn"] + tally["fp"]
    captures = len({r.get("inputSha256") for r in labelled})
    blockers = []
    if label_source != METRIC_GATE["label_source"]:
        blockers.append(f"label_source_{label_source}")
    if positives < METRIC_GATE["min_positive_units"]:
        blockers.append("insufficient_positive_units")
    if negatives < METRIC_GATE["min_negative_units"]:
        blockers.append("insufficient_negative_units")
    if captures < METRIC_GATE["min_independent_captures"]:
        blockers.append("insufficient_independent_captures")
    units = len(labelled)
    abstained = sum(1 for r in labelled if r[mechanism]["disposition"] == "abstain")
    result: dict[str, Any] = {
        "units": units,
        "positiveUnits": positives,
        "negativeUnits": negatives,
        **tally,
        "abstentionRate": round(abstained / units, 4) if units else None,
        "metricGate": "PASS" if not blockers else "NOT_MET",
        "metricBlockers": blockers,
        "precision": None,
        "recall": None,
        "f1": None,
        "prAuc": None,
        "prAucReason": "no_continuous_score",
    }
    if not blockers:
        tp, fp, fn = tally["tp"], tally["fp"], tally["fn"]
        result["precision"] = round(tp / (tp + fp), 4) if tp + fp else None
        result["recall"] = round(tp / (tp + fn), 4) if tp + fn else None
        result["f1"] = round(2 * tp / (2 * tp + fp + fn), 4) if tp + fp + fn else None
    return result


def timing(fn: Callable[[], object], repeats: int) -> dict[str, Any]:
    fn()
    samples = []
    for _ in range(repeats):
        began = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - began) * 1000)
    samples.sort()
    return {
        "p50Ms": round(statistics.median(samples), 3),
        "maxMs": round(samples[-1], 3),
        "repeats": repeats,
        "kind": "offline_cpu_wall_time_per_input_not_live_latency",
    }


def run(*, recorded: bool = False, with_timing: bool = False, repeats: int = 20) -> dict[str, Any]:
    mods = load_live()
    suite = scenarios(mods["ids_testkit"])
    synthetic = [run_scenario(mods, s) for s in suite]
    report: dict[str, Any] = {
        "schema": "agnobet-detect01a-flood-benchmark-v1",
        "unit": "target_window_10s",
        "thresholds": asdict(Thresholds.from_v1(mods["live_ids"])),
        "metricGate": METRIC_GATE,
        "synthetic": {
            "scenarios": synthetic,
            "v1": score(synthetic, "v1", "constructed"),
            "shadow": score(synthetic, "shadow", "constructed"),
        },
    }
    if recorded:
        directory = replay_inputs()
        rows = run_recorded(mods, directory)
        report["recorded"] = {
            "windows": rows,
            "v1": score(rows, "v1", "excerpt_level"),
            "shadow": score(rows, "shadow", "excerpt_level"),
            "fridayExtended": descriptive_extended(directory),
        }
    if with_timing:
        ids, cap, kit = mods["live_ids"], mods["capture"], mods["ids_testkit"]
        lat: dict[str, Any] = {}
        for s in suite:
            raw = kit.pcap_bytes(s.rows)

            def v1(raw: bytes = raw) -> object:
                return ids.run_replay(BytesIO(raw), mask=str, evidence={"inputSha256": "0" * 64})

            def shadow(s: Scenario = s) -> object:
                return review_floods(
                    kit.records(s.rows),
                    target=TARGET,
                    endpoints=cap.endpoints,
                    thresholds=Thresholds.from_v1(ids),
                    interval=s.interval,
                    coverage=s.coverage,
                    attribution=s.attribution,
                )

            lat[s.name] = {
                "v1Pipeline": timing(v1, repeats),
                "shadowReview": timing(shadow, repeats),
            }
        report["offlineDecisionLatency"] = lat
    return report


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--recorded", action="store_true", help="include private hash-pinned excerpts"
    )
    parser.add_argument("--time", action="store_true", help="add offline CPU wall time")
    args = parser.parse_args(argv)
    print(json.dumps(run(recorded=args.recorded, with_timing=args.time), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
