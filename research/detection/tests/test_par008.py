"""Offline Windows lifecycle, packaging and loopback-only HTTP acceptance."""

import hashlib
import http.client
import json
import subprocess
import sys
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from importlib import import_module
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[3]
LIVE = ROOT / "deploy/professional-live"
T0 = 1_700_000_000
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")


@pytest.fixture
def win(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    for path in (ROOT / "deploy/professor-demo", LIVE):
        monkeypatch.syspath_prepend(str(path))
    return SimpleNamespace(
        cap=import_module("capture"),
        quality=import_module("capture_quality"),
        views=import_module("runtime_contracts"),
        ids=import_module("live_ids"),
        engine=import_module("live_alerts"),
        kit=import_module("ids_testkit"),
        lab=import_module("test_virtual_lab"),
        ledger=import_module("live_measurement"),
        build=import_module("build"),
        server=import_module("server"),
    )


def test_package_from_empty_directory(win: SimpleNamespace, tmp_path: Path) -> None:
    stage = tmp_path / "stage"
    app = stage / "app"
    app.mkdir(parents=True)
    win.build.stage_runtime(app)
    target = tmp_path / "backend.zip"
    expanded = tmp_path / "expanded"
    result = win.build.archive(stage, target, expanded)
    with ZipFile(target) as archive:
        manifest = json.loads(archive.read(win.build.MANIFEST))
    # AI-03: the shadow process computes its windows with the reviewed research files themselves.
    extractor = {f"research/ai/{name}" for name in win.build.SHADOW_EXTRACTOR}
    assert extractor == {f"research/ai/{n}.py" for n in ("fast", "features", "features2")}
    # B18: the file that judges the Zeek connection log is the reviewed one of the ingest service.
    assert win.build.ZEEK_SOURCE.name == "zeek_source.py"
    copied = {"windows_budget.py", win.build.ZEEK_SOURCE.name}
    expected = set(win.build.RUNTIME_MODULES) | copied | extractor
    assert {"capture_quality.py", "runtime_contracts.py"} <= expected
    assert set(manifest) == {"app/" + f for f in expected}
    assert result["files"] == len(expected)
    assert result["policy"]["pcaps"] == []
    for name in expected:
        assert manifest["app/" + name] == hashlib.sha256((app / name).read_bytes()).hexdigest()
    # Isolated interpreter, no PYTHONPATH, site packages, editable installation or source fallback.
    code = """
import sys, pathlib, importlib, json
root = pathlib.Path.cwd().resolve()
sys.path.insert(0, str(root))
for file in sorted(root.glob("*.py")):
    module = importlib.import_module(file.stem)
    if pathlib.Path(module.__file__).resolve() != file:
        raise RuntimeError(file.name)
from capture import Capture
print(json.dumps(Capture().quality_snapshot()))
"""
    completed = subprocess.run(  # noqa: S603
        [sys.executable, "-I", "-S", "-B", "-c", code],
        cwd=expanded / "app",
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert json.loads(completed.stdout)["phase"] == "idle"
    with pytest.raises(ValueError, match="invalid_runtime_module"):
        win.build.stage_runtime(app)


def test_packaging_fails_before_partial_copy(
    win: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(win.build, "RUNTIME_MODULES", ("capture.py", "absent_module.py"))
    with pytest.raises(ValueError, match="invalid_runtime_module"):
        win.build.stage_runtime(tmp_path)
    assert not list(tmp_path.iterdir())


def execute(win: SimpleNamespace, capture: Any, data: bytes, exit_code: int = 0) -> Any:
    capture.adapters = [win.lab.LAB]
    consent = win.lab.body() | {
        "id": "local",
        "sessionId": "fixture",
        "grantedSeconds": 20,
        "maxPackets": 5000,
    }
    with (
        patch("capture.discover", return_value=[win.lab.LAB]),
        patch("capture.subprocess.Popen") as spawn,
    ):
        proc = win.lab._fake(spawn, data)
        proc.wait.return_value = exit_code
        capture.start(win.cap.LAB_ADAPTER_ID, consent=consent)
        capture.worker.join(5)
    assert not capture.worker.is_alive()
    assert proc.stdout.closed
    assert capture.proc is None
    assert capture.job is None
    return proc


def test_runtime_real_counters_and_reset(
    win: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    capture = win.cap.Capture(flow_features=True)
    capture.ids_sink = win.engine.AlertEngine(None).ingest
    monkeypatch.setattr(win.ids, "MAX_STATE_ITEMS", 25)
    execute(win, capture, win.lab.null_pcap(win.lab.lab_scan(T0)))
    quality = capture.quality_snapshot()
    status = capture.status()
    assert quality["phase"] == "stopped"
    assert quality["source"] == "lab_live"
    assert quality["physicalVerification"] == "not_verified"
    assert "captureLoss" not in status
    assert quality["captureLoss"]["kernelDropped"] is None
    assert quality["captureLoss"]["interfaceDropped"] is None
    assert (
        quality["captureLoss"]["flowTableEvicted"]
        == status["capacityTelemetry"]["flowTableEvicted"]
    )
    assert quality["sample"]["counters"]["idsCapacityEvents"] == status["liveIds"]["capacityEvents"]
    assert quality["sample"]["counters"]["idsCapacityEvents"] > 0
    assert quality["sample"]["lastDataAt"] is not None
    assert quality["health"] == "stale"
    quality["sample"]["counters"]["idsErrors"] = 99
    assert capture.quality_snapshot()["sample"]["counters"]["idsErrors"] == 0
    execute(win, capture, win.lab.null_pcap([]))
    later = capture.quality_snapshot()
    assert later["sample"]["counters"]["idsCapacityEvents"] == 0
    assert later["sample"]["lastDataAt"] is None
    assert later["sample"]["resets"] == []
    assert later["source"] == "lab_live"


@pytest.mark.parametrize(("data", "code", "errors"), [(b"bad", 0, 1), (None, 7, 0)])
def test_process_and_framing_failures(
    win: SimpleNamespace, data: bytes | None, code: int, errors: int
) -> None:
    capture = win.cap.Capture()
    execute(win, capture, data or win.lab.null_pcap([]), code)
    quality = capture.quality_snapshot()
    assert quality["phase"] == "failed"
    assert quality["coverageUncertain"]
    assert quality["sample"]["counters"]["parseErrors"] == errors
    assert quality["sample"]["counters"]["idsErrors"] is None
    assert quality["captureLoss"] is None


def test_setup_failure_finalizes_session(win: SimpleNamespace) -> None:
    capture = win.cap.Capture()
    capture.session_sink = Mock()
    with patch.object(capture, "_prepare_capture", side_effect=RuntimeError("private")):
        execute(win, capture, b"")
    capture.session_sink.assert_called_once()
    assert capture.status()["reason"] == "capture_worker_failed"
    assert capture.quality_snapshot()["health"] == "failed"


def test_thread_failure_releases_process(win: SimpleNamespace) -> None:
    capture = win.cap.Capture()
    capture.adapters = [win.lab.LAB]
    consent = win.lab.body() | {
        "id": "local",
        "sessionId": "fixture",
        "grantedSeconds": 20,
        "maxPackets": 5000,
    }
    with (
        patch("capture.discover", return_value=[win.lab.LAB]),
        patch("capture.subprocess.Popen") as spawn,
        patch("threading.Thread.start", side_effect=RuntimeError("thread")),
    ):
        proc = win.lab._fake(spawn, b"")
        with pytest.raises(win.cap.CaptureError, match="capture_worker_unavailable"):
            capture.start(win.cap.LAB_ADAPTER_ID, consent=consent)
    proc.kill.assert_called_once()
    assert proc.stdout.closed
    assert capture.proc is None
    assert capture.quality_snapshot()["health"] == "failed"


def test_ids_error_survives_final_sample(win: SimpleNamespace) -> None:
    capture = win.cap.Capture()
    capture.ids_sink = win.engine.AlertEngine(None).ingest
    with patch.object(win.ids.LiveIdsPipeline, "finish", side_effect=RuntimeError("private")):
        execute(win, capture, win.lab.null_pcap([]))
    sample = capture.quality_snapshot()["sample"]
    assert sample["counters"]["idsErrors"] == capture.status()["liveIds"]["errors"] == 1
    assert "idsErrors" in sample["increased"]
    assert "private" not in json.dumps(sample)


def test_provider_gaps_stale_and_terminal_freeze(win: SimpleNamespace) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    now = start
    provider = Mock(return_value={"liveIds": {"errors": 0}})
    monitor = win.quality.RuntimeQuality(provider, clock=lambda: now)
    monitor.start("lab_live")
    monitor.tick("starting")
    assert monitor.snapshot()["health"] == "unknown"
    now += timedelta(seconds=6)
    monitor.tick("running")
    assert monitor.snapshot()["health"] == "stale"
    provider.side_effect = OSError("private")
    monitor.tick("running")
    unavailable = monitor.snapshot()
    assert unavailable["sample"] is None
    assert unavailable["providerFailures"] == 1
    assert unavailable["health"] == "unavailable"
    assert "private" not in json.dumps(unavailable)
    provider.side_effect = None
    provider.return_value = {"liveIds": {"errors": 3, "lastPacketAt": now.isoformat()}}
    monitor.tick("running")
    assert monitor.snapshot()["sample"]["deltas"]["idsErrors"] is None
    assert monitor.snapshot()["health"] == "partial"
    now += timedelta(seconds=1)
    provider.return_value["liveIds"]["errors"] = 0
    monitor.tick("stopped")
    last = monitor.snapshot()
    assert last["sample"]["resets"] == ["idsErrors"]
    assert last["coverageUncertain"]
    assert last["health"] == "degraded"
    monitor.tick("running")
    assert monitor.snapshot() == last


def test_v3_interrupted_session_and_preview(win: SimpleNamespace, tmp_path: Path) -> None:
    ledger = win.ledger.BenignLedger("mixed")
    for stamp in (T0, T0 + 10, T0 + 3600):
        ledger.packet(stamp)
    ledger.interrupt()
    consent = {"id": "c", "sessionId": "s", "sessions": [{"startedAt": "t"}]}
    report = ledger.report(consent, stop_reason="capture_failed", packets=3)
    store = win.ledger.ValidationStore(tmp_path)
    store.save(report)
    assert report["observedSeconds"] == 3600
    name = "portscan_behavior"
    assert store.aggregate()["detectors"][name]["benign"]["hours"] is None
    assert store.public_report("s")["schema"] == "agnobet-benign-ledger-v2"
    view = win.views.measurement_v3(report, name)
    assert view["observedSeconds"] is None
    assert view["candidateEpisodes"] is None
    assert view["evaluableWindowSeconds"] == 30
    assert view["confirmedFalseAlerts"] is None
    assert view["label"] == "assumed_benign"
    assert "rows" not in view
    for version in ("v1", "v2"):
        with pytest.raises(ValueError, match="requires_v3"):
            win.views.measurement_v3({"schema": "agnobet-benign-ledger-" + version}, name)
    with pytest.raises(ValueError, match="unexpected_model_state"):
        win.views.research_model_v1({"status": "active"})


@pytest.fixture
def local(
    win: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[SimpleNamespace]:
    srv = win.server
    app = tmp_path / "app"
    samples = app / "showcase"
    samples.mkdir(parents=True)
    profile = tmp_path / "profile"
    profile.mkdir()
    monkeypatch.setattr(srv, "ROOT", app)
    monkeypatch.setattr(srv, "API_PORT", 0)
    monkeypatch.setattr(srv.ids_engines, "health", lambda: {"engines": {}})
    cases: dict[str, Any] = {}
    monkeypatch.setattr(srv, "showcase_catalog", lambda: {"cases": cases})
    server = srv.LabServer(profile)
    monkeypatch.setattr(
        server.spool, "npcap_gate", lambda: {"state": "FAIL", "reasons": ["fixture_absent"]}
    )
    port = server.server_address[1]
    monkeypatch.setattr(srv, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
    )
    thread.start()

    def request(
        route: str, token: str = "", body: dict[str, Any] | None = None, csrf: str = ""
    ) -> tuple[int, Any, str]:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        headers = {
            "Host": srv.API_HOST,
            "Cookie": token,
            "Origin": srv.WEB_ORIGIN,
            "X-CSRF-Token": csrf,
            "Content-Type": "application/json",
        }
        try:
            data = json.dumps(body).encode() if body is not None else None
            conn.request("POST" if body is not None else "GET", "/api/v1" + route, data, headers)
            response = conn.getresponse()
            raw = response.read()
            cookie = (response.getheader("Set-Cookie") or "").split(";", 1)[0]
            return response.status, json.loads(raw) if raw else None, cookie
        finally:
            conn.close()

    def login(role: str) -> tuple[str, str]:
        code, session, token = request(
            "/auth/login", body={"username": role, "password": server.credentials[role]}
        )
        assert code == 200
        return token, session["csrf_token"]

    def recording(rows: list[tuple[float, bytes]]) -> None:
        raw = win.kit.pcap_bytes(rows)
        (samples / "portscan.pcap").write_bytes(raw)
        cases["portscan"] = {"sha256": hashlib.sha256(raw).hexdigest(), "packets": len(rows)}

    try:
        yield SimpleNamespace(server=server, request=request, login=login, recording=recording)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
        assert not thread.is_alive()
        assert not server.guard_worker.is_alive()
        assert not server.spool_worker.is_alive()
        assert server.model_runtime.closed


def test_authorized_offline_chain_and_quality(local: SimpleNamespace, win: SimpleNamespace) -> None:
    req = local.request
    replay = "/windows/ids/replay"
    alerts = "/windows/ids/alerts"
    body = {"case": "portscan"}
    assert req(alerts)[0] == 401
    admin, csrf = local.login("admin")
    analyst, read_csrf = local.login("analyst")
    assert req(replay, analyst, body, read_csrf)[0] == 403
    assert req(replay, admin, body)[0] == 403
    records = win.kit.vertical_scan(start=T0)
    local.recording(records)
    code, result, _ = req(replay, admin, body, csrf)
    assert code == 200
    assert result["decisions"] == {"alerted": 1}
    assert result["source"] == "offline_replay"
    assert not result["liveCounted"]
    assert req(replay, admin, body, csrf)[1]["decisions"] == {"duplicate_evidence": 1}
    (incident_id,) = result["incidentIds"]
    path = f"/incidents/{incident_id}"
    assert req(path)[0] == 401
    before = req(path, analyst)[1]
    local.recording(win.kit.vertical_scan(start=T0 + 20))
    assert req(replay, admin, body, csrf)[1]["decisions"] == {"merged": 1}
    after = req(path, analyst)[1]
    assert after["id"] == before["id"]
    assert after["origin"] == "offline_replay"
    assert after["last_observed_at"] > before["last_observed_at"]
    assert len(after["signals"]) == 1
    assert req(alerts, analyst)[1]["items"][0]["occurrences"] == 2
    records.insert(30, (T0 - 10, records[0][1]))
    local.recording(records)
    degraded = req(replay, admin, body, csrf)[1]
    assert degraded["pipeline"]["timestampRegressions"] == 1
    assert degraded["decisions"] == {"abstained": 1}
    assert req(alerts, analyst)[1]["items"][0]["occurrences"] == 2
    for source in ("live", "lab_live"):
        assert req(f"{alerts}?source={source}", analyst)[1]["total"] == 0
    assert req("/auth/logout", admin, {}, csrf)[0] == 204
    assert req(replay, admin, body, csrf)[0] == 401


def test_idle_api_and_sse_keep_v1_without_sensor_or_models(
    local: SimpleNamespace, win: SimpleNamespace
) -> None:
    token, _ = local.login("analyst")
    req = local.request
    assert req("/ml/health", token)[1]["operational_inference"] == "disabled"
    assert req("/ml/models", token)[1]["items"] == []
    assert local.server.runtime_quality()["sample"] is None
    assert "captureLoss" not in req("/windows/live", token)[1]
    snapshot = req("/live/snapshot", token)[1]
    assert snapshot["contract"] == "agnobet.live.v1"
    assert "captureLoss" not in snapshot["session"]
    assert snapshot["authorization"]["npcap"] == "FAIL"
    conn = http.client.HTTPConnection("127.0.0.1", local.server.server_address[1], timeout=5)
    try:
        conn.request(
            "GET", "/api/v1/live/stream", headers={"Cookie": token, "Host": win.server.API_HOST}
        )
        response = conn.getresponse()
        assert response.status == 200
        assert response.readline().strip() == b"retry: 2000"
        assert not response.readline().strip()
        assert response.readline().strip() == b"event: snapshot"
        stream = json.loads(response.readline().removeprefix(b"data: "))
        assert stream.keys() == snapshot.keys()
        assert stream["session"].keys() == snapshot["session"].keys()
        assert stream["contract"] == snapshot["contract"]
    finally:
        conn.close()


def test_guard_tick_and_controlled_stop(local: SimpleNamespace, win: SimpleNamespace) -> None:
    capture = local.server.capture
    capture.adapters = [win.lab.LAB]
    consent = win.lab.body() | {
        "id": "local",
        "sessionId": "fixture",
        "grantedSeconds": 20,
        "maxPackets": 5000,
    }
    capture.session_sink = Mock()
    reached = threading.Event()
    stop = threading.Event()

    class ControlledStream(BytesIO):
        def read(self, n: int | None = -1) -> bytes:
            data = super().read(n)
            if not data:
                reached.set()
                stop.wait(5)
            return data

    with (
        patch("capture.discover", return_value=[win.lab.LAB]),
        patch("capture.subprocess.Popen") as spawn,
    ):
        proc = spawn.return_value
        proc.stdout = ControlledStream(win.lab.null_pcap(win.lab.lab_scan(T0)))
        proc.wait.return_value = 1
        proc.poll.side_effect = lambda: 1 if stop.is_set() else None
        proc.kill.side_effect = stop.set
        capture.start(win.cap.LAB_ADAPTER_ID, consent=consent)
        try:
            assert reached.wait(3)
            assert local.server.live_guard() is None
            active = local.server.runtime_quality()
            assert active["phase"] == "running"
            assert active["source"] == "lab_live"
            assert active["sample"]["counters"]["idsErrors"] == 0
        finally:
            capture.stop("server_shutdown")
            stop.set()
        capture.worker.join(5)
        assert not capture.worker.is_alive()
        assert local.server.runtime_quality()["phase"] == "stopped"
        assert capture.status()["reason"] == "server_shutdown"
        assert proc.stdout.closed
        capture.session_sink.assert_called_once()
    token, _ = local.login("analyst")
    for source, count in (("lab_live", 1), ("live", 0), ("offline_replay", 0)):
        result = local.request(f"/windows/ids/alerts?source={source}", token)[1]
        assert result["total"] == count


def test_fixture_previews(win: SimpleNamespace) -> None:
    contract = json.loads((Path(__file__).parent / "fixtures/par008.json").read_bytes())
    assert win.cap.Capture().quality_snapshot() == contract["idle"]
    assert win.views.research_model_v1(None) == contract["missingModel"]
    detail = {
        "artifact_verified": True,
        "research_only": True,
        "activated_at": None,
        "status": "experimental",
        "parity_status": "live_feature_schema_mismatch",
        "dataset_gates_passed": False,
    }
    assert win.views.research_model_v1(detail) == contract["researchModel"]
    ledger = win.ledger.BenignLedger("mixed")
    ledger.packet(T0)
    ledger.packet(T0 + 5)
    data = ledger.report(
        {"id": "c", "sessionId": "s", "sessions": [{"startedAt": "t"}]},
        stop_reason="fixture",
        packets=2,
    )
    assert win.views.measurement_v3(data, "portscan_behavior") == contract["measurement"]
    data["measurement"]["portscan_behavior"]["alertsCreated"] = -1
    with pytest.raises(ValueError, match="invalid_count"):
        win.views.measurement_v3(data, "portscan_behavior")


def replay(win: SimpleNamespace, rows: list[tuple[float, bytes]]) -> list[dict[str, Any]]:
    raw = win.kit.pcap_bytes(rows)
    evidence = {"inputSha256": hashlib.sha256(raw).hexdigest(), "fixture": "synthetic"}
    pipe = win.ids.run_replay(BytesIO(raw), mask=str, evidence=evidence)
    return list(pipe.signals)


def test_load_single_many_and_visibility(win: SimpleNamespace) -> None:
    fixtures = import_module("test_distributed_flood")
    one = replay(win, fixtures.flood(1, 3200, proto=6))
    assert [s["detector"] for s in one] == ["single_source_flood"]
    assert one[0]["metrics"]["natSourceCountUncertain"]
    many = sorted(fixtures.flood(32, 100, proto=6), key=lambda r: r[0])
    distributed = replay(win, many)
    assert [s["detector"] for s in distributed] == ["distributed_flood"]
    assert distributed[0]["metrics"]["spoofingOrNatUncertain"]
    assert distributed[0]["metrics"]["visibleSources"] == 32
    high_volume = [
        (
            T0 + i / 1000,
            win.kit.frame(
                "10.1.1.2", "10.1.1.1", 12345, 443, flags=win.kit.ACK, payload=b"x" * 400
            ),
        )
        for i in range(3200)
    ]
    assert replay(win, high_volume) == []
    # Identical SYN retransmissions do not constitute independently confirmed connections.
    repeated = [(T0 + i / 1000, one_frame) for i, one_frame in enumerate([many[0][1]] * 2000)]
    assert [s["detector"] for s in replay(win, repeated)] == ["single_source_flood"]


def test_reverse_direction_and_quality_matter(win: SimpleNamespace) -> None:
    fixtures = import_module("test_distributed_flood")
    inbound = sorted(fixtures.flood(32, 100), key=lambda r: r[0])
    requests = [
        (T0 - 1, win.kit.frame(fixtures.TARGET, f"198.51.0.{i + 1}", 80, 40000, proto=17))
        for i in range(32)
    ]
    assert replay(win, requests + inbound) == []
    (signal,) = replay(win, inbound)
    assert signal["detector"] == "distributed_flood"
    assert signal["dataQuality"]["status"] == "ok"
    # An observed timestamp regression is detectable, unlike a missing direction.
    inbound.insert(1500, (T0 - 10, inbound[0][1]))
    (degraded,) = replay(win, inbound)
    assert "timestamp_regression" in degraded["dataQuality"]["flags"]
    engine = win.engine.AlertEngine(None)
    assert engine.ingest(degraded)["decision"] == "abstained"
    assert not engine.alerts


def test_flood_rate_limits_and_merge(win: SimpleNamespace) -> None:
    fixtures = import_module("test_distributed_flood")
    (signal,) = replay(win, fixtures.flood(1, 2200, proto=6))
    now = [0.0]
    engine = win.engine.AlertEngine(None, clock=lambda: now[0])

    def ingest(i: int, key: str) -> str:
        event = signal | {"dedupKey": key, "evidence": {"windowSha256": f"{i:064x}"}}
        return str(engine.ingest(event)["decision"])

    assert ingest(1, "one") == "alerted"
    assert ingest(2, "one") == "merged"
    for index in range(3, 12):
        assert ingest(index, str(index)) == "alerted"
    assert ingest(12, "another") == "rate_limited"
    assert ingest(13, "one") == "merged"
    now[0] = 61.0
    assert ingest(14, "another") == "alerted"


def test_no_cross_session_or_gap_denominator(win: SimpleNamespace, tmp_path: Path) -> None:
    store = win.ledger.ValidationStore(tmp_path)
    for index in range(2):
        ledger = win.ledger.BenignLedger("mixed")
        ledger.packet(T0)
        ledger.packet(T0 + 60)
        if index:
            ledger.unavailable(["dns_anomaly"])
        report = ledger.report(
            {"id": "c", "sessionId": str(index), "sessions": [{"startedAt": "t"}]},
            stop_reason="fixture",
            packets=2,
        )
        store.save(report)
    out = store.aggregate()["detectors"]
    assert out["dns_anomaly"]["benign"]["hours"] is None
    assert out["portscan_behavior"]["benign"]["hours"] == round(120 / 3600, 4)
    assert out[win.ledger.DDOS]["benign"]["hours"] is None
    assert out["dns_anomaly"]["benign"]["falseAlarmsPerHour"] is None


def test_dropped_provider_field_never_becomes_zero(win: SimpleNamespace) -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    provider = Mock(return_value={"liveIds": {"errors": 7, "capacityEvents": 2}})
    monitor = win.quality.RuntimeQuality(provider, clock=lambda: now)
    monitor.start("lab_live")
    monitor.tick("running")
    now += timedelta(seconds=1)
    provider.return_value = {"liveIds": {"errors": 8}}
    monitor.tick("running")
    result = monitor.snapshot()
    assert result["sample"]["deltas"]["idsErrors"] == 1
    assert result["sample"]["deltas"]["idsCapacityEvents"] is None
    assert result["sample"]["counters"]["idsCapacityEvents"] is None
    assert result["coverageUncertain"]


def test_model_worker_pipes_close_on_timeout(win: SimpleNamespace) -> None:
    runtime = win.server.ModelRuntime()
    proc = Mock()
    proc.poll.return_value = None
    proc.wait.side_effect = subprocess.TimeoutExpired("synthetic", 2)
    runtime.process = proc
    with pytest.raises(subprocess.TimeoutExpired):
        runtime.close()
    proc.stdin.close.assert_called_once()
    proc.stdout.close.assert_called_once()
    assert runtime.closed
    assert runtime.process is None


def test_shutdown_after_guard_start_failure(
    win: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    profile = tmp_path / "profile"
    profile.mkdir()
    monkeypatch.setattr(win.server, "API_PORT", 0)
    real_start = threading.Thread.start
    workers = []

    def fail_second(thread: threading.Thread) -> None:
        workers.append(thread)
        if len(workers) == 2:
            raise RuntimeError("guard startup")
        real_start(thread)

    with (
        patch("threading.Thread.start", fail_second),
        pytest.raises(RuntimeError, match="guard startup"),
    ):
        win.server.LabServer(profile)
    assert not any(w.is_alive() for w in workers)


def test_denied_capture_never_initializes_monitor(win: SimpleNamespace) -> None:
    cap = win.cap.Capture()
    cap.adapters = [win.lab.LAB]
    with (
        patch("capture.discover", return_value=[win.lab.LAB]),
        patch("capture.subprocess.Popen") as spawn,
        pytest.raises(win.cap.CaptureError, match="lab_consent_required"),
    ):
        cap.start(win.cap.LAB_ADAPTER_ID)
    spawn.assert_not_called()
    assert cap.quality_snapshot()["phase"] == "idle"


@pytest.mark.parametrize(
    ("case", "packets", "expected", "alert_count"),
    [
        ("dos", 335, [], 0),
        ("ddos", 17033, ["single_source_flood"] * 2, 1),
        ("portscan", 2028, ["portscan_behavior"], 1),
    ],
)
def test_private_recordings_remain_offline(
    win: SimpleNamespace, case: str, packets: int, expected: list[str], alert_count: int
) -> None:
    directory = import_module("test_live_ids").REPLAY_INPUTS
    path = directory / f"{case}.pcap"
    if not path.is_file():
        pytest.skip(f"non-distributed CICIDS2017 {case} recording absent")
    policy = import_module("package_policy")
    digest = policy.sha256(path)
    assert policy.WITHHELD_PCAPS[digest] == (f"cicids2017-{case}", path.stat().st_size)
    engine = win.engine.AlertEngine(None)
    with path.open("rb") as stream:
        pipe = win.ids.run_replay(
            stream,
            mask=win.ids.hmac_mask(b"offline-fixture"),
            evidence={"case": case, "inputSha256": digest},
            sink=engine.ingest,
        )
    assert pipe.status()["packets"] == packets
    assert [signal["detector"] for signal in pipe.signals] == expected
    assert all(s["dataQuality"]["status"] == "ok" for s in pipe.signals)
    alerts = engine.summary()["alerts"]
    assert alerts["offline_replay"]["total"] == alert_count
    assert alerts["live"]["total"] == 0
    assert alerts["lab_live"]["total"] == 0


def test_capture_failure_marks_ledger_without_erasing_counts(
    win: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    capture = win.cap.Capture()
    capture.ids_sink = win.engine.AlertEngine(None).ingest
    ledger = win.ledger.BenignLedger("mixed", require_closed=True)
    prepare = capture._prepare_capture

    def with_ledger(addresses: Any) -> Any:
        capture.ledger = ledger
        return prepare(addresses)

    monkeypatch.setattr(capture, "_prepare_capture", with_ledger)
    execute(win, capture, win.lab.null_pcap(win.lab.lab_scan(T0)), exit_code=7)
    report = ledger.report(
        {"id": "c", "sessionId": "s", "sessions": [{"startedAt": "t"}]},
        stop_reason="capture_failed",
        packets=capture.packets,
    )
    m = report["measurement"]["portscan_behavior"]
    assert m["coverageInterrupted"]
    assert m["observedSeconds"] is None
    assert m["flaggedPerObservedHour"] is None
    assert m["alertsCreated"] == 1
    assert m["rawCandidates"] == 1


def test_failed_cleanup_closes_job_and_pipe(win: SimpleNamespace) -> None:
    capture = win.cap.Capture()
    capture.job = object()
    proc = Mock()
    proc.wait.side_effect = subprocess.TimeoutExpired("fixture", 3)
    with patch("capture.close_job") as close:
        assert not capture._release_process(proc)
    close.assert_called_once()
    assert capture.job is None
    proc.stdout.close.assert_called_once()
