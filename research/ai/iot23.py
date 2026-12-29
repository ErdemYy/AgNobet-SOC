"""AI-01B. Selected IoT-23 scenarios as an external, evaluation-only data set. Nothing is trained.

    python -m research.ai.iot23 fetch      (official HTTPS server, listed files only, byte cap)
    python -m research.ai.iot23 build      (labelled windows; needs the committed freeze record)

The labels are the publisher's: an analyst wrote rules on the Zeek flows of these same recordings.
They are flow labels, better than a schedule, but they are not an independent record of what the
attacker did. Every packet of the device is joined to one Zeek flow; a window takes its label from
its own packets, never from the fact that the device is infected.

This file holds no address and no publisher file name: those stay in the local manifest.
"""

import gzip
import hashlib
import html
import json
import lzma
import os
import re
import sys
import time
import urllib.request
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from importlib import import_module
from ipaddress import ip_address
from pathlib import Path
from typing import IO, Any

from research.ai import sensor
from research.ai.dataset2018 import exclusion
from research.ai.features import SCHEMA_SHA256, SNAPLEN, WINDOW_SECONDS, FeatureWindows, Record
from research.ai.resources import guarded, peak_rss, require

HOME = "https://www.stratosphereips.org/datasets-iot23"
SERVER = "https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset/"
LICENCE = "https://creativecommons.org/licenses/by/2.0/"
MAX_BYTES = 3_000_000_000
MIN_FREE_RAM, MIN_FREE_DISK = 2 << 30, 20 << 30
AGENT = {"User-Agent": "Mozilla/5.0"}


@dataclass(frozen=True)
class Scenario:
    key: str
    folder: str
    kind: str  # publisher's type: malicious | benign
    subject: str  # malware family or device, as published
    recording_bytes: int  # exact size on the server; picks the file without naming it here
    labels_bytes: int
    why: str
    has_capinfos: bool = False  # publisher's SHA-256 of the uncompressed recording


M, H = "CTU-IoT-Malware-Capture-", "CTU-Honeypot-Capture-"
SCENARIOS = (
    Scenario("hide_and_seek", M + "1-1", "malicious", "Hide and Seek", 145_928_231, 148_305_428,
             "longest recording (112 h); horizontal scanning, unlike anything in training"),
    Scenario("muhstik", M + "3-1", "malicious", "Muhstik", 57_919_772, 24_383_537,
             "other subnet; IRC-controlled botnet"),
    Scenario("hakai", M + "8-1", "malicious", "Hakai", 2_098_362, 1_431_000,
             "small; command traffic is dominant according to the published flow table"),
    Scenario("torii", M + "20-1", "malicious", "Torii", 4_057_401, 419_604,
             "small and quiet; tests the case with few malicious flows"),
    Scenario("mirai", M + "34-1", "malicious", "Mirai", 126_317_980, 2_926_718,
             "scan, command traffic and an outgoing flood in one recording", True),
    Scenario("hue_bridge", H + "4-1", "benign", "Philips Hue", 376_840, 61_653,
             "real, uninfected device; quiet", True),
    Scenario("echo_dot", H + "5-1", "benign", "Amazon Echo", 381_382_656, 182_147,
             "real, uninfected device; high volume, a hard negative for volume rules"),
)  # fmt: skip
RESERVED = {
    M + "21-1": "Torii; kept unopened for a later single test",
    M + "42-1": "Trojan; kept unopened for a later single test",
    H + "7-1": "Somfy door lock, benign; kept unopened for a later single test",
}
NOT_SELECTED = {
    "too_large_for_the_download_or_disk_limit": [
        M + n for n in ("7-1", "9-1", "17-1", "33-1", "35-1", "36-1", "39-1", "43-1", "44-1",
                        "48-1", "49-1", "52-1", "60-1")
    ],
}  # fmt: skip


def store() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", "")) / "AgNobet" / "ai-research" / "ai-01b"


# ---------------------------------------------------------------------------------------- download
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # a redirect would leave the verified server; it becomes an error


def _open(url: str, method: str = "GET") -> Any:
    if not url.startswith(SERVER):
        raise ValueError("not the official server")
    request = urllib.request.Request(url, headers=AGENT, method=method)  # noqa: S310 - https only
    return urllib.request.build_opener(_NoRedirect).open(request, timeout=60)


def allowed(name: str) -> bool:
    """The user's list of permitted file types."""
    return name in ("README.md", "conn.log.labeled") or name.endswith(
        (".pcap", ".pcap.xz", ".capinfos")
    )


