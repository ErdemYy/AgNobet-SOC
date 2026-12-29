"""AI-01. Which features can each local recording really support? Counts only; no label is read.

    python -m research.ai.compatibility <out.json> [packet limit per recording]

Every recording was already used for development in earlier phases. Each packet goes through the
extractor twice, once as recorded and once cut to the live snaplen, and the vectors must be equal.
Addresses stay out of the output.
"""

import json
import sys
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from itertools import islice
from pathlib import Path
from typing import Any

from research.ai import sensor
from research.ai.features import FEATURES, SCHEMA, SCHEMA_SHA256, SNAPLEN, Record, WindowVector
from research.ai.leakage import separability, vector_problems
from research.detection.cic2018_eval import base

FOLDERS = {
    "b": "paket_b_2018_botnet/capEC2AMAZ-O4EL3NG-172.31.69.",
    "c": "paket_c_2018_ddos/",
    "a": "paket_a/",
    "x": "../windows-full-soc-20261207/replay-inputs/",
}
AWS, CTU, CIC = "172.31.69.", "147.32.84.165", "192.168.10.50"
# name: (folder, file, monitored host, day). Hosts come from DATASET_PROVENANCE_REPORT.md.
RECORDINGS = {
    "cic2018_benign_host": ("c", "capEC2AMAZ-O4EL3NG-172.31.69.10.pcap", AWS + "10", "2018-02-21"),
    "cic2018_ddos_victim_1": ("c", "UCAP172.31.69.28_part_1.deflate", AWS + "28", "2018-02-21"),
    "cic2018_ddos_victim_2": ("c", "UCAP172.31.69.28_part_2.deflate", AWS + "28", "2018-02-21"),
    "cic2018_botnet_host_26": ("b", "26.pcap", AWS + "26", "2018-03-02"),
    "cic2018_botnet_host_29": ("b", "29.pcap", AWS + "29", "2018-03-02"),
    "cic2018_botnet_host_30": ("b", "30.pcap", AWS + "30", "2018-03-02"),
    "ctu13_sc12_host": ("a", "sc12-nsis/capture20110819.truncated.pcap.bz2", CTU, "2011-08-19"),
    "ctu13_sc06_host": ("a", "sc06-menti/capture20110816.truncated.pcap.bz2", CTU, "2011-08-16"),
    "cicids2017_ddos_excerpt": ("x", "ddos.pcap", CIC, "2017-07-07"),
    "cicids2017_dos_excerpt": ("x", "dos.pcap", CIC, "2017-07-05"),
    "cicids2017_portscan_excerpt": ("x", "portscan.pcap", CIC, "2017-07-07"),
}


def measure(path: Path, host: str, limit: int) -> tuple[dict[str, Any], list[WindowVector]]:
    begun = time.perf_counter()
    full, live = sensor.extractor([host]), sensor.extractor([host])
    vectors: list[WindowVector] = []
    count = longest = same = 0

    def rows(stream: Any) -> Iterator[Record]:
        yield from islice(sensor.records(stream, snaplen=None), limit)

    def both(a: list[WindowVector], b: list[WindowVector]) -> int:
        vectors.extend(b)
        return sum(x == y for x, y in zip(a, b, strict=True))

    with sensor.open_recording(path) as stream:
        for stamp, wire, frame in rows(stream):
            count, longest = count + 1, max(longest, len(frame))
            # feed() cuts to the live snaplen itself; the uncut frame is decoded here instead.
            header = full.decode(frame, wire)
            ip = len(frame) >= 14 and frame[12:14] in (b"\x08\x00", b"\x86\xdd")
            whole = full.feed_header(stamp, header, undecodable=header is None and ip)
            same += both(whole, live.feed((stamp, wire, frame[:SNAPLEN])))
    same += both(full.finish(), live.finish())
    complete = [v for v in vectors if "partial_window" not in v.quality["flags"]]
    settled = [v for v in complete if v.quality["baselineWindows"] >= 12]
    reasons: Counter[str] = Counter(w for v in settled for w in v.missing.values())
    return {
        "packetsRead": count,
        "reachedLimit": count == limit,
        "longestStoredFrame": longest,
        "windows": len(vectors),
        "identicalAtLiveSnaplen": same,
        "contractProblems": sum(bool(vector_problems(v)) for v in vectors),
        "completeWindows": len(complete),
        "windowsAfterWarmup": len(settled),
        "okWindows": sum(v.quality["status"] == "ok" for v in complete),
        "flags": dict(Counter(f for v in vectors for f in v.quality["flags"])),
        "missingReasonsAfterWarmup": dict(reasons),
        "availableShareAfterWarmup": {
            n: round(sum(v.named()[n] is not None for v in settled) / len(settled), 4)
            for n in FEATURES
        }
        if settled
        else None,
        "seconds": round(time.perf_counter() - begun, 1),
    }, settled


def main(out: str, limit: str = "400000") -> int:
    result: dict[str, Any] = {
        "schema": SCHEMA, "schemaSha256": SCHEMA_SHA256, "snaplen": SNAPLEN,
        "packetLimit": int(limit), "labelsRead": False, "recordings": {},
    }  # fmt: skip
    settled: dict[str, list[WindowVector]] = {}
    with ProcessPoolExecutor(4) as pool:
        jobs = {}
        for name, (folder, file, host, _) in RECORDINGS.items():
            path = base() / (FOLDERS[folder] + file)
            if path.is_file():
                share = 4 if folder == "a" else 1  # busy network, few packets of the host
                jobs[name] = pool.submit(measure, path, host, share * int(limit))
            else:
                result["recordings"][name] = {"status": "not_available"}
        for name, job in jobs.items():
            row, settled[name] = job.result()
            result["recordings"][name] = {"day": RECORDINGS[name][3], **row}
            print(name, row["windows"], row["identicalAtLiveSnaplen"], row["seconds"], flush=True)
    # Same publisher, two days and hosts: what tells the recordings apart without any label?
    a, b = settled.get("cic2018_benign_host"), settled.get("cic2018_botnet_host_29")
    if a and b:
        result["separabilityBetweenRecordings"] = {
            "pair": ["cic2018_benign_host", "cic2018_botnet_host_29"],
            "note": "One set holds botnet traffic, so this mixes network and behaviour.",
            "features": separability(a, b),
        }
    text = json.dumps(result, indent=1, allow_nan=False) + "\n"
    Path(out).write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
