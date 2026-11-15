"""Engine: event time, lateness, duplicates, replay determinism, checkpoints,
provenance, bounds, and catalog/config/explanation consistency."""

from __future__ import annotations

import ipaddress
import json
import struct
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from agnobet_detector.config import DetectorSettings, LoadedConfig, load_config
from agnobet_detector.detectors import REGISTRY
from agnobet_detector.engine import Engine, SignalOut
from agnobet_detector.explain import EXPLANATIONS, MITRE_NOTES, MITRE_RATIONALE, TITLES
from agnobet_detector.features import label_features, shannon_entropy, split_domain
from agnobet_detector.scenario import build_packets
from agnobet_ingest.fixture import render_pcap
from agnobet_schema import DetectionSignal, NetworkEvent
from agnobet_schema.detectors import DETECTOR_CATALOG

from .conftest import RUN, flow, run_events

LIVE_SENSOR = UUID("5e000000-0000-4000-8000-0000000000aa")


def _scan(start: float = 1.0, **kw: Any) -> list[NetworkEvent]:
    return [
        flow("10.30.0.66", "10.30.0.80", p, start + i * 0.1, sport=40000 + i, state="REJ", **kw)
        for i, p in enumerate(range(20, 60))
    ]


def _summary(signals: list[SignalOut]) -> list[tuple[str, str, int]]:
    return sorted(
        (str(s.signal.id), str(s.signal.rule_id), s.row["evidence_count"]) for s in signals
    )


def test_empty_input_produces_nothing(engine: Engine) -> None:
    assert run_events(engine, []) == []
    assert engine.stats.events == 0


def test_duplicate_events_are_ignored(engine: Engine) -> None:
    events = _scan()
    signals = run_events(engine, events + events)
    assert engine.stats.duplicates == 40
    assert len(signals) == 1
    assert signals[0].row["evidence_count"] == 40


def test_out_of_order_input_gives_identical_signals(
    loaded: LoadedConfig, settings: DetectorSettings
) -> None:
    events = _scan()
    a = run_events(Engine(loaded, settings), events)
    b = run_events(Engine(loaded, settings), list(reversed(events)))
    assert _summary(a) == _summary(b) != []
    assert a[0].row["context"]["metrics"] == b[0].row["context"]["metrics"]


def test_signal_ids_are_deterministic(loaded: LoadedConfig, settings: DetectorSettings) -> None:
    ids1 = _summary(run_events(Engine(loaded, settings), _scan()))
    ids2 = _summary(run_events(Engine(loaded, settings), _scan()))
    assert ids1 == ids2


def test_checkpoint_roundtrip_equals_uninterrupted_run(
    loaded: LoadedConfig, settings: DetectorSettings
) -> None:
    upload = flow("10.30.0.99", "198.51.100.25", 9443, 1500, orig=12 * 1024 * 1024, resp=3)
    events = [*_scan(), upload]
    reference = run_events(Engine(loaded, settings), events)

    first = Engine(loaded, settings)
    for e in events[:17]:
        first.process(e)
    state = json.loads(json.dumps(first.dump()))  # exactly what PostgreSQL stores
    second = Engine(loaded, settings)
    second.load(state)
    resumed = run_events(second, events[17:])
    assert _summary(resumed) == _summary(reference)
    assert len(reference) == 2


def test_checkpoint_of_a_different_config_is_refused(
    loaded: LoadedConfig, settings: DetectorSettings
) -> None:
    eng = Engine(loaded, settings)
    state = eng.dump()
    state["config_version"] = "other"
    with pytest.raises(ValueError, match="config_version"):
        Engine(loaded, settings).load(state)


def test_events_for_a_finalized_recording_are_recorded_as_late(engine: Engine) -> None:
    events = _scan()
    for e in events[:-1]:
        engine.process(e)
    engine.finalize_partition(f"run:{RUN}", "run_complete")
    assert engine.process(events[-1]) == "late"
    _, late = engine.take()
    assert late
    assert late[0].reason == "partition_closed"
    assert late[0].detector_id == "port_scan"
    assert engine.process(events[0]) == "duplicate"  # already-seen ids are duplicates, not late


