"""Phase 4B capture pipeline: fake dumpcap processes and the recorded lab fixture only.

No adapter is opened, no packet is captured and no real engine starts in these tests.
"""

import functools
import json
import os
import shutil
import struct
import subprocess
import time
from pathlib import Path

import capture_pipeline as cp
import ids_engines as ie
import pytest
from soc_engine import LocalSocStore
from test_ids_engines import READY, recorded_suricata, recorded_zeek
from test_soc_engine_and_api import _make_users

ADMIN = {"id": "00000000-0000-4000-8000-000000000001", "role": "admin"}
ANALYST = {"id": "00000000-0000-4000-8000-000000000002", "role": "analyst"}
ADAPTER = {"id": "AGNOBET-VIRTUAL-LAB-LOOPBACK", "lab": True, "ready": True, "device": r"\Device\NPF_Loopback",
           "addresses": frozenset()}
BODY = {"interface": ADAPTER["id"], "durationMinutes": 10, "scope": "isolated lab acceptance", "rawPcapToDisk": True,
        "quotaMiB": 64, "retentionHours": 1, "snaplen": 512, "acknowledgement": cp.ACKNOWLEDGEMENT}


class FakeProc:
    def __init__(self):
        self.alive, self.terminated = True, False

    def poll(self):
        return None if self.alive else 0

    def terminate(self):
        self.alive, self.terminated = False, True

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self.alive = False


class FakePopen:
    def __init__(self):
        self.calls, self.proc = [], FakeProc()

    def __call__(self, args, **kwargs):
        assert kwargs["shell"] is False and kwargs["stdout"] == subprocess.DEVNULL
        self.calls.append(args)
        return self.proc


def sub(tmp_path, name) -> Path:
    d = tmp_path / name
    d.mkdir()
    return d


def fixture_bytes(tmp_path) -> bytes:
    return ie.fixture_pcap(tmp_path / "fx").read_bytes()


def records(raw: bytes):
    out, off = [], 24
    while off < len(raw):
        incl = struct.unpack("<IIII", raw[off:off + 16])[2]
        out.append(raw[off:off + 16 + incl])
        off += 16 + incl
    return raw[:24], out


def ring(incoming: Path, n: int, data: bytes) -> Path:
    p = incoming / f"agnobet_{n:05d}_20261210120000.pcap"
    p.write_bytes(data)
    return p


def consent(store_dir, clock=time.time):
    store = cp.SpoolConsentStore(store_dir / "spool-consents.json", clock=clock)
    status, created = store.create(dict(BODY), ADMIN, [ADAPTER])
    assert status == 201
    return store, store.redeem(created["token"], ADAPTER["id"])


def pipeline(tmp_path, *, analyze=None, sink=None, budget=None, disk_free=None, clock=time.time, audit=None):
    analyze = analyze or functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=recorded_zeek,
                                           zeek_state=READY, state_dir=tmp_path)
    return cp.CapturePipeline(tmp_path / "profile" / "pcap-spool", tmp_path / "profile" / "engine_runs",
                              tmp_path / "profile" / "pcap-spool-ledger.jsonl", analyze=analyze, sink=sink,
                              budget=budget, disk_free=disk_free or (lambda p: 100 * 1024**3), clock=clock,
                              audit=audit, origin="lab_simulation", classification="lab_fixture",
                              encryption_gate=ENCRYPTED, own_producer=True)


ENCRYPTED = lambda root: {"state": "PASS", "reasons": [], "volume": "C:"}  # noqa: E731 - verified-volume stand-in


def started(tmp_path, **kw):
    _, c = consent(tmp_path)
    pl = pipeline(tmp_path, **kw)
    fake = FakePopen()
    pl.start(c, ADAPTER, popen=fake, args_builder=lambda a, inc, pol: ["dumpcap", "-w", str(inc / "agnobet.pcap")])
    return pl, fake


# ------------------------------------------------------------------ consent


