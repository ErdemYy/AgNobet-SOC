"""DETECT-02A.3: decisions K1-K5 and product changes Ü1-Ü2 in the preregistration draft and readers.

Offline only. The Attack Lab runs with a mock capture and stub generators: no capture starts, no
packet is sent.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from research.validation import attack_lab_adapter as ad
from research.validation import lab
from research.validation import preregistration as pr
from research.validation import reference_log as rl
from research.validation.latency import Clock, Stamp, measure
from research.validation.tests.test_detect02a_2 import K5_OK, _lab, _wait
from research.validation.tests.test_detect02a_2 import runtime as runtime_fixture

runtime = runtime_fixture  # the same fixture, under the name the tests request

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "docs/evidence/detect-02a-3"
SIG = {
    "detector": "single_source_flood",
    "rule": "r",
    "severity": "high",
    "window": {"end": "2026-12-21T10:00:20+00:00"},
    "metrics": {},
    "evidence": {"windowSha256": "b" * 64},
}


# ------------------------------------------------------------------ K1 / Ü1: session groups
def _run(tmp_path: Path, rt: Any, batches: int) -> None:
    lab_ = _lab(tmp_path, rt, [SIG], pr.digest())
    for _ in range(batches):
        lab_.start(["syn_flood", "normal"], {"id": "u", "role": "admin"}, "tok")
        _wait(lab_)


def test_process_session_is_the_group_and_a_restart_makes_a_new_one(
    tmp_path: Path, runtime: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    import lab_timing  # type: ignore[import-not-found]

    _, _, lab_run_archive = runtime
    _run(tmp_path, runtime, 2)
    monkeypatch.setattr(lab_timing, "PROCESS_SESSION", "proc/" + "c" * 16)  # an app restart
    monkeypatch.setattr(lab_timing, "CLOCK_DOMAIN", "sensor-proc/" + "c" * 12)
    _run(tmp_path, runtime, 1)
    entries = rl.load(tmp_path / "ref.jsonl")
    records = lab_run_archive.RunArchive(tmp_path / "runs").load()
    assert len(entries) == len(records) == 6
    assert len({e["runGroup"] for e in entries}) == 3  # three batches
    assert {e["clock"]["source"] for e in entries} == {"perf_counter"}
    out = ad.adapt_archive(records, entries, preregistration=pr.digest())
    assert out["accepted"] == 6
    assert out["rejected"] == []
    groups = [e["record"]["reference"]["capture_group"] for e in out["ledger"]]
    assert len(set(groups)) == 2
    assert groups.count("proc/" + "c" * 16) == 2
    # The reference clock domain is the process latency clock, shared with the sensor stamps.
    assert entries[-1]["clock"]["domain"] == "sensor-proc/" + "c" * 12


def test_archive_and_reference_must_name_the_same_session(tmp_path: Path, runtime: Any) -> None:
    _, _, lab_run_archive = runtime
    _run(tmp_path, runtime, 1)
    entries = rl.load(tmp_path / "ref.jsonl")
    records = lab_run_archive.RunArchive(tmp_path / "runs").load()
    forged = [dict(r) for r in records]
    for r in forged:
        r["processSession"] = "proc/" + "d" * 16
    # Re-seal the forged chain so only the session check can catch it.
    prev: str = lab.GENESIS
    for r in forged:
        r["prev"] = prev
        body = {k: v for k, v in r.items() if k != "hash"}
        r["hash"] = lab.sha256(body)
        prev = r["hash"]
    out = ad.adapt_archive(forged, entries, preregistration=pr.digest())
    assert out["rejectedByReason"] == {"process_session_mismatch": 2}


def test_records_written_before_the_change_keep_their_batch_group() -> None:
    legacy: dict[str, Any] = {
        "schema": rl.SCHEMA,
        "runGroup": "attack-lab/2026-12-15/0a0b0c0d",
        "scenarioId": "attack_lab/normal",
        "scenarioVersion": 1,
        "expectedClass": None,
        "referenceSource": "attacker_generator_log",
        "preregistrationSha256": "0" * 64,
        "startedUtc": "2026-12-15T10:00:00.000000Z",
        "endedUtc": "2026-12-15T10:00:20.000000Z",
        "clock": {"domain": "attack-lab/0a0b0c0d", "startedMonotonic": 1.0, "endedMonotonic": 21.0},
        "visibility": {"coverage": "both_directions", "snaplen": 128, "path": "loopback"},
        "completion": "completed",
        "counters": {},
        "seq": 0,
        "prev": lab.GENESIS,
    }
    legacy["hash"] = lab.sha256(legacy)
    ref = rl.references([legacy])[0]
    assert ref.usable
    assert ref.label.capture_group == "attack-lab/2026-12-15/0a0b0c0d"
    with pytest.raises(rl.ReferenceLogError, match="clock source"):
        rl.validate(legacy | {"clock": {**legacy["clock"], "source": "rdtsc"}})
    with pytest.raises(rl.ReferenceLogError, match="processSession"):
        rl.validate(legacy | {"processSession": "Not An Id"})


# ------------------------------------------------------------------ K2: design and ICC
def test_planned_design_is_six_groups_at_an_assumed_icc() -> None:
    d = pr.planned_design()
    assert d == {
        "sessionGroups": 6,
        "icc": 0.02,
        "iccBasis": "planning_assumption_not_measured",
        "positivesPerClass": 42,
        "negatives": 96,
        "classes": ["ddos", "dos"],
        "runsZeroErrors": 180,
        "dosScenarioMinimumEach": 14,
    }
    limits = pr.adequacy()["limitations"]
    assert "icc_0_02_is_a_planning_assumption_not_a_measurement" in limits
    assert "an_application_restart_is_a_boundary_not_proof_of_independence" in limits
    assert pr.ICC_SENSITIVITY == (0.0, 0.01, 0.02, 0.05, 0.10)  # sensitivity kept
    assert pr.TARGETS["recall_min"] == 0.90  # targets unchanged


# ------------------------------------------------------------------ K3: dos scenarios
def _dos_ledger(
    syn: tuple[int, int], udp: tuple[int, int], *, groups: int = 6, neg_abstain: int = 0
) -> lab.Ledger:
    """(units, misses) per dos scenario, spread over groups; 16 negatives per group, the first
    ``neg_abstain`` of them abstaining, the rest silent."""
    led = lab.Ledger(ad.registry())
    n, abstained = 0, 0
    plan = [("syn_flood", "single_source_flood", *syn), ("udp_flood", "udp_icmp_flood", *udp)]
    for g in range(groups):
        for scenario, detector, units, misses in plan:
            for i in range(units // groups):
                n += 1
                miss = i < misses // groups + (1 if g < misses % groups else 0)
                obs = (
                    lab.Observation("no_candidate", None, (), None)
                    if miss
                    else lab.Observation("candidate", "dos", (detector,), 1e9 + n)
                )
                ref = lab.ReferenceLabel("independent", "dos", 1e9 + n, f"{n:064x}", f"g{g}")
                cov = "both_directions" if scenario == "udp_flood" else "unknown"
                led.append(
                    lab.Session(
                        "attack_lab/" + scenario,
                        1,
                        "m",
                        ref,
                        lab.Visibility(cov, 128),
                        obs,
                        f"{n:064x}",
                    )
                )
        for _ in range(16):
            n += 1
            abstain = abstained < neg_abstain
            abstained += abstain
            ref = lab.ReferenceLabel("independent", None, 1e9 + n, f"{n:064x}", f"g{g}")
            led.append(
                lab.Session(
                    "attack_lab/normal",
                    1,
                    "m",
                    ref,
                    lab.Visibility("unknown", 128),
                    lab.Observation("abstain" if abstain else "no_candidate", None, (), None),
                    f"{n:064x}",
                )
            )
    return led


def _traces(n: int = 30, seconds: float = 9.0, conditions: Any = K5_OK) -> list[dict[str, Any]]:
    gen = Clock("utc", "gen", 0.01)
    out = []
    for _ in range(n):
        t = measure(
            "lab_live",
            [
                Stamp("reference_onset", 0.0, gen, "reference_log"),
                Stamp("frontend_visible", seconds, gen, "frontend"),
            ],
        )
        out.append(t | ({"conditions": conditions} if conditions is not None else {}))
    return out


def test_dos_is_judged_as_one_class_and_per_scenario() -> None:
    good = pr.assess(
        _dos_ledger((24, 0), (24, 0)), "m", latency_traces=_traces(), integrity_ok=True
    )
    dos = good["perClass"]["dos"]
    assert set(dos["byScenario"]) == {"attack_lab/syn_flood", "attack_lab/udp_flood"}
    assert dos["byScenario"]["attack_lab/udp_flood"]["units"] == 24
    assert dos["targetsMet"]["eachScenario"] is True
    assert good["verdict"] == "TARGETS_MET"
    # 60 syn runs carry the class while udp misses 6 of 18: pooled recall 72/78, udp alone 0.67.
    weak = pr.assess(
        _dos_ledger((60, 0), (18, 6)), "m", latency_traces=_traces(), integrity_ok=True
    )
    wd = weak["perClass"]["dos"]
    assert wd["recall"] >= 0.9
    assert wd["byScenario"]["attack_lab/udp_flood"]["met"] is False
    assert wd["targetsMet"]["eachScenario"] is False
    assert weak["verdict"] == "TARGETS_NOT_MET"
    # Too few runs of one scenario fail its share even with no miss.
    thin = pr.assess(
        _dos_ledger((72, 0), (12, 0)), "m", latency_traces=_traces(), integrity_ok=True
    )
    assert thin["perClass"]["dos"]["byScenario"]["attack_lab/udp_flood"]["shareMet"] is False


# ------------------------------------------------------------------ K4: abstentions on negatives
def test_negative_abstentions_stay_in_the_sample_and_have_a_coverage_condition() -> None:
    few = pr.assess(
        _dos_ledger((24, 0), (24, 0), neg_abstain=3),
        "m",
        latency_traces=_traces(),
        integrity_ok=True,
    )
    neg = few["negativeControls"]
    assert neg["units"] == 96
    assert neg["abstain"] == 3
    assert neg["evaluableUnits"] == 93
    assert neg["coverageConditionMet"] is True
    assert neg["conservativeRateAbstainAsAlarm"] == round(3 / 96, 4)
    assert few["verdict"] == "TARGETS_MET"
    many = pr.assess(
        _dos_ledger((24, 0), (24, 0), neg_abstain=6),
        "m",
        latency_traces=_traces(),
        integrity_ok=True,
    )
    assert many["negativeControls"]["units"] == 96  # never silently removed
    assert many["negativeControls"]["coverageConditionMet"] is False
    assert many["negativeControls"]["targetMet"] is False
    assert many["verdict"] == "TARGETS_NOT_MET"


# ------------------------------------------------------------------ K5: latency validity
def test_latency_trace_validity_reasons() -> None:
    assert pr.latency_trace_reasons(K5_OK) == []
    assert pr.latency_trace_reasons(None) == ["k5_conditions_not_recorded"]
    cases = {
        "sameHost": (False, "k5_not_same_host"),
        "visibilityState": ("hidden", "k5_tab_not_visible"),
        "visibleSinceUtc": ("2026-12-22T10:00:01Z", "k5_tab_hidden_after_alert_persisted"),
        "clockStep": (True, "k5_wall_clock_step"),
        "utcMonotonicDisagreementSeconds": (0.051, "k5_utc_monotonic_disagreement"),
    }
    for key, (value, reason) in cases.items():
        assert pr.latency_trace_reasons(K5_OK | {key: value}) == [reason], key
    assert "k5_tab_hidden_after_alert_persisted" in pr.latency_trace_reasons(
        K5_OK | {"visibleSinceUtc": None}
    )


def test_invalid_latency_traces_are_counted_not_hidden() -> None:
    led = _dos_ledger((24, 0), (24, 0))
    traces = [*_traces(25), *_traces(5, conditions=K5_OK | {"visibilityState": "hidden"})]
    res = pr.assess(led, "m", latency_traces=traces, integrity_ok=True)
    assert res["latency"]["traces"] == 30
    assert res["latency"]["measured"] == 25
    assert res["latency"]["unmeasured"] == {"k5_tab_not_visible": 5}
    unrecorded = pr.assess(led, "m", latency_traces=_traces(conditions=None), integrity_ok=True)
    assert unrecorded["latency"]["measured"] == 0
    assert unrecorded["latencyTargetMet"] is False


# ------------------------------------------------------------------ evidence
def test_committed_draft_4_matches_the_code() -> None:
    path = EVIDENCE / "preregistration-draft-4.json"
    if not path.exists():
        pytest.skip("evidence not generated yet")
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved == json.loads(json.dumps(pr.draft()))
    assert saved["sha256"] == pr.DRAFT_SHA256
    assert saved["status"] == "draft_k1_k5_accepted_unsealed"
