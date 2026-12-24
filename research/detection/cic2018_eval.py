"""DETECT-01B. Offline V1 vs shadow on local CSE-CIC-IDS2018 DDoS members. Development data only.

Everything below the ``PREREGISTERED`` block was fixed before the first run: unit definition,
sample sizes, ordering seed, history length and both coverage declarations. Labels are the
publisher-schedule contexts in ``paket_c_windows.json``; they are time-interval labels, so the
metric gate cannot pass and no rate is printed. Members are inflated in memory, never extracted.
"""

import argparse
import hashlib
import json
import os
import re
import time
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Any

from research.detection import deflate_pcap as dp
from research.detection import flood_benchmark as fb
from research.detection.flood_shadow import FloodReview, Thresholds

# PREREGISTERED (DETECT-01B, before any replay of these members)
SEED = "detect01b"
UNIT_SECONDS = 10
HISTORY_SECONDS = 31  # V1 UdpIcmpFlood needs 30 s of conversation history
GRACE_SECONDS = 2
SAMPLE = {
    ("p1", "DDoS-LOIC-UDP"): 6,  # about 1 M packets per 10 s: compute-bound
    ("p1", "Benign"): 30,
    ("p2", "DDoS-HOIC"): 30,
    ("p2", "Benign"): 30,
    ("ben10", "Benign"): 30,
}
LABEL = {"DDoS-LOIC-UDP": "ddos", "DDoS-HOIC": "ddos", "Benign": "benign"}
PARTS = {
    "p1": ("paket_c_2018_ddos/UCAP172.31.69.28_part_1.deflate", "172.31.69.28"),
    "p2": ("paket_c_2018_ddos/UCAP172.31.69.28_part_2.deflate", "172.31.69.28"),
    "ben10": ("paket_c_2018_ddos/capEC2AMAZ-O4EL3NG-172.31.69.10.deflate", "172.31.69.10"),
}
COVERAGES = ("unknown", "both_directions")
# p1, p2 and ben10 are one network on one day: together they are ONE independent capture.
CAPTURE_GROUP = "cse-cic-ids2018/2018-02-21"
# END PREREGISTERED


def base() -> Path:
    return (
        Path(os.environ.get("LOCALAPPDATA", ""))
        / "AgNobet/professional-soc-live/abc-botnet-ddos-20261207"
    )


def eligible_units(windows: dict[str, list[dict[str, Any]]]) -> dict[tuple[str, str], list[int]]:
    """10 s units aligned to V1 whose two 5 s halves carry the same non-embargo context."""
    out: dict[tuple[str, str], list[int]] = defaultdict(list)
    for part, rows in windows.items():
        by_start = {int(r["start_utc"]): r["context"] for r in rows}
        for start, context in by_start.items():
            if start % UNIT_SECONDS or context == "Embargo":
                continue
            if by_start.get(start + 5) == context:
                out[(part, context)].append(start)
    return out


def select(units: dict[tuple[str, str], list[int]]) -> dict[str, list[tuple[int, str]]]:
    """Seeded order per class, non-overlapping replay segments per member."""
    chosen: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for (part, context), k in SAMPLE.items():
        order = sorted(
            units.get((part, context), []),
            key=lambda s: hashlib.sha256(f"{SEED}:{part}:{s}".encode()).hexdigest(),
        )
        taken = 0
        for start in order:
            if taken == k:
                break
            lo = start - HISTORY_SECONDS
            hi = start + UNIT_SECONDS + GRACE_SECONDS
            if any(
                lo < s + UNIT_SECONDS + GRACE_SECONDS and s - HISTORY_SECONDS < hi
                for s, _ in chosen[part]
            ):
                continue
            chosen[part].append((start, context))
            taken += 1
    return {part: sorted(rows) for part, rows in chosen.items()}


def _v1(pipe: Any, start: int, target: str) -> dict[str, Any]:
    names = {
        "single_source_flood": "dos",
        "distributed_flood": "ddos",
        "udp_icmp_flood": "flood_unattributed",
    }
    found = [
        s
        for s in pipe.signals
        if s["detector"] in names
        and fb._start(s) == start
        and s.get("_raw", {}).get("dst") == target
    ]
    rate = next(d for d in pipe.detectors if d.name == "udp_icmp_flood")
    abstained = [a for a in rate.abstentions if a[0] == start]
    if found:
        classes = {names[s["detector"]] for s in found}
        cls = "ddos" if "ddos" in classes else "dos" if "dos" in classes else "flood_unattributed"
        return {
            "disposition": "candidate",
            "flood_class": cls,
            "detectors": sorted({s["detector"] for s in found}),
        }
    if abstained:
        return {
            "disposition": "abstain",
            "flood_class": "none",
            "reasons": sorted({r for a in abstained for r in a[2]}),
        }
    return {"disposition": "no_candidate", "flood_class": "none"}


