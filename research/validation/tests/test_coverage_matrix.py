"""MASTER-05. The coverage matrix names only tests, symbols, versions and classes that exist."""

import re
from pathlib import Path

import pytest

from research.detection.release_parity import module
from research.validation import offline_events as oe

ROOT = Path(__file__).resolve().parents[3]
TEXT = (ROOT / "docs/v2/DETECTION_COVERAGE_MATRIX_RC4.md").read_text(encoding="utf-8")
FOLDERS = ("deploy/professional-live", "apps/detector/tests", "apps/correlator/tests")


@pytest.mark.parametrize(("file", "test"), re.findall(r"`(test_\w+\.py)::(test_\w+)`", TEXT))
def test_every_cited_test_exists(file: str, test: str) -> None:
    found = [ROOT / f / file for f in FOLDERS if (ROOT / f / file).is_file()]
    assert found
    assert any(f"def {test}(" in p.read_text(encoding="utf-8") for p in found)


def test_detectors_versions_and_symbols_are_those_of_the_code() -> None:
    live = module("live_ids", None)
    rows = dict(re.findall(r"^\| `(\w+)` [\d.]+ \| `(\w+)` \|", TEXT, re.M))
    assert set(rows) == set(oe.DETECTOR_CLASSES)
    for name, symbol in rows.items():
        assert f"`{name}` {live.DETECTORS[name]['version']} |" in TEXT
        assert getattr(live, symbol).name == name


def test_the_thirteen_classes_and_unsupported_ones() -> None:
    [section] = [
        x for x in re.split(r"^## ", TEXT, flags=re.M) if x.startswith("S\u0131n\u0131flar")
    ]
    rows = re.findall(r"^\| (\d+) \| ([^|]+) \| ([^|]+) \|", section, re.M)
    assert [name for _, name, _ in rows] == list(oe.TEXTS["classes"].values())
    state = {name: text for _, name, text in rows}
    for name in ("Botnet", "ARP sahteciliği", "Şüpheli MITM"):
        assert "Desteklenmiyor" in state[name]


def test_the_table_of_detectors_agrees_with_the_evaluator() -> None:
    names = ["dos", "ddos", "port_scan", "auth_abuse", "dns_tunnel", "dga", "botnet"]
    names += ["c2_beacon", "exfiltration", "lateral_movement"]
    for detector, classes in oe.DETECTOR_CLASSES.items():
        row = next(x for x in TEXT.splitlines() if x.startswith(f"| `{detector}` "))
        cells = [c.strip() for c in row.split("|")[3:-1]]
        assert {n for n, c in zip(names, cells, strict=True) if c == "●"} == set(classes)
