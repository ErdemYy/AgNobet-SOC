"""The sealed preregistration cannot change without a new version (O3-M; now final-2). Offline."""

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from research.validation import attack_lab_adapter as ad
from research.validation import lab
from research.validation import preregistration as pr
from research.validation import seal_preregistration as sp
from research.validation.tests.test_detect02a_2 import runtime  # noqa: F401

ROOT = Path(__file__).resolve().parents[3]
# One line per sealed version: (preregistration digest, SHA-256 of the seal record file).
# Never edit a line; a change adds a version.
SEALED = {
    1: (
        "48df655648d11afdef7919a63b347102c3d4a3f3beeb486714899cc038c71f02",
        "8413e350b2b17c1825012abbf0f765ce80d9728a152e6e8404b2a669b7b14110",
    ),
    2: (
        "dec47a5412abed3b9555cc206c65cf10855e01ac3eedcb19aa893e46f60df4a9",
        "aa6f60308c8e1ceed02daa5a9e530ed721807678e86f32fd68fc9c9db3734ed9",
    ),
}


def _record() -> dict[str, Any]:
    out: dict[str, Any] = json.loads(pr.SEAL_PATH.read_text(encoding="utf-8"))
    return out


def _file_sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def test_every_sealed_version_is_pinned() -> None:
    assert max(SEALED) == pr.VERSION
    assert SEALED[pr.VERSION][0] == pr.digest()
    assert SEALED[1] == (pr.SUPERSEDES["sha256"], pr.SUPERSEDES["recordSha256"])
    files = {p.name: _file_sha(p) for p in pr.SEAL_PATH.parent.glob("*.json")}
    assert files == {f"lab-preregistration-final-{v}.json": h for v, (_, h) in SEALED.items()}
    assert pr.seal_problems() == []


def test_the_seal_keeps_the_accepted_rules() -> None:
    record, evidence = (
        _record(),
        json.loads(
            (ROOT / "docs/evidence/detect-02a-3/preregistration-draft-4.json").read_text("utf-8")
        ),
    )
    assert record["payload"]["basedOnDraft"]["sha256"] == evidence["sha256"] == pr.DRAFT_SHA256
    for ours, theirs in {
        "targets": "targets",
        "gate": "metricGate",
        "rule": "decisionRule",
        "dependenceIcc": "dependenceIcc",
        "dependenceIccBasis": "dependenceIccBasis",
        "groupDefinition": "groupDefinition",
        "plannedSessionGroups": "plannedSessionGroups",
        "plannedScenarios": "plannedScenarios",
        "subclassScenarios": "subclassScenarios",
        "negativeCoverageMin": "negativeCoverageMin",
        "latencyValidity": "latencyValidity",
    }.items():
        assert record["payload"][ours] == evidence[theirs]
    assert record["iccSensitivity"] == evidence["iccSensitivity"]
    assert record["limitations"] == evidence["adequacy"]["limitations"]
    assert record["plannedDesign"] == evidence["adequacy"]["plannedDesign"]
    assert record["declarations"]["evaluableLabResultsBeforeSeal"] == 0


def test_the_package_repeats_the_seal(runtime: Any) -> None:  # noqa: F811
    import lab_preregistration as lp  # type: ignore[import-not-found]

    record = _record()
    assert {
        "sealedAtUtc": record["sealedAtUtc"],
        "sourceCommit": record["sourceCommit"],
        "recordSha256": SEALED[pr.VERSION][1],
    } == lp.SEAL


@pytest.mark.parametrize(
    ("name", "value", "problem"),
    [
        ("NEGATIVE_COVERAGE_MIN", 0.85, "seal_sha256_mismatch"),
        ("DEPENDENCE_ICC", 0.0, "seal_draft_rules_changed"),
        ("PLANNED_SESSION_GROUPS", 2, "seal_payload_mismatch"),
        ("VERSION", 3, "seal_version_mismatch"),
        ("TOTAL_UNITS", 181, "seal_sha256_mismatch"),
        ("MAX_ATTEMPTS_PER_SLOT", 9, "seal_sha256_mismatch"),
        ("ORDER_SEED", "another", "seal_payload_mismatch"),
        ("STATUS", "draft_x", "seal_status_mismatch"),
    ],
)
def test_a_changed_rule_breaks_the_seal(
    monkeypatch: pytest.MonkeyPatch, name: str, value: Any, problem: str
) -> None:
    monkeypatch.setattr(pr, name, value)
    assert problem in pr.seal_problems()