def test_raw_pcap_needs_its_own_explicit_admin_consent(tmp_path):
    store = cp.SpoolConsentStore(tmp_path / "c.json")
    assert store.create(dict(BODY), ANALYST, [ADAPTER])[0] == 403
    assert store.create(BODY | {"rawPcapToDisk": False}, ADMIN, [ADAPTER])[1]["error"] == "raw_pcap_acknowledgement_required"
    assert store.create(BODY | {"acknowledgement": "yes"}, ADMIN, [ADAPTER])[0] == 422
    assert store.create(BODY | {"quotaMiB": 4096}, ADMIN, [ADAPTER])[1]["error"] == "invalid_quota"
    assert store.create(BODY | {"retentionHours": 0}, ADMIN, [ADAPTER])[1]["error"] == "invalid_retention"
    assert store.create(BODY | {"snaplen": 65535}, ADMIN, [ADAPTER])[1]["error"] == "invalid_snaplen"
    assert store.create(BODY | {"noRawPcap": True}, ADMIN, [ADAPTER])[0] == 422
    assert store.create(BODY | {"interface": "x"}, ADMIN, [ADAPTER])[0] == 409
    status, created = store.create(dict(BODY), ADMIN, [ADAPTER])
    assert status == 201 and "token" in created and "tokenSha256" not in created
    assert created["token"] not in (tmp_path / "c.json").read_text(encoding="utf-8")
    with pytest.raises(cp.PipelineError, match="consent_interface_mismatch"):
        store.redeem(created["token"], "other")
    store.redeem(created["token"], ADAPTER["id"])
    with pytest.raises(cp.PipelineError, match="raw_pcap_consent_inactive"):
        store.redeem(created["token"], ADAPTER["id"])  # one session per consent


def test_pipeline_refuses_without_raw_consent_and_metadata_consents_do_not_count(tmp_path):
    pl = pipeline(tmp_path)
    for bad in (None, {"purpose": "benign_measurement", "interface": ADAPTER["id"], "noRawPcap": True},
                {"purpose": cp.PURPOSE, "interface": ADAPTER["id"], "rawPcapToDisk": False}):
        with pytest.raises(cp.PipelineError, match="raw_pcap_consent_required"):
            pl.start(bad, ADAPTER, popen=FakePopen())
    assert not (tmp_path / "profile" / "pcap-spool").exists()


def test_expired_and_revoked_consents_cannot_start(tmp_path):
    now = [1_000_000.0]
    store = cp.SpoolConsentStore(tmp_path / "c.json", clock=lambda: now[0])
    _, a = store.create(dict(BODY), ADMIN, [ADAPTER])
    _, b = store.create(dict(BODY), ADMIN, [ADAPTER])
    assert store.revoke(b["id"])
    now[0] += 11 * 60
    for tok in (a["token"], b["token"]):
        with pytest.raises(cp.PipelineError, match="raw_pcap_consent_inactive"):
            store.redeem(tok, ADAPTER["id"])


def test_producer_args_ring_without_overwrite_and_bounded_by_quota():
    pol = cp.SpoolPolicy(quota_bytes=64 * 1024**2, retention_s=3600, snaplen=512, seconds=600)
    lab = {"id": "AGNOBET-VIRTUAL-LAB-LOOPBACK", "lab": True, "device": r"\Device\NPF_Loopback",
           "addresses": frozenset({__import__("capture").LAB_TARGET})}
    args = cp.producer_args(lab, Path("C:/spool/incoming"), pol)
    joined = " ".join(args)
    assert "-b duration:60" in joined and "-b filesize:16384" in joined and "-a files:4" in joined
    assert "files:" not in " ".join(a for i, a in enumerate(args) if i and args[i - 1] == "-b")  # no ring overwrite
    assert args[args.index("-s") + 1] == "512" and args[-2:] == ["-w", str(Path("C:/spool/incoming/agnobet.pcap"))]
    assert "127.77.0.0/24" in args[args.index("-f") + 1]


# ------------------------------------------------------------------ lifecycle


def test_full_lifecycle_seal_analyse_soc_and_secure_cleanup(tmp_path):
    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    audit = []
    pl, fake = started(tmp_path, sink=store.add_run, audit=lambda a, d: audit.append(a))
    inc = pl.dirs["incoming"]
    raw = fixture_bytes(tmp_path)
    ring(inc, 1, raw)
    ring(inc, 2, raw[:24])  # dumpcap is still writing the newest file
    pl.tick()
    assert (inc / "agnobet_00002_20261210120000.pcap").exists()  # never read while open
    entries = pl.ledger.entries()
    sealed = [e for e in entries if e["event"] == "sealed"]
    assert len(sealed) == 1 and sealed[0]["sha256"] == ie.FIXTURE_SHA256
    analysis = next(e for e in entries if e["event"] == "analysis")
    assert analysis["status"] == "analysed" and analysis["engines"]["zeek"]["status"] == "succeeded"
    run = next(r for r in store.unified_summary()["runs"] if r["run_id"] == analysis["run_id"])
    assert run["records"] == {"total": 24, "suricata": 13, "zeek": 11} and run["shared_flows"] == 6
    assert any(e["event"] == "deleted" and e["reason"] == "analysed" for e in pl.ledger.entries())
    assert not list(pl.dirs["work"].iterdir()) and not list(pl.dirs["sealed"].iterdir())

    pl.stop("operator_stop")
    assert fake.proc.terminated
    result = pl.finalize()
    assert result == {"clean": True, "remaining": []}
    assert not (tmp_path / "profile" / "pcap-spool" / pl.session_id).exists()
    assert "capture.spool_start" in audit and "capture.spool_stop" in audit
    text = (tmp_path / "profile" / "pcap-spool-ledger.jsonl").read_text(encoding="utf-8")
    assert "10.20.0." not in text and raw[24:60].hex() not in text  # metadata only, no addresses or bytes


