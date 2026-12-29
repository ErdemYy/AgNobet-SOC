"""Why did three labelled DDoS episodes of one development recording give no DDoS signal?

    python -m research.coverage.ddos_vantage <result.json>

Reads the IoT-23 development recording that MASTER-05 already used, once and offline. It changes no
rule. For every 10 s window with a DDoS label it notes where the recording stood (at a sender or at
the target), how many senders were visible there and which of the rule's conditions held. The result
holds counts only: no address, port or name.
"""

import json
import sys
from collections import Counter, defaultdict
from ipaddress import ip_address
from pathlib import Path
from typing import Any

from research.ai import iot23, sensor
from research.ai.features import SNAPLEN
from research.detection.development_events import STEP, runs
from research.detection.release_parity import module

KEY, LABEL = "mirai", "malicious:DDoS"


def main(target: Path) -> dict[str, Any]:
    windows = {w["start"]: w for w in iot23.load(KEY)}
    flagged = {s for s, w in windows.items() if LABEL in w["details"]}
    entry = iot23.load_manifest()["scenarios"][KEY]
    folder = iot23.store() / "raw" / KEY
    device = ip_address(entry["device"])
    decode = sensor.capture_module().endpoints
    with (folder / entry["files"]["labels"]["name"]).open(encoding="utf-8") as lines:
        labels = iot23.FlowLabels(lines)
    sent: dict[int, Counter[Any]] = defaultdict(Counter)
    toward: dict[int, dict[Any, Counter[Any]]] = defaultdict(lambda: defaultdict(Counter))
    protocols: Counter[str] = Counter()
    labelled: Counter[str] = Counter()
    with iot23.recording(folder / entry["files"]["recording"]["name"]) as stream:
        for stamp, wire, frame in iot23._records(stream):
            at = int(stamp) // STEP * STEP
            if at not in flagged:
                continue
            row = decode(frame[:SNAPLEN], wire)
            if row is None:
                continue
            toward[at][row.dst][row.src] += 1
            proto = "icmp" if row.protocol.startswith("ICMP") else row.protocol.lower()
            key = iot23.flow_key(proto, row.src, row.sport, row.dst, row.dport)
            if labels.find(key, stamp) != LABEL:
                continue
            labelled["from_device" if row.src == device else "to_device"] += 1
            if row.src == device:
                sent[at][row.dst] += 1
                syn = row.tcp_flags is not None and row.tcp_flags & 0x12 == 0x02
                protocols["tcp_syn" if syn else proto] += 1
    rule = module("live_ids", None).DistributedFlood
    single = module("live_ids", None).SingleSourceFlood
    episodes = []
    for span in runs(flagged):
        inside = [s for s in flagged if span["start"] <= s < span["end"]]
        peak: Counter[str] = Counter()
        for s in inside:
            if not sent[s]:
                continue
            victim, packets = sent[s].most_common(1)[0]
            peak["packets"] = max(peak["packets"], packets)
            peak["senders"] = max(peak["senders"], len(toward[s][victim]))
            peak["victims"] = max(peak["victims"], len(sent[s]))
        episodes.append({
            "seconds": span["end"] - span["start"],
            "windowsWithLabel": len(inside),
            "windowsWithGoodQuality": sum(windows[s]["quality"]["status"] == "ok" for s in inside),
            "mostSendersSeenAtOneTarget": peak["senders"],
            "mostPacketsToOneTargetPerWindow": peak["packets"],
            "mostTargetsPerWindow": peak["victims"],
            "v1SignalsInTheseWindows": dict(Counter(d for s in inside for d in windows[s]["v1"])),
            "conditions": {
                "visible_sources": peak["senders"] >= rule.MIN_SOURCES,
                "unsolicited_packets": peak["packets"] >= rule.MIN_PACKETS,
                "single_source_packets": peak["packets"] >= single.MIN_PACKETS,
            },
        })  # fmt: skip
    away = labelled["from_device"] >= labelled["to_device"]
    result = {
        "schema": "agnobet-ddos-vantage-v1", "recording": KEY, "use": "development",
        "labelledPackets": dict(labelled), "protocolsSent": dict(protocols),
        "observationPoint": "participant" if away else "target",
        "ruleNeeds": {"visibleSources": rule.MIN_SOURCES, "packets": rule.MIN_PACKETS},
        "episodes": episodes, "ruleChanged": False, "rate": None,
    }  # fmt: skip
    target.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    return result


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), indent=1))
