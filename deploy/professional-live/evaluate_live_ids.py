"""Offline evaluation of the live IDS detectors on locally available labelled captures.

Nothing is downloaded or transmitted. Each capture is replayed through the same pipeline the live
capture uses, truncated to the 128-byte live snaplen, and every signal is matched against episode
labels documented below. Results are `offline_replay` evidence, not live acceptance.

Episode labels (documented attacker/victim pairs of the public datasets):
- CICIDS2017 Friday PortScan excerpt: 172.16.0.1 -> 192.168.10.50 is a port scan.
- CICIDS2017 Wednesday DoS / Friday DDoS excerpts: attack traffic that is not a port scan.
- AgNobet lab scenario PCAP (synthetic, lab_simulation): positives/negatives listed in
  apps/detector/src/agnobet_detector/scenario.py.
- CSE-CIC-IDS2018 Friday-02-03 host captures 172.31.69.26/.29/.30: Ares bots whose C&C peer is
  18.219.211.138. No scanning is documented for these hosts.
- CSE-CIC-IDS2018 Wednesday-21-02 host capture 172.31.69.10: a non-victim host on a DDoS day.

Usage: evaluate_live_ids.py OUTPUT.json [--scenario PATH] [--replay-inputs DIR] [--cic2018 DIR]
"""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import time

from live_ids import DETECTORS, run_replay

CNC = "18.219.211.138"
BOTS = ("172.31.69.26", "172.31.69.29", "172.31.69.30")


def digest(path):
    with path.open("rb") as stream:
        return sha256(stream.read()).hexdigest()


def corpus(args):
    items = []
    if args.replay_inputs:
        for case in ("portscan", "dos", "ddos"):
            path = args.replay_inputs / f"{case}.pcap"
            if path.is_file():
                items.append({"name": f"cicids2017_{case}", "path": path, "kind": "real", "source": "offline_replay",
                              "scans": {("172.16.0.1", "192.168.10.50")} if case == "portscan" else set()})
    if args.scenario and args.scenario.is_file():
        items.append({"name": "agnobet_lab_scenarios", "path": args.scenario, "kind": "synthetic",
                      "source": "lab_simulation", "scans": {("10.30.0.66", "10.30.0.80"), ("10.30.0.66", None)},
                      "lab_positive": {"auth_abuse_rate": {"10.30.0.44"}, "dns_anomaly": {"10.30.0.77", "10.30.0.88"},
                                       "beacon_periodicity": {"10.30.0.55"}, "outbound_volume": {"10.30.0.99"}}})
    if args.cic2018:
        for path in sorted(args.cic2018.rglob("capEC2AMAZ-O4EL3NG-172.31.69.*.pcap")):
            items.append({"name": "cic2018_" + path.stem.split("-")[-1], "path": path, "kind": "real",
                          "source": "offline_replay", "scans": set()})
    return items


def evaluate(item):
    started = time.perf_counter()
    with item["path"].open("rb") as stream:
        pipe = run_replay(stream, mask=str, evidence={"input": item["name"]}, source=item["source"], keep_raw=True)
    status = pipe.status()
    hours = 0.0
    if pipe.first_stamp is not None:
        hours = max(0.0, (pipe.last_stamp - pipe.first_stamp) / 3600)
    per = defaultdict(lambda: {"signals": 0, "tp": 0, "fp": 0, "degraded": 0, "rules": Counter()})
    found_scans = set()
    bots_with_cnc_beacon = set()
    for s in pipe.signals:
        row = per[s["detector"]]
        row["signals"] += 1
        row["rules"][s["rule"]] += 1
        if s["dataQuality"]["status"] != "ok":
            row["degraded"] += 1
        raw = s["_raw"]
        if s["detector"] == "portscan_behavior":
            key = (raw["src"], raw["dst"])
            if key in item["scans"]:
                row["tp"] += 1
                found_scans.add(key)
            else:
                row["fp"] += 1
        elif s["detector"] == "beacon_periodicity" and item["name"].startswith("cic2018"):
            if raw["dst"] == CNC and raw["src"] in BOTS:
                row["tp"] += 1
                bots_with_cnc_beacon.add(raw["src"])
            else:
                row["fp"] += 1
        elif "lab_positive" in item:
            if raw["src"] in item["lab_positive"].get(s["detector"], set()):
                row["tp"] += 1
            else:
                row["fp"] += 1
    return {
        "name": item["name"], "kind": item["kind"], "source": item["source"], "sha256": digest(item["path"]),
        "bytes": item["path"].stat().st_size, "packets": status["packets"], "hours": round(hours, 4),
        "capacityEvents": status["capacityEvents"], "timestampRegressions": status["timestampRegressions"],
        "incompleteTransportHeaders": status["incompleteTransportHeaders"],
        "elapsedSeconds": round(time.perf_counter() - started, 2),
        "packetsPerSecond": round(status["packets"] / max(time.perf_counter() - started, 1e-9)),
        "portscanEpisodes": len(item["scans"]), "portscanEpisodesFound": len(found_scans),
        "botsWithCncBeacon": sorted(bots_with_cnc_beacon),
        "detectors": {k: {**v, "rules": dict(v["rules"])} for k, v in per.items()},
    }