def _plan(s: Scenario) -> list[tuple[str, str, int]]:
    """(role, url, exact size). The recording is recognised by its size alone."""
    base = SERVER + "IndividualScenarios/" + s.folder + "/"
    page = _open(base).read().decode("utf-8", "replace")
    names = [html.unescape(n) for n in re.findall(r'<a href="([^"?/]+)"', page)]
    size = {
        n: int(_open(base + n, "HEAD").headers["Content-Length"])
        for n in names
        if allowed(n) and not n.startswith("http")
    }
    match = [n for n, v in size.items() if ".pcap" in n and v == s.recording_bytes]
    if len(match) != 1:
        raise ValueError(f"recording not identified: {s.key}")
    out = [("recording", base + match[0], s.recording_bytes),
           ("labels", base + "bro/conn.log.labeled", s.labels_bytes),
           ("readme", base + "README.md", size["README.md"])]  # fmt: skip
    if s.has_capinfos:
        name = next(n for n in size if n.endswith(".capinfos"))
        out.append(("capinfos", base + name, size[name]))
    return out


def looks_right(role: str, head: bytes) -> bool:
    if role == "recording":
        return head[:4] in (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4") or head[:6] == b"\xfd7zXZ\0"
    return b"\0" not in head and (role != "labels" or head.startswith(b"#separator"))


def _download(folder: Path, role: str, url: str, size: int) -> dict[str, Any]:
    name = url.rsplit("/", 1)[1]
    if not allowed(name) or Path(name).name != name:
        raise ValueError("file type not permitted")
    target, partial = folder / name, folder / (name + ".part")
    row = {"role": role, "url": url, "name": name, "bytes": size}
    if not target.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with _open(url) as source, partial.open("wb") as out:
            if int(source.headers["Content-Length"]) != size:
                raise ValueError(f"size changed on the server: {name}")
            row["etag"] = source.headers.get("ETag")
            seen = 0
            while block := source.read(1 << 20):
                if seen == 0 and not looks_right(role, block[:4096]):
                    raise ValueError(f"unexpected content: {role}")
                seen += len(block)
                if seen > size:
                    raise ValueError("more bytes than announced")
                out.write(block)
        if seen != size:
            raise ValueError(f"incomplete download: {role}")
        partial.rename(target)
    return row | {"sha256": file_sha256(target)}


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def published_sha256(capinfos: str) -> str | None:
    found = re.search(r"^SHA256:\s+([0-9a-f]{64})\s*$", capinfos, re.M)
    return found[1] if found else None


def device(readme: str) -> str:
    """The recorded device's own address, as the publisher states it."""
    found = re.search(r"(?:Infected (?:device|host)|IP address):\s*([0-9.]+)", readme)
    if not found or not ip_address(found[1]).is_private:
        raise ValueError("device address not stated")
    return found[1]


def fetch() -> dict[str, Any]:
    with ThreadPoolExecutor(2) as pool:
        plans = dict(zip([s.key for s in SCENARIOS], pool.map(_plan, SCENARIOS), strict=True))
    total = sum(size for plan in plans.values() for _, _, size in plan)
    if total > MAX_BYTES:
        raise ValueError("download limit")
    before = require(store(), MIN_FREE_RAM, MIN_FREE_DISK + total)
    print("total bytes", total, before, flush=True)
    jobs = [(store() / "raw" / key, *item) for key, plan in plans.items() for item in plan]
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(lambda j: (j[0].name, _download(*j)), jobs))
    manifest: dict[str, Any] = {"totalBytes": total, "before": before, "scenarios": {}}
    for s in SCENARIOS:
        files = {row["role"]: row for key, row in rows if key == s.key}
        folder = store() / "raw" / s.key
        entry: dict[str, Any] = {"files": files, "publishedRecordingSha256": None}
        entry["device"] = device((folder / files["readme"]["name"]).read_text("utf-8", "replace"))
        if s.has_capinfos:
            told = published_sha256((folder / files["capinfos"]["name"]).read_text("utf-8"))
            with recording(folder / files["recording"]["name"]) as stream:
                mine = hashlib.file_digest(stream, "sha256").hexdigest()
            entry |= {"publishedRecordingSha256": told, "matchesPublished": told == mine}
        manifest["scenarios"][s.key] = entry
    manifest["after"] = require(store(), MIN_FREE_RAM, MIN_FREE_DISK)
    (store() / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest


def recording(path: Path) -> Any:
    sensor.refuse_evaluation_data(path)
    return lzma.open(path, "rb") if path.suffix == ".xz" else path.open("rb")


def load_manifest() -> dict[str, Any]:
    out: dict[str, Any] = json.loads((store() / "manifest.json").read_text(encoding="utf-8"))
    return out


# ------------------------------------------------------------------------------------------ labels
# LABEL RULES (fixed before any model output was seen)
FLOW_SLACK = 1.0  # seconds a packet may lie after the last packet Zeek counted in the flow
START_SLACK = 0.001  # rounding of the log's timestamps
MALICIOUS_SHARE = 0.5  # of the device's packets in the window
UNMATCHED_SHARE = 0.1  # more unmatched packets than this leave the window undecided
type Key = tuple[str, tuple[int, int], tuple[int, int]]
type Flow = tuple[float, float, int]  # start, end, index into the label names


def flow_key(proto: str, a: Any, a_port: int | None, b: Any, b_port: int | None) -> Key:
    ports = proto in ("tcp", "udp")
    one = (int(a), a_port or 0 if ports else 0)
    two = (int(b), b_port or 0 if ports else 0)
    return (proto, *sorted((one, two)))  # type: ignore[return-value]


class FlowLabels:
    """The publisher's labelled Zeek log, joined to packets by endpoints and time."""

    def __init__(self, lines: Iterable[str]) -> None:
        self.names: list[str] = []
        self.flows: dict[Key, list[Flow]] = {}
        self.census: Counter[str] = Counter()
        self.problems: Counter[str] = Counter()
        index: dict[str, int] = {}
        for line in lines:
            if line.startswith("#"):
                continue
            # Some logs put the two label columns into the last one, separated by three spaces.
            cells = re.split(r"\t| {3}", line.rstrip("\n"))
            if len(cells) != 23:
                self.problems["unreadable_row"] += 1
                continue
            verdict, detail = cells[-2].strip().lower(), cells[-1].strip()
            if verdict not in ("benign", "malicious"):
                self.problems["unknown_label"] += 1
                verdict = "unknown"
            name = verdict if detail in ("-", "") else f"{verdict}:{detail}"
            if name not in index:
                index[name] = len(self.names)
                self.names.append(name)
            start = float(cells[0])
            end = start + (0.0 if cells[8] == "-" else float(cells[8]))
            a, b = ip_address(cells[2]), ip_address(cells[4])
            key = flow_key(cells[6], a, int(cells[3]), b, int(cells[5]))
            self.flows.setdefault(key, []).append((start, end, index[name]))
            self.census[name] += 1
        for rows in self.flows.values():
            rows.sort()

    def find(self, key: Key, stamp: float) -> str | None:
        rows = self.flows.get(key)
        if rows is None:
            return None
        at = bisect_right(rows, (stamp + START_SLACK, float("inf"), 0))
        for start, end, name in reversed(rows[max(0, at - 4) : at]):  # latest flow that covers it
            if start - START_SLACK <= stamp <= end + FLOW_SLACK:
                return self.names[name]
        return None


def window_label(kind: str, seen: Counter[str]) -> str:
    """``seen`` counts the device's packets by verdict: malicious, benign, unknown, unmatched."""
    total = sum(seen.values())
    bad, undecided = seen["malicious"], seen["unmatched"] + seen["unknown"]
    if kind == "benign":
        return "benign" if not bad else "conflict_malicious_in_benign_capture"
    if bad:
        return "malicious" if bad / total >= MALICIOUS_SHARE else "mixed"
    if undecided / total > UNMATCHED_SHARE:
        return "unmatched"
    # Not a trustworthy negative: the device is infected and the analyst may have missed traffic.
    return "unflagged_on_infected_device"


# ----------------------------------------------------------------------------------------- windows
def _overlapped(begin: str, end: str) -> range:
    lo, hi = (datetime.fromisoformat(t).timestamp() for t in (begin, end))
    first = int(lo) // WINDOW_SECONDS * WINDOW_SECONDS
    return range(first, max(first + 1, int(-(-hi // 1))), WINDOW_SECONDS)


def extract(
    kind: str, address: str, rows: Iterator[Record], labels: FlowLabels
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Vectors, label facts and V1 signals from one pass. Labels never reach the extractor or V1."""
    host = ip_address(address)
    decode = sensor.capture_module().endpoints  # also makes the sensor folder importable
    live_ids: Any = import_module("live_ids")
    pipe = live_ids.LiveIdsPipeline(
        source="offline_replay", mask=live_ids.hmac_mask(b"ai-01b-offline-research-only-key"),
        evidence={}, local=[address],
    )  # fmt: skip
    live, full = FeatureWindows([host], decode), FeatureWindows([host], decode)
    facts: dict[int, Counter[str]] = {}
    details: dict[int, Counter[str]] = {}
    totals: Counter[str] = Counter()
    sources: set[Any] = set()
    vectors, same, longest, newest = [], 0, 0, 0.0
    stopped = None

    def join(whole: list[Any], cut: list[Any]) -> int:
        vectors.extend(cut)
        return sum(x == y for x, y in zip(whole, cut, strict=True))

    try:
        for stamp, wire, frame in rows:
            totals["packets"] += 1
            longest, newest = max(longest, len(frame)), max(newest, stamp)
            header = decode(frame, wire)
            ip = len(frame) >= 14 and frame[12:14] in (b"\x08\x00", b"\x86\xdd")
            whole = full.feed_header(stamp, header, undecodable=header is None and ip)
            cut = frame[:SNAPLEN]
            same += join(whole, live.feed((stamp, wire, cut)))
            pipe.observe((stamp, wire, cut))
            if header is None or host not in (header.src, header.dst):
                totals["not_ip" if header is None else "other_hosts"] += 1
                continue
            if header.dst == host:
                sources.add(header.src)
            proto = "icmp" if header.protocol.startswith("ICMP") else header.protocol.lower()
            name = labels.find(
                flow_key(proto, header.src, header.sport, header.dst, header.dport), stamp
            )
            verdict = "unmatched" if name is None else name.split(":")[0]
            at = int(newest) // WINDOW_SECONDS * WINDOW_SECONDS
            facts.setdefault(at, Counter())[verdict] += 1
            details.setdefault(at, Counter())[name or f"unmatched:{proto}"] += 1
            totals[verdict] += 1
    except (EOFError, ValueError, RuntimeError) as exc:  # a cut-off last record, reported
        stopped = f"{type(exc).__name__}:{exc}"
    same += join(full.finish(), live.finish())
    v1: dict[int, set[str]] = {}
    for signal in pipe.finish():
        for at in _overlapped(signal["window"]["start"], signal["window"]["end"]):
            v1.setdefault(at, set()).add(signal["detector"])
    out = []
    for v in vectors:
        seen = facts.get(v.start, Counter())
        out.append({
            "start": v.start, "values": v.values, "missing": v.missing, "quality": v.quality,
            "label": window_label(kind, seen) if seen else "unmatched", "excluded": exclusion(v),
            "packetsBy": dict(seen), "details": dict(details.get(v.start, Counter())),
            "v1": sorted(v1.get(v.start, ())),
        })  # fmt: skip
    return out, {
        "packetsBy": dict(totals), "longestFrame": longest, "readStopped": stopped,
        "windows": len(out), "identicalAtLiveSnaplen": same,
        "v1Signals": dict(Counter(s["detector"] for s in pipe.signals)),
        "v1Status": {k: v for k, v in pipe.status().items() if isinstance(v, int)},
        "remoteSourcesSeen": len(sources),
    }  # fmt: skip


def _build(key: str) -> dict[str, Any]:
    s = next(x for x in SCENARIOS if x.key == key)
    entry, folder = load_manifest()["scenarios"][key], store() / "raw" / key
    begun = time.perf_counter()
    with (folder / entry["files"]["labels"]["name"]).open(encoding="utf-8") as lines:
        labels = FlowLabels(lines)
    joined = time.perf_counter()
    with recording(folder / entry["files"]["recording"]["name"]) as stream:
        rows, facts = extract(s.kind, entry["device"], _records(stream), labels)
    path = store() / "windows" / f"{key}.jsonl.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as out:
        out.writelines(json.dumps(row, allow_nan=False) + "\n" for row in rows)
    return facts | {
        "scenario": key, "schema": SCHEMA_SHA256, "flows": dict(labels.census),
        "flowProblems": dict(labels.problems), "labelSeconds": round(joined - begun, 1),
        "packetSeconds": round(time.perf_counter() - joined, 1),
        "peakRssMiB": round(peak_rss() / 2**20),
    }  # fmt: skip


def _records(stream: IO[bytes]) -> Iterator[Record]:
    return sensor.records(stream, snaplen=None)


def build(workers: int = 3) -> list[dict[str, Any]]:
    from research.ai.external import verify_freeze

    verify_freeze()
    require(store(), MIN_FREE_RAM, MIN_FREE_DISK)

    def one(s: Scenario) -> dict[str, Any]:
        row, cost = guarded(_build, s.key, ram=MIN_FREE_RAM, max_seconds=1500)
        print(s.key, {k: row[k] for k in ("windows", "packetSeconds", "readStopped")}, flush=True)
        return dict(row) | {"process": cost}

    # Largest first, so one long recording does not run alone at the end.
    order = sorted(SCENARIOS, key=lambda s: -s.labels_bytes - s.recording_bytes)
    with ThreadPoolExecutor(workers) as pool:
        done = sorted(pool.map(one, order), key=lambda r: str(r["scenario"]))
    text = json.dumps(done, indent=1) + "\n"
    (store() / "build.json").write_text(text, encoding="utf-8")
    return done


def load(key: str) -> list[dict[str, Any]]:
    with gzip.open(store() / "windows" / f"{key}.jsonl.gz", "rt", encoding="utf-8") as rows:
        return [json.loads(line) for line in rows]


if __name__ == "__main__":
    step: Any = {"fetch": fetch, "build": build}.get(" ".join(sys.argv[1:]))
    if step is None:
        raise SystemExit(__doc__)
    step()
