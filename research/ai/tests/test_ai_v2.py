"""AI-02A: label fallback, spread rule, episodes, V1 watch and the committed evidence."""

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest

from research.ai import compare2, external, extract2, iot23, v1review
from research.ai.features2 import FEATURES, SCHEMA_SHA256

EVIDENCE = compare2.EVIDENCE
OLD = {
    "docs/evidence/ai-01/dataset-compatibility.json": "7aaa077c",
    "docs/evidence/ai-01a/results.json": "6171f5fb",
    "docs/evidence/ai-01b/exploratory.json": "dd61e872",
    "docs/evidence/ai-01b/freeze.json": "22b58912",
    "docs/evidence/ai-01b/results.json": "b42998c8",
    "docs/v2/AI_01A_MODEL_REGISTRY.json": "e9cb4ed3",
}


def flow(start: float, seconds: float, ports: tuple[int, int], label: str) -> str:
    cells = [str(start), "C1", "10.0.0.2", str(ports[0]), "192.0.2.7", str(ports[1]), "udp", "-",
             str(seconds), *["-"] * 12, label, "DDoS" if label == "Malicious" else "-"]  # fmt: skip
    return "\t".join(cells)


def test_a_packet_without_ports_takes_the_label_only_when_all_flows_agree() -> None:
    lines = [flow(100, 10, (1, 2), "Malicious"), flow(105, 10, (3, 4), "Malicious"),
             flow(112, 10, (5, 6), "Benign")]  # fmt: skip
    labels = iot23.FlowLabels(lines)
    pairs = compare2.PairLabels(labels)
    a, b = 0x0A000002, 0xC0000207
    key = iot23.flow_key("udp", a, None, b, None)
    assert labels.find(key, 106) is None  # rule v1 leaves it unmatched
    assert pairs.find(key, 106) == "malicious:DDoS"
    assert pairs.find(iot23.flow_key("udp", b, None, a, None), 106) == "malicious:DDoS"
    assert pairs.find(key, 113) is None  # two different labels cover it
    assert pairs.find(key, 500) is None  # nothing covers it
    assert pairs.find(iot23.flow_key("tcp", a, 1, b, 2), 106) is None


def row(targets: float | None, share: float | None, why: str = "") -> dict[str, Any]:
    values: list[float | None] = [None] * len(FEATURES)
    values[compare2.AT["attempt_targets_10m"]] = targets
    values[compare2.AT["attempts_answered_share_1m"]] = share
    return {"v2": values, "v2missing": {"attempts_answered_share_1m": why} if why else {}}


def test_the_spread_rule_abstains_instead_of_guessing() -> None:
    assert compare2.spread(row(100, 0.1), 50) is True
    assert compare2.spread(row(100, 0.9), 50) is False
    assert compare2.spread(row(50, 0.0), 50) is False
    assert compare2.spread(row(None, 0.0), 50) is None
    assert compare2.spread(row(100, None, "reverse_direction_not_seen"), 50) is None
    assert compare2.spread(row(100, None, "no_connection_attempt"), 50) is False


def test_repeated_windows_of_one_event_are_one_episode() -> None:
    assert compare2.episodes([]) == 0
    assert compare2.episodes([0, 10, 20, 90]) == 1  # 60 s of silence at most
    assert compare2.episodes([0, 10, 100]) == 2


def test_one_different_v1_value_is_noticed() -> None:
    class V:
        start, values, missing, quality = 10, (1.0, None), {"b": "x"}, {"packets": 1}

    old = {"start": 10, "values": [1.0, None], "missing": {"b": "x"}, "quality": {"packets": 1}}
    same: Any = [(V(), None)]
    assert extract2.differences([old], same) == 0
    assert extract2.differences([old | {"values": [1.0000001, None]}], same) == 1
    assert extract2.differences([old, old], same) == 2


def test_the_watched_history_counts_returning_peers() -> None:
    history = v1review.Watched()
    history["a"], history["b"] = [1], [1, 2]
    history.popitem(last=False)
    history["c"] = []
    history["a"] = []
    assert history.returned == 1
    assert dict(history.evicted_starts) == {1: 1}


@pytest.mark.parametrize("name", sorted(OLD))
def test_older_evidence_is_unchanged(name: str) -> None:
    data = (external.ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest().startswith(OLD[name])


def load(name: str) -> Any:
    return json.loads((EVIDENCE / name).read_text(encoding="utf-8"))


def test_the_evidence_states_its_limits_and_agrees_with_itself() -> None:
    comparison, parity = load("comparison.json"), load("parity.json")
    assert comparison["metrics"] is None
    assert comparison["protocol"] == extract2.PROTOCOL
    assert all(comparison["recomputedEqualsAi01b"].values())
    assert parity["different"] == 0
    assert len(parity["recordings"]) == len(extract2.RECORDINGS)
    assert load("features-v2.json")["schema"] == SCHEMA_SHA256
    pairs: dict[str, set[int]] = {}
    for run in load("benchmark.json")["runs"]:
        pairs.setdefault(run["recording"], set()).add(run["resultDigest"])
    assert all(len(v) == 1 for v in pairs.values())


def test_the_evidence_holds_no_address_file_name_or_user_path() -> None:
    files: list[Path] = sorted(EVIDENCE.glob("*.json"))
    assert len(files) >= 6
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", text), path.name
        assert not re.search(r"\.pcap|\.xz|Users|([0-9a-f]{2}:){5}", text), path.name
        assert not re.search(r'"(precision|recall|f1|prAuc|rocAuc)"', text), path.name
