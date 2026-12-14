"""Readiness separates the expected restricted mode from real faults; showcase staging is integrity-checked."""

from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import shutil
import threading

import pytest

import stage_showcase

PACKAGE = Path(os.environ.get(
    "AGNOBET_VERIFIED_PACKAGE",
    Path(os.environ.get("LOCALAPPDATA", "")) / "AgNobet" / "professional-soc-live"
    / "windows-claude-full-soc-20261208" / "extracted"))


@pytest.fixture()
def server(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    yield srv_mod, srv, port
    srv.shutdown()
    srv.server_close()
    srv.model_runtime.close()
    srv.capture.stop("test_done")


def _get(port, path):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", path, headers={"Host": f"127.0.0.1:{port}"})
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read())
    finally:
        conn.close()


def test_restricted_mode_is_ready_and_honest(server, monkeypatch):
    srv_mod, _, port = server
    monkeypatch.setattr(srv_mod, "showcase_catalog", lambda: None)
    status, body = _get(port, "/health/ready")
    assert status == 200
    assert body["status"] == "ready" and body["mode"] == "restricted"
    assert body["checks"]["database"] == {"status": "up", "kind": "local_json_store"}
    # This profile never uses Redis: it must not be reported as "up" nor as a failure.
    assert body["checks"]["redis"]["status"] == "not_used"
    for item in ("suricata_live_engine_blocked", "zeek_live_engine_blocked", "production_ids_blocked",
                 "offline_replay_catalog_unavailable"):
        assert item in body["restrictions"]
    # Phase 4J: the one release version (apps/web/package.json), never a path.
    import release_version
    assert body["version"] == release_version.source_version(Path(srv_mod.__file__).resolve().parents[2])
    # Unauthenticated probe exposes no paths or secrets.
    assert str(port) not in json.dumps(body) and "\\\\" not in json.dumps(body)


def test_unreadable_state_is_a_real_fault(server):
    _, srv, port = server
    srv.soc.state_load_error = True
    status, body = _get(port, "/health/ready")
    assert status == 503
    assert body["status"] == "not_ready" and body["checks"]["database"]["status"] == "down"


def test_corrupt_persisted_state_flags_load_error(tmp_path, monkeypatch):
    import server as srv_mod

    (tmp_path / "soc-state.json").write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    try:
        assert srv.soc.state_load_error is True
        assert srv.readiness()[0] == 503
    finally:
        srv.server_close()
        srv.model_runtime.close()


@pytest.mark.parametrize("name", ["soc-state.json", "audit-log.json"])
def test_unreadable_profile_file_is_preserved_before_overwrite(tmp_path, monkeypatch, name):
    """An analyst action after a corrupt load must not destroy the only copy of the unreadable file."""
    import server as srv_mod

    garbage = b"{ corrupt profile file"
    (tmp_path / name).write_bytes(garbage)
    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    monkeypatch.setattr(srv_mod, "SHOW_RECORDED_RUNS", True)    # these workflows act on the recorded runs
    srv = srv_mod.LabServer(tmp_path)
    try:
        assert srv.readiness()[0] == 503
        copies = sorted(tmp_path.glob(name.replace(".json", ".corrupt-*.json")))
        assert len(copies) == 1 and copies[0].read_bytes() == garbage
        assert srv.soc.preserved_corrupt_files == [copies[0].name]
        # The next write replaces the live file atomically; the preserved copy stays untouched.
        srv.soc.record_audit(actor_type="admin", actor_id="qa", action="qa.probe", outcome="success")
        incident = next(iter(srv.soc.incidents_by_id))
        srv.soc.incident_add_note(incident, {"client_request_id": "qa-corrupt", "body": "probe"},
                                  srv.soc.users_by_name["admin"])
        assert copies[0].read_bytes() == garbage
        assert json.loads((tmp_path / name).read_bytes())  # rewritten, valid JSON again
    finally:
        srv.server_close()
        srv.model_runtime.close()


def test_invalid_catalog_is_reported_not_hidden(server, monkeypatch):
    srv_mod, _, port = server

    def broken():
        raise srv_mod.ModelError("replay_manifest")

    monkeypatch.setattr(srv_mod, "showcase_catalog", broken)
    status, body = _get(port, "/health/ready")
    assert status == 200 and "offline_replay_catalog_invalid" in body["restrictions"]