def test_resubmitted_chunk_adds_no_signal_or_incident(tmp_path):
    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    pl, _ = started(tmp_path, sink=store.add_run)
    raw = fixture_bytes(tmp_path)
    ring(pl.dirs["incoming"], 1, raw)
    ring(pl.dirs["incoming"], 2, raw)
    ring(pl.dirs["incoming"], 3, raw[:24])
    pl.tick()
    runs = store.unified_summary()["runs"]
    before = (len(runs), sum(r["signals"]["total"] for r in runs), sum(r["incidents"] for r in runs))
    analyses = [e for e in pl.ledger.entries() if e["event"] == "analysis"]
    assert [a["status"] for a in analyses] == ["analysed", "duplicate"]
    assert analyses[1]["duplicate_of"] == analyses[0]["seq"]
    # A new session with the same bytes is also a duplicate (ledger survives restarts).
    pl.stop("x")
    pl.finalize()
    pl2, _ = started_again(tmp_path, sink=store.add_run)
    ring(pl2.dirs["incoming"], 1, raw)
    pl2.stop("x")
    pl2.tick()
    runs = store.unified_summary()["runs"]
    assert (len(runs), sum(r["signals"]["total"] for r in runs), sum(r["incidents"] for r in runs)) == before


def started_again(tmp_path, **kw):
    store = cp.SpoolConsentStore(tmp_path / "spool-consents.json")
    _, created = store.create(dict(BODY), ADMIN, [ADAPTER])
    c = store.redeem(created["token"], ADAPTER["id"])
    pl = pipeline(tmp_path, **kw)
    fake = FakePopen()
    pl.start(c, ADAPTER, popen=fake, args_builder=lambda a, inc, pol: ["dumpcap"])
    return pl, fake


# ------------------------------------------------------------------ integrity and path safety


def test_partial_tail_is_truncated_only_after_the_producer_stops(tmp_path):
    pl, _ = started(tmp_path)
    raw = fixture_bytes(tmp_path)
    ring(pl.dirs["incoming"], 1, raw + raw[24:40])  # rotated file with a torn record: corruption
    ring(pl.dirs["incoming"], 2, raw + raw[24:40])  # newest file, torn by the stop
    pl.tick()
    q = [e for e in pl.ledger.entries() if e["event"] == "quarantined"]
    assert [e["reason"] for e in q] == ["truncated_record"]
    pl.stop("operator_stop")
    sealed = [e for e in pl.ledger.entries() if e["event"] == "sealed"]
    assert sealed[-1]["truncated_tail_bytes"] == 16 and sealed[-1]["sha256"] == ie.FIXTURE_SHA256


def test_non_pcap_unexpected_files_and_links_are_quarantined_never_followed(tmp_path):
    import _winapi

    pl, _ = started(tmp_path)
    inc = pl.dirs["incoming"]
    secret = tmp_path / "outside" / "secret.txt"
    secret.parent.mkdir()
    secret.write_text("keep me", encoding="utf-8")
    ring(inc, 1, b"not a pcap at all, just text bytes")
    (inc / "..evil.pcap").write_bytes(b"x")
    _winapi.CreateJunction(str(secret.parent), str(inc / "agnobet_00003_20261210120000.pcap"))
    ring(inc, 4, b"")  # newest, still open
    pl.tick()
    reasons = sorted(e["reason"] for e in pl.ledger.entries() if e["event"] == "quarantined")
    assert reasons == ["not_pcap", "unexpected_file", "unexpected_file"]
    assert secret.read_text(encoding="utf-8") == "keep me"  # the junction target was not touched
    assert not any(e["event"] == "analysis" for e in pl.ledger.entries())


