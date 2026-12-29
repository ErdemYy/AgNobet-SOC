"""MASTER-07. The quick reader gives the sensor's own records; nothing real is read."""

import struct
from collections import Counter
from ipaddress import ip_address
from itertools import pairwise
from pathlib import Path

from research.ai import deviation_data as data
from research.ai import sensor
from research.ai.fast import FastWindows
from research.detection import flood_benchmark

kit = flood_benchmark.load_live()["ids_testkit"]
OWN, OTHER = data.DEVICES["H"], data.DEVICES["I"]


def pcapng(rows, unit=6):
    def block(kind, body):
        body += bytes(-len(body) % 4)
        size = len(body) + 12
        return struct.pack("<II", kind, size) + body + struct.pack("<I", size)

    out = block(0x0A0D0D0A, struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1))
    out += block(1, struct.pack("<HHI", 1, 0, 65535) + struct.pack("<HHB3xHH", 9, 1, unit, 0, 0))
    for stamp, frame in rows:
        ticks = round(stamp * 10**unit)
        head = struct.pack("<IIIII", 0, ticks >> 32, ticks & 0xFFFFFFFF, len(frame), len(frame))
        out += block(6, head + frame)
    return out


def traffic():
    rows = []
    for i in range(900):
        own = OWN if i % 3 else OTHER
        far = f"203.0.113.{i % 7 + 1}"
        a, b = (own, far) if i % 2 else (far, own)
        rows.append((1_499_000_000 + i * 0.2, kit.frame(a, b, 40000 + i % 5, 443, flags=16,
                                                        payload=b"x" * (i % 300))))  # fmt: skip
        rows.append((1_499_000_000 + i * 0.2 + 0.01, bytes(12) + b"\x08\x06" + bytes(28)))
    return rows


def test_quick_reader_equals_the_sensors_reader(tmp_path: Path):
    path = tmp_path / "x.pcapng"
    path.write_bytes(pcapng(traffic()))
    wanted = {ip_address(OWN).packed}
    with sensor.open_recording(path) as stream:
        slow = [r for r in sensor.records(stream)
                if r[2][12:14] == b"\x08\x00" and {r[2][26:30], r[2][30:34]} & wanted]  # fmt: skip
    quick = [r for _, _, r in data.frames(path, frozenset(wanted))]
    assert quick == slow
    assert 0 < len(quick) < 900


def test_a_cut_off_recording_ends_at_the_last_whole_block(tmp_path: Path):
    path = tmp_path / "x.pcapng"
    path.write_bytes(pcapng(traffic())[:-37])
    assert len(list(data.frames(path, frozenset({ip_address(OWN).packed})))) in (599, 600)


def test_prepare_gives_the_windows_of_a_straight_run_and_stores_no_address(tmp_path, monkeypatch):
    (tmp_path / "PCAPs").mkdir()
    rows = traffic()
    rows[41], rows[43] = rows[43], rows[41]  # some disorder, as in the real recordings
    raw = pcapng(rows)
    for name in data.DAYS.values():
        (tmp_path / "PCAPs" / name).write_bytes(raw)
    monkeypatch.setattr(data, "DATASET", tmp_path)
    monkeypatch.setattr(data, "store", lambda: tmp_path / "store")
    (tmp_path / "store" / "windows").mkdir(parents=True)
    done = data._prepare(("friday", ("H", "I")))
    straight = FastWindows([ip_address(OWN)], sensor.capture_module().endpoints)
    own = [r for _, _, r in data.frames(tmp_path / "PCAPs" / data.DAYS["friday"],
                                        frozenset({ip_address(OWN).packed}))]  # fmt: skip
    pairs = list(straight.run(data.ordered(own, Counter()))) + straight.finish_pairs()
    stored = data.load("friday", "H")
    assert [(r["start"], tuple(r["values"]), r["missing"]) for r in stored] == [
        (v.start, v.values, v.missing) for _, v in pairs
    ]
    assert done[0]["packets"] == len(own)
    for path in (tmp_path / "store").rglob("*.gz"):
        import gzip

        text = gzip.decompress(path.read_bytes()).decode()
        assert "192.168" not in text
        assert "203.0.113" not in text
    sample = tmp_path / "store" / "sample.pcap"
    with sample.open("rb") as stream:
        again = list(sensor.records(stream))
    assert len(again) == len(own)
    assert all(b[0] >= a[0] for a, b in pairwise(again))


def test_catalog_opens_no_recording(monkeypatch, tmp_path):
    (tmp_path / "PCAPs").mkdir()
    (tmp_path / "PCAPs" / "a.pcap").write_bytes(b"x" * 10)
    monkeypatch.setattr(data, "DATASET", tmp_path)
    monkeypatch.setattr(data, "store", lambda: tmp_path / "ai-research" / "master-07")
    monkeypatch.setattr(Path, "open", lambda *a, **k: (_ for _ in ()).throw(AssertionError("read")))
    rows = data.catalog()
    assert [r["present"] for r in rows] == [True, False, False, False, False]
    assert not any(name in str(rows) for name in ("21-1", "42-1", "7-1", "final-2"))
