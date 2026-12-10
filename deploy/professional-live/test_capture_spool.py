"""Offline spool distribution: lab fixture only, no capture, no adapter."""

import functools
import json
import shutil

import capture_spool as cs
import ids_engines as ie
import native_suricata as ns
from test_ids_engines import READY, recorded_suricata, recorded_zeek


def _fixture(tmp_path):
    return ie.fixture_pcap(tmp_path / "fx")


def _chunk(spool, seq, src, *, marker=True, sha=None, size=None):
    dst = spool / f"chunk-{seq:06d}.pcap"
    shutil.copyfile(src, dst)
    if marker:
        meta = {"sha256": sha or cs._sha256(dst), "bytes": dst.stat().st_size if size is None else size, "seq": seq}
        (spool / (dst.name + ".done")).write_text(json.dumps(meta), encoding="utf-8")
    return dst


def test_only_closed_verified_chunks_are_read_and_bad_ones_quarantined(tmp_path):
    fx = _fixture(tmp_path)
    spool = tmp_path / "spool"
    spool.mkdir()
    _chunk(spool, 1, fx)
    _chunk(spool, 2, fx, marker=False)              # still being written
    _chunk(spool, 3, fx, sha="0" * 64)               # hash mismatch
    _chunk(spool, 4, fx, size=1)                     # truncated
    (spool / "chunk-000005.pcap").write_bytes(b"x")
    (spool / "chunk-000005.pcap.done").write_text("{bad", encoding="utf-8")
    ready = cs.ready_chunks(spool)
    assert [c.seq for c in ready] == [1] and ready[0].sha256 == ie.FIXTURE_SHA256
    assert (spool / "chunk-000002.pcap").exists()
    q = sorted(p.name for p in (spool / "quarantine").glob("*.reason"))
    assert q == ["chunk-000003.pcap.reason", "chunk-000004.pcap.reason", "chunk-000005.pcap.reason"]


def test_distribution_to_both_engines_dedups_and_survives_one_engine_failing(tmp_path):
    fx = _fixture(tmp_path)
    spool, runs = tmp_path / "spool", tmp_path / "runs"
    spool.mkdir()
    runs.mkdir()

    def broken_zeek(*a, **k):
        raise RuntimeError("zeek down")

    # Zeek down: Suricata still publishes; the run is Suricata-only and a later chunk retries Zeek.
    _chunk(spool, 1, fx)
    analyze = functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=broken_zeek, zeek_state=READY)
    res = cs.distribute(spool, runs, analyze, origin="lab_simulation", classification="lab_fixture")
    assert res[0]["status"] == "analysed"
    assert res[0]["engines"]["zeek"]["status"] == "failed" and res[0]["engines"]["suricata"]["status"] == "succeeded"
    assert cs.ready_chunks(spool) == []

    # Healthy engines: the same bytes get Zeek once, then identical chunks are deduplicated.
    _chunk(spool, 2, fx)
    _chunk(spool, 3, fx)
    analyze = functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY)
    res = cs.distribute(spool, runs, analyze, origin="lab_simulation", classification="lab_fixture")
    assert [r["status"] for r in res] == ["analysed", "duplicate"]
    assert res[0]["engines"]["zeek"]["status"] == "succeeded" and res[1]["run_id"] == res[0]["run_id"]


def test_failed_analysis_keeps_chunk_for_retry_and_quota_never_drops_unanalysed(tmp_path):
    fx = _fixture(tmp_path)
    spool = tmp_path / "spool"
    spool.mkdir()
    _chunk(spool, 1, fx)
    _chunk(spool, 2, fx)

    def busy(*a, **k):
        raise ns.NativeSuricataError("engine_busy")

    res = cs.distribute(spool, tmp_path / "runs", busy, origin="lab_simulation", classification="lab_fixture")
    assert {r["status"] for r in res} == {"failed"} and res[0]["error_code"] == "engine_busy"
    assert cs.enforce_quota(spool, 0) == []  # nothing analysed: nothing deleted
    (spool / "chunk-000001.pcap.analysed").write_text("r", encoding="utf-8")
    assert cs.enforce_quota(spool, 0) == ["chunk-000001.pcap"]
    assert (spool / "chunk-000002.pcap").exists() and not (spool / "chunk-000001.pcap.done").exists()


def test_live_origin_is_refused_by_the_engine_contract(tmp_path):
    fx = _fixture(tmp_path)
    spool = tmp_path / "spool"
    spool.mkdir()
    _chunk(spool, 1, fx)
    analyze = functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY)
    res = cs.distribute(spool, tmp_path / "runs", analyze, origin="live_capture", classification="lab_fixture")
    assert res[0]["status"] == "failed"