def test_tampered_chunk_between_seal_and_claim_is_quarantined(tmp_path):
    pl, _ = started(tmp_path)
    raw = fixture_bytes(tmp_path)
    ring(pl.dirs["incoming"], 1, raw)
    pl.analysis_paused = True
    pl._seal(producer_running=False)
    chunk = pl.dirs["sealed"] / "chunk-000001.pcap"
    os.chmod(chunk, 0o600)
    chunk.write_bytes(raw[:-1] + b"\x00")  # same size, different bytes
    pl._process()
    q = [e for e in pl.ledger.entries() if e["event"] == "quarantined"]
    assert q[-1]["reason"] == "integrity_mismatch"
    assert not any(e["event"] == "analysis" for e in pl.ledger.entries())


def test_engine_hash_must_match_sealed_bytes(tmp_path):
    def wrong(pcap, runs_dir, **kw):
        out = functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=recorded_zeek,
                                zeek_state=READY, state_dir=tmp_path)(pcap, runs_dir, **kw)
        m = Path(out["run_dir"]) / "manifest.json"
        data = json.loads(m.read_text(encoding="utf-8"))
        data["pcap"]["sha256"] = "0" * 64
        m.write_text(json.dumps(data), encoding="utf-8")
        return out

    pl, _ = started(tmp_path, analyze=wrong)
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    pl.stop("x")
    pl.tick()
    assert [e["reason"] for e in pl.ledger.entries() if e["event"] == "quarantined"] == ["engine_hash_mismatch"]


def test_preplanted_session_directory_or_junction_root_is_refused(tmp_path):
    import _winapi

    store, c = consent(tmp_path)
    root = tmp_path / "profile" / "pcap-spool"
    (root / c["sessionId"]).mkdir(parents=True)
    with pytest.raises(FileExistsError):
        pipeline(tmp_path).start(c, ADAPTER, popen=FakePopen(), args_builder=lambda *a: ["dumpcap"])
    shutil.rmtree(root)
    (tmp_path / "elsewhere").mkdir()
    _winapi.CreateJunction(str(tmp_path / "elsewhere"), str(root))
    _, c2 = consent(sub(tmp_path, "second"))
    with pytest.raises(cp.PipelineError, match="unsafe_path"):
        pipeline(tmp_path).start(c2, ADAPTER, popen=FakePopen(), args_builder=lambda *a: ["dumpcap"])


# ------------------------------------------------------------------ engines failing, quota, resources


def test_zeek_failure_keeps_suricata_result_and_reports_partial(tmp_path):
    def broken(*a, **k):
        raise RuntimeError("zeek down")

    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    pl, _ = started(tmp_path, sink=store.add_run, analyze=functools.partial(
        ie.analyze_offline, suricata=recorded_suricata, zeek=broken, zeek_state=READY, state_dir=tmp_path))
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    pl.stop("x")
    pl.tick()
    a = next(e for e in pl.ledger.entries() if e["event"] == "analysis")
    assert a["status"] == "partial" and a["engines"]["suricata"]["status"] == "succeeded"
    assert a["engines"]["zeek"] == {"status": "failed", "version": None, "error_code": "RuntimeError"}
    run = next(r for r in store.unified_summary()["runs"] if r["run_id"] == a["run_id"])
    assert run["records"] == {"total": 13, "suricata": 13, "zeek": 0}
    assert (pl.dirs["retained"] / "chunk-000001.pcap").exists()  # kept (bounded) for a later Zeek pass
    assert pl.finalize()["remaining"] == [f"{pl.session_id}/retained/chunk-000001.pcap"]


def test_docker_or_missing_zeek_is_not_run_and_suricata_unavailable_is_retried_then_retained(tmp_path):
    blocked = {"state": "blocked", "reason": "docker_desktop_running"}
    pl, _ = started(tmp_path, analyze=functools.partial(
        ie.analyze_offline, suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=blocked, state_dir=tmp_path))
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    pl.stop("x")
    pl.tick()
    a = next(e for e in pl.ledger.entries() if e["event"] == "analysis")
    assert a["status"] == "partial" and a["engines"]["zeek"]["error_code"] == "docker_desktop_running"

    calls = []

    def unavailable(*a, **k):
        calls.append(1)
        raise ie.ns.NativeSuricataError("suricata_not_installed")

    pl2, _ = started_again(sub(tmp_path, "b"), analyze=unavailable)
    raw = fixture_bytes(tmp_path)
    ring(pl2.dirs["incoming"], 1, raw[:24] + records(raw)[1][0])  # different bytes than the analysed chunk
    pl2.stop("x")
    for _ in range(cp.MAX_ATTEMPTS):
        pl2.tick()
    assert len(calls) == cp.MAX_ATTEMPTS
    entries = pl2.ledger.entries()
    final = [e for e in entries if e["event"] == "analysis"][-1]
    assert final["status"] == "failed" and final["error_code"] == "suricata_not_installed"
    assert (pl2.dirs["retained"] / "chunk-000001.pcap").exists()
    assert not any(e["event"] == "deleted" for e in entries if e.get("session_id") == pl2.session_id)