def summarise(results):
    scan = {"episodes": 0, "found": 0, "tp": 0, "fp": 0, "negativeCaptures": 0, "negativeHours": 0.0}
    for r in results:
        d = r["detectors"].get("portscan_behavior", {"tp": 0, "fp": 0})
        scan["episodes"] += r["portscanEpisodes"]
        scan["found"] += r["portscanEpisodesFound"]
        scan["tp"] += d["tp"]
        scan["fp"] += d["fp"]
        if not r["portscanEpisodes"]:
            scan["negativeCaptures"] += 1
            scan["negativeHours"] += r["hours"]
    real_negative_hours = sum(r["hours"] for r in results if r["kind"] == "real" and not r["portscanEpisodes"])
    real_fp = sum(r["detectors"].get("portscan_behavior", {}).get("fp", 0) for r in results if r["kind"] == "real")
    scan.update(
        recall=round(scan["found"] / scan["episodes"], 4) if scan["episodes"] else None,
        precision=round(scan["tp"] / (scan["tp"] + scan["fp"]), 4) if scan["tp"] + scan["fp"] else None,
        negativeCapturesWithFalseAlarm=sum(
            1 for r in results if not r["portscanEpisodes"] and r["detectors"].get("portscan_behavior", {}).get("fp")),
        realNegativeHours=round(real_negative_hours, 3),
        realFalseAlarmsPerHour=round(real_fp / real_negative_hours, 4) if real_negative_hours else None,
    )
    scan["fpr"] = round(scan["negativeCapturesWithFalseAlarm"] / scan["negativeCaptures"], 4) if scan["negativeCaptures"] else None
    cic = [r for r in results if r["name"].startswith("cic2018")]
    bots = sorted({b for r in cic for b in r["botsWithCncBeacon"]})
    beacon = {
        "hostHours": round(sum(r["hours"] for r in cic), 3),
        "signals": sum(r["detectors"].get("beacon_periodicity", {}).get("signals", 0) for r in cic),
        "cncSignals": sum(r["detectors"].get("beacon_periodicity", {}).get("tp", 0) for r in cic),
        "otherPeriodicSignals": sum(r["detectors"].get("beacon_periodicity", {}).get("fp", 0) for r in cic),
        "botsWithCncBeacon": bots, "botRecall": round(len(bots) / len(BOTS), 4) if cic else None,
    }
    if beacon["hostHours"]:
        beacon["otherPeriodicSignalsPerHostHour"] = round(beacon["otherPeriodicSignals"] / beacon["hostHours"], 4)
    shadow_rates = {}
    for name in DETECTORS:
        sig = sum(r["detectors"].get(name, {}).get("signals", 0) for r in results if r["kind"] == "real")
        hours = sum(r["hours"] for r in results if r["kind"] == "real")
        if sig or name in ("auth_abuse_rate", "dns_anomaly", "outbound_volume", "single_source_flood", "udp_icmp_flood", "distributed_flood", "beacon_periodicity"):
            shadow_rates[name] = {"realSignals": sig, "realHours": round(hours, 3),
                                  "signalsPerHour": round(sig / hours, 4) if hours else None}
    return {"portscan_behavior": scan, "beacon_periodicity": beacon, "signalRatesOnRealCaptures": shadow_rates}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scenario", type=Path)
    parser.add_argument("--replay-inputs", type=Path)
    parser.add_argument("--cic2018", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists")
    results = []
    for item in corpus(args):
        results.append(evaluate(item))
        print(json.dumps({k: results[-1][k] for k in ("name", "packets", "hours", "elapsedSeconds")}), flush=True)
    report = {"schema": "agnobet-live-ids-offline-evaluation-v1", "snaplenBytes": 128,
              "note": "offline_replay and lab_simulation evidence; not live acceptance",
              "captures": results, "summary": summarise(results)}
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
