"""Native Windows Suricata 8.0.8: offline-only adapter, SOC integration and re-analysis deduplication.

Two kinds of tests live here and are named apart:
* ``test_recorded_*`` / ``test_adapter_*`` use the recorded 14 Nov 2026 container output or no engine at all.
* ``test_real_engine_*`` run the installed suricata.exe on the deterministic lab fixture PCAP and are skipped
  (never faked) when the pinned binary is absent.
"""

import json
import shutil
import subprocess
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

import pytest

import native_suricata as ns
import soc_engine
from soc_engine import LIVE_ORIGINS, SENSOR_SURICATA_ID, LocalSocStore
from test_soc_engine_and_api import _make_users

REFERENCE_RUN = soc_engine.REPO_ROOT / "data" / "runs" / "596049a42fd34173b3c3377437254190"
FIXTURE_SHA = "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c"


def _sid_signals(store):
    return [s for s in store.signals if s["rule"].startswith("suricata_sid_")]


def _copy_run(eve, root, name, ingested_at):
    run_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"agnobet:test:{name}"))
    run = root / "ids_runs" / run_id.replace("-", "")
    (run / "suricata").mkdir(parents=True)
    shutil.copyfile(eve, run / "suricata" / "eve.json")
    (run / "manifest.json").write_text(json.dumps({
        "run_id": run_id, "origin": "lab_simulation", "classification": "lab_fixture",
        "pcap": {"display_name": "agnobet-lab-fixture.pcap", "sha256": FIXTURE_SHA},
        "engines": {"suricata": {"version": "8.0.8", "status": "succeeded", "platform": "windows-native"},
                    "zeek": {"version": None, "status": "not_run"}},
        "ruleset": "agnobet-local-fixture-v1@sha256:502d69d60071", "analyzed_at": ingested_at,
        "started_at": ingested_at}), encoding="utf-8")
    return run_id


# ------------------------------------------------------------------ adapter guards (no engine)


@pytest.mark.parametrize("origin", ["live", "lab_live", "offline_replay", "live_capture", "external_feed"])
def test_adapter_refuses_any_live_or_external_origin(tmp_path, origin):
    with pytest.raises(ValueError, match="not offline"):
        ns.analyze(tmp_path / "x.pcap", tmp_path / "runs", origin=origin, classification="lab_fixture")
    assert not (tmp_path / "runs").exists()


def test_adapter_refuses_an_unpinned_binary_and_publishes_nothing(tmp_path):
    fake = tmp_path / "suricata.exe"
    fake.write_bytes(b"MZ not the verified engine")
    pcap = tmp_path / "x.pcap"
    pcap.write_bytes(b"\xd4\xc3\xb2\xa1")
    with pytest.raises(ns.NativeSuricataError) as err:
        ns.analyze(pcap, tmp_path / "runs", origin="lab_simulation", classification="lab_fixture", exe=fake)
    assert err.value.code == "suricata_binary_unverified"
    assert not (tmp_path / "runs").exists()


def test_adapter_rejects_malformed_eve_output(tmp_path):
    eve = tmp_path / "eve.json"
    eve.write_text('{"event_type": "flow"}\nnot json\n', encoding="utf-8")
    with pytest.raises(ns.NativeSuricataError) as err:
        ns._count_eve(eve)
    assert err.value.code == "suricata_eve_invalid_json"


# ------------------------------------------------------------------ Windows offline profile (no engine)

DOCKER_PINS = {  # scripts/v1_local_acceptance.py CONFIG_DIGESTS: the 4M (19 259 packet) acceptance reference
    "agnobet-overrides.yaml": "a3afd2a8a67ce5800418218d5e1d785f710f4639b3d114bcefdc0bb08185cf78",
    "rules/agnobet-fixture.rules": "502d69d60071ccc77e40a87be2b12beaeb6b360000e6d6aa45e0da04a8086c82",
}
STOCK_YAML = Path(r"C:\Program Files\Suricata\suricata.yaml")


def _profile():
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load((ns.PROFILE_DIR / ns.PROFILE_FILE).read_text(encoding="utf-8"))


def test_adapter_profile_files_match_their_pins():
    assert ns.verify_profile()["profile_sha256"] == ns.PROFILE_PINS[ns.PROFILE_FILE]