def run_part(
    mods: dict[str, Any], part: str, units: list[tuple[int, str]], entry: dict[str, Any]
) -> list[dict[str, Any]]:
    ids, cap = mods["live_ids"], mods["capture"]
    rel, target = PARTS[part]
    thresholds = Thresholds.from_v1(ids)
    out: list[dict[str, Any]] = []
    pending = list(units)
    active: dict[str, Any] | None = None
    began = time.perf_counter()

    def close(seg: dict[str, Any]) -> None:
        seg["pipe"].finish()
        start = seg["start"]
        row: dict[str, Any] = {
            "unit": "recorded_target_window",
            "part": part,
            "start": start,
            "context": seg["context"],
            "label": LABEL[seg["context"]],
            "labelSource": "schedule_context",
            "inputSha256": CAPTURE_GROUP,
            "segmentPackets": seg["packets"],
            "v1": _v1(seg["pipe"], start, target),
        }
        for cov, review in seg["shadow"].items():
            result = next(r for r in review.finish() if r.start == start)
            data = asdict(result)
            data["reasons"] = list(result.reasons)
            row[f"shadow_{cov}"] = data
        out.append(row)

    with dp.open_member(base() / rel, entry) as stream:
        for stamp, wire, frame in ids.replay_records(stream):
            if active is not None and stamp >= active["start"] + UNIT_SECONDS + GRACE_SECONDS:
                close(active)
                active = None
            if active is None:
                if not pending:
                    break
                start, context = pending[0]
                if stamp < start - HISTORY_SECONDS:
                    continue
                pending.pop(0)
                active = {
                    "start": start,
                    "context": context,
                    "packets": 0,
                    "pipe": ids.LiveIdsPipeline(
                        source="offline_replay",
                        mask=ids.hmac_mask(b"detect01b"),
                        evidence={"inputSha256": entry["sha256"]},
                        keep_raw=True,
                    ),
                    "shadow": {
                        cov: FloodReview(
                            target=target,
                            endpoints=cap.endpoints,
                            thresholds=thresholds,
                            interval=(start - HISTORY_SECONDS, start + UNIT_SECONDS),
                            coverage=cov,  # type: ignore[arg-type]
                        )
                        for cov in COVERAGES
                    },
                }
                if stamp >= start + UNIT_SECONDS:
                    close(active)  # Gap in the capture: the unit has no packets at all.
                    active = None
                    continue
            if stamp < active["start"] + UNIT_SECONDS:
                active["packets"] += 1
                record = (stamp, wire, frame)
                active["pipe"].observe(record)
                for review in active["shadow"].values():
                    review.observe(stamp, wire, frame)
    if active is not None:
        close(active)
    for start, context in pending:
        out.append(
            {
                "part": part,
                "start": start,
                "context": context,
                "status": "not_reached",
                "inputSha256": CAPTURE_GROUP,
            }
        )
    print(f"{part}: {len(out)} units in {time.perf_counter() - began:.0f} s", flush=True)
    return out


def tallies(rows: list[dict[str, Any]]) -> dict[str, Any]:
    done = [r for r in rows if r.get("status") != "not_reached"]
    report: dict[str, Any] = {}
    for mech in ("v1", *(f"shadow_{c}" for c in COVERAGES)):
        report[mech] = fb.score(done, mech, "schedule_context")
        per: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in done:
            per[f"{r['part']}:{r['context']}"][r[mech]["disposition"]] += 1
        report[mech]["byClass"] = {k: dict(v) for k, v in sorted(per.items())}
    return report


def run(parts: tuple[str, ...] = ("ben10", "p2", "p1")) -> dict[str, Any]:
    root = base()
    windows = json.loads((root / "paket_c_windows.json").read_text(encoding="utf-8"))
    entries = {
        Path(e["compressed_path"]).name: e
        for _, e in dp.manifest_entries(root / "download-manifest.json")
    }
    units = eligible_units(windows)
    chosen = select(units)
    mods = fb.load_live()
    rows: list[dict[str, Any]] = []
    for part in parts:
        rows += run_part(mods, part, chosen.get(part, []), entries[Path(PARTS[part][0]).name])
    return {
        "schema": "agnobet-detect01b-cic2018-v1",
        "use": "development_only_previously_inspected",
        "windowsSha256": hashlib.sha256((root / "paket_c_windows.json").read_bytes()).hexdigest(),
        "eligibleUnits": {f"{p}:{c}": len(v) for (p, c), v in sorted(units.items())},
        "sample": {f"{p}:{c}": k for (p, c), k in SAMPLE.items()},
        "units": rows,
        "tallies": tallies(rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parts", default="ben10,p2,p1")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(tuple(args.parts.split(",")))
    text = json.dumps(report, indent=2, sort_keys=True)
    if re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", text):
        raise ValueError("address leaked into the report")
    args.out.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
