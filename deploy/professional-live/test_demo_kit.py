"""USB Demo Kit builder: structure, manifest, honest recording metadata, PCAP only on request and only verified."""

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import demo_studio as ds
import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("build_demo_kit", REPO / "deploy" / "demo-kit" / "build_demo_kit.py")
kit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kit)
sys.path.insert(0, str(REPO / "apps" / "ingest" / "src"))
from agnobet_ingest.fixture import write_fixture  # noqa: E402


@pytest.fixture
def only_fixture(tmp_path, monkeypatch):
    """Only the lab fixture is 'on this machine'; the rest are missing."""
    fx = write_fixture(tmp_path / "src" / "agnobet-lab-fixture.pcap")
    monkeypatch.setattr(kit.ds, "locate", lambda rec, roots=None: (fx, "verified") if rec["id"] == "lab-fixture"
                        else (None, "recording_missing"))
    return fx


def manifest_ok(out: Path) -> int:
    n = 0
    for line in (out / "MANIFEST-SHA256.txt").read_text(encoding="utf-8").splitlines():
        sha, rel = line.split("  ", 1)
        assert hashlib.sha256((out / rel).read_bytes()).hexdigest() == sha
        n += 1
    return n


def test_kit_without_pcap_carries_metadata_hashes_and_no_packet_bytes(tmp_path, only_fixture):
    out = tmp_path / "AGNOBET-DEMO-KIT"
    res = kit.build(out, include_pcap=False, pdf=False, force=False)
    for sub in ("scenarios", "pcap", "reports", "presentation", "fallback", "scripts"):
        assert (out / sub).is_dir()
    for name in ("README-TR.md", "README-EN.md", "MANIFEST-SHA256.txt", "scripts/verify-kit.ps1",
                 "scripts/check-readiness.ps1", "fallback/recorded-results.json", "pcap/CITATION-CICIDS2017.txt"):
        assert (out / name).is_file(), name
    assert not list(out.rglob("*.pcap")) and res["pcapIncluded"] == []
    assert manifest_ok(out) == res["files"]
    recs = json.loads((out / "pcap" / "RECORDINGS.json").read_text(encoding="utf-8"))
    by = {r["id"]: r for r in recs["recordings"]}
    assert by["lab-fixture"]["availableOnBuildMachine"] is True and by["lab-fixture"]["includedInKit"] is False
    assert by["detection-scenarios"]["buildState"] == "recording_missing"
    assert by["lab-fixture"]["verified"]["engines"]["suricata"] == "8.0.8"
    assert isinstance(by["cicids2017-portscan"]["verified"], str)          # not claimed as Suricata/Zeek analysed
    assert all(r["license"] and r["source"] and len(r["sha256"]) == 64 for r in recs["recordings"])
    assert {m["scenario"][:2] for m in recs["missingPcapScenarios"]} == {"07", "10"}
    assert hashlib.sha256((out / "fallback" / "recorded-results.json").read_bytes()).hexdigest() == ds.RECORDED_SHA256
    scen = json.loads((out / "scenarios" / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]
    assert [s["id"] for s in scen] == [f"{i:02d}" for i in range(1, 11)]


def test_pcap_is_copied_only_on_request_and_only_with_its_pin(tmp_path, only_fixture):
    out = tmp_path / "kit"
    res = kit.build(out, include_pcap=True, pdf=False, force=False)
    assert res["pcapIncluded"] == ["lab-fixture"]
    assert [p.name for p in (out / "pcap").glob("*.pcap")] == ["agnobet-lab-fixture.pcap"]
    assert hashlib.sha256((out / "pcap" / "agnobet-lab-fixture.pcap").read_bytes()).hexdigest() == ds.RECORDINGS[0]["sha256"]
    manifest_ok(out)


def test_rebuild_only_replaces_a_folder_the_builder_made(tmp_path, only_fixture):
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    (foreign / "keep.txt").write_text("x")
    with pytest.raises(SystemExit):
        kit.build(foreign, include_pcap=False, pdf=False, force=True)
    assert (foreign / "keep.txt").is_file()
    out = tmp_path / "kit"
    kit.build(out, include_pcap=False, pdf=False, force=False)
    kit.build(out, include_pcap=False, pdf=False, force=True)
    manifest_ok(out)


def test_guide_html_renders_tables_lists_and_escapes_markup():
    page = kit.markdown_to_html("# T\n\n| a | b |\n|---|---|\n| `x` | **y** |\n\n- one\n- <two>\n", "t")
    assert "<table>" in page and "<code>x</code>" in page and "<strong>y</strong>" in page
    assert "&lt;two&gt;" in page and "<two>" not in page
