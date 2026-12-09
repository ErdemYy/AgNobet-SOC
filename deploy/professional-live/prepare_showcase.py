"""Create header-only, bounded replay excerpts from the verified CICIDS2017 captures."""

import argparse
from hashlib import file_digest
from ipaddress import ip_address
import json
from pathlib import Path
import struct
import subprocess

from capture import SNAPLEN, WIRESHARK, endpoints, packet_records
from cicids2017 import CAPTURES, label_time, order_capture_records, verified
from collections import Counter

CASES = {"portscan": (7, "3:22", 5), "dos": (5, "9:53", 15), "ddos": (7, "3:57", 15)}
TARGET = ip_address("192.168.10.50")


def header_only(frame, wire):
    if frame[12:14] != b"\x08\x00":
        return None
    decoded = endpoints(frame, wire)
    if not decoded or TARGET not in (decoded.src, decoded.dst) or not decoded.transport_complete:
        return None
    transport = 14 + (frame[14] & 15) * 4
    size = (frame[transport + 12] >> 4) * 4 if decoded.protocol == "TCP" else 8
    clipped = frame[:transport + size]
    if len(clipped) > SNAPLEN or endpoints(clipped, wire) != decoded:
        raise ValueError("Header-only excerpt changes the feature contract")
    return clipped


def prepare(dataset, output):
    captures = {day: verified(dataset, *CAPTURES[day]) for day in (5, 7)}
    output.mkdir()
    index = {}
    for case, (day, clock, seconds) in CASES.items():
        start = label_time(f"{day}/7/2017 {clock}", day)[0] // 1_000_000
        args = [WIRESHARK / "editcap.exe", "-F", "pcap", "-s", str(SNAPLEN),
                "-A", str(start), "-B", str(start + seconds), captures[day], "-"]
        destination = output / f"{case}.pcap"
        count = 0
        with subprocess.Popen(args, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as child:
            try:
                with destination.open("xb") as stream:
                    stream.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, SNAPLEN, 1))
                    records = packet_records(child.stdout, snaplen_limit=262_144)
                    for record in order_capture_records(records, Counter()):
                        if record is None:
                            continue
                        stamp, wire, frame = record
                        clipped = header_only(frame, wire)
                        if clipped is None:
                            continue
                        sec, usec = divmod(round(stamp * 1_000_000), 1_000_000)
                        stream.write(struct.pack("<IIII", sec, usec, len(clipped), wire))
                        stream.write(clipped)
                        count += 1
                        if count > 30_000:
                            raise ValueError("Excerpt packet budget exceeded")
            except BaseException:
                child.kill()
                raise
            if child.wait() or not count:
                raise ValueError("Excerpt conversion failed")
        with destination.open("rb") as stream:
            sha = file_digest(stream, "sha256").hexdigest()
        index[case] = {"sha256": sha, "captureMd5": CAPTURES[day][1], "packets": count,
                       "startUtc": start, "seconds": seconds}
    with (output / "index.json").open("x", encoding="utf-8") as stream:
        json.dump(index, stream, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.dataset, args.output)
