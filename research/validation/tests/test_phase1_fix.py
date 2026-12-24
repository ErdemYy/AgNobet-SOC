"""PHASE1-FIX: the packaged preregistration and the research reader agree; bad bindings are refused.

Mock capture and stub generators only: no capture starts, no packet is sent.
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from research.validation import attack_lab_adapter as ad
from research.validation import lab as vlab
from research.validation import preregistration as pr
from research.validation import reference_log as rl
from research.validation.tests.test_detect02a_2 import _lab, _wait, runtime  # noqa: F401


@pytest.fixture
def bound(tmp_path: Path, runtime: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:  # noqa: F811
    import lab_preregistration  # type: ignore[import-not-found]

    lab = _lab(tmp_path, runtime, [], lab_preregistration.current())
    lab.start(["normal", "normal"], {"id": "u", "role": "admin"}, "tok")
    _wait(lab)
    archive = runtime[2].RunArchive(tmp_path / "runs")
    return archive.load(), rl.load(tmp_path / "ref.jsonl")


def _reseal(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    prev = vlab.GENESIS
    for r in records:
        r["prev"] = prev
        r["hash"] = prev = vlab.sha256({k: v for k, v in r.items() if k != "hash"})
    return records


def test_the_runtime_ships_exactly_the_research_preregistration(runtime: Any) -> None:  # noqa: F811
    import lab_preregistration as lp

    assert pr.payload() == lp.PAYLOAD
    assert lp.current() == {
        "id": pr.identity(),
        "sha256": pr.digest(),
        "status": "final",
        "sealed": True,
    }
    assert lp.SEALED_STATUS == rl.SEALED_STATUS


def test_bound_records_pass_with_the_expected_digest(bound: Any) -> None:
    records, entries = bound
    out = ad.adapt_archive(records, entries, preregistration=pr.digest())
    assert out["accepted"] == 2
    assert out["rejected"] == []
    assert out["source"]["preregistrationVerified"] is True
    assert out["source"]["preregistrationStatuses"] == [pr.STATUS]
    # Accepting the binding does not open the gate.
    row = out["report"]["results"]["v1_lab_live"]
    assert row["negativeControls"]["falseAlarmRate"] is None
    assert ad.adapt_archive(records, entries)["source"]["preregistrationVerified"] is False


SEAL = {"id": pr.identity(), "status": "final", "sealed": True}
DRAFT = {"id": pr.draft_identity(), "status": pr.DRAFT_STATUS, "sealed": False}


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"preregistrationSha256": None}, "preregistration_missing"),
        ({"preregistrationSha256": "0" * 64}, "preregistration_missing"),
        ({"preregistrationSha256": "f" * 64}, "preregistration_mismatch"),
        ({"preregistration": {**SEAL, "sealed": False}}, "preregistration_identity_invalid"),
        ({"preregistration": DRAFT}, "preregistration_link_mismatch"),
        ({"preregistration": None}, "preregistration_link_mismatch"),
    ],
)
def test_missing_or_disagreeing_bindings_are_rejected(
    bound: Any, change: dict[str, Any], reason: str
) -> None:
    records, entries = copy.deepcopy(bound[0]), bound[1]
    records[1].update(change)
    out = ad.adapt_archive(_reseal(records), entries, preregistration=pr.digest())
    assert out["accepted"] == 1
    assert out["rejectedByReason"] == {reason: 1}


def test_archive_and_reference_must_agree_even_without_an_expected_digest(bound: Any) -> None:
    records, entries = copy.deepcopy(bound[0]), bound[1]
    records[0]["preregistrationSha256"] = "f" * 64
    out = ad.adapt_archive(_reseal(records), entries)
    assert out["rejectedByReason"] == {"preregistration_link_mismatch": 1}


@pytest.mark.parametrize(
    ("digest", "claim"),
    [
        (pr.DRAFT_SHA256, {**DRAFT, "status": "final", "sealed": True}),
        (pr.DRAFT_SHA256, SEAL),
        (pr.digest(), DRAFT),
        (pr.digest(), {**SEAL, "id": pr.SUPERSEDES["id"]}),
        (pr.SUPERSEDES["sha256"], SEAL),
        (pr.digest(), {**SEAL, "id": "agnobet-lab-preregistration-v1/final-9"}),
    ],
)
def test_a_consistent_false_claim_is_still_rejected(
    bound: Any, digest: str, claim: dict[str, Any]
) -> None:
    records, entries = copy.deepcopy(bound[0]), copy.deepcopy(bound[1])
    for e in entries:
        e |= {"preregistrationSha256": digest, "preregistration": dict(claim)}
    _reseal(entries)
    for r, e in zip(records, entries, strict=True):
        r |= {"preregistrationSha256": digest, "preregistration": dict(claim)}
        r["reference"]["hash"] = e["hash"]
    out = ad.adapt_archive(_reseal(records), entries, preregistration=digest)
    assert out["accepted"] == 0
    assert out["rejectedByReason"] == {"preregistration_status_mismatch": 2}


@pytest.mark.parametrize(
    "info",
    [
        {**SEAL, "status": pr.DRAFT_STATUS},
        {**SEAL, "sealed": False},
        {"id": "x", "status": "final"},
        "final",
    ],
)
def test_the_reference_reader_refuses_a_bad_identity(bound: Any, info: Any) -> None:
    entry = {**bound[1][0], "preregistration": info}
    with pytest.raises(rl.ReferenceLogError, match="preregistration"):
        rl.validate(entry)


def test_recorded_phase1_evidence_stays_readable_and_unregistered() -> None:
    """The real Phase 1 records predate the binding: valid, but unregistered."""
    root = Path(__file__).resolve().parents[3]
    evidence = json.loads((root / "docs/v2/LAB_PHASE1_EVIDENCE.json").read_text(encoding="utf-8"))
    entries = evidence["referenceRecords"]
    for e in entries:
        rl.validate(e)
    assert rl.verify(entries)
    assert entries[-1]["hash"] == evidence["chainHeads"]["referenceHead"]
    for run, e in zip(evidence["runs"], entries, strict=True):
        assert ad.preregistration_problem(run, e, None) is None
        assert ad.preregistration_problem(run, e, pr.digest()) == "preregistration_missing"
