"""MASTER-13. Bağımsız etiketli bir kaynağın beklenen biçimi ve salt okunur bağdaştırıcısı.

    python -m research.ai.independent layout          beklenen klasör yapısını ve örnek beyanı yazar
    python -m research.ai.independent pins <id>       dosyaların boyutunu ve özetlerini yazar
    python -m research.ai.independent check <id>      dosyaları denetler, yalnız sayıları yazar

A source lies in ``%LOCALAPPDATA%\\AgNobet\\independent\\<id>``. It is read, never changed, moved
or sent. This file downloads nothing and accepts no licence: a person does both and says so in
``source.json``. ``check`` only answers whether the recording and its labels fit the 22 inputs of
the models. It gives no score: a model may look at a new source once, after a plan has been
committed, and that plan is not written here.
"""

import json
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from hashlib import file_digest
from importlib import import_module
from ipaddress import ip_address
from itertools import chain
from pathlib import Path
from statistics import median
from typing import Any, NamedTuple

from research.ai import blind_eval, iot23, sensor
from research.ai import deviation2 as method
from research.ai import deviation_data as data
from research.ai.fast import FastWindows
from research.ai.features import SNAPLEN, Record

SCHEMA, WINDOW = "agnobet-independent-source-v1", 10
MAX_FILE, MAX_LABELS = 32 * 2**30, 4 * 2**30
ID = re.compile(r"[a-z0-9][a-z0-9-]{2,40}")
# Publisher families every model or threshold here has already met, or that must stay closed.
USED = ("cicids2017", "cicids2018", "ctu-13", "iot-23", "ait-lds-v2", "final-2", "own-recording")
FIELDS = {
    "schema": str, "id": str, "title": str, "publisher": str, "url": str, "accessed": str,
    "licence": str, "licenceReadBy": str, "publisherFamilies": list, "seenInDevelopment": bool,
    "vantage": str, "host": str, "files": list, "labels": dict,
}  # fmt: skip
ZEEK = ("ts", "id.orig_h", "id.orig_p", "id.resp_h", "id.resp_p", "proto", "duration", "label")
VERDICTS = ("benign", "malicious", "unknown")
EXAMPLE = {
    "schema": SCHEMA, "id": "ctu-sme-11-win7ad-1", "title": "CTU-SME-11, Windows7AD-1",
    "publisher": "Stratosphere Laboratory, CTU Prague",
    "url": "https://zenodo.org/records/7958259", "accessed": "YYYY-MM-DD",
    "licence": "CC BY 4.0", "licenceReadBy": "<lisansı okuyup kabul eden kişi>",
    "publisherFamilies": ["ctu-sme-11"], "seenInDevelopment": False,
    "vantage": "endpoint | gateway | unknown", "host": "192.168.1.108",
    "files": [{"name": "packets/day-1.pcap", "bytes": 0, "sha256": "<64 hex>"}],
    "labels": {"kind": "zeek", "file": "labels/conn.log.labeled", "bytes": 0,
               "sha256": "<64 hex>", "offsetSeconds": 0},
}  # fmt: skip
SPANS = {"kind": "spans", "source": "publisher's written timeline", "offsetSeconds": 0,
         "spans": [{"from": 0, "to": 3600, "label": "benign"}]}  # fmt: skip


# What the publisher offers for download, when its own (often MD5) digest is to be checked too.
ARCHIVE = {"name": str, "bytes": int, "md5": str}
CLOCK_FLOWS, CLOCK_AGREE = 20, 0.5  # flows, and their share, that must tell the same shift


class Unfit(ValueError):
    """One code: why the source cannot be used."""


class Row(NamedTuple):
    """One ten-second window as the models meet it, and beside it what the publisher says."""

    start: int
    label: str
    kind: str | None  # the publisher's own word for a malicious window
    values: list[float] | None  # None: no model may judge this window
    why: str | None


def need(ok: bool, code: str) -> None:
    if not ok:
        raise Unfit(code)


