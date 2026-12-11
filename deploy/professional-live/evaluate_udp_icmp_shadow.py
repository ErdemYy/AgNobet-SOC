"""Faz 5B: offline evaluation of the UDP/ICMP flood shadow detector on records that already exist.

Two sources, reported separately because they observe different things:

1. CSE-CIC-IDS2018 target windows (paket_c_windows.json, 5 s, inbound only). Only the volume and protocol-share
   conditions can be computed; the reply-ratio and target-opened conditions need both directions and are NOT
   evaluated here. The same constants as live_ids.UdpIcmpFlood are used, scaled to the window length; nothing
   is fitted. "Embargo" windows (label boundaries) are excluded.
2. The three CICIDS2017 replay captures, run through the real live IDS pipeline (both directions, 128 B snaplen).

No capture is started and nothing is written except the JSON report given on the command line.
"""

import argparse
import hashlib
import json
from pathlib import Path

import live_ids
from live_ids import UdpIcmpFlood

UDP_FLOOR = UdpIcmpFlood.MIN_UDP_PPS
ICMP_FLOOR = UdpIcmpFlood.MIN_ICMP_PPS
SHARE = UdpIcmpFlood.MIN_PROTOCOL_SHARE
UDP_ATTACKS = {"DDoS-LOIC-UDP"}


def window_verdict(w, seconds):
    total = sum(w["protocol_packets"].values()) or 1
    udp = w["protocol_packets"].get("UDP", 0)
    icmp = w["protocol_packets"].get("ICMP", 0)
    fired = (udp >= UDP_FLOOR * seconds and udp / total >= SHARE) or (icmp >= ICMP_FLOOR * seconds and icmp / total >= SHARE)
    degraded = w["incomplete_transport_headers"] > 0 or w["source_limit_hit"] or w["flow_limit_hit"] \
        or w["monitored_destination_fraction"] < 1.0
    return fired, degraded


def rates(tp, fp, fn, tn):
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(tp / (tp + fp), 4) if tp + fp else None,
            "recall": round(tp / (tp + fn), 4) if tp + fn else None,
            "fpr": round(fp / (fp + tn), 6) if fp + tn else None}


def evaluate_windows(path, seconds=5):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {"file": Path(path).name, "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(), "windowSeconds": seconds,
           "conditionsEvaluated": ["packets_per_second", "protocol_share"],
           "conditionsNotEvaluable": ["reply_ratio", "target_opened_exclusion", "conversation_history"],
           "parts": {}}
    tot = dict(tp=0, fp=0, fn=0, tn=0)
    for part, windows in data.items():
        by = {}
        for w in windows:
            label = w["context"]
            if label == "Embargo":
                by.setdefault("Embargo", {"excluded": 0})["excluded"] += 1
                continue
            fired, degraded = window_verdict(w, seconds)
            row = by.setdefault(label, {"windows": 0, "fired": 0, "degraded": 0})
            row["windows"] += 1
            row["fired"] += fired
            row["degraded"] += degraded
            positive = label in UDP_ATTACKS
            key = ("tp" if fired else "fn") if positive else ("fp" if fired else "tn")
            tot[key] += 1
        out["parts"][part] = by
    out["total"] = rates(**tot)
    out["note"] = ("DDoS-HOIC (HTTP over TCP) counts as a negative here: it is outside this detector's scope and belongs "
                   "to the TCP paths. No labelled ICMP flood exists in these records, so ICMP recall is not measured.")
    return out


def evaluate_replays(folder):
    folder = Path(folder)
    out = {}
    for name in ("portscan", "dos", "ddos"):
        path = folder / f"{name}.pcap"
        with path.open("rb") as stream:
            pipe = live_ids.run_replay(stream, mask=str, evidence={"inputSha256": "replay"})
        flood = next(d for d in pipe.detectors if isinstance(d, UdpIcmpFlood))
        seconds = (pipe.last_stamp or 0) - (pipe.first_stamp or 0)
        out[name] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "packets": pipe.packets,
                     "seconds": round(seconds, 1),
                     "udpIcmpSignals": sum(s["detector"] == "udp_icmp_flood" for s in pipe.signals),
                     "abstentions": len(flood.abstentions),
                     "historyAvailable": seconds >= UdpIcmpFlood.HISTORY_SECONDS}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--windows", required=True)
    parser.add_argument("--replays", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    report = {"detector": "udp_icmp_flood", "version": live_ids.DETECTORS["udp_icmp_flood"]["version"],
              "constants": {"MIN_UDP_PPS": UDP_FLOOR, "MIN_ICMP_PPS": ICMP_FLOOR, "MIN_PROTOCOL_SHARE": SHARE,
                            "MAX_REPLY_RATIO": UdpIcmpFlood.MAX_REPLY_RATIO, "HISTORY_SECONDS": UdpIcmpFlood.HISTORY_SECONDS},
              "cse_cic_ids2018_windows": evaluate_windows(args.windows),
              "cicids2017_replays": evaluate_replays(args.replays)}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report["cse_cic_ids2018_windows"]["total"]), json.dumps(report["cicids2017_replays"]))


if __name__ == "__main__":
    main()
