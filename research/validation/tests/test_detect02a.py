"""DETECT-02A. Validation lab and application telemetry contract. Offline fixtures only."""

import copy
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from research.detection import flood_benchmark as fb
from research.validation import app_telemetry as at
from research.validation import lab

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "app_telemetry_synthetic.jsonl"
H = "a" * 64


def registry() -> lab.ScenarioRegistry:
    r = lab.ScenarioRegistry()
    r.register(
        lab.Scenario(
            "udp.flood", 1, "attack", "ddos", ("distributed_flood",), "both_directions", "x"
        )
    )
    r.register(lab.Scenario("normal.web", 1, "negative_control", None, (), "unknown", "y"))
    return r


def session(
    sid: str,
    *,
    cls: str | None,
    disposition: str,
    group: str,
    n: int,
    source: str = "independent",
    mech: str = "m",
) -> lab.Session:
    return lab.Session(
        scenario_id=sid,
        scenario_version=1,
        mechanism=mech,
        reference=lab.ReferenceLabel(source, cls, 100.0 if cls else None, f"{n:064x}", group),  # type: ignore[arg-type]
        visibility=lab.Visibility("both_directions", 128),
        observation=lab.Observation(
            disposition,  # type: ignore[arg-type]
            "flood_unattributed" if disposition == "candidate" else None,
            (),
            112.5 if disposition == "candidate" else None,
        ),
        input_sha256=f"{n:064x}",
    )


def test_gate_is_the_preregistered_one() -> None:
    assert lab.METRIC_GATE == fb.METRIC_GATE


def test_registry_rejects_silent_redefinition_and_bad_scenarios() -> None:
    r = registry()
    with pytest.raises(ValueError, match="version bump"):
        r.register(lab.Scenario("udp.flood", 1, "attack", "dos", (), "unknown", "changed"))
    r.register(lab.Scenario("udp.flood", 2, "attack", "dos", (), "unknown", "changed"))
    with pytest.raises(ValueError, match="controls"):
        lab.Scenario("bad", 1, "negative_control", "ddos", (), "unknown", "")
    with pytest.raises(ValueError, match="no detector"):
        lab.Scenario("bad", 1, "negative_control", None, ("distributed_flood",), "unknown", "")
    empty = lab.ScenarioRegistry()
    empty.register(lab.Scenario("only.attack", 1, "attack", "dos", (), "unknown", ""))
    assert empty.classes_without_negative_control() == ["dos"]
    assert registry().classes_without_negative_control() == []


def test_session_ids_are_deterministic_and_visibility_is_enforced() -> None:
    a = session("udp.flood", cls="ddos", disposition="candidate", group="g1", n=1)
    b = session("udp.flood", cls="ddos", disposition="candidate", group="g1", n=1)
    assert a.session_id == b.session_id
    ledger = lab.Ledger(registry())
    blind = session("udp.flood", cls="ddos", disposition="candidate", group="g1", n=2)
    blind.visibility = lab.Visibility("unknown", 128)
    with pytest.raises(ValueError, match="both directions"):
        ledger.append(blind)
    ledger.append(a)
    with pytest.raises(ValueError, match="duplicate"):
        ledger.append(b)


def test_latency_contract_never_reports_live_from_offline() -> None:
    s = session("udp.flood", cls="ddos", disposition="candidate", group="g", n=3)
    kinds = {x.kind: x for x in lab.latency(s.reference, s.observation)}
    assert kinds["packet_time"].seconds == 12.5
    assert kinds["live_wallclock"].seconds is None
    assert kinds["live_wallclock"].basis == "not_measured"
    assert "offline_processing" not in kinds
    neg = session("normal.web", cls=None, disposition="no_candidate", group="g", n=4)
    assert {x.kind: x.seconds for x in lab.latency(neg.reference, neg.observation)}[
        "packet_time"
    ] is None
    with pytest.raises(ValueError, match="decision time"):
        lab.Observation("no_candidate", None, (), 5.0)


def test_ledger_detects_tampering_reordering_and_removal() -> None:
    ledger = lab.Ledger(registry())
    for n in range(4):
        ledger.append(session("normal.web", cls=None, disposition="no_candidate", group="g", n=n))
    assert lab.Ledger.verify(ledger.entries)
    edited = copy.deepcopy(ledger.entries)
    edited[1]["record"]["observation"]["disposition"] = "candidate"
    assert not lab.Ledger.verify(edited)
    assert not lab.Ledger.verify([ledger.entries[1], ledger.entries[0], *ledger.entries[2:]])
    assert not lab.Ledger.verify(ledger.entries[1:])
    ledger.entries = edited
    with pytest.raises(ValueError, match="integrity"):
        lab.report(ledger, ("m",))