def test_live_origin_stays_refused_and_chunk_is_retained_not_deleted(tmp_path):
    _, c = consent(tmp_path)
    pl = cp.CapturePipeline(tmp_path / "spool", tmp_path / "runs", tmp_path / "ledger.jsonl",
                            analyze=functools.partial(ie.analyze_offline, suricata=recorded_suricata,
                                                      zeek=recorded_zeek, zeek_state=READY, state_dir=tmp_path),
                            disk_free=lambda p: 100 * 1024**3, encryption_gate=ENCRYPTED,
                            own_producer=True)
    pl.start(c, ADAPTER, popen=FakePopen(), args_builder=lambda *a: ["dumpcap"])
    assert pl.origin == "lab_live"
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    pl.stop("x")
    pl.tick()
    final = [e for e in pl.ledger.entries() if e["event"] == "analysis"][-1]
    assert final["status"] == "failed" and final["error_code"] == "live_origin_not_accepted"
    assert (pl.dirs["retained"] / "chunk-000001.pcap").exists()
    assert not (tmp_path / "runs").exists() or not any((tmp_path / "runs").iterdir())


def test_quota_stops_the_producer_and_never_deletes_unanalysed_chunks(tmp_path):
    pl, fake = started(tmp_path)
    pl.analysis_paused = True
    pl.budget = None
    raw = fixture_bytes(tmp_path)
    pl.policy = cp.SpoolPolicy(quota_bytes=len(raw) * 2, retention_s=3600, snaplen=512, seconds=600)
    pl._process = lambda: None  # analysis is stalled: the queue only grows
    for n in range(1, 4):
        ring(pl.dirs["incoming"], n, raw if n < 3 else raw[:24])
        pl.tick()
    assert pl.state == "stopped" and pl.stop_reason == "quota_exhausted" and fake.proc.terminated
    assert len(list(pl.dirs["sealed"].glob("chunk-*.pcap"))) >= 2
    assert not any(e["event"] == "deleted" and e["reason"] != "empty_chunk" for e in pl.ledger.entries())


def test_disk_floor_and_start_reserve(tmp_path):
    _, c = consent(tmp_path)
    with pytest.raises(cp.PipelineError, match="disk_reserve"):
        pipeline(tmp_path, disk_free=lambda p: cp.DISK_FLOOR).start(c, ADAPTER, popen=FakePopen(),
                                                                     args_builder=lambda *a: ["dumpcap"])
    free = [100 * 1024**3]
    pl, fake = started(sub(tmp_path, "x"),
                       disk_free=lambda p: free[0])
    free[0] = cp.DISK_FLOOR - 1
    pl.tick()
    assert pl.stop_reason == "disk_reserve" and fake.proc.terminated


def test_resource_pressure_stops_capture_pauses_analysis_and_resumes(tmp_path):
    pressure = [False]

    def budget():
        if pressure[0]:
            raise RuntimeError("Windows bellek rezervi azaldı.")

    with pytest.raises(cp.PipelineError, match="resource_pressure"):
        pressure[0] = True
        _, c = consent(tmp_path)
        pipeline(tmp_path, budget=budget).start(c, ADAPTER, popen=FakePopen(), args_builder=lambda *a: ["d"])
    pressure[0] = False
    pl, fake = started(sub(tmp_path, "r"), budget=budget)
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    ring(pl.dirs["incoming"], 2, b"")
    pressure[0] = True
    pl.tick()
    assert pl.stop_reason == "resource_pressure" and pl.analysis_paused and fake.proc.terminated
    assert not any(e["event"] == "analysis" for e in pl.ledger.entries())
    assert len(list(pl.dirs["sealed"].glob("chunk-*.pcap"))) >= 1  # sealed, waiting, not deleted
    pressure[0] = False
    pl.tick()
    assert any(e["event"] == "analysis" and e["status"] == "analysed" for e in pl.ledger.entries())


