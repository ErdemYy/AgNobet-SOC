"""Phase 4C single-capture architecture: one dumpcap feeds the RAM-only PortScan detector and, only with its
own raw-PCAP consent, the Suricata/Zeek spool.

dumpcap is replaced by an in-memory DLT_NULL stream (mock Popen); no packet is captured or sent, no engine
or WSL starts (the root conftest refuses them).
"""

import functools
from io import BytesIO
from unittest.mock import patch

import capture_pipeline as cp
import ids_engines as ie
import ids_testkit as kit
import pytest
from capture import LAB_ADAPTER_ID, Capture, CaptureError, FanoutReader, capture_args
from live_alerts import AlertEngine
from live_measurement import ConsentStore
from soc_engine import LocalSocStore
from test_capture_pipeline import ADMIN, BODY, ENCRYPTED
from test_ids_engines import READY, recorded_suricata, recorded_zeek
from test_soc_engine_and_api import _make_users
from test_virtual_lab import APP, LAB, SCANNER, TARGET, USER, WIFI, _fake, body, lab_scan, null_pcap

SPOOL_LAB = {"id": LAB_ADAPTER_ID, "lab": True, "ready": True}


def scenario():
    start = 1_800_000_000.0
    normal = [(start + 20 + i, kit.frame(SCANNER, TARGET, 41000 + i, 18080, flags=kit.SYN)) for i in range(3)]
    return sorted(lab_scan(start=start) + normal, key=lambda r: r[0])


def lab_consent(tmp_path):
    store = ConsentStore(tmp_path / "lab-consents.json")
    return store.redeem(store.create(body(), USER, [LAB])[1]["token"], LAB_ADAPTER_ID)


def spool_consent(tmp_path, **over):
    store = cp.SpoolConsentStore(tmp_path / "spool-consents.json")
    status, created = store.create(BODY | over, ADMIN, [SPOOL_LAB])
    assert status == 201
    return store.redeem(created["token"], over.get("interface", LAB_ADAPTER_ID))


def spool_pipeline(tmp_path, *, gate=ENCRYPTED, audit=None, origin="lab_simulation"):
    analyze = functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY,
                                state_dir=tmp_path)
    return cp.CapturePipeline(tmp_path / "profile" / "pcap-spool", tmp_path / "profile" / "engine_runs",
                              tmp_path / "profile" / "pcap-spool-ledger.jsonl", analyze=analyze,
                              disk_free=lambda p: 100 * 1024**3, encryption_gate=gate, audit=audit,
                              origin=origin, classification="lab_fixture")


def run_capture(tmp_path, data, *, spool=None):
    alerts = AlertEngine(tmp_path / f"alerts-{id(data)}.json")
    capture = Capture(flow_features=True)
    capture.adapters = [LAB]
    capture.ids_sink = alerts.ingest
    with patch("capture.discover", return_value=[LAB]), patch("capture.subprocess.Popen") as spawn:
        _fake(spawn, data)
        capture.start(LAB_ADAPTER_ID, consent=lab_consent(tmp_path), spool=spool)
        capture.worker.join(5)
    return capture, alerts, spawn


def portscan(alerts):
    a = alerts.list(source="lab_live")["items"]
    return [(x["rule"], x["severity"], x["metrics"]["distinctProbedPorts"]) for x in a]


# ------------------------------------------------------------------ one stream, two views


def test_detector_view_is_byte_identical_to_the_metadata_capture_and_the_tap_gets_raw_records():
    rows = scenario()
    raw = null_pcap(rows, snaplen=512)

    class Tap:
        def __init__(self):
            self.hdr, self.recs = None, []

        def header(self, b):
            self.hdr = b

        def record(self, b):
            self.recs.append(b)

        def running(self):
            return True

    tap = Tap()
    view = FanoutReader(BytesIO(raw), 118, tap).read()
    assert view == null_pcap(rows, snaplen=118)            # exactly what the 118-byte dumpcap produced
    assert tap.hdr + b"".join(tap.recs) == raw and len(tap.recs) == len(rows)  # spool gets every raw byte once
    long = [(s, f + bytes(300)) for s, f in rows[:3]]      # records longer than the metadata snaplen
    tap2 = Tap()
    assert FanoutReader(BytesIO(null_pcap(long, snaplen=512)), 118, tap2).read() == null_pcap(long, snaplen=118)
    assert tap2.hdr + b"".join(tap2.recs) == null_pcap(long, snaplen=512)