def test_adapter_docker_profile_is_untouched():
    for name, digest in DOCKER_PINS.items():
        assert ns._sha256(soc_engine.REPO_ROOT / "sensors" / "suricata" / name) == digest


@pytest.mark.parametrize("victim", [*ns.PROFILE_PINS, "rules"])
def test_adapter_refuses_an_edited_profile_file(tmp_path, victim):
    profile = tmp_path / "profile"
    shutil.copytree(ns.PROFILE_DIR, profile)
    rules = tmp_path / "agnobet-fixture.rules"
    shutil.copyfile(ns.RULES_FILE, rules)
    target = rules if victim == "rules" else profile / victim
    target.write_bytes(target.read_bytes() + b"\n# edited\n")
    with pytest.raises(ns.NativeSuricataError) as err:
        ns.verify_profile(profile, rules)
    assert err.value.code == "suricata_config_unverified"


def test_adapter_refuses_a_missing_profile_file(tmp_path):
    profile = tmp_path / "profile"
    shutil.copytree(ns.PROFILE_DIR, profile)
    (profile / "threshold.config").unlink()
    with pytest.raises(ns.NativeSuricataError) as err:
        ns.verify_profile(profile)
    assert err.value.code == "suricata_config_missing"


def test_adapter_command_is_offline_only(tmp_path):
    cmd = ns.command(Path("suricata.exe"), tmp_path / "x.pcap", tmp_path / "out")
    assert cmd[cmd.index("-r") + 1] == str(tmp_path / "x.pcap")
    assert not ns.LIVE_FLAGS.intersection(cmd) and "--include" not in cmd
    assert cmd[cmd.index("-c") + 1] == str(ns.PROFILE_DIR / ns.PROFILE_FILE)


def test_adapter_engine_messages_split_errors_and_warnings(tmp_path):
    log = tmp_path / "console.log"
    log.write_text("i: x\nW: suricata: setrlimit unavailable.\nE: rule-vars: Variable \"X\" is not defined\n",
                   encoding="utf-8")
    errors, warnings = ns.engine_messages(log)
    assert errors == ['E: rule-vars: Variable "X" is not defined']
    assert warnings == list(ns.BENIGN_WARNINGS)


def test_profile_keeps_every_variable_and_only_offline_outputs():
    prof = _profile()
    groups = prof["vars"]
    assert len(groups["address-groups"]) == 15 and len(groups["port-groups"]) == 12
    assert {"TEREDO_PORTS", "VXLAN_PORTS", "GENEVE_PORTS", "HTTP_PORTS", "SSH_PORTS"} <= set(groups["port-groups"])
    assert groups["address-groups"]["HOME_NET"] == "[10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7]"
    assert [next(iter(o)) for o in prof["outputs"]] == ["eve-log"]
    assert prof["outputs"][0]["eve-log"]["community-id"] is True
    assert prof["stats"]["enabled"] is False and prof["rule-files"] == []
    assert (prof["classification-file"], prof["reference-config-file"], prof["threshold-file"]) == \
           ("classification.config", "reference.config", "threshold.config")
    coverage = (ns.PROFILE_DIR / "validation" / "vars-coverage.rules").read_text(encoding="utf-8")
    for name in [*groups["address-groups"], *groups["port-groups"]]:
        assert f"${name} " in coverage