def test_live_watermark_finalizes_and_late_events_are_recorded(engine: Engine) -> None:
    live: dict[str, Any] = {"origin": "live_capture", "sensor": LIVE_SENSOR}
    for e in _scan(**live):
        engine.process(e)
    assert engine.take()[0] == []  # window still open
    # An event 10 minutes later moves the watermark past the scan window.
    engine.process(flow("10.30.0.5", "10.30.0.6", 80, 601, **live))
    signals, _ = engine.take()
    assert [s.signal.rule_id for s in signals] == ["port_scan.vertical"]
    assert signals[0].signal.provenance.origin.value == "derived"
    assert signals[0].signal.provenance.is_synthetic is False
    # A straggler for the finalized window is late, not re-evaluated.
    straggler = flow("10.30.0.66", "10.30.0.80", 99, 5, sport=49999, state="REJ", **live)
    assert engine.process(straggler) == "late"
    _, late = engine.take()
    assert [r.reason for r in late] == ["window_finalized"]


def test_run_completion_is_deterministic(engine: Engine) -> None:
    events = _scan()
    for e in events:
        engine.process(e)
    assert engine.complete_runs({str(RUN): ("published", 41)}) == []  # one event still missing
    assert engine.complete_runs({str(RUN): ("running", 40)}) == []
    assert engine.complete_runs({str(RUN): ("published", 40)}) == [f"run:{RUN}"]
    assert engine.stats.finalized == {"run_complete": 1}
    assert len(engine.take()[0]) == 1


def test_idle_flush_finalizes_incomplete_recordings(
    loaded: LoadedConfig, settings: DetectorSettings
) -> None:
    now = [0.0]
    eng = Engine(loaded, settings, clock=lambda: now[0])
    for e in _scan():
        eng.process(e)
    assert eng.flush_idle() == []
    now[0] = loaded.config.time.idle_flush_seconds + 1
    assert eng.flush_idle() == [f"run:{RUN}"]
    assert eng.stats.finalized == {"idle_flush": 1}


def test_lab_and_replay_recordings_never_share_windows(engine: Engine) -> None:
    other_run = UUID("7d1d6c3e-0000-4000-8000-000000000002")
    half_lab = _scan()[:20]
    half_real = [
        flow(
            "10.30.0.66",
            "10.30.0.80",
            p,
            3 + i * 0.1,
            sport=45000 + i,
            state="REJ",
            run_id=other_run,
            origin="pcap_replay",
        )
        for i, p in enumerate(range(60, 80))
    ]
    assert run_events(engine, half_lab + half_real) == []  # 20 + 20 never combined


def test_lab_signals_are_marked_synthetic(engine: Engine) -> None:
    s = run_events(engine, _scan())[0]
    assert s.signal.provenance.origin.value == "lab_simulation"
    assert s.row["is_synthetic"] is True
    assert s.row["origin"] == "lab_simulation"


def test_replay_origin_signals_are_derived(engine: Engine) -> None:
    s = run_events(engine, _scan(origin="pcap_replay"))[0]
    assert s.row["origin"] == "derived"
    assert s.row["is_synthetic"] is False


def test_state_is_bounded(loaded: LoadedConfig, settings: DetectorSettings) -> None:
    det = loaded.config.detectors
    small = det.port_scan.model_copy(update={"max_entities": 10})
    cfg = loaded.config.model_copy(
        update={"detectors": det.model_copy(update={"port_scan": small})}
    )
    eng = Engine(loaded.model_copy(update={"config": cfg}), settings)
    for i in range(50):  # 50 distinct sources, cap 10 entity-windows
        eng.process(flow(f"10.30.5.{i}", "10.30.0.80", 80, 1 + i * 0.1, sport=40000 + i))
    port_scan = next(d for d in eng.detectors if d.detector_id == "port_scan")
    assert port_scan.stats.entity_overflow == 40
    assert port_scan.open_records() == 10


