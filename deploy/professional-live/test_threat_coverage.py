"""MASTER-FINAL 07: the coverage page follows the running rules, and the recorded-run rules are not "enabled"."""

import re
from pathlib import Path

import live_ids
import pytest
import threat_coverage as tc
from soc_engine import LocalSocStore

L = live_ids
WEB = Path(__file__).resolve().parents[2] / "apps" / "web" / "src" / "i18n" / "coverage.ts"


def by_id():
    return {row["id"]: row for row in tc.coverage()["classes"]}


def test_the_thirteen_classes_and_their_counts():
    data = tc.coverage()
    assert len(data["classes"]) == len({r["id"] for r in data["classes"]}) == 13
    assert data["counts"] == {"supported": 1, "partial": 7, "research": 2, "unsupported": 3}
    assert all(r["measuredRate"] is None for r in data["classes"])


def test_versions_and_gates_come_from_the_running_table():
    for row in tc.coverage()["classes"]:
        for d in row["direct"] + row["indirect"]:
            spec = live_ids.DETECTORS[d["id"]]
            assert (d["version"], d["gate"], d["liveAlert"]) == (spec["version"], spec["gate"], spec["liveAlert"])


def test_every_alerting_rule_belongs_to_a_class():
    used = {d["id"] for r in tc.coverage()["classes"] for d in r["direct"]}
    assert used == {name for name, spec in live_ids.DETECTORS.items() if spec["liveAlert"]}


def test_a_rule_that_may_not_alert_is_only_research(monkeypatch):
    monkeypatch.setitem(live_ids.DETECTORS, "portscan_behavior",
                        live_ids.DETECTORS["portscan_behavior"] | {"liveAlert": False, "gate": "shadow_ready"})
    assert by_id()["port_scan"]["state"] == "research"


def test_one_dns_signal_is_not_two_findings():
    rows = by_id()
    assert rows["dga"]["direct"] == rows["dns_tunnel"]["direct"]
    assert rows["dga"]["sharesSignalWith"] == ["dns_tunnel"] and rows["dns_tunnel"]["sharesSignalWith"] == ["dga"]


@pytest.mark.parametrize(("name", "numbers"), [
    ("port_scan", (L.PortScan.seconds, L.PortScan.MIN_PORTS, L.PortScan.MIN_HOSTS)),
    ("auth_abuse", (L.AuthAbuse.seconds, L.AuthAbuse.MIN_ATTEMPTS, L.AuthAbuse.MIN_FTP_FAILURES)),
    ("dns_tunnel", (L.DnsAnomaly.seconds, L.DnsAnomaly.MIN_ENCODED)),
    ("dga", (L.DnsAnomaly.seconds, L.DnsAnomaly.MIN_NXDOMAIN)),
    ("c2_beacon", (L.Beacon.MIN_STARTS, L.Beacon.MIN_STARTS - 1)),
    ("exfiltration", (L.OutboundVolume.seconds, L.OutboundVolume.MIN_BYTES // 2**20, L.OutboundVolume.MIN_RATIO)),
])
def test_the_page_states_the_numbers_of_the_code(name, numbers):
    """F1: a page or a table once said "8 intervals"; the rule needs 8 starts, which are 7 intervals."""
    blocks = re.findall(rf"^    {name}: \{{\n(.*?)\n    \}},", WEB.read_text(encoding="utf-8"), re.S | re.M)
    assert len(blocks) == 2                                      # Turkish and English
    for block in blocks:
        sees = re.search(r'sees: "([^"]+)"', block)[1]
        assert sorted(int(n) for n in re.findall(r"\d+", sees)) == sorted(int(n) for n in numbers)


def test_rules_over_recorded_runs_are_never_called_enabled(tmp_path):
    empty = LocalSocStore(tmp_path / "a", tmp_path, {}, recorded=False).detections_catalog()
    assert empty["scope"] == "recorded_runs"
    assert {d["status"] for d in empty["detectors"]} == {"not_deployed"}
    root = Path(__file__).resolve().parent
    loaded = LocalSocStore(tmp_path / "b", root, {}).detections_catalog()
    ran = {d["status"] for d in loaded["detectors"] if d["windows_evaluated"]}
    assert ran <= {"recorded_only"}
    assert all(d["status"] == "not_deployed" for d in loaded["detectors"] if not d["windows_evaluated"])
