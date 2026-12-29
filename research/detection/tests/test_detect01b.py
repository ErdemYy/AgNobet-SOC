"""DETECT-01B. Bounded raw-DEFLATE reader, dataset gate and shadow extensions. Offline only."""

import hashlib
import io
import itertools
import sys
import zlib
from pathlib import Path
from typing import Any

import pytest

from research.detection import deflate_pcap as dp
from research.detection import flood_benchmark as fb

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")


@pytest.fixture(scope="module")
def mods() -> dict[str, Any]:
    return fb.load_live()


def raw_deflate(data: bytes) -> bytes:
    c = zlib.compressobj(6, zlib.DEFLATED, -15)
    return c.compress(data) + c.flush()


def member(tmp_path: Path, mods: dict[str, Any]) -> tuple[Path, bytes, dict[str, Any]]:
    suite = fb.scenarios(mods["ids_testkit"])
    pcap = bytes(mods["ids_testkit"].pcap_bytes(suite[2].rows))
    path = tmp_path / "m.deflate"
    path.write_bytes(raw_deflate(pcap))
    entry = {"crc32": zlib.crc32(pcap), "uncomp_bytes": len(pcap), "method": 8}
    return path, pcap, entry


@pytest.mark.parametrize(("chunk", "out"), [(7, 5), (1 << 20, 1 << 22), (4096, 1)])
def test_round_trip_any_budget_and_file_untouched(
    tmp_path: Path, mods: dict[str, Any], chunk: int, out: int
) -> None:
    path, pcap, entry = member(tmp_path, mods)
    before = hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns
    raw = dp.RawInflate(
        path,
        expected_crc32=entry["crc32"],
        expected_size=entry["uncomp_bytes"],
        chunk=chunk,
        max_output=out,
    )
    with io.BufferedReader(raw, buffer_size=64) as stream:
        assert stream.read() == pcap
    assert (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["m.deflate"]


def test_records_match_direct_parse(tmp_path: Path, mods: dict[str, Any]) -> None:
    path, pcap, entry = member(tmp_path, mods)
    ids = mods["live_ids"]
    with dp.open_member(path, entry) as stream:
        inflated = list(ids.replay_records(stream))
    assert inflated == list(ids.replay_records(io.BytesIO(pcap)))


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"crc32": 1}, "crc32_mismatch"),
        ({"uncomp_bytes": 10}, "inflated_size_exceeds_manifest"),
        ({"uncomp_bytes": 10**9}, "inflated_size_mismatch"),
    ],
)
def test_manifest_mismatch_raises(
    tmp_path: Path, mods: dict[str, Any], change: dict[str, int], error: str
) -> None:
    path, _, entry = member(tmp_path, mods)
    with pytest.raises(dp.IntegrityError, match=error), dp.open_member(path, entry | change) as s:
        s.read()
    check = dp.verify_member(path, entry | change)
    assert not (check.crc32_ok and check.size_ok)


def test_truncated_and_trailing_members_raise(tmp_path: Path, mods: dict[str, Any]) -> None:
    path, _, _ = member(tmp_path, mods)
    data = path.read_bytes()
    cut = tmp_path / "cut.deflate"
    cut.write_bytes(data[: len(data) // 2])
    with pytest.raises(dp.IntegrityError, match="truncated"), dp.open_member(cut) as s:
        s.read()
    extra = tmp_path / "extra.deflate"
    extra.write_bytes(data + b"\x00junk")
    with pytest.raises(dp.IntegrityError, match="trailing"), dp.open_member(extra) as s:
        s.read()


def test_invalid_budget() -> None:
    with pytest.raises(ValueError, match="invalid budget"):
        dp.RawInflate(Path("unused"), chunk=0)


def test_units_exclude_embargo_and_mixed_halves() -> None:
    from research.detection import cic2018_eval as ce

    rows = [
        {"start_utc": 100, "context": "Benign"},
        {"start_utc": 105, "context": "Benign"},
        {"start_utc": 110, "context": "Benign"},
        {"start_utc": 115, "context": "Embargo"},
        {"start_utc": 120, "context": "Embargo"},
        {"start_utc": 125, "context": "Embargo"},
        {"start_utc": 130, "context": "DDoS-HOIC"},
        {"start_utc": 135, "context": "DDoS-HOIC"},
        {"start_utc": 141, "context": "DDoS-HOIC"},
    ]
    assert dict(ce.eligible_units({"p2": rows})) == {
        ("p2", "Benign"): [100],
        ("p2", "DDoS-HOIC"): [130],
    }


def test_selection_is_deterministic_and_segments_never_overlap() -> None:
    from research.detection import cic2018_eval as ce

    units = {
        ("p2", "DDoS-HOIC"): list(range(0, 4000, 10)),
        ("p2", "Benign"): list(range(5000, 9000, 10)),
    }
    first, second = ce.select(units), ce.select(units)
    assert first == second
    rows = first["p2"]
    assert sum(c == "DDoS-HOIC" for _, c in rows) == ce.SAMPLE[("p2", "DDoS-HOIC")]
    spans = sorted(
        (s - ce.HISTORY_SECONDS, s + ce.UNIT_SECONDS + ce.GRACE_SECONDS) for s, _ in rows
    )
    assert all(a[1] <= b[0] for a, b in itertools.pairwise(spans))


def test_flood_review_stream_matches_batch(mods: dict[str, Any]) -> None:
    from research.detection.flood_shadow import FloodReview, Thresholds, review_floods

    kit, cap, ids = mods["ids_testkit"], mods["capture"], mods["live_ids"]
    for sc in fb.scenarios(kit):
        records = list(ids.replay_records(io.BytesIO(bytes(kit.pcap_bytes(sc.rows)))))
        args = {
            "target": fb.TARGET,
            "endpoints": cap.endpoints,
            "thresholds": Thresholds.from_v1(ids),
            "interval": sc.interval,
        }
        stream = FloodReview(**args)
        for record in records:
            stream.observe(*record)
        assert stream.finish() == review_floods(records, **args)
