import copy

import pytest
from lab_acceptance import NEGATIVES, evaluate


def _alert(aid, severity, occurrences=1, incident="inc"):
    return {"id": aid, "source": "lab_live", "detector": "portscan_behavior", "severity": severity,
            "occurrences": occurrences, "incidentId": incident}


def passing():
    medium, high = _alert("a1", "medium", 2), _alert("a2", "high")
    scenarios = {"positive_medium": {"alertsAfter": {"items": [medium]}, "dumpcapAfterStop": 0},
                 "positive_high": {"alertsAfter": {"items": [high, medium]}, "dumpcapAfterStop": 0}}
    for name in NEGATIVES:
        scenarios[name] = {"alertsAfter": {"items": [high, medium]}, "dumpcapAfterStop": 0}
    refused = ("labAdapterWithoutLabConsent", "labConsentOnPhysicalAdapter", "physicalPurposeOnLabAdapter")
    return {"scenarios": scenarios, "dumpcapAtEnd": 0,
            "incidents": [{"summary": {"origin": "lab_live"}}] * 2,
            "refusals": {k: {"status": 409} for k in refused},
            "isolation": [{"passed": True}]}


def failed(results):
    return {r["id"] for r in evaluate(results) if not r["ok"]}


def test_a_complete_run_passes_every_criterion():
    assert failed(passing()) == set()


def test_a_false_alert_on_a_negative_fails():
    r = passing()
    r["scenarios"]["negative_n2_slow_ports"]["alertsAfter"]["items"].append(_alert("x", "low"))
    assert failed(r) == {"negative_n2_slow_ports.silent"}


@pytest.mark.parametrize(("change", "expected"), [
    (lambda r: [sc["alertsAfter"].update(items=[a for a in sc["alertsAfter"]["items"] if a["id"] != "a2"])
                for sc in r["scenarios"].values()],
     {"positive_high.one_alert", "positive_high.severity", "positive_high.incident"}),
    (lambda r: r["scenarios"]["positive_high"]["alertsAfter"]["items"][0].update(severity="medium"),
     {"positive_high.severity"}),
    (lambda r: r["scenarios"]["positive_medium"]["alertsAfter"]["items"][0].update(occurrences=1),
     {"positive_medium.merged"}),
    (lambda r: r["scenarios"]["positive_high"]["alertsAfter"]["items"][0].update(incidentId=None),
     {"positive_high.incident"}),
    (lambda r: r.update(dumpcapAtEnd=1), {"no_dumpcap_at_end"}),
    (lambda r: r["refusals"]["labConsentOnPhysicalAdapter"].update(status=200),
     {"refused.labConsentOnPhysicalAdapter"}),
    (lambda r: r.update(isolation=[]), {"isolation_verified"}),
    (lambda r: r["scenarios"].pop("negative_n1_single_service"), {"negative_n1_single_service"}),
    (lambda r: r.update(error="RuntimeError: boom"), {"run_without_error"}),
])
def test_each_broken_condition_is_reported(change, expected):
    r = copy.deepcopy(passing())
    change(r)
    assert failed(r) == expected
