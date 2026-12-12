"""Phase 4F: read-only Npcap preflight, its fail-closed lab gate and the readiness warning.

Every scenario is an injected observation: no registry value is written, no service is touched, no adapter is
opened and nothing is captured. One test reads this machine's real values (read-only) without asserting them.
"""

from __future__ import annotations

import json
import sys
import uuid

import pytest

import npcap_preflight as npf
from test_capture_service import Rig, accepted_lab, pcaps, switches_on  # noqa: F401  (fixture)

READY = {"version": "1.89", "software": {"AdminOnly": 1, "WinPcapCompatible": 0},
         "driver": {"AdminOnly": 1, "LoopbackSupport": 1, "WinPcapCompatible": 0, "DltNull": 1},
         "service": "Running"}


def with_(**changes):
    raw = json.loads(json.dumps(READY))
    for path, value in changes.items():
        if "__" in path:
            part, key = path.split("__")
            if raw[part] is None:
                raw[part] = {}
            raw[part][key] = value
        else:
            raw[path] = value
    return raw


def test_reviewed_configuration_passes():
    result = npf.evaluate(READY)
    assert result["state"] == "PASS" and result["reasons"] == [] and result["readOnly"] is True
    assert {c["id"] for c in result["checks"]} == {"version", "AdminOnly", "LoopbackSupport", "WinPcapCompatible",
                                                    "service"}
    assert all(c["ok"] for c in result["checks"])


@pytest.mark.parametrize("raw,reasons", [
    ({"version": None, "software": None, "driver": None, "service": "missing"}, ["npcap_not_installed"]),
    (with_(version="1.88"), ["npcap_version_unexpected"]),
    (with_(driver__AdminOnly=0, software__AdminOnly=0), ["npcap_admin_only_disabled"]),
    (with_(driver__LoopbackSupport=0), ["npcap_loopback_disabled"]),
    (with_(driver__WinPcapCompatible=1, software__WinPcapCompatible=1), ["npcap_winpcap_compatible_enabled"]),
    (with_(service="Stopped"), ["npcap_service_not_running"]),
    (with_(driver__AdminOnly=1, software__AdminOnly=0), ["npcap_registry_views_disagree"]),
    (with_(driver=None), ["npcap_admin_only_disabled", "npcap_loopback_disabled",
                          "npcap_winpcap_compatible_enabled"]),
    (with_(driver__LoopbackSupport=None), ["npcap_loopback_disabled"]),
])
def test_missing_or_mismatched_configuration_is_blocked_and_named(raw, reasons):
    result = npf.evaluate(raw)
    assert result["state"] == "BLOCKED" and result["reasons"] == reasons
    assert set(result["reasons"]) <= set(npf.REASONS)


def test_unreadable_state_is_blocked_never_pass():
    def fail():
        raise OSError(5, "access denied")

    result = npf.check(reader=fail)
    assert result == {"state": "BLOCKED", "reasons": ["npcap_state_unknown"], "checks": [], "error": "OSError",
                      "readOnly": True, "expected": result["expected"]}


@pytest.mark.skipif(sys.platform != "win32", reason="Windows registry")
def test_real_machine_read_is_read_only_and_well_formed():
    raw = npf.read_state()
    assert set(raw) == {"version", "software", "driver", "service"}
    assert npf.check()["state"] in {"PASS", "BLOCKED"}


def test_preflight_module_never_writes_or_controls_services():
    source = (npf.__file__ and open(npf.__file__, encoding="utf-8").read())
    for forbidden in ("SetValue", "CreateKey", "DeleteKey", "DeleteValue", "StartService", "ControlService",
                      "ChangeServiceConfig", "subprocess", "dumpcap", "KEY_WRITE", "KEY_ALL_ACCESS"):
        assert forbidden not in source


# ------------------------------------------------------------------ lab gate (fail-closed)

def test_lab_start_is_refused_before_any_token_or_byte_when_npcap_is_not_verified(tmp_path, switches_on):  # noqa: F811
    rig = Rig(tmp_path, npcap=npf.evaluate(with_(driver__AdminOnly=0, software__AdminOnly=0)))
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    code, payload, spawn = rig.start(lab, spool)
    assert code == 409 and payload["error"] == "lab_live_publish_blocked"
    assert {"npcap_not_verified", "npcap_admin_only_disabled"} <= set(payload["reasons"])
    assert spawn.call_count == 0 and rig.analyze_calls == [] and pcaps(rig.profile) == []
    assert [c["state"] for c in rig.spool_consents.list()] == ["active"]       # token not spent
    assert rig.lab_consents.list()[0]["sessionsUsed"] == 0
    health = rig.svc.health()
    assert health["npcap"]["state"] == "BLOCKED" and "npcap_not_verified" in health["publish"]["decision"]["reasons"]


def test_lab_start_proceeds_when_npcap_passes(tmp_path, switches_on):  # noqa: F811
    rig = Rig(tmp_path, npcap=npf.evaluate(READY))
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    code, payload, spawn = rig.start(lab, spool)
    assert code == 200, payload
    assert spawn.call_count == 1 and rig.svc.health()["npcap"]["state"] == "PASS"
    rig.svc.tick()
    rig.svc.tick()


def test_unreadable_npcap_state_blocks_the_lab(tmp_path, switches_on):  # noqa: F811
    rig = Rig(tmp_path, npcap=npf.check(reader=lambda: (_ for _ in ()).throw(OSError("denied"))))
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    code, payload, spawn = rig.start(lab, spool)
    assert code == 409 and "npcap_state_unknown" in payload["reasons"] and spawn.call_count == 0


# ------------------------------------------------------------------ readiness: warning, not an outage

@pytest.mark.parametrize("raw,expected", [
    (READY, None),
    ({"version": None, "software": None, "driver": None, "service": "missing"},
     ["npcap_not_installed", "lab_capture_blocked_by_npcap"]),
    (with_(driver__WinPcapCompatible=1, software__WinPcapCompatible=1),
     ["npcap_winpcap_compatible_enabled", "lab_capture_blocked_by_npcap"]),
])
def test_readiness_reports_npcap_without_blocking_offline_features(tmp_path, monkeypatch, raw, expected):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path / "profile")   # a new profile: created with the secure DACL (4G-R)
    try:
        monkeypatch.setattr(srv.spool, "npcap_gate", lambda: npf.evaluate(raw))
        code, body = srv.readiness()
        assert code == 200 and body["status"] == "ready" and body["mode"] == "restricted"
        assert body["checks"]["npcap"] == {"status": "up" if expected is None else "degraded",
                                           "kind": "npcap_preflight"}
        assert body.get("warnings") == expected
        assert all(isinstance(r, str) for r in body["restrictions"])
    finally:
        srv.server_close()


def test_physical_adapter_refusal_is_unchanged(tmp_path, switches_on):  # noqa: F811
    from test_virtual_lab import WIFI

    rig = Rig(tmp_path, npcap=npf.evaluate(READY))
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    code, payload = rig.svc.start({"interface": WIFI["id"], "consent": lab, "spoolConsent": spool,
                                   "requestId": str(uuid.uuid4())}, {"id": "a", "role": "admin"})
    assert (code, payload["error"]) == (409, "physical_capture_not_accepted")
