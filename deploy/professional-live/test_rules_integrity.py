"""Phase 4F: Suricata/Zeek configuration is canonical LF, pinned, and the live ruleset is unchanged.

No engine starts here: ``verify_profile`` is a hash and byte check that runs before any Suricata process.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess

import pytest

import native_suricata as ns
import soc_engine

REPO = soc_engine.REPO_ROOT
LIVE_RULES_PIN = "502d69d60071ccc77e40a87be2b12beaeb6b360000e6d6aa45e0da04a8086c82"
CANDIDATE = REPO / "sensors" / "suricata" / "rules" / "candidates" / "agnobet-scan-candidate.rules"
EVIDENCE = REPO / "docs" / "evidence" / "phase4d-suricata-candidate"
REV2_TESTED_CRLF = "9bdb849bfdcdcc345350bfa2c81e6846196daab85ed815d199d3845a411085bd"
REV2_CANONICAL_LF = "29cd3c16eaeb07bee964c83b324add0667f331a832779ec66d8ec86a0e7f0d4d"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_live_rules_pin_is_unchanged_and_the_file_matches_it():
    assert ns.RULES_SHA256 == LIVE_RULES_PIN
    assert ns.RULES_FILE.name == "agnobet-fixture.rules"
    assert _sha(ns.RULES_FILE.read_bytes()) == LIVE_RULES_PIN
    assert ns.verify_profile()["rules_sha256"] == LIVE_RULES_PIN


def test_every_sensor_configuration_file_is_canonical_lf():
    files = [p for p in (REPO / "sensors").rglob("*")
             if p.is_file() and p.suffix in {".rules", ".zeek", ".yaml", ".config", ".sh", ".conf"}]
    assert any(p.name == "agnobet-fixture.rules" for p in files)
    assert {p.relative_to(REPO).as_posix(): ns.non_canonical(p.read_bytes()) for p in files
            if ns.non_canonical(p.read_bytes())} == {}


def test_gitattributes_pins_engine_configuration_to_lf():
    lines = (REPO / ".gitattributes").read_text(encoding="utf-8").splitlines()
    for rule in ("*.rules text eol=lf", "*.zeek text eol=lf", "sensors/suricata-windows/*.yaml text eol=lf",
                 "sensors/suricata-windows/*.config text eol=lf"):
        assert rule in lines
    if shutil.which("git"):
        out = subprocess.run(["git", "check-attr", "eol", "--", "sensors/suricata/rules/agnobet-fixture.rules",
                              "sensors/suricata/rules/candidates/agnobet-scan-candidate.rules"],
                             cwd=REPO, capture_output=True, text=True, check=True).stdout
        assert out.count("eol: lf") == 2


@pytest.mark.parametrize("mutate,code", [
    (lambda b: b.replace(b"\n", b"\r\n"), "crlf"),
    (lambda b: b"\xef\xbb\xbf" + b, "bom"),
    (lambda b: b.replace(b"\n", b"\r", 1), "cr"),
])
def test_verify_profile_names_non_canonical_rules_before_the_pin(tmp_path, mutate, code):
    rules = tmp_path / "agnobet-fixture.rules"
    rules.write_bytes(mutate(ns.RULES_FILE.read_bytes()))
    with pytest.raises(ns.NativeSuricataError) as err:
        ns.verify_profile(rules=rules)
    assert err.value.code == "suricata_config_not_canonical"
    assert str(err.value).endswith(f"agnobet-fixture.rules:{code}")


def test_verify_profile_still_refuses_an_edited_lf_rule(tmp_path):
    rules = tmp_path / "agnobet-fixture.rules"
    rules.write_bytes(ns.RULES_FILE.read_bytes() + b"alert ip any any -> any any (sid:9000999;)\n")
    with pytest.raises(ns.NativeSuricataError) as err:
        ns.verify_profile(rules=rules)
    assert err.value.code == "suricata_config_unverified"


def test_candidate_stays_candidate_and_canonical():
    assert _sha(CANDIDATE.read_bytes()) == REV2_CANONICAL_LF
    text = CANDIDATE.read_text(encoding="utf-8")
    assert "sid:9000101; rev:2;" in text and "sid:9000102;" in text
    assert text.count("agnobet_status candidate_not_live") == 2
    assert "candidates" not in str(ns.RULES_FILE) and CANDIDATE != ns.RULES_FILE


def test_historical_crlf_lf_difference_is_preserved_in_the_evidence():
    """The tested bytes (CRLF) and the committed bytes (LF) are both recorded; normalising one into the other
    must leave the rule identical and must never rewrite the record."""
    rows = [json.loads(x) for x in (EVIDENCE / "rev2-results.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {r["rules_sha256"] for r in rows} == {REV2_TESTED_CRLF}
    rev1 = [json.loads(x) for x in (EVIDENCE / "rev1-results.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["verdict"] for r in rev1].count("FAIL") == 1
    copy = (EVIDENCE / "agnobet-scan-candidate.rev2.rules").read_bytes()
    assert _sha(copy) in {REV2_TESTED_CRLF, REV2_CANONICAL_LF}      # CRLF in a working tree, LF in a clean checkout
    assert _sha(copy.replace(b"\r\n", b"\n")) == REV2_CANONICAL_LF
    report = (REPO / "docs" / "reports" / "AGNOBET_PHASE4D_IDS_HARDENING_TR.md").read_text(encoding="utf-8")
    assert REV2_CANONICAL_LF in report