def test_retention_expiry_deletes_with_a_ledger_entry_never_silently(tmp_path):
    now = [time.time()]
    pl, _ = started(tmp_path, clock=lambda: now[0])
    pl.analysis_paused = True
    (pl.dirs["incoming"] / "junk.bin").write_bytes(b"x" * 10)
    pl.tick()  # quarantined
    q = next(pl.dirs["quarantine"].iterdir())
    assert q.exists()
    now[0] += pl.policy.retention_s + 1
    pl.tick()
    assert not q.exists()
    deleted = [e for e in pl.ledger.entries() if e["event"] == "deleted"]
    assert deleted and deleted[-1]["reason"] == "retention_expired_unanalysed"


def test_secure_delete_zeroes_and_refuses_links(tmp_path):
    import _winapi

    f = tmp_path / "a.pcap"
    f.write_bytes(b"\xff" * 5000)
    cp.secure_delete(f)
    assert not f.exists()
    (tmp_path / "d").mkdir()
    _winapi.CreateJunction(str(tmp_path / "d"), str(tmp_path / "j"))
    with pytest.raises(cp.PipelineError, match="unsafe_path"):
        cp.secure_delete(tmp_path / "j")
    assert (tmp_path / "d").is_dir()


def test_clean_restart_recovers_sealed_queue_and_status_counts(tmp_path):
    pl, _ = started(tmp_path)
    raw = fixture_bytes(tmp_path)
    ring(pl.dirs["incoming"], 1, raw)
    ring(pl.dirs["incoming"], 2, raw[:24] + records(raw)[1][0])  # still open when the process dies
    pl._process = lambda: None  # analysis never gets to run
    pl.tick()  # chunk 1 sealed, not analysed; then the process "crashes" (no stop, no finalize)
    ledger = tmp_path / "profile" / "pcap-spool-ledger.jsonl"
    summary = cp.ledger_summary(ledger)
    assert summary["sealed"] == 1 and summary["pending"] == 1
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write('{"event": "analysis", "seq"')  # torn line from the crash

    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    restarted = pipeline(tmp_path, sink=store.add_run)
    assert restarted.recover() == [pl.session_id]
    assert restarted.state == "stopped" and restarted.stop_reason == "recovered_after_restart"
    restarted.tick()
    summary = cp.ledger_summary(ledger)
    assert summary["sealed"] == 2 and summary["pending"] == 0 and summary["analysed"] == 2
    assert summary["last_chunk"]["status"] == "analysed"
    assert {e["seq"] for e in cp.Ledger(ledger).entries() if e["event"] == "sealed"} == {1, 2}
    assert restarted.finalize() == {"clean": True, "remaining": []}
    assert not (tmp_path / "profile" / "pcap-spool" / pl.session_id).exists()
    assert pipeline(tmp_path).recover() == []


def test_ledger_refuses_unknown_fields():
    with pytest.raises(ValueError):
        cp.Ledger(Path(os.environ.get("TEMP", ".")) / f"l-{os.getpid()}.jsonl").append({"event": "x", "payload": "aa"})


# ------------------------------------------------------------------ Phase 4C: Zeek-only completion of partial chunks


def counting(fn, calls):
    def wrapped(*a, **k):
        calls.append(1)
        return fn(*a, **k)
    return wrapped


def broken_zeek(*a, **k):
    raise RuntimeError("zeek down")


def partial_pipeline(tmp_path, store, *, complete=None, zeek_ready=lambda: True, suricata_calls=None, audit=None):
    """A pipeline whose first pass publishes Suricata only (Zeek fails), with Zeek completion wired."""
    suri = counting(recorded_suricata, suricata_calls if suricata_calls is not None else [])
    analyze = functools.partial(ie.analyze_offline, suricata=suri, zeek=broken_zeek, zeek_state=READY,
                                state_dir=tmp_path)
    pl, _ = started(tmp_path, sink=store.add_run, analyze=analyze, audit=audit)
    pl.complete, pl.zeek_ready = complete, zeek_ready
    return pl


