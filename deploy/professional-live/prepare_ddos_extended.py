"""Deterministically derive the `ddos_friday_extended` replay input from verified target windows.

Source: the `cicids2017_target_windows.run()` evidence (`target-windows.json`) computed from the
verified CICIDS2017 Wednesday/Friday captures with full-frame vs 128-byte parity. This script only
selects and copies existing fields; it never computes or invents window features.

Selection (fixed, documented):
- target: the published internal victim 192.168.10.50, i.e. its index in the sorted CICIDS2017 scope;
  it is re-labelled `target-1` because the replay exposes a single masked target.
- warmup: the first 12 windows of that target in "Friday reference context" (benign reference).
- evaluation: every window of that target in "Friday DDoS scenario context".

The output is canonical JSON (sorted keys, compact separators, UTF-8, trailing newline), so the
same source always yields the same bytes and SHA-256.
"""

import argparse
from hashlib import sha256
from ipaddress import ip_address
import json
from pathlib import Path

from cicids2017 import SCOPE
from ddos_relative_window import MIN_WARMUP_WINDOWS

SOURCE_SHA256 = "d3139f502773b577dffee203976ee06da884cdda541feaf4db7cec82bb551685"
VICTIM = ip_address("192.168.10.50")
REFERENCE = "Friday reference context"
SCENARIO = "Friday DDoS scenario context"
FIELDS = ("start_utc", "packets", "packets_per_second", "monitored_destination_fraction", "protocol_packets",
          "incomplete_transport_headers", "distinct_inbound_tuples", "visibly_distinct_sources",
          "source_limit_hit", "flow_limit_hit")
NAMES = {
    "name_tr": "CICIDS2017 Cuma DDoS Uzun Gölge Replay (12 Isınma + 69 Pencere)",
    "name_en": "CICIDS2017 Friday DDoS Extended Shadow Replay (12 Warmup + 69 Windows)",
}


def canonical(data) -> bytes:
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
            + "\n").encode("utf-8")


def victim_label() -> str:
    ordered = sorted(SCOPE, key=str)
    return f"target-{ordered.index(VICTIM) + 1}"


def project(window: dict) -> dict:
    missing = [field for field in FIELDS if field not in window]
    if missing:
        raise ValueError(f"Source window lacks required fields: {missing}")
    if not isinstance(window["protocol_packets"], dict):
        raise ValueError("protocol_packets must be an object")
    row = {field: window[field] for field in FIELDS}
    row["target"] = "target-1"
    return row


def derive(source_bytes: bytes) -> tuple[bytes, dict]:
    digest = sha256(source_bytes).hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError(f"Unexpected source artifact SHA-256 {digest}")
    source = json.loads(source_bytes)
    if source.get("source") != "offline_replay" or source.get("window_seconds") != 5:
        raise ValueError("Unexpected source artifact contract")
    label = victim_label()
    contexts = source["observations_without_labels"]
    pick = lambda context: [w for w in contexts[context]["observations"] if w["target"] == label]
    reference, scenario = pick(REFERENCE), pick(SCENARIO)
    if len(reference) < MIN_WARMUP_WINDOWS or not scenario:
        raise ValueError("Not enough victim windows in the source artifact")
    warmup = [project(w) for w in reference[:MIN_WARMUP_WINDOWS]]
    evaluation = [project(w) for w in scenario]
    starts = [w["start_utc"] for w in warmup + evaluation]
    if starts != sorted(starts) or len(set(starts)) != len(starts):
        raise ValueError("Windows are not strictly time ordered")
    payload = {
        "schema": "agnobet-target-window-v1",
        "source": "CICIDS2017_Friday_target_windows_verified",
        "sourceArtifactSha256": digest,
        "sourceTarget": label,
        "selection": {"warmup": f"first {MIN_WARMUP_WINDOWS} of '{REFERENCE}'", "evaluation": f"all of '{SCENARIO}'"},
        "windowSeconds": 5,
        "warmupWindows": warmup,
        "evaluationWindows": evaluation,
    }
    raw = canonical(payload)
    entry = {
        "sha256": sha256(raw).hexdigest(),
        "sourceArtifactSha256": digest,
        "warmupWindows": len(warmup),
        "evaluationWindows": len(evaluation),
        "windowSeconds": 5,
        "packets": sum(w["packets"] for w in warmup + evaluation),
        "captureMd5": "7366c552425956e610bd69f57feb7e7a",
        **NAMES,
    }
    return raw, entry


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="target-windows.json from cicids2017_target_windows.py")
    parser.add_argument("showcase", type=Path, help="existing showcase input folder with index.json")
    parser.add_argument("output", type=Path, help="new folder to create (never overwritten)")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output folder already exists")
    raw, entry = derive(args.source.read_bytes())
    index = json.loads((args.showcase / "index.json").read_bytes())
    index["ddos_friday_extended"] = entry
    args.output.mkdir(parents=True)
    for name in ("portscan.pcap", "dos.pcap", "ddos.pcap"):
        data = (args.showcase / name).read_bytes()
        if sha256(data).hexdigest() != index[name.removesuffix(".pcap")]["sha256"]:
            raise ValueError(f"Catalog mismatch for {name}")
        (args.output / name).write_bytes(data)
    (args.output / "ddos_friday_extended.json").write_bytes(raw)
    (args.output / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(entry, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