def _fake_package(root):
    """A tiny package whose files are pinned by the digests computed here."""
    app = root / "app"
    (app / "showcase").mkdir(parents=True)
    files = {"showcase/portscan.pcap": b"p" * 10, "showcase/dos.pcap": b"d" * 10, "showcase/ddos.pcap": b"x" * 10,
             "showcase/portscan.json": b"{}", "showcase/portscan.txt": b"model"}
    index = {case: {"sha256": sha256(files[f"showcase/{case}.pcap"]).hexdigest()} for case in ("portscan", "dos", "ddos")}
    files["showcase/index.json"] = json.dumps(index).encode()
    files["eval.json"] = b"{}"
    for name, raw in files.items():
        (app / name).write_bytes(raw)
    manifest = {f"app/{name}": sha256(raw).hexdigest() for name, raw in files.items()}
    (root / "WINDOWS_LIVE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    pinned = {name.removeprefix("showcase/"): manifest[f"app/{name}"] for name in files if name.startswith("showcase/")}
    return pinned, ("eval.json", manifest["app/eval.json"])


def test_stage_rejects_pin_and_manifest_mismatch(tmp_path):
    pinned, evaluation = _fake_package(tmp_path)
    assert set(stage_showcase.verify_package(tmp_path, pinned, evaluation)) >= {"showcase/index.json", "eval.json"}
    (tmp_path / "app" / "showcase" / "dos.pcap").write_bytes(b"tampered!!")
    with pytest.raises(stage_showcase.StageError, match="manifest_mismatch"):
        stage_showcase.verify_package(tmp_path, pinned, evaluation)
    manifest = json.loads((tmp_path / "WINDOWS_LIVE_MANIFEST.json").read_text(encoding="utf-8"))
    manifest["app/showcase/dos.pcap"] = sha256(b"tampered!!").hexdigest()
    (tmp_path / "WINDOWS_LIVE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    # A consistently forged package still fails the digests pinned in code.
    with pytest.raises(stage_showcase.StageError, match="pin_mismatch"):
        stage_showcase.verify_package(tmp_path, pinned, evaluation)


@pytest.mark.skipif(not (PACKAGE / "WINDOWS_LIVE_MANIFEST.json").is_file(), reason="verified package not present")
def test_stage_real_package_and_replay_extended(tmp_path):
    import showcase

    target = stage_showcase.stage(PACKAGE, tmp_path)
    assert target == tmp_path / "showcase"
    data = showcase.catalog(tmp_path)
    assert set(data["cases"]) == {"portscan", "dos", "ddos", "ddos_friday_extended"}
    assert data["source"] == "research"
    with pytest.raises(stage_showcase.StageError, match="showcase_exists"):
        stage_showcase.stage(PACKAGE, tmp_path)
    result = showcase.replay("ddos_friday_extended", lambda _stage: None, root=tmp_path)
    assert result["source"] == "offline_replay" and result["alerts"] == 0
    assert result["socEvent"]["detectionSource"] == "offline_replay"
    shadow = result["ddosShadow"]
    assert shadow["warmupWindows"] == 12 and shadow["evaluatedWindows"] == 69
    assert shadow["aboveThresholdCandidates"] == 64 and round(shadow["maxScore"], 4) == 5.7293
    ddos = showcase.replay("ddos", lambda _stage: None, root=tmp_path)
    assert ddos["source"] == "offline_replay" and ddos["alerts"] == 0


def test_low_memory_refuses_replay_before_spawning_a_worker(server, monkeypatch):
    """The 2 GiB host reserve is enforced as-is: refusal is reported as model_resource_pressure, no worker starts."""
    import model_runtime
    import windows_budget

    srv_mod, srv, _ = server
    real = windows_budget.snapshot(srv.profile)
    low = windows_budget.Snapshot(ram=windows_budget.HOST_RESERVE + 50 * windows_budget.MIB, commit=real.commit,
                                  disk=real.disk, idle=real.idle, total=real.total)
    monkeypatch.setattr(srv_mod, "snapshot", lambda _profile: low)
    assert windows_budget.HOST_RESERVE == 2 * 1024**3 and model_runtime.MEMORY_MIB == 256  # gate not relaxed
    with pytest.raises(model_runtime.RuntimeFailure) as failure:
        srv.model_runtime.run({"replay": "ddos_friday_extended"}, srv.reserve)
    assert str(failure.value) == "model_resource_pressure" and failure.value.stage == "admission"
    assert srv.model_runtime.process is None and srv.model_runtime.state == "cold"
    with pytest.raises(ValueError, match="resource_pressure"):
        srv.reserve(64)  # IDS replay admission uses the same reserve
    ok = windows_budget.Snapshot(ram=windows_budget.HOST_RESERVE + 100 * windows_budget.MIB, commit=real.commit,
                                 disk=real.disk, idle=real.idle, total=real.total)
    monkeypatch.setattr(srv_mod, "snapshot", lambda _profile: ok)
    srv.reserve(64)  # 100 MiB above the reserve admits the 64 MiB IDS replay ...
    with pytest.raises(ValueError, match="resource_pressure"):
        srv.reserve(256)  # ... but not a cold 256 MiB model worker


# ------------------------------------------------------------------ not distributed excerpts (Phase 4J-R)
def _catalogue_without_excerpts(root):
    import showcase
    from pcap_features import FEATURES, SCHEMA

    directory = root / "showcase"
    directory.mkdir(parents=True)
    index = {case: {"sha256": "0" * 64, "packets": 1} for case in ("portscan", "dos", "ddos")}
    (directory / "index.json").write_text(json.dumps(index), encoding="utf-8")
    report = {"schema": SCHEMA, "live_eligible": False,
              "evaluation": {"test": {"macro_f1": 1.0},
                             "research_artifact": {"sha256": showcase.PIN, "feature_order": list(FEATURES)}}}
    (directory / "portscan.json").write_text(json.dumps(report), encoding="utf-8")
    return showcase


def test_catalogue_keeps_cases_whose_excerpt_is_not_distributed(tmp_path):
    showcase = _catalogue_without_excerpts(tmp_path)
    data = showcase.catalog(tmp_path)
    assert set(data["cases"]) == {"portscan", "dos", "ddos"}
    assert all(case["available"] is False and case["sha256"] == "0" * 64 for case in data["cases"].values())
    assert data["notDistributed"] == ["ddos", "dos", "portscan"]
    with pytest.raises(showcase.ModelError, match="replay_not_distributed"):
        showcase.replay("portscan", lambda _stage: None, root=tmp_path)


def test_readiness_names_the_not_distributed_excerpts(server, monkeypatch):
    srv_mod, _, port = server
    monkeypatch.setattr(srv_mod, "showcase_catalog", lambda: {"cases": {}, "notDistributed": ["portscan"]})
    status, body = _get(port, "/health/ready")
    assert status == 200 and body["status"] == "ready"
    assert "offline_replay_excerpts_not_distributed" in body["restrictions"]
    assert not any("distribut" in w for w in body.get("warnings", []))  # a design restriction, not a warning
