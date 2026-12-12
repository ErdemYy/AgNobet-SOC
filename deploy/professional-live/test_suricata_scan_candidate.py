"""Suricata scan-signature candidate (sid 9000101): independent positive and negative evidence on offline fixtures.

Two kinds of tests:
* ``test_candidate_*`` need no engine: the candidate stays out of the live ruleset and its premise (closed-port
  RST+ACK answers separate a vertical scan from DoS/DDoS) is checked on the fixture bytes.
* ``test_real_engine_candidate_*`` run the pinned Suricata 8.0.8 with the pinned Windows profile and the candidate
  rules file, inside a 512 MiB Windows job. They run only through run_real_engine_tests.py after the person typed
  the approval phrase (root conftest guard) and are skipped, never faked, when a fixture or the binary is absent.

Fixtures (read only, never written): CICIDS2017 PortScan / DoS / DDoS header-only showcase excerpts (sha256 pinned
in showcase/index.json) and the existing deterministic benign lab fixture data/fixtures/agnobet-lab-fixture.pcap.
"""

from __future__ import annotations

import collections
import hashlib
import json
import struct
import subprocess
import tempfile
from pathlib import Path

import pytest

import native_suricata as ns
import soc_engine

HERE = Path(__file__).resolve().parent
CANDIDATE = soc_engine.REPO_ROOT / "sensors" / "suricata" / "rules" / "candidates" / "agnobet-scan-candidate.rules"
SID = 9000101
FIXTURES = {  # name -> (path, sha256, expected candidate alerts: True = at least one, False = none)
    "portscan": (HERE / "showcase" / "portscan.pcap",
                 "6c529ee4a0e8994ae81399dfb512fc0cab955f12fd5fae77e7c4201cf26c3e84", True),
    "dos": (HERE / "showcase" / "dos.pcap", "8fa08805822298763fb07480c454f75cb08f65715cdd89ece6a5a441c7f3acf4", False),
    "ddos": (HERE / "showcase" / "ddos.pcap",
             "c9890ffa24ffe7e19416d174db556947e86eb69ad957011de0ae589534e7d974", False),
}
TARGET = bytes([192, 168, 10, 50])  # the CICIDS2017 victim the showcase excerpts are centred on


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fixture(name):
    path, sha, expected = FIXTURES[name]
    if not path.is_file() or _sha(path) != sha:
        pytest.skip(f"offline fixture {name} is absent or not the pinned excerpt; not faked")
    return path, expected


def _tcp(path: Path):
    """(src, dst, sport, dport, flags) of every Ethernet/IPv4/TCP record; header-only excerpts are enough."""
    data = path.read_bytes()
    endian = "<" if data[:4] in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1") else ">"
    off = 24
    while off + 16 <= len(data):
        _, _, caplen, _ = struct.unpack(endian + "IIII", data[off:off + 16])
        frame = data[off + 16:off + 16 + caplen]
        off += 16 + caplen
        if frame[12:14] != b"\x08\x00":
            continue
        ip = frame[14:]
        if len(ip) < 20 or ip[9] != 6:
            continue
        tcp = ip[(ip[0] & 15) * 4:]
        if len(tcp) < 14:
            continue
        sport, dport = struct.unpack("!HH", tcp[:4])
        yield ip[12:16], ip[16:20], sport, dport, tcp[13]


# ------------------------------------------------------------------ no engine

def test_candidate_is_not_part_of_the_live_ruleset():
    assert ns.RULES_FILE.name == "agnobet-fixture.rules"
    assert ns._sha256(ns.RULES_FILE) == ns.RULES_SHA256 == \
        "502d69d60071ccc77e40a87be2b12beaeb6b360000e6d6aa45e0da04a8086c82"
    assert CANDIDATE.parent != ns.RULES_FILE.parent
    assert "candidates" not in ns.RULES_FILE.read_text(encoding="utf-8")


MARKER_SID = 9000102