def test_malformed_stream_is_still_rejected_by_the_detector_parser():
    from capture import packet_records

    bad = null_pcap(scenario()[:2], snaplen=512)[:-5]
    with pytest.raises(CaptureError, match="pcap_record"):
        list(packet_records(FanoutReader(BytesIO(bad), 118, None), allow_null=True))


# ------------------------------------------------------------------ RAM-only PortScan without a spool


def test_without_spool_consent_portscan_runs_in_ram_and_nothing_is_written(tmp_path):
    rows = scenario()
    capture, alerts, spawn = run_capture(tmp_path, null_pcap(rows))
    args = spawn.call_args[0][0]
    assert spawn.call_count == 1 and args[args.index("-s") + 1] == "118" and args[-2:] == ["-w", "-"]
    assert capture.status()["packets"] == len(rows) and capture.status()["rawSpool"] is None
    assert portscan(alerts) == [("vertical_tcp_probe", "high", 100)]
    assert not list(tmp_path.rglob("*.pcap"))              # no raw PCAP anywhere


# ------------------------------------------------------------------ one capture, both consumers


def test_one_dumpcap_feeds_portscan_and_the_spool_without_double_counting(tmp_path):
    rows = scenario()
    audit = []
    pl = spool_pipeline(tmp_path, audit=lambda a, d: audit.append(a))
    writer = pl.attach(spool_consent(tmp_path), LAB)
    capture, alerts, spawn = run_capture(tmp_path, null_pcap(rows, snaplen=512), spool=writer)
    assert spawn.call_count == 1                            # a single capture session
    args = spawn.call_args[0][0]
    assert args[args.index("-s") + 1] == "512" and args[args.index("-i") + 1] == LAB["device"]
    status = capture.status()
    assert status["packets"] == len(rows)                   # counted once, by the capture
    assert status["rawSpool"]["records"] == len(rows) and status["rawSpool"]["state"] == "stopped"
    assert portscan(alerts) == [("vertical_tcp_probe", "high", 100)]  # same detection as RAM-only
    pl.stop("capture_finished")
    sealed = [e for e in pl.ledger.entries() if e["event"] == "sealed"]
    assert sum(e["packets"] for e in sealed) == len(rows) and all(e["truncated_tail_bytes"] == 0 for e in sealed)
    pl.tick()
    analyses = [e for e in pl.ledger.entries() if e["event"] == "analysis"]
    assert analyses and all(a["engines"]["suricata"]["status"] == "succeeded" for a in analyses)
    assert "capture.spool_start" in audit and "capture.spool_stop" in audit


def test_chunks_rotate_by_size_and_time_and_never_exceed_the_quota(tmp_path):
    rows = scenario()
    now = [1_800_000_000.0]
    pl = spool_pipeline(tmp_path)
    pl.clock = lambda: now[0]
    writer = pl.attach(spool_consent(tmp_path), LAB)
    writer.policy = cp.SpoolPolicy(quota_bytes=6000, retention_s=3600, snaplen=512, seconds=600,
                                   chunk_seconds=60, chunk_max_bytes=2000)
    raw = null_pcap(rows, snaplen=512)
    capture, alerts, _ = run_capture(tmp_path, raw, spool=writer)
    assert writer.state == "quota_exhausted" and writer.total <= 6000 and writer.index >= 3
    assert capture.status()["packets"] == len(rows)         # the spool stopped, live detection did not
    assert portscan(alerts) == [("vertical_tcp_probe", "high", 100)]
    sizes = [p.stat().st_size for p in pl.dirs["incoming"].iterdir()]
    assert sizes and max(sizes) <= 2000
    (tmp_path / "rot").mkdir()
    w2 = cp.ChunkWriter(tmp_path / "rot", cp.SpoolPolicy(10**6, 3600, 512, 600), LAB_ADAPTER_ID, clock=lambda: now[0])
    w2.header(raw[:24])
    w2.record(bytes(16))
    w2.record(bytes(16))
    now[0] += 61
    w2.record(bytes(16))
    w2.stop()
    assert w2.index == 2 and w2.records == 3               # a new file once chunk_seconds passed


# ------------------------------------------------------------------ spool failure never stops live monitoring