def soc_counts(store):
    """Counters for the runs this profile's engines published (the store also loads packaged baseline runs)."""
    mine = {json.loads((d / "manifest.json").read_text())["run_id"]
            for d in (store.engine_runs_dir.iterdir() if store.engine_runs_dir.is_dir() else ())}
    runs = [r for r in store.unified_summary()["runs"] if r["run_id"] in mine]
    return {"runs": len(runs), "records": [r["records"] for r in runs],
            "signals": sum(r["signals"]["total"] for r in runs), "incidents": len(store.incidents_by_id),
            "duplicate_event_ids": sum(r["duplicate_event_ids"] for r in runs)}


def test_zeek_completion_adds_zeek_to_the_same_run_without_rerunning_suricata(tmp_path):
    # Reference: the same chunk analysed by both engines in one pass.
    ref_store = LocalSocStore(sub(tmp_path, "ref") / "profile", tmp_path / "ref" / "root", _make_users())
    ref, _ = started(tmp_path / "ref", sink=ref_store.add_run)
    ring(ref.dirs["incoming"], 1, fixture_bytes(tmp_path))
    ref.stop("x")
    ref.tick()
    reference = soc_counts(ref_store)

    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    suri_calls, zeek_calls = [], []
    complete = functools.partial(ie.complete_zeek, zeek=counting(recorded_zeek, zeek_calls), zeek_state=READY,
                                 state_dir=tmp_path)
    pl = partial_pipeline(tmp_path, store, complete=None, suricata_calls=suri_calls)
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    pl.stop("x")
    pl.tick()
    first = next(e for e in pl.ledger.entries() if e["event"] == "analysis")
    assert first["status"] == "partial"
    assert soc_counts(store)["records"] == [{"total": 13, "suricata": 13, "zeek": 0}]  # Suricata result is kept

    pl.complete = complete
    pl.tick()
    done = [e for e in pl.ledger.entries() if e["event"] == "analysis" and e.get("engine") == "zeek"]
    assert len(done) == 1 and done[0]["status"] == "analysed" and done[0]["run_id"] == first["run_id"]
    assert done[0]["engines"]["suricata"]["status"] == "succeeded"
    assert done[0]["engines"]["zeek"]["status"] == "succeeded"
    assert len(suri_calls) == 1 and len(zeek_calls) == 1  # Suricata never ran again
    after = soc_counts(store)
    assert after == reference  # same records, signals and incidents as one two-engine pass; nothing doubled
    assert after["records"] == [{"total": 24, "suricata": 13, "zeek": 11}] and after["duplicate_event_ids"] == 0
    manifest = json.loads((ie.run_dir_for(pl.runs_dir, first["run_id"]) / "manifest.json").read_text())
    assert manifest["unified"]["zeek_completion"]["suricata_rerun"] is False
    assert any(e["event"] == "deleted" and e["reason"] == "analysed" and e["seq"] == 1 for e in pl.ledger.entries())

    pl.tick()  # nothing left to complete; no second Zeek pass
    assert len(zeek_calls) == 1
    summary = cp.ledger_summary(tmp_path / "profile" / "pcap-spool-ledger.jsonl")
    assert summary["partial"] == 0 and summary["zeek_completed"] == 1 and summary["analysed"] == 0
    assert pl.finalize() == {"clean": True, "remaining": []}
    reloaded = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    assert soc_counts(reloaded) == reference  # a restart reads the completed run once


def test_zeek_completion_failures_are_bounded_and_never_lose_the_suricata_result(tmp_path):
    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    audit, zeek_calls = [], []
    complete = functools.partial(ie.complete_zeek, zeek=counting(broken_zeek, zeek_calls), zeek_state=READY,
                                 state_dir=tmp_path)
    ready = [False]
    pl = partial_pipeline(tmp_path, store, complete=complete, zeek_ready=lambda: ready[0],
                          audit=lambda a, d: audit.append(a))
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    pl.stop("x")
    pl.tick()
    pl.tick()
    assert zeek_calls == []  # Zeek not ready (memory gate, Docker): no attempt is spent
    ready[0] = True
    for _ in range(cp.MAX_ATTEMPTS + 2):
        pl.tick()
    assert len(zeek_calls) == cp.MAX_ATTEMPTS
    fails = [e for e in pl.ledger.entries() if e["event"] == "analysis_attempt_failed" and e.get("engine") == "zeek"]
    assert [f["attempt"] for f in fails] == [1, 2, 3] and {f["error_code"] for f in fails} == {"RuntimeError"}
    assert "capture.spool_zeek_retry_exhausted" in audit
    assert soc_counts(store)["records"] == [{"total": 13, "suricata": 13, "zeek": 0}]
    run_id = next(e for e in pl.ledger.entries() if e["event"] == "analysis")["run_id"]
    manifest = json.loads((ie.run_dir_for(pl.runs_dir, run_id) / "manifest.json").read_text())
    assert manifest["engines"]["suricata"]["status"] == "succeeded"
    assert manifest["engines"]["zeek"]["status"] == "failed" and manifest["engines"]["zeek"]["completion_attempts"] == 3
    assert not (ie.run_dir_for(pl.runs_dir, run_id) / "zeek").exists()
    assert (pl.dirs["retained"] / "chunk-000001.pcap").exists()  # kept until retention, never silently removed
    assert cp.ledger_summary(tmp_path / "profile" / "pcap-spool-ledger.jsonl")["partial"] == 1