@pytest.mark.skipif(not STOCK_YAML.is_file(), reason="Suricata MSI not installed")
def test_profile_is_reproducible_from_the_verified_stock_config():
    import importlib.util

    spec = importlib.util.spec_from_file_location("build_profile", ns.PROFILE_DIR / "build_profile.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    if ns._sha256(STOCK_YAML) != build.STOCK["suricata.yaml"]:
        pytest.skip("installed suricata.yaml is not the verified 8.0.8 MSI file")
    yaml = pytest.importorskip("yaml")
    stock = yaml.safe_load(STOCK_YAML.read_text(encoding="utf-8"))
    derived = build.derive(STOCK_YAML.read_text(encoding="utf-8"))
    assert derived.encode("utf-8") == (ns.PROFILE_DIR / ns.PROFILE_FILE).read_bytes()
    prof = _profile()
    assert prof["vars"]["port-groups"] == stock["vars"]["port-groups"]          # no default port group dropped
    stock_addr = dict(stock["vars"]["address-groups"], HOME_NET=prof["vars"]["address-groups"]["HOME_NET"])
    assert prof["vars"]["address-groups"] == stock_addr
    for section in ("app-layer", "decoder", "flow", "stream", "detect", "defrag", "pcap-file"):
        assert prof[section] == stock[section]


# ------------------------------------------------------------------ SOC integration on recorded engine output


def test_recorded_zeek_not_run_gets_no_invented_version(tmp_path):
    _copy_run(REFERENCE_RUN / "suricata" / "eve.json", tmp_path, "suricata-only", "2026-12-09T18:00:00Z")
    run_dir = next((tmp_path / "ids_runs").iterdir())
    run_item, events = soc_engine._parse_run_events(run_dir)
    assert run_item["zeek_version"] is None and run_item["zeek_status"] == "not_run"
    assert run_item["suricata_version"] == "8.0.8" and len(events) == 13


def test_recorded_same_pcap_analysed_twice_is_one_alert_signal(tmp_path):
    """The recorded container run is loaded by every store; a second analysis of the same PCAP must not
    create a second alert signal or grow the incident."""
    baseline = LocalSocStore(tmp_path / "p0", tmp_path / "r0", _make_users())
    (tmp_path / "r1").mkdir()
    second = _copy_run(REFERENCE_RUN / "suricata" / "eve.json", tmp_path / "r1", "second-analysis",
                       "2026-12-09T18:00:00Z")
    store = LocalSocStore(tmp_path / "p1", tmp_path / "r1", _make_users())

    assert len(store.runs) == len(baseline.runs) + 1
    assert len(_sid_signals(baseline)) == len(_sid_signals(store)) == 1
    before, after = _sid_signals(baseline)[0], _sid_signals(store)[0]
    assert after["id"] == before["id"]                       # the single-run identity is unchanged
    assert second in after["run_ids"] and set(before["run_ids"]) < set(after["run_ids"])
    assert set(store.incidents_by_id) == set(baseline.incidents_by_id)
    assert {i: x["signal_count"] for i, x in store.incidents_by_id.items()} == \
           {i: x["signal_count"] for i, x in baseline.incidents_by_id.items()}
    assert {e["origin"] for e in store.events} == {"lab_simulation"}
    assert not any(e["origin"] in LIVE_ORIGINS for e in store.events)
    assert not any(s["origin"] in LIVE_ORIGINS for s in store.signals)


# ------------------------------------------------------------------ real native engine (skipped if absent)

EXE = ns.locate()
_installed = pytest.mark.skipif(
    EXE is None or ns._sha256(EXE) != ns.EXPECTED_EXE_SHA256,
    reason="pinned native Windows Suricata 8.0.8 is not installed; real-engine tests are skipped, not faked")


def real_engine(fn):
    """Starts the installed binary: runs only via run_real_engine_tests.py (root conftest guard)."""
    return pytest.mark.real_engine(_installed(fn))


@pytest.fixture(scope="module")
def native_run(tmp_path_factory):
    from agnobet_ingest.fixture import write_fixture

    work = tmp_path_factory.mktemp("native")
    pcap = work / "input" / "capture.pcap"
    pcap.parent.mkdir()
    write_fixture(pcap)
    before = pcap.read_bytes()
    root = work / "root"
    run_dir = ns.analyze(pcap, root / "ids_runs", origin="lab_simulation", classification="lab_fixture",
                         display_name="agnobet-lab-fixture.pcap")
    assert pcap.read_bytes() == before                       # the input is never modified
    return root, run_dir


def _records(eve):
    return [json.loads(line) for line in Path(eve).read_bytes().splitlines() if line.strip()]


def _utc(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%f%z").timestamp()


@real_engine
def test_real_engine_binary_is_the_pinned_release():
    identity = ns.verify(EXE)
    assert identity["version"] == "8.0.8" and identity["sha256"] == ns.EXPECTED_EXE_SHA256


def _config_test(cmd_head, rules, cwd):
    with tempfile.TemporaryDirectory() as logs:
        out = subprocess.run([*cmd_head, "-S", str(rules), "-T", "--init-errors-fatal", "-l", logs], cwd=cwd,
                             env=ns.engine_env(), capture_output=True, timeout=60)
    text = (out.stdout + out.stderr).decode("utf-8", "replace").splitlines()
    return out.returncode, [x for x in text if x.startswith(("E: ", "W: "))]


@real_engine
def test_real_engine_config_check_passes_without_errors_or_warnings():
    result = ns.check_config()
    assert result == {"exit_code": 0, "loaded": True, "errors": [], "warnings": []}


@real_engine
def test_real_engine_resolves_every_stock_variable_in_the_windows_profile():
    code, messages = _config_test([str(EXE), "-c", str(ns.PROFILE_DIR / ns.PROFILE_FILE)],
                                  ns.PROFILE_DIR / "validation" / "vars-coverage.rules", ns.PROFILE_DIR)
    assert (code, messages) == (0, [])


@real_engine
def test_real_engine_known_defect_docker_profile_drops_stock_variables():
    """Documents (does not fix) the Docker profile defect: its `vars` include replaces the stock node. The file is
    pinned to the 4M acceptance reference; when it is fixed and re-pinned, this test must be inverted."""
    code, messages = _config_test([str(EXE), "-c", str(EXE.parent / "suricata.yaml"), "--include",
                                   str(soc_engine.REPO_ROOT / "sensors" / "suricata" / "agnobet-overrides.yaml")],
                                  ns.PROFILE_DIR / "validation" / "vars-coverage.rules", ns.PROFILE_DIR)
    assert code != 0
    assert 'E: rule-vars: Variable "TEREDO_PORTS" is not defined in configuration file' in messages
    assert any('Variable "HTTP_SERVERS" is not defined' in m for m in messages)


@real_engine
def test_real_engine_refuses_an_edited_profile_before_starting(tmp_path):
    profile = tmp_path / "profile"
    shutil.copytree(ns.PROFILE_DIR, profile)
    with open(profile / ns.PROFILE_FILE, "a", encoding="utf-8") as fh:
        fh.write("\nstats:\n  enabled: yes\n")
    pcap = tmp_path / "x.pcap"
    pcap.write_bytes(b"\xd4\xc3\xb2\xa1")
    with pytest.raises(ns.NativeSuricataError) as err:
        ns.analyze(pcap, tmp_path / "runs", origin="lab_simulation", classification="lab_fixture",
                   profile_dir=profile)
    assert err.value.code == "suricata_config_unverified"
    assert not (tmp_path / "runs").exists()


@real_engine
def test_real_engine_manifest_is_offline_and_names_the_native_engine(native_run):
    _, run_dir = native_run
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["origin"] == "lab_simulation" and manifest["classification"] == "lab_fixture"
    assert manifest["pcap"]["sha256"] == FIXTURE_SHA
    assert manifest["ruleset"] == "agnobet-local-fixture-v1@sha256:502d69d60071"
    suri = manifest["engines"]["suricata"]
    assert suri["platform"] == "windows-native" and suri["version"] == "8.0.8" and suri["exit_code"] == 0
    assert suri["binary_sha256"] == ns.EXPECTED_EXE_SHA256 and suri["log_files"] == {"eve.json": 13}
    assert manifest["engines"]["zeek"]["status"] == "not_run"
    assert manifest["config"] == {"profile": "agnobet-suricata-windows-offline-v1",
                                  "profile_sha256": ns.PROFILE_PINS[ns.PROFILE_FILE],
                                  "rules_sha256": ns.RULES_SHA256,
                                  "engine_warnings": list(ns.BENIGN_WARNINGS)}
    errors, _ = ns.engine_messages(run_dir / "suricata-console.log")
    assert errors == []
    assert sorted(p.name for p in (run_dir / "suricata").iterdir()) == ["eve.json", "suricata.log"]


@real_engine
def test_real_engine_eve_matches_the_recorded_container_run(native_run):
    """Same packets, same verdicts: only run-local values (flow_id) and the timestamp's UTC offset differ."""
    _, run_dir = native_run
    ref, win = _records(REFERENCE_RUN / "suricata" / "eve.json"), _records(run_dir / "suricata" / "eve.json")
    assert len(ref) == len(win) == 13

    def key(r):
        return (r["event_type"], _utc(r["timestamp"]), r.get("src_ip"), r.get("src_port"), r.get("dest_ip"),
                r.get("dest_port"), r.get("proto"), r.get("community_id"))

    assert sorted(map(key, ref), key=str) == sorted(map(key, win), key=str)
    flows = [r for r in win if r["event_type"] == "flow"]
    assert len({r["community_id"] for r in flows}) == 6
    assert {r["flow_id"] for r in win} == {r["flow_id"] for r in flows}     # every record belongs to a flow
    alerts = [r for r in win if r["event_type"] == "alert"]
    assert [(a["alert"]["signature_id"], a["alert"]["rev"], a["dest_port"]) for a in alerts] == [(9000001, 1, 80)]


@real_engine
def test_real_engine_output_passes_the_ingest_contract(native_run):
    normalize = pytest.importorskip("agnobet_ingest.normalize")
    schema = pytest.importorskip("agnobet_schema")
    _, run_dir = native_run
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    ctx = normalize.NormalizeContext(uuid.UUID(manifest["run_id"]), FIXTURE_SHA, schema.Origin.LAB_SIMULATION,
                                     datetime.fromisoformat(manifest["analyzed_at"]), "8.0.8",
                                     manifest["ruleset"])
    result = normalize.normalize_suricata(run_dir / "suricata" / "eve.json", ctx)
    ref = normalize.normalize_suricata(REFERENCE_RUN / "suricata" / "eve.json", ctx)
    assert not result.rejections and len(result.events) == 13
    assert sorted((e.kind.value, e.observed_at, e.community_id) for e in result.events) == \
           sorted((e.kind.value, e.observed_at, e.community_id) for e in ref.events)
    assert all(e.provenance.is_synthetic and e.provenance.origin is schema.Origin.LAB_SIMULATION
               for e in result.events)


@real_engine
def test_real_engine_run_flows_into_alert_incident_and_evidence(native_run, tmp_path):
    root, run_dir = native_run
    store = LocalSocStore(tmp_path / "profile", root, _make_users())
    run_id = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))["run_id"]
    native_events = [e for e in store.events if e["run_id"] == run_id]
    assert len(native_events) == 13
    assert {e["origin"] for e in native_events} == {"lab_simulation"}
    assert all(e["is_synthetic"] and e["provenance"]["sensor_id"] == SENSOR_SURICATA_ID for e in native_events)
    assert not any(e["origin"] in LIVE_ORIGINS for e in store.events)

    sig = _sid_signals(store)
    assert len(sig) == 1 and run_id in sig[0]["run_ids"]             # one detection, both analyses as evidence
    assert sig[0]["origin"] == "lab_simulation" and sig[0]["origin"] not in LIVE_ORIGINS
    inc = next(i for i in store.incidents_by_id.values() if sig[0]["id"] in {s["id"] for s in i["signals"]})
    assert inc["signal_count"] == 1 and inc["origin"] == "lab_simulation"
    evidence = store.incident_evidence(inc["id"])
    assert evidence["chain"] == ["pcap", "sensor", "observation", "signal", "incident"]
    runs = {r["id"]: r for r in evidence["runs"]}
    assert run_id in runs and runs[run_id]["pcap_sha256"] == FIXTURE_SHA and runs[run_id]["origin"] == "lab_simulation"
    [served] = evidence["signals"]
    assert served["evidence_count"] == 2 and served["observations_listed"] == 2
    assert {o["engine"] for o in served["observations"]} == {"suricata"}
    assert any(e["source"]["evidence_path"] == f"{run_id}/suricata/eve.json:{e['source']['line_number']}"
               for e in native_events if e["kind"] == "ids_alert")
    assert store.runs[run_id]["suricata_status"] == "succeeded" and store.runs[run_id]["zeek_version"] is None


@real_engine
def test_real_engine_leaves_no_process_behind(native_run):
    listing = subprocess.run(["tasklist", "/FI", "IMAGENAME eq suricata.exe", "/NH"], capture_output=True,
                             text=True, check=True).stdout
    assert "suricata.exe" not in listing.lower()