def test_a_changed_evaluation_source_or_missing_record_stops_the_assessment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    led = lab.Ledger(ad.registry())
    assert pr.assess(led, "m", integrity_ok=True)["sealProblems"] == []
    hashes = pr.source_hashes() | {"latency.py": "0" * 64}
    monkeypatch.setattr(pr, "source_hashes", lambda: hashes)
    broken = pr.assess(led, "m", integrity_ok=True)
    assert broken["sealProblems"] == ["seal_source_changed:latency.py"]
    assert broken["verdict"] == "NOT_EVALUABLE"
    assert broken["perClass"] is None
    monkeypatch.undo()
    # The replaced version is historical evidence: changing or losing it is noticed too.
    for p in pr.SEAL_PATH.parent.glob("*.json"):
        shutil.copy(p, tmp_path)
    monkeypatch.setattr(pr, "SEAL_PATH", tmp_path / pr.SEAL_PATH.name)
    assert pr.seal_problems() == []
    with (tmp_path / "lab-preregistration-final-1.json").open("a") as f:
        f.write(" ")
    assert pr.seal_problems() == ["seal_history_changed"]
    monkeypatch.setattr(pr, "SEAL_PATH", tmp_path / "none.json")
    assert pr.seal_problems() == ["seal_record_unreadable"]


def test_a_broken_seal_blocks_an_otherwise_passing_sample(monkeypatch: pytest.MonkeyPatch) -> None:
    from research.validation.tests.test_detect02a_3 import _dos_ledger

    led = _dos_ledger((24, 0), (24, 0))
    assert pr.assess(led, "m", integrity_ok=True)["perClass"] is not None
    monkeypatch.setattr(pr, "seal_problems", lambda: ["seal_sha256_mismatch"])
    out = pr.assess(led, "m", integrity_ok=True)
    assert (out["metricGate"], out["verdict"], out["perClass"]) == ("MET", "NOT_EVALUABLE", None)


def test_line_ends_do_not_change_source_hashes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    before = pr.source_hashes()
    for name in pr.EVALUATION_SOURCES:
        text = (Path(pr.__file__).parent / name).read_bytes().replace(b"\r\n", b"\n")
        (tmp_path / name).write_bytes(text.replace(b"\n", b"\r\n"))
    monkeypatch.setattr(pr, "__file__", str(tmp_path / "preregistration.py"))
    assert pr.source_hashes() == before


def test_an_existing_seal_is_never_overwritten(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    copy = tmp_path / pr.SEAL_PATH.name
    shutil.copy(pr.SEAL_PATH, copy)
    monkeypatch.setattr(pr, "SEAL_PATH", copy)
    with pytest.raises(FileExistsError):
        sp.main("a" * 40)
    assert _file_sha(copy) == SEALED[pr.VERSION][1]
    with pytest.raises(ValueError, match="source commit"):
        sp.record("c13c4a3", datetime.now(UTC))


def test_phase1_records_never_enter_the_sealed_sample() -> None:
    path = ROOT / "docs/v2/LAB_PHASE1_RETEST_EVIDENCE.json"
    evidence = json.loads(path.read_text(encoding="utf-8"))
    runs, entries = evidence["runs"], evidence["referenceRecords"]
    out = ad.adapt_archive(runs, entries, preregistration=pr.digest())
    assert out["accepted"] == 0
    assert out["rejectedByReason"] == {"preregistration_mismatch": 3}
    # Under the draft they were recorded with, they read exactly as reported.
    draft = ad.adapt_archive(runs, entries, preregistration=pr.DRAFT_SHA256)
    assert draft["accepted"] == 2
    assert draft["rejectedByReason"] == {"run_cancelled": 1}
