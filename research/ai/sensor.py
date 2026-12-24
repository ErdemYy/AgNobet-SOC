"""AI-01. Offline source for the shared extractor: the sensor's own decoder on a recorded pcap.

Read-only. The recording is cut to the live snaplen before decoding, so a replay sees what the
capture would have seen. Attack Lab profiles hold preregistered evaluation material and are refused.
"""

import bz2
import io
from collections.abc import Iterable, Iterator
from importlib import import_module
from ipaddress import ip_address
from pathlib import Path
from typing import IO, Any

from research.ai.features import SNAPLEN, FeatureWindows, Record, WindowVector
from research.detection import flood_benchmark

# Files that exist only in an Attack Lab profile (reference log, run archive).
LAB_MARKERS = ("attack-lab-reference.jsonl", "attack-lab-runs", "attack-lab.json")


def capture_module() -> Any:
    flood_benchmark.load_live()
    return import_module("capture")


def refuse_evaluation_data(path: Path) -> None:
    """Preregistered lab material must never tune a model or a threshold."""
    path = Path(path).resolve()
    for folder in (path, *path.parents):
        if folder.name in LAB_MARKERS or any((folder / m).exists() for m in LAB_MARKERS):
            raise PermissionError("preregistered evaluation data is not a development source")


def open_recording(path: Path) -> IO[bytes]:
    refuse_evaluation_data(path)
    if path.suffix == ".bz2":
        return bz2.open(path, "rb")
    if path.suffix == ".deflate":
        from research.detection.deflate_pcap import open_member

        return open_member(path)
    return path.open("rb")


def records(stream: IO[bytes], *, snaplen: int | None = SNAPLEN) -> Iterator[Record]:
    packet_records = capture_module().packet_records
    buffered = stream if hasattr(stream, "peek") else io.BufferedReader(stream)  # type: ignore[type-var]
    if buffered.peek(4)[:4] == b"\x0a\x0d\x0d\x0a":  # pcapng: envelope only, same decoder after it
        source = import_module("ctu13_extended").read_pcapng(buffered)
    else:
        source = packet_records(buffered, 262_144)
        next(source)
    for stamp, wire, frame in source:
        yield stamp, wire, frame if snaplen is None else frame[:snaplen]


def extractor(scope: Iterable[str]) -> FeatureWindows:
    return FeatureWindows([ip_address(a) for a in scope], capture_module().endpoints)


def extract(rows: Iterable[Record], scope: Iterable[str]) -> Iterator[WindowVector]:
    windows = extractor(scope)
    for row in rows:
        yield from windows.feed(row)
    yield from windows.finish()
