"""The packaged long DDoS replay is derived deterministically from verified target windows.

Recomputes every figure through the detector; nothing is hard-coded into the API.
Skips when the local evidence artifacts are not present (e.g. on another machine).
"""

import json
import os
from pathlib import Path

import pytest

from ddos_relative_window import DdosShadowDetector, FIXED_DDOS_THRESHOLD
import prepare_ddos_extended as prep

EVIDENCE = Path(os.environ.get("LOCALAPPDATA", "")) / "AgNobet" / "professional-soc-live"
SOURCE = EVIDENCE / "cicids2017-specialists-20261207" / "target-windows.json"
LEGACY = EVIDENCE / "windows-full-soc-20261207" / "replay-inputs" / "ddos_friday_extended.json"
pytestmark = pytest.mark.skipif(not SOURCE.is_file(), reason="local CICIDS2017 target-window evidence not present")


def score(payload):
    detector = DdosShadowDetector(source="offline_replay", freeze_after_warmup=True)
    for w in payload["warmupWindows"]:
        detector.observe(w, evidence_input_sha256="x", force_benign_warmup=True)
    for w in payload["evaluationWindows"]:
        detector.observe(w, evidence_input_sha256="x")
    return detector.summary()


def test_derivation_is_deterministic_and_complete():
    first, entry = prep.derive(SOURCE.read_bytes())
    second, _ = prep.derive(SOURCE.read_bytes())
    assert first == second
    payload = json.loads(first)
    assert entry["sourceArtifactSha256"] == prep.SOURCE_SHA256
    assert payload["sourceTarget"] == "target-10"  # 192.168.10.50 in the sorted CICIDS2017 scope
    for w in payload["warmupWindows"] + payload["evaluationWindows"]:
        assert set(prep.FIELDS) <= set(w) and sum(w["protocol_packets"].values()) == w["packets"]


def test_recomputed_shadow_result_matches_research_evidence():
    summary = score(json.loads(prep.derive(SOURCE.read_bytes())[0]))
    assert summary["threshold"] == pytest.approx(FIXED_DDOS_THRESHOLD)
    assert (summary["warmupWindows"], summary["evaluatedWindows"], summary["aboveThresholdCandidates"]) == (12, 69, 64)
    assert summary["maxScore"] == pytest.approx(5.7293, abs=5e-5)
    assert (summary["alertsGenerated"], summary["incidentsGenerated"], summary["shadowMode"]) == (0, 0, True)
    assert summary["baselines"]["target-1"]["tcpMean"] == pytest.approx(0.9683, abs=5e-5)


@pytest.mark.skipif(not LEGACY.is_file(), reason="legacy package input not present")
def test_legacy_input_explains_the_lower_score():
    legacy = json.loads(LEGACY.read_bytes())
    canonical = json.loads(prep.derive(SOURCE.read_bytes())[0])
    for old, new in zip(legacy["warmupWindows"] + legacy["evaluationWindows"],
                        canonical["warmupWindows"] + canonical["evaluationWindows"]):
        assert (old["start_utc"], old["packets"], old["distinct_inbound_tuples"], old["incomplete_headers"],
                old["visible_sources"]) == (new["start_utc"], new["packets"], new["distinct_inbound_tuples"],
                                            new["incomplete_transport_headers"], new["visibly_distinct_sources"])
        assert "protocol_packets" not in old
    assert score(legacy)["maxScore"] == pytest.approx(5.6976, abs=5e-5)