def store() -> Path:
    root: Path = data.store().parent.parent
    return root / "independent"


def inside(folder: Path, name: Any) -> Path:
    need(type(name) is str and not Path(name).is_absolute(), "file_name_invalid")
    path: Path = folder / name
    need(path.resolve().is_relative_to(folder.resolve()), "file_outside_the_source")
    need(path.is_file(), "file_missing")
    return path


def about(folder: Path) -> dict[str, Any]:
    """The declaration of a person about the source, checked for form and for what it admits."""
    try:
        told: dict[str, Any] = json.loads((folder / "source.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Unfit("source_json_missing_or_invalid") from exc
    need(type(told) is dict and set(told) - {"archive"} == set(FIELDS), "source_json_fields")
    need(all(type(told[k]) is kind for k, kind in FIELDS.items()), "source_json_types")
    need(told["schema"] == SCHEMA and told["id"] == folder.name, "source_json_identity")
    need(bool(ID.fullmatch(told["id"])), "source_json_identity")
    need(re.fullmatch(r"\d{4}-\d\d-\d\d", told["accessed"]) is not None, "access_date_missing")
    need(told["url"].startswith("https://"), "official_url_missing")
    need(bool(told["licence"]) and "<" not in told["licenceReadBy"] + told["licence"]
         and bool(told["licenceReadBy"]), "licence_not_read")  # fmt: skip
    families = told["publisherFamilies"]
    need(bool(families) and all(type(f) is str for f in families), "source_json_types")
    said = " ".join((told["id"], told["title"], *families)).lower()
    need(not told["seenInDevelopment"] and not any(u in said for u in USED), "already_used")
    need(not any(r.lower() in said for r in blind_eval.RESERVED), "reserved")
    try:
        ip_address(told["host"])
    except ValueError as exc:
        raise Unfit("host_invalid") from exc
    need(told["labels"].get("kind") in ("zeek", "spans"), "labels_kind")
    archive = told.get("archive")
    if archive is not None:
        need(type(archive) is dict and set(archive) == set(ARCHIVE), "source_json_types")
        need(all(type(archive[k]) is kind for k, kind in ARCHIVE.items()), "source_json_types")
    return told


def digest(path: Path, how: str = "sha256") -> str:
    with path.open("rb") as stream:
        return file_digest(stream, how).hexdigest()


def digests(folder: Path, told: dict[str, Any]) -> list[Path]:
    """Every named file is the declared one, and the download is the publisher's."""
    paths = []
    archive = told.get("archive")
    if archive is not None:
        path = inside(folder, archive["name"])
        need(path.stat().st_size == archive["bytes"], "archive_size_differs")
        need(digest(path, "md5") == archive["md5"].lower(), "archive_digest_differs")
    listed = [*told["files"], *([told["labels"]] if told["labels"]["kind"] == "zeek" else [])]
    need(bool(told["files"]), "file_missing")
    for item in listed:
        need(type(item) is dict, "source_json_types")
        path = inside(folder, item.get("name", item.get("file")))
        size = path.stat().st_size
        need(size == item.get("bytes") and size <= MAX_FILE, "file_size_differs")
        need(digest(path) == item.get("sha256"), "file_digest_differs")
        need(path not in paths, "file_listed_twice")
        paths.append(path)
    return paths[: len(told["files"])]


# ----------------------------------------------------------------------------------------- labels
def zeek(lines: Iterable[str]) -> Iterator[str]:
    """Any labelled Zeek ``conn.log`` in the column order that ``iot23.FlowLabels`` reads. Columns
    are found by the names in the ``#fields`` line, never by their place."""
    place: dict[str, int] = {}
    for line in lines:
        if line.startswith("#fields"):
            names = re.split(r"\t| +", line.rstrip("\n"))[1:]
            place = {n: i for i, n in enumerate(names)}
            need(all(n in place for n in ZEEK), "labels_columns_missing")
        if line.startswith("#") or not line.strip():
            continue
        need(bool(place), "labels_header_missing")
        cells = re.split(r"\t| {3}", line.rstrip("\n"))
        need(len(cells) == len(place), "labels_row_unreadable")
        row = ["-"] * 23
        for at, name in zip((0, 2, 3, 4, 5, 6, 8, 21), ZEEK, strict=True):
            row[at] = cells[place[name]].strip()
        row[21] = row[21].lower() if row[21].lower() in VERDICTS else "unknown"
        if "detailedlabel" in place:
            row[22] = cells[place["detailedlabel"]].strip()
        yield "\t".join(row)


class Spans:
    """A written timeline: the whole computer is benign or malicious between two times."""

    def __init__(self, spans: Any) -> None:
        need(type(spans) is list and bool(spans), "labels_spans")
        self.spans: list[tuple[float, float, str]] = []
        for s in spans:
            need(type(s) is dict and set(s) == {"from", "to", "label"}, "labels_spans")
            need(s["label"] in VERDICTS and s["from"] < s["to"], "labels_spans")
            need(not self.spans or s["from"] >= self.spans[-1][1], "labels_spans_overlap")
            self.spans.append((s["from"], s["to"], s["label"]))
        self.census = Counter(label for _, _, label in self.spans)

    def find(self, _: Any, stamp: float) -> str | None:
        return next((label for low, high, label in self.spans if low <= stamp < high), None)


def labels(folder: Path, told: dict[str, Any]) -> Any:
    how = told["labels"]
    need(type(how.get("offsetSeconds")) in (int, float), "labels_offset_missing")
    if how["kind"] == "spans":
        return Spans(how.get("spans"))
    path = inside(folder, how["file"])
    need(path.stat().st_size <= MAX_LABELS, "file_size_differs")
    with path.open(encoding="utf-8", errors="replace") as stream:
        return iot23.FlowLabels(zeek(stream))


class Clock:
    """Do labels and packets tell the same time? A flow whose ends occur once in the label file
    begins with its first packet, so the difference of the two moments is the shift of the clocks.
    The shift is told; nobody applies it. Only a person may write it into ``offsetSeconds``."""

    def __init__(self, known: Any, host: Any, offset: float) -> None:
        mine = {k: v for k, v in getattr(known, "flows", {}).items()
                if k[0] in ("tcp", "udp") and int(host) in (k[1][0], k[2][0])}  # fmt: skip
        self.flows, self.offset, self.seen = mine, offset, set[Any]()
        self.gaps: list[float] = []
        self.first: float | None = None
        self.last = 0.0

    def see(self, key: Any, stamp: float) -> None:
        at = stamp + self.offset
        self.first = at if self.first is None else self.first
        self.last = max(self.last, at)
        if key in self.seen or key not in self.flows:
            return
        self.seen.add(key)
        if len(self.flows[key]) == 1:
            self.gaps.append(at - self.flows[key][0][0])

    def told(self) -> dict[str, Any]:
        begin = self.first or 0.0
        due = {k for k, rows in self.flows.items() if any(begin <= r[0] <= self.last for r in rows)}
        out: dict[str, Any] = {
            "flowsCompared": len(self.gaps), "shiftSeconds": None, "agree": None, "why": None,
            "labelledFlowsInTime": len(due), "ofThemWithPackets": len(due & self.seen),
        }  # fmt: skip
        if len(self.gaps) < CLOCK_FLOWS:
            return out | {"why": "too_few_flows_to_compare_the_clocks"}
        middle = median(self.gaps)
        agree = sum(abs(g - middle) <= iot23.FLOW_SLACK for g in self.gaps) / len(self.gaps)
        out["agree"] = round(agree, 4)
        if agree < CLOCK_AGREE:
            return out | {"why": "no_constant_shift"}
        return out | {"shiftSeconds": round(middle, 3)}

    def problems(self) -> list[str]:
        told = self.told()
        shift, due = told["shiftSeconds"], told["labelledFlowsInTime"]
        return [code for bad, code in (
            (shift is not None and abs(shift) > iot23.FLOW_SLACK,
             "labels_and_packets_on_different_clocks"),
            (due >= CLOCK_FLOWS and told["ofThemWithPackets"] < 0.9 * due,
             "labelled_flows_without_packets"),
        ) if bad]  # fmt: skip


# ---------------------------------------------------------------------------------------- windows
def verdict(seen: Counter[str]) -> str:
    """The label of one window. One malicious packet makes it malicious; a window with packets
    that no label explains is unknown, and unknown is never counted as benign."""
    if seen["malicious"]:
        return "malicious"
    if not seen["benign"] or seen["unknown"] or seen["unmatched"]:
        return "unknown"
    return "benign"


def windows(folder: Path, told: dict[str, Any], paths: Sequence[Path], tally: Counter[str],
            known: Any = None, observe: Callable[[Record, Any, str | None], None] | None = None,
            ) -> Iterator[dict[str, Any]]:  # fmt: skip
    """The computer's ten-second windows in the form the models read, each with its label. The
    label never reaches the extractor. ``observe`` sees every record, the key of its flow when it
    is one of the computer's, and the publisher's word for it."""
    host, decode = ip_address(told["host"]), sensor.capture_module().endpoints
    known, offset = known or labels(folder, told), told["labels"]["offsetSeconds"]
    facts: dict[int, Counter[str]] = {}

    def one(path: Path) -> Iterator[Record]:
        with sensor.open_recording(path) as stream:
            yield from sensor.records(stream)

    def seen() -> Iterator[Record]:
        before = 0.0
        for record in data.ordered(chain.from_iterable(map(one, paths)), Counter()):
            stamp, wire, frame = record
            tally["packets"] += 1
            tally["backwards"] += stamp < before - 1
            tally["shortFrames"] += len(frame) < min(wire, SNAPLEN)
            before = max(before, stamp)
            h = decode(frame, wire)
            key = name = None
            if h is not None and host in (h.src, h.dst):
                tally["sent" if h.src == host else "received"] += 1
                if h.protocol in ("TCP", "UDP"):
                    key = iot23.flow_key(h.protocol.lower(), h.src, h.sport, h.dst, h.dport)
                    name = known.find(key, stamp + offset)
                    who = "unmatched" if name is None else name.split(":")[0]
                    tally["packets:" + who] += 1
                    facts.setdefault(int(stamp) // WINDOW * WINDOW, Counter())[who] += 1
            if observe is not None:
                observe(record, key, name)
            yield record

    made = FastWindows([host], decode)

    def pairs() -> Iterator[Any]:
        yield from made.run(seen())
        yield from made.finish_pairs()

    for _, vector in pairs():
        kept: dict[str, Any] = json.loads(data.line(vector))
        yield kept | {"label": verdict(facts.pop(vector.start, Counter()))}
    for left in facts.values():  # labelled packets for which the extractor gave no window
        tally["slotsWithoutAWindow:" + verdict(left)] += 1


def survey(
    folder: Path, told: dict[str, Any], paths: Sequence[Path],
    observe: Callable[[Record], None] | None = None,
) -> tuple[list[Row], dict[str, Any]]:  # fmt: skip
    """One pass over the packets: every window with its label, and whether the source fits."""
    tally: Counter[str] = Counter()
    known = labels(folder, told)
    clock = Clock(known, ip_address(told["host"]), told["labels"]["offsetSeconds"])
    kinds: dict[int, Counter[str]] = {}

    def look(record: Record, key: Any, name: str | None) -> None:
        if observe is not None:
            observe(record)
        if key is not None:
            clock.see(key, record[0])
        if name is not None and name.startswith("malicious"):
            slot = int(record[0]) // WINDOW * WINDOW
            kinds.setdefault(slot, Counter())[name.partition(":")[2] or "malicious"] += 1

    rows = []
    try:
        for r in windows(folder, told, paths, tally, known, look):
            usable, why = method.judge([r])
            kind = kinds.pop(r["start"], None) if r["label"] == "malicious" else None
            rows.append(Row(r["start"], r["label"], kind.most_common(1)[0][0] if kind else None,
                            usable[0][1] if usable else None, next(iter(why), None)))  # fmt: skip
    except import_module("capture").CaptureError as exc:
        raise Unfit("recording_unreadable") from exc
    return rows, assess(told, tally, rows, clock)


def assess(
    told: dict[str, Any], tally: Counter[str], rows: Sequence[Row], clock: Clock
) -> dict[str, Any]:
    """Counts only: no address, no time of day and no name of a flow leaves this function."""
    ready = Counter(r.label for r in rows if r.values is not None)
    why = Counter(r.why for r in rows if r.why is not None)
    matched = tally["packets:benign"] + tally["packets:malicious"] + tally["packets:unknown"]
    joined = matched / max(1, matched + tally["packets:unmatched"])
    problems = [code for bad, code in (
        (not tally["sent"], "nothing_sent_by_the_host"),
        (not tally["received"], "nothing_received_by_the_host"),
        (tally["backwards"] > tally["packets"] / 1000, "timestamps_out_of_order"),
        (tally["shortFrames"] > tally["packets"] / 100, "frames_shorter_than_the_live_capture"),
        (joined < 0.9, "labels_do_not_meet_the_packets"),
        (ready["benign"] < 1000, "too_little_benign_time_to_train"),
        (ready["malicious"] < 30, "too_little_malicious_time"),
    ) if bad] + clock.problems()  # fmt: skip
    return {
        "schema": "agnobet-independent-check-v1", "id": told["id"], "vantage": told["vantage"],
        "verdict": "COMPATIBLE" if not problems else "NOT_USABLE", "problems": problems,
        "packets": dict(tally), "packetsWithALabel": round(joined, 4), "windows": len(rows),
        "usable": sum(ready.values()), "usableByLabel": dict(ready), "notUsable": dict(why),
        "notUsableByLabel": dict(Counter(r.label for r in rows if r.values is None)),
        "clock": clock.told(),
        "note": "Compatible is not validated: no model has been asked.",
    }  # fmt: skip


def check(name: str) -> dict[str, Any]:
    need(bool(ID.fullmatch(name)), "source_json_identity")
    folder = store() / name
    told = about(folder)
    return survey(folder, told, digests(folder, told))[1]


def pins(name: str) -> list[dict[str, Any]]:
    """Size and digests of what lies in the folder, ready to be copied into ``source.json``."""
    need(bool(ID.fullmatch(name)) and (store() / name).is_dir(), "source_json_identity")
    folder = store() / name
    return [{"name": p.relative_to(folder).as_posix(), "bytes": p.stat().st_size,
             "sha256": digest(p), "md5": digest(p, "md5")}
            for p in sorted(folder.rglob("*"))
            if p.is_file() and p.name != "source.json"]  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    if list(arguments) == ["layout"]:
        print(f"{store()}\\<id>\\\n  source.json\n  packets\\*.pcap | *.pcapng\n"
              "  labels\\conn.log.labeled   (labels.kind = zeek)\n")  # fmt: skip
        print(json.dumps(EXAMPLE, indent=1, ensure_ascii=False))
        print("\nYazılı zaman çizelgesi varsa labels:\n" + json.dumps(SPANS, indent=1))
        return
    if len(arguments) != 2 or arguments[0] not in ("check", "pins"):
        raise SystemExit(__doc__)
    try:
        print(json.dumps({"check": check, "pins": pins}[arguments[0]](arguments[1]), indent=1))
    except Unfit as why:
        raise SystemExit(f"NOT_USABLE: {why}") from why


if __name__ == "__main__":
    main(sys.argv[1:])