def test_candidate_rules_are_reserved_sids_marked_not_live():
    rules = [line for line in CANDIDATE.read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    assert len(rules) == 2 and all(r.startswith("alert tcp any any -> any any (") for r in rules)
    assert all("agnobet_status candidate_not_live" in r for r in rules)
    marker, rule = rules
    assert f"sid:{MARKER_SID};" in marker and "flowbits:noalert;" in marker
    assert "flags:S,CE;" in marker and "flowbits:set,agnobet.scan_syn;" in marker
    assert f"sid:{SID};" in rule and "rev:2;" in rule
    assert all(9000000 <= x <= 9099999 for x in (SID, MARKER_SID))
    for part in ("flow:to_client,not_established;", "flags:RA,CE;", "flowbits:isset,agnobet.scan_syn;",
                 "threshold:type both, track by_dst, count 20, seconds 10;", "classtype:attempted-recon;"):
        assert part in rule


def test_candidate_premise_closed_port_answers_separate_scan_from_dos():
    """Fixture statistics the rule relies on (not engine evidence): only the scan victim answers with RST+ACK."""
    counts = {}
    for name in FIXTURES:
        path, _ = _fixture(name)
        c = collections.Counter()
        for src, dst, sport, dport, flags in _tcp(path):
            if flags & 0x14 == 0x14:
                c["rst_from_target" if src == TARGET else "rst_to_target"] += 1
            if flags & 0x12 == 0x02:
                c["syn"] += 1
        counts[name] = c
    assert counts["portscan"]["rst_from_target"] >= 20
    assert counts["dos"]["rst_from_target"] == 0 and counts["dos"]["syn"] >= 20         # a SYN rule would fire
    assert counts["ddos"]["rst_from_target"] == 0 and counts["ddos"]["rst_to_target"] >= 20


# ------------------------------------------------------------------ real native engine (approval-gated)

EXE = ns.locate()
_installed = pytest.mark.skipif(
    EXE is None or ns._sha256(EXE) != ns.EXPECTED_EXE_SHA256,
    reason="pinned native Windows Suricata 8.0.8 is not installed; real-engine tests are skipped, not faked")


def real_engine(fn):
    return pytest.mark.real_engine(_installed(fn))


def _run_candidate(pcap: Path, tmp: Path) -> dict:
    """Pinned binary + pinned profile + candidate rules, 512 MiB job, offline read of one recorded PCAP."""
    import windows_job

    ns.verify(EXE)
    ns.verify_profile()  # the live profile and live ruleset are unchanged
    out = tmp / "out"
    out.mkdir()
    cmd = ns.command(EXE, pcap, out, ns.PROFILE_DIR, CANDIDATE)
    job = windows_job.create(ns.JOB_MEMORY_MIB)
    try:
        with open(tmp / "console.log", "wb") as console:
            proc = subprocess.Popen(cmd, cwd=ns.PROFILE_DIR, env=ns.engine_env(), stdin=subprocess.DEVNULL,
                                    stdout=console, stderr=subprocess.STDOUT, creationflags=ns.CREATE_NO_WINDOW)
            windows_job.assign(job, int(proc._handle))
            code = proc.wait(timeout=ns.TIMEOUT_S)
        peak = windows_job.peak_bytes(job)
    finally:
        windows_job.API.CloseHandle(job)
    errors, warnings = ns.engine_messages(tmp / "console.log")
    records = [json.loads(line) for line in (out / "eve.json").read_bytes().splitlines() if line.strip()]
    alerts = [r for r in records if r.get("event_type") == "alert"]
    return {"exit": code, "errors": errors, "warnings": warnings, "peak": peak, "records": len(records),
            "sids": collections.Counter(a["alert"]["signature_id"] for a in alerts)}


def _report(name, pcap_sha, result):
    """One evidence line per fixture (shown with pytest -s): measured engine output, never inferred."""
    print("CANDIDATE_RESULT " + json.dumps({"fixture": name, "pcap_sha256": pcap_sha, "exit": result["exit"],
                                            "eve_records": result["records"], "alerts_by_sid": dict(result["sids"]),
                                            "peak_job_bytes": result["peak"], "errors": result["errors"],
                                            "warnings": result["warnings"]}))


@real_engine
@pytest.mark.parametrize("name", ["portscan", "dos", "ddos"])
def test_real_engine_candidate_positive_and_negatives(name):
    pcap, expected = _fixture(name)
    before = _sha(pcap)
    with tempfile.TemporaryDirectory(prefix="agnobet-scan-candidate-") as tmp:
        result = _run_candidate(pcap, Path(tmp))
    _report(name, before, result)
    assert _sha(pcap) == before                                  # the fixture is never modified
    assert result["exit"] == 0 and result["errors"] == []
    assert set(result["warnings"]) <= set(ns.BENIGN_WARNINGS)
    assert result["peak"] is not None and result["peak"] <= ns.JOB_MEMORY_MIB * 1024**2
    assert set(result["sids"]) <= {SID}
    assert (result["sids"][SID] >= 1) is expected, result


LAB_FIXTURE = (soc_engine.REPO_ROOT / "data" / "fixtures" / "agnobet-lab-fixture.pcap",
               "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c")


@real_engine
def test_real_engine_candidate_benign_lab_fixture_is_silent(tmp_path):
    """The existing deterministic lab fixture (pinned hash), read only: no new PCAP is written."""
    pcap, sha = LAB_FIXTURE
    if not pcap.is_file() or _sha(pcap) != sha:
        pytest.skip("benign lab fixture is absent or not the pinned file; not faked")
    result = _run_candidate(pcap, tmp_path)
    _report("lab_fixture", sha, result)
    assert _sha(pcap) == sha
    assert result["exit"] == 0 and result["errors"] == []
    assert set(result["warnings"]) <= set(ns.BENIGN_WARNINGS)
    assert result["sids"][SID] == 0