def test_rates_stay_null_unless_every_gate_condition_holds() -> None:
    def build(source: str, groups: int, pos: int, neg: int) -> dict[str, Any]:
        ledger = lab.Ledger(registry())
        n = 0
        for i in range(pos):
            n += 1
            ledger.append(
                session(
                    "udp.flood",
                    cls="ddos",
                    disposition="candidate" if i % 4 else "no_candidate",
                    group=f"g{i % groups}",
                    n=n,
                    source=source,
                )
            )
        for i in range(neg):
            n += 1
            ledger.append(
                session(
                    "normal.web",
                    cls=None,
                    disposition="candidate" if i == 0 else "no_candidate",
                    group=f"g{i % groups}",
                    n=n,
                    source=source,
                )
            )
        return lab.evaluate(ledger, "m")

    # In-memory arithmetic fixture, not evidence: it only checks the formulas behind the gate.
    met = build("independent", 2, 40, 40)
    c = met["perClass"]["ddos"]
    assert c["metricGate"] == "MET"
    assert c["recall"] == 0.75
    assert c["precision"] == round(30 / 31, 4)
    assert met["negativeControls"]["falseAlarmRate"] == 0.025
    assert c["prAuc"] is None
    for blocked, reason in (
        (build("schedule_context", 2, 40, 40), "label_source_schedule_context"),
        (build("independent", 1, 40, 40), "insufficient_independent_captures"),
        (build("independent", 2, 29, 40), "insufficient_positive_units"),
        (build("independent", 2, 40, 29), "insufficient_negative_units"),
    ):
        row = blocked["perClass"]["ddos"]
        assert row["metricGate"] == "NOT_MET"
        assert reason in row["metricBlockers"]
        assert row["precision"] is row["recall"] is row["f1"] is None


@pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")
def test_existing_records_run_end_to_end_and_reproducibly() -> None:
    from research.validation import offline_fixtures as of

    first, second = of.run(), of.run()
    assert first == second
    syn = first["synthetic"]["results"]
    assert syn["v1"]["perClass"]["ddos"]["metricGate"] == "NOT_MET"
    if of.CIC2018_EVIDENCE.is_file():
        cic = first["cic2018"]["results"]
        assert cic["v1"]["negativeControls"] == {
            "units": 90,
            "falseCandidates": 0,
            "abstain": 0,
            "falseAlarmRate": None,
        }
        assert cic["shadow_unknown"]["perClass"]["ddos"]["abstain"] == 6
        assert cic["v1"]["latency"]["packetTimeSeconds"]["n"] == 0  # schedule labels have no onset
    assert "172." not in json.dumps(first)


def fixtures() -> dict[str, dict[str, Any]]:
    rows = [json.loads(line) for line in FIXTURES.read_text(encoding="utf-8").splitlines()]
    return {r["_fixture"]: r["event"] for r in rows}


def test_telemetry_fixtures_validate_and_privacy_is_fail_closed() -> None:
    events = fixtures()
    assert {k: at.validate(v).health for k, v in events.items()}[
        "slow_headers_synthetic"
    ] == "degraded"
    good = events["normal"]
    cases: list[tuple[Callable[[dict[str, Any]], None], str]] = [
        (lambda e: e.update(clientIp="203.0.113.9"), "forbidden_field"),
        (lambda e: e["source"].update(serviceId="web01.example.com"), "invalid_source"),
        (lambda e: e["requests"].update(path="/login"), "forbidden_field"),
        (lambda e: e["source"].update(kind="10.0.0.1"), "address_in_event"),
        (lambda e: e["privacy"].update(payloadIncluded=True), "privacy_violation"),
        (lambda e: e.update(schema="agnobet-app-telemetry-v2"), "unknown_schema"),
        (lambda e: e["requests"].update(completed=10_000), "inconsistent_requests"),
        (lambda e: e["window"].update(seconds=600), "invalid_window"),
        (lambda e: e["requests"].update(total=-1), "invalid_count"),
        (lambda e: e.update(extra=1), "invalid_event"),
    ]
    for mutate, reason in cases:
        bad = copy.deepcopy(good)
        mutate(bad)
        with pytest.raises(at.TelemetryError, match=reason):
            at.validate(bad)


def test_correlation_is_never_a_verified_class() -> None:
    ev = {k: at.validate(v) for k, v in fixtures().items()}
    svc = "svc-0123456789abcdef"

    def win(e: at.AppWindow, d: str) -> dict[str, Any]:
        return {"start": e.start, "seconds": 10, "disposition": d}

    normal = at.correlate(win(ev["normal"], "no_candidate"), [ev["normal"]], service_id=svc)
    crowd = at.correlate(
        win(ev["flash_crowd_normal"], "no_candidate"), [ev["flash_crowd_normal"]], service_id=svc
    )
    slow = at.correlate(
        win(ev["slow_headers_synthetic"], "no_candidate"),
        [ev["slow_headers_synthetic"]],
        service_id=svc,
    )
    vol = at.correlate(
        win(ev["volumetric_overload_synthetic"], "candidate"),
        [ev["volumetric_overload_synthetic"]],
        service_id=svc,
    )
    unsynced = at.correlate(
        win(ev["clock_unsynced"], "candidate"), [ev["clock_unsynced"]], service_id=svc
    )
    other = at.correlate(
        win(ev["normal"], "candidate"), [ev["normal"]], service_id="svc-ffffffffffffffff"
    )
    assert (
        normal["evidenceLevel"] == crowd["evidenceLevel"] == "no_stress"
    )  # a busy but healthy service is not an attack
    assert slow["evidenceLevel"] == "app_only"
    assert slow["candidate"] == "application_layer_dos"
    assert {"incomplete_requests", "slow_connections"} <= set(slow["appIndicators"])
    assert vol["evidenceLevel"] == "corroborated"
    assert vol["candidate"] is None
    assert unsynced["evidenceLevel"] == other["evidenceLevel"] == "insufficient"
    assert unsynced["appWindowsRejected"] == 1
    assert all(r["verifiedClass"] is None for r in (normal, crowd, slow, vol, unsynced, other))