def test_spool_write_failure_detaches_the_spool_and_keeps_detection_running(tmp_path):
    rows = scenario()
    audit = []
    pl = spool_pipeline(tmp_path, audit=lambda a, d: audit.append((a, d)))
    writer = pl.attach(spool_consent(tmp_path), LAB)
    calls = [0]
    real_rotate = writer._rotate

    def failing_rotate(now):
        calls[0] += 1
        if calls[0] > 1:
            raise OSError("disk full")
        return real_rotate(now)

    writer._rotate = failing_rotate
    writer.policy = cp.SpoolPolicy(10**6, 3600, 512, 600, chunk_seconds=60, chunk_max_bytes=1500)
    capture, alerts, _ = run_capture(tmp_path, null_pcap(rows, snaplen=512), spool=writer)
    status = capture.status()
    assert status["packets"] == len(rows) and portscan(alerts) == [("vertical_tcp_probe", "high", 100)]
    assert status["rawSpool"]["state"] == "failed" and status["rawSpool"]["error"] == "OSError"
    assert ("capture.spool_writer_failed", {"sessionId": pl.session_id, "error": "OSError"}) in audit

    class Exploding:
        interface, snaplen = LAB_ADAPTER_ID, 512

        def running(self):
            return True

        def header(self, b):
            raise RuntimeError("tap bug")

        def stop(self):
            pass

        def public(self):
            return {"state": "failed", "error": "RuntimeError"}

    (tmp_path / "b").mkdir()
    capture2, alerts2, _ = run_capture(tmp_path / "b", null_pcap(rows, snaplen=512), spool=Exploding())
    assert capture2.status()["packets"] == len(rows) and capture2.status()["rawSpool"]["tapError"] == "RuntimeError"
    assert portscan(alerts2) == [("vertical_tcp_probe", "high", 100)]


# ------------------------------------------------------------------ consents and gates stay independent


def test_capture_and_spool_consents_are_checked_independently(tmp_path):
    pl = spool_pipeline(tmp_path)
    with pytest.raises(cp.PipelineError, match="raw_pcap_consent_required"):
        pl.attach({"purpose": "virtual_lab_portscan", "interface": LAB_ADAPTER_ID, "noRawPcap": True}, LAB)
    (tmp_path / "x").mkdir()
    (tmp_path / "y").mkdir()
    blocked = spool_pipeline(tmp_path / "x", gate=lambda root: {"state": "BLOCKED", "reasons": ["protection_not_on"]})
    with pytest.raises(cp.PipelineError, match="disk_encryption_not_verified"):
        blocked.attach(spool_consent(tmp_path), LAB)
    with pytest.raises(cp.PipelineError, match="single_capture_required"):
        spool_pipeline(tmp_path / "y").start(spool_consent(tmp_path), LAB)
    writer = pl.attach(spool_consent(tmp_path), LAB)
    capture = Capture()
    capture.adapters = [WIFI, LAB]
    with patch("capture.discover", return_value=[WIFI, LAB]), patch("capture.subprocess.Popen") as spawn:
        with pytest.raises(CaptureError, match="lab_consent_required"):
            capture.start(LAB_ADAPTER_ID, spool=writer)    # a raw-PCAP consent never starts a capture by itself
        foreign = type("W", (), {"interface": WIFI["id"], "snaplen": 512, "running": lambda self: True})()
        with pytest.raises(CaptureError, match="spool_not_allowed"):
            capture.start(LAB_ADAPTER_ID, consent=lab_consent(tmp_path), spool=foreign)
        writer.stop()
        with pytest.raises(CaptureError, match="spool_not_allowed"):  # a stopped writer is not re-attached
            capture.start(LAB_ADAPTER_ID, consent=lab_consent(tmp_path), spool=writer)
        assert spawn.call_count == 0
    with pytest.raises(CaptureError, match="spool_not_allowed"):
        capture_args(WIFI, 60, 100, spool_snaplen=512)      # never a raw spool on a physical adapter
    with pytest.raises(CaptureError, match="spool_snaplen_invalid"):
        capture_args(LAB, 60, 100, spool_snaplen=64)


def test_lab_spool_session_is_labelled_lab_live_never_live(tmp_path):
    pl = cp.CapturePipeline(tmp_path / "s", tmp_path / "r", tmp_path / "l.jsonl", disk_free=lambda p: 100 * 1024**3,
                            encryption_gate=ENCRYPTED)
    pl.attach(spool_consent(tmp_path), LAB)
    assert pl.origin == "lab_live"
    store = LocalSocStore(tmp_path / "p", APP, _make_users())
    assert store.detections_summary()["by_origin"]["live"] == 0
