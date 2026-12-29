"""AI-01B: download limits, flow labels, window labels, frozen evaluation. Constructed data only."""

import json
import re
import struct
import sys
from collections import Counter
from ipaddress import ip_address
from pathlib import Path
from typing import Any

import pytest

from research.ai import external, iot23
from research.ai.leakage import vector_problems

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")
ROOT = Path(__file__).resolve().parents[3]
HOST, PEER, OTHER = "192.168.50.2", "93.184.216.34", "93.184.216.35"
HEAD = "#separator \\x09\n#fields\tts\n"


def row(start: float, dst: str, port: int, label: str, detail: str, *, old: bool = False) -> str:
    cells = [str(start), "C1", HOST, "40000", dst, str(port), "tcp", "-", "5.0", "0", "0", "S0",
             "-", "-", "0", "S", "1", "60", "0", "0"]  # fmt: skip
    tail = f"(empty)   {label}   {detail}" if old else f"-\t{label}\t{detail}"
    return "\t".join([*cells, tail]) + "\n"


def tcp(src: str, dst: str, sport: int, dport: int, size: int = 0) -> bytes:
    def ip(text: str) -> bytes:
        return bytes(int(p) for p in text.split("."))

    segment = struct.pack("!HHIIBBHHH", sport, dport, 1, 0, 0x50, 0x02, 1024, 0, 0) + bytes(size)
    head = struct.pack("!BBHHHBBH", 0x45, 0, 20 + len(segment), 0, 0, 64, 6, 0) + ip(src) + ip(dst)
    return bytes(12) + b"\x08\x00" + head + segment


def test_only_listed_file_types_from_the_official_server_within_the_cap() -> None:
    assert all(iot23.allowed(n) for n in ("a.pcap", "a.pcap.xz", "README.md", "conn.log.labeled"))
    refused = ("a.exe.zip", "a.tar.gz", "sample", "a.elf", "conn.log", "a.pcap.zip", "mitm.out")
    assert not any(iot23.allowed(n) for n in refused)
    with pytest.raises(ValueError, match="official server"):
        iot23._open("https://example.org/a.pcap")
    planned = sum(s.recording_bytes + s.labels_bytes for s in iot23.SCENARIOS)
    assert planned < iot23.MAX_BYTES
    assert not iot23.looks_right("recording", b"MZ\x90\0")
    assert not iot23.looks_right("recording", b"\x7fELF")
    assert iot23.looks_right("labels", b"#separator \\x09")


def test_reserved_scenarios_are_not_evaluated() -> None:
    used = {s.folder for s in iot23.SCENARIOS}
    assert not used & set(iot23.RESERVED)
    assert not used & {n for names in iot23.NOT_SELECTED.values() for n in names}


def test_malware_hash_in_the_readme_is_never_taken_as_the_recording_digest() -> None:
    assert iot23.published_sha256("- SHA256: " + "a" * 64) is None
    assert iot23.published_sha256("SHA256:              " + "b" * 64 + "\n") == "b" * 64


@pytest.mark.parametrize("old", [True, False])
def test_both_label_layouts_and_the_time_join(old: bool) -> None:
    log = iot23.FlowLabels([
        HEAD, row(100, PEER, 23, "Malicious", "PartOfAHorizontalPortScan", old=old),
        row(200, PEER, 23, "Benign", "-", old=old), "broken\n",
    ])  # fmt: skip
    a, b = ip_address(HOST), ip_address(PEER)
    there = iot23.flow_key("tcp", a, 40000, b, 23)
    assert there == iot23.flow_key("tcp", b, 23, a, 40000)
    assert log.find(there, 103) == "malicious:PartOfAHorizontalPortScan"
    assert log.find(there, 201) == "benign"  # the same ports later are another flow
    assert log.find(there, 150) is None
    assert log.find(iot23.flow_key("tcp", a, 40001, b, 23), 103) is None
    assert log.problems == {"unreadable_row": 1}


def test_an_infected_device_is_not_an_attack_by_itself() -> None:
    def label(kind: str, **seen: int) -> str:
        return iot23.window_label(kind, Counter(seen))

    assert label("malicious", benign=9) == "unflagged_on_infected_device"
    assert label("malicious", benign=5, malicious=5) == "malicious"
    assert label("malicious", benign=6, malicious=4) == "mixed"
    assert label("malicious", benign=5, unmatched=5) == "unmatched"
    assert label("benign", benign=5) == "benign"
    assert label("benign", benign=5, malicious=1) == "conflict_malicious_in_benign_capture"


