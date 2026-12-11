"""Phase 4C SOC source safety: lab_live engine publishing is prepared but stays off; live stays refused.

Recorded engine outputs only; no engine, WSL or capture starts.
"""

import functools

import capture
import capture_pipeline as cp
import ids_engines as ie
import pytest
from soc_engine import EVIDENCE_ORIGINS, LocalSocStore
from test_capture_pipeline import broken_zeek, fixture_bytes, ring, started
from test_ids_engines import READY, _pcap, recorded_suricata, recorded_zeek
from test_soc_engine_and_api import _make_users

SESSION = {"origin": "lab_live", "adapterKind": "lab", "interface": capture.LAB_ADAPTER_ID}
ENC = {"state": "PASS"}
ISO = {"routes_loopback_only": True, "lab_addresses_on_adapters": 0, "forwarding_interfaces": 0}
TESTS = {"source_separation": "PASS", "permissions": "PASS"}


def decide(**over):
    args = {"session": SESSION, "encryption": ENC, "isolation": ISO, "source_tests": TESTS} | over
    return ie.lab_live_publish_decision(**args)


def test_lab_live_publishing_is_off_even_when_every_other_condition_holds():
    assert ie.LAB_LIVE_PUBLISH_ENABLED is False
    assert decide() == {"allowed": False, "reasons": ["lab_live_publish_disabled"]}
    assert ie.LAB_ADAPTER_ID == capture.LAB_ADAPTER_ID


@pytest.mark.parametrize("over, reason", [
    ({"session": SESSION | {"adapterKind": "physical"}}, "not_an_isolated_lab_session"),
    ({"session": SESSION | {"origin": "live"}}, "not_an_isolated_lab_session"),
    ({"session": SESSION | {"interface": "wifi-1"}}, "not_an_isolated_lab_session"),
    ({"encryption": {"state": "BLOCKED"}}, "disk_encryption_not_verified"),
    ({"encryption": None}, "disk_encryption_not_verified"),
    ({"isolation": ISO | {"lab_addresses_on_adapters": 1}}, "lab_isolation_not_verified"),
    ({"isolation": ISO | {"routes_loopback_only": False}}, "lab_isolation_not_verified"),
    ({"isolation": ISO | {"forwarding_interfaces": 2}}, "lab_isolation_not_verified"),
    ({"source_tests": TESTS | {"permissions": "FAIL"}}, "source_and_permission_tests_not_passed"),
    ({"source_tests": None}, "source_and_permission_tests_not_passed"),
])
def test_each_condition_is_required(over, reason):
    d = decide(enabled=True, **over)
    assert d["allowed"] is False and d["reasons"] == [reason]
    assert decide(enabled=True) == {"allowed": True, "reasons": []}


def test_analyze_refuses_lab_live_while_disabled_even_with_an_allowed_decision(tmp_path):
    allowed = decide(enabled=True)
    with pytest.raises(ValueError, match="lab_live"):
        ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="lab_live", classification="authorized_capture",
                           suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY, state_dir=tmp_path,
                           lab_live_decision=allowed)
    assert not (tmp_path / "runs").exists()


def test_switch_alone_is_not_enough_and_the_soc_keeps_its_own_offline_check(tmp_path, monkeypatch):
    monkeypatch.setattr(ie, "LAB_LIVE_PUBLISH_ENABLED", True)
    blocked = decide(encryption={"state": "BLOCKED"})
    with pytest.raises(ValueError, match="disk_encryption_not_verified"):
        ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="lab_live", classification="authorized_capture",
                           suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY, state_dir=tmp_path,
                           lab_live_decision=blocked)
    out = ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="lab_live", classification="authorized_capture",
                             suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY, state_dir=tmp_path,
                             lab_live_decision=decide())
    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    with pytest.raises(ValueError, match="not an offline origin"):
        store.add_run(out["run_dir"])  # second, independent block: the SOC loader still refuses lab_live runs
    assert "lab_live" not in EVIDENCE_ORIGINS and "live" not in EVIDENCE_ORIGINS


def test_physical_live_engine_runs_stay_refused_whatever_the_switch(tmp_path, monkeypatch):
    monkeypatch.setattr(ie, "LAB_LIVE_PUBLISH_ENABLED", True)
    with pytest.raises(ValueError, match="not offline"):
        ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="live", classification="authorized_capture",
                           suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY, state_dir=tmp_path,
                           lab_live_decision={"allowed": True, "reasons": []})


def test_offline_origins_are_unchanged(tmp_path):
    out = ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="lab_simulation", classification="lab_fixture",
                             suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY, state_dir=tmp_path)
    assert out["engines"]["suricata"]["status"] == "succeeded"


def test_failed_engine_reason_is_audited(tmp_path):
    audit = []
    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    pl, _ = started(tmp_path, sink=store.add_run, audit=lambda a, d: audit.append((a, d)), analyze=functools.partial(
        ie.analyze_offline, suricata=recorded_suricata, zeek=broken_zeek, zeek_state=READY, state_dir=tmp_path))
    pl.complete = functools.partial(ie.complete_zeek, zeek=broken_zeek, zeek_state=READY, state_dir=tmp_path)
    pl.zeek_ready = lambda: True
    ring(pl.dirs["incoming"], 1, fixture_bytes(tmp_path))
    pl.stop("x")
    pl.tick()
    partial = [d for a, d in audit if a == "capture.spool_engine_partial"]
    assert partial == [{"sessionId": pl.session_id, "seq": 1,
                        "failed": {"zeek": {"status": "failed", "error": "RuntimeError"}}}]
    retries = [d for a, d in audit if a == "capture.spool_zeek_retry_failed"]
    assert retries and retries[0]["error"] == "RuntimeError" and retries[0]["attempt"] == 1
    assert isinstance(cp.MAX_ATTEMPTS, int)
