"""Phase 4C final integration: the detection states accepted in Phase 5B stay as they were, and the SOC-03 numbers
the packaged SOC loads today are pinned separately from the historical acceptance evidence (which is not edited)."""

import json
import tempfile
from collections import Counter
from pathlib import Path

import ids_engines as ie
import soc_engine
from live_ids import DETECTORS
from soc_engine import LocalSocStore
from test_soc_engine_and_api import _make_users
from test_virtual_lab import APP

HISTORICAL = Path(__file__).resolve().parents[2] / "docs/evidence/claude-full-completion/windows-acceptance.json"


def test_phase5b_detection_states_are_preserved():
    assert {n for n, s in DETECTORS.items() if s["liveAlert"]} == {"portscan_behavior"}
    assert DETECTORS["portscan_behavior"]["gate"] == "live_candidate"
    for shadow in ("udp_icmp_flood", "ddos_relative_window", "single_source_flood", "beacon_periodicity"):
        assert DETECTORS[shadow]["gate"] == "shadow_ready" and DETECTORS[shadow]["liveAlert"] is False
    assert DETECTORS["ctu13_botnet_model"]["gate"] == "blocked"
    assert ie.LAB_LIVE_PUBLISH_ENABLED is False and soc_engine.LAB_LIVE_RUNS_ENABLED is False


def test_soc03_current_counts_are_separate_from_the_historical_evidence():
    with tempfile.TemporaryDirectory() as d:
        store = LocalSocStore(Path(d), APP, _make_users())
        rules = Counter(f"{s['detector']}.{s['rule']}" for s in store.signals)
        current = {"events": len(store.events), "signals": len(store.signals), "incidents": len(store.incidents_by_id)}
    # Current (Phase 5A/5B detectors): horizontal scan added, duplicate SSH/outbound/signature signals merged.
    assert current == {"events": 861, "signals": 8, "incidents": 7}
    assert rules["port_scan.horizontal_port_scan"] == 1 and rules["ids_signature.suricata_sid_9000001"] == 1
    # Historical acceptance (packaged ZIP run) stays as recorded: 861 -> 8 -> 8. It is evidence, not a target.
    soc = json.loads(HISTORICAL.read_text(encoding="utf-8"))["socReal"]
    assert (soc["telemetryTotal"], soc["signalsTotal"], soc["incidentsTotal"]) == (861, 8, 8)