def test_zeek_completion_rehashes_the_retained_chunk_and_retention_still_applies(tmp_path):
    now = [time.time()]
    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    zeek_calls = []
    complete = functools.partial(ie.complete_zeek, zeek=counting(recorded_zeek, zeek_calls), zeek_state=READY,
                                 state_dir=tmp_path)
    suri = functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=broken_zeek, zeek_state=READY,
                             state_dir=tmp_path)
    pl, _ = started(tmp_path, sink=store.add_run, analyze=suri, clock=lambda: now[0])
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    ring(pl.dirs["incoming"], 2, fixture_bytes(tmp_path)[:24] + records(fixture_bytes(tmp_path))[1][0])
    pl.stop("x")
    pl.tick()
    kept = pl.dirs["retained"] / "chunk-000001.pcap"
    os.chmod(kept, 0o600)
    kept.write_bytes(kept.read_bytes()[:-1] + b"\x00")  # changed after the Suricata pass
    pl.complete, pl.zeek_ready = complete, (lambda: True)
    pl.tick()
    assert zeek_calls == [1]  # only the untouched chunk 2 was completed
    q = [e for e in pl.ledger.entries() if e["event"] == "quarantined"]
    assert q and q[-1]["reason"] == "integrity_mismatch" and q[-1]["seq"] == 1

    # A partial chunk that is never completed is still removed when its retention expires.
    pl2 = partial_pipeline(sub(tmp_path, "b"), store, complete=complete, zeek_ready=lambda: False)
    pl2.clock = lambda: now[0]
    ring(pl2.dirs["incoming"], 1, fixture_bytes(tmp_path))
    pl2.stop("x")
    pl2.tick()
    assert (pl2.dirs["retained"] / "chunk-000001.pcap").exists()
    # Retention compares the fake clock with the real file mtime: advance from now, not from the test's start.
    now[0] = time.time() + pl2.policy.retention_s + 1
    pl2.tick()
    assert not (pl2.dirs["retained"] / "chunk-000001.pcap").exists()
    assert pl2.ledger.entries()[-1]["reason"] == "retention_expired_retained"


def test_zeek_completion_is_off_unless_wired(tmp_path):
    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    pl = partial_pipeline(tmp_path, store)  # complete=None: the default never reaches an engine
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    pl.stop("x")
    pl.tick()
    pl.tick()
    assert not any(e.get("engine") == "zeek" for e in pl.ledger.entries())
    assert cp.CapturePipeline(tmp_path / "x", tmp_path / "y", tmp_path / "z.jsonl").complete is None


def test_raw_spool_is_lab_loopback_only_until_live_acceptance(tmp_path):
    wifi = {"id": "wifi-1", "lab": False, "ready": True, "device": r"\Device\NPF_{x}", "addresses": frozenset()}
    store = cp.SpoolConsentStore(tmp_path / "c.json")
    status, created = store.create(BODY | {"interface": "wifi-1"}, ADMIN, [ADAPTER, wifi])
    assert status == 201  # a consent can be recorded, but the pipeline still refuses to capture from it
    c = store.redeem(created["token"], "wifi-1")
    fake = FakePopen()
    with pytest.raises(cp.PipelineError, match="physical_capture_not_accepted"):
        pipeline(tmp_path).start(c, wifi, popen=fake, args_builder=lambda *a: ["dumpcap"])
    with pytest.raises(cp.PipelineError, match="physical_capture_not_accepted"):  # a forged "lab" flag alone fails
        pipeline(tmp_path).start(c, wifi | {"lab": True}, popen=fake, args_builder=lambda *a: ["dumpcap"])
    assert fake.calls == [] and not (tmp_path / "profile" / "pcap-spool" / c["sessionId"]).exists()