def test_every_signal_is_a_valid_contract(engine: Engine) -> None:
    for s in run_events(engine, _scan()):
        again = DetectionSignal.model_validate_json(s.signal.model_dump_json())
        assert again.schema_version == "1.2"
        assert again.context is not None
        assert all(c.met for c in again.context.conditions if c.required)


def test_contract_rejects_inconsistent_conditions(engine: Engine) -> None:
    s = run_events(engine, _scan())[0]
    data = json.loads(s.signal.model_dump_json())
    data["context"]["conditions"][0]["met"] = False
    with pytest.raises(ValidationError):
        DetectionSignal.model_validate(data)


# --------------------------------------------------------------------------- catalog / config


def test_registry_matches_catalog_and_templates() -> None:
    assert {d["id"]: d["version"] for d in DETECTOR_CATALOG} == {
        k: v.version for k, v in REGISTRY.items()
    }
    for d in DETECTOR_CATALOG:
        for rule in d["rules"]:
            key = f"{d['id']}.{rule}"
            assert key in TITLES
            assert key in EXPLANATIONS
            for lang in ("en", "tr"):
                assert TITLES[key][lang]
                assert EXPLANATIONS[key][lang]
        for t in d["techniques"]:
            assert f"{d['id']}:{t}" in MITRE_RATIONALE
    for note in MITRE_NOTES.values():
        assert note["en"]
        assert note["tr"]


def test_default_config_is_valid_and_hashed() -> None:
    loaded = load_config()
    assert loaded.config.config_version == "2026.11.1"
    assert len(loaded.sha256) == 64


@pytest.mark.parametrize(
    ("snippet", "message"),
    [
        (
            'config_version = "x"\n[detectors.port_scan]\nwindow_seconds = 60\nmystery = 1\n',
            "mystery",
        ),
        (
            'config_version = "x"\n[detectors.port_scan]\nvertical_min_ports = 1\n',
            "vertical_min_ports",
        ),
        (
            'config_version = "x"\n[detectors.outbound_transfer]\ninternal_networks = ["nope"]\n',
            "internal_networks",
        ),
        ('config_version = "../etc"\n', "config_version"),
    ],
)
def test_invalid_config_is_rejected(tmp_path: Path, snippet: str, message: str) -> None:
    path = tmp_path / "bad.toml"
    path.write_text(snippet, encoding="utf-8")
    with pytest.raises(ValidationError, match=message):
        load_config(path)


# --------------------------------------------------------------------------- features


def test_feature_formulas() -> None:
    assert shannon_entropy("") == 0.0
    assert shannon_entropy("aaaa") == 0.0
    assert shannon_entropy("abcd") == pytest.approx(2.0)
    parts = split_domain("a.b.example.co.uk")
    assert parts is not None
    assert parts.registered == "example.co.uk"
    assert parts.subdomain == "a.b"
    assert split_domain("localhost") is None
    f = label_features("xkcdqwrtz9")
    assert f.max_consonant_run == 9
    assert f.digit_ratio == pytest.approx(0.1)


# --------------------------------------------------------------------------- scenario pcap


def test_scenario_pcap_is_deterministic_and_never_targets_public_addresses() -> None:
    a, b = render_pcap(build_packets()), render_pcap(build_packets())
    assert a == b
    allowed = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "198.51.100.0/24", "203.0.113.0/24")]
    offset = 24
    seen: set[str] = set()
    while offset < len(a):
        _, _, incl, _ = struct.unpack("<IIII", a[offset : offset + 16])
        frame = a[offset + 16 : offset + 16 + incl]
        offset += 16 + incl
        if frame[12:14] == b"\x08\x00":
            seen.add(str(ipaddress.ip_address(frame[26:30])))
            seen.add(str(ipaddress.ip_address(frame[30:34])))
    assert seen
    for addr in seen:
        assert any(ipaddress.ip_address(addr) in n for n in allowed), addr