def build_rows(labels: list[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    packets = [(1000.0 + i, 254, tcp(HOST, PEER, 40000, 23, 200)) for i in range(200)]
    return iot23.extract("malicious", HOST, iter(packets), iot23.FlowLabels(labels))


def test_labels_change_the_window_label_but_never_the_model_input() -> None:
    line = row(1000, PEER, 23, "Malicious", "C&C").replace("\t5.0\t", "\t500.0\t")
    bad, facts = build_rows([line])
    good, _ = build_rows([line.replace("Malicious", "Benign")])
    assert [r["values"] for r in bad] == [r["values"] for r in good]
    assert {r["label"] for r in bad} == {"malicious"}
    assert {r["label"] for r in good} == {"unflagged_on_infected_device"}
    assert facts["identicalAtLiveSnaplen"] == facts["windows"] == len(bad)
    assert facts["longestFrame"] == 254
    assert not any(vector_problems(external.vector(r)) for r in bad)
    assert external.main_detail(bad[0]) == "C&C"


def test_a_cut_off_recording_is_reported_not_hidden() -> None:
    def broken() -> Any:
        yield 1000.0, 54, tcp(HOST, PEER, 1, 2)
        raise EOFError("cut")

    rows, facts = iot23.extract("benign", HOST, broken(), iot23.FlowLabels([]))
    assert facts["readStopped"] == "EOFError:cut"
    assert len(rows) == 1


def cells(bad: tuple[int, int], good: tuple[int, int]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for s in iot23.SCENARIOS:
        name, (windows, hits) = ("malicious", bad) if s.kind == "malicious" else ("benign", good)
        out[s.key] = {name: {"windows": windows, "candidates": hits, "abstained": 0}}
    return out


def test_the_reading_rule_needs_both_sides() -> None:
    assert external.generalises(cells((100, 60), (100, 5)))["result"]
    assert not external.generalises(cells((100, 40), (100, 0)))["result"]
    assert not external.generalises(cells((100, 100), (100, 6)))["result"]  # flags everything
    assert not external.generalises(cells((20, 20), (100, 0)))["result"]  # too few windows


def test_an_abstention_is_counted_and_is_not_a_candidate() -> None:
    rows = [{"label": "malicious"}] * 3
    assert external.tally(rows, [None, 2.0, 0.5], 1.0) == {
        "malicious": {"windows": 3, "candidates": 1, "abstained": 1}
    }


def test_flow_labels_do_not_pass_the_unchanged_metric_gate() -> None:
    many = {"a": [{"label": "malicious"}] * 100, "b": [{"label": "benign"}] * 100}
    gate = external.metric_gate(many)
    assert gate["status"] == "NOT_MET"
    assert gate["blockers"] == ["label_source_rules_on_the_same_recording"]
    assert set(gate["metrics"].values()) == {None}


def test_nothing_runs_without_a_committed_freeze(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "freeze.json"
    path.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(external, "FREEZE", path)
    monkeypatch.setattr(external, "committed", lambda _: False)
    with pytest.raises(PermissionError, match="not committed"):
        external.verify_freeze()
    monkeypatch.setattr(external, "committed", lambda _: True)
    monkeypatch.setattr(external, "record", lambda: {"models": []})
    path.write_text('{"models": [1]}', encoding="utf-8")
    with pytest.raises(PermissionError, match="frozen state changed"):
        external.verify_freeze()


def test_this_stage_has_no_training_call() -> None:
    for name in ("iot23.py", "external.py"):
        text = (ROOT / "research/ai" / name).read_text(encoding="utf-8")
        assert not re.search(
            r"\.fit\(|final_fit|one_fit|artefacts\.save|operating_point\(model", text
        )


@pytest.mark.parametrize("name", ["freeze.json", "results.json", "exploratory.json"])
def test_evidence_holds_no_address_file_name_or_rate(name: str) -> None:
    path = ROOT / "docs/evidence/ai-01b" / name
    if not path.exists():
        pytest.skip("not produced yet")
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", text)
    assert not re.search(r"\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b", text, re.I)
    assert ".pcap" not in text
    if name == "results.json":
        assert set(json.loads(text)["metricGate"]["metrics"].values()) == {None}
