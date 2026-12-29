"""Every record names code and tests that exist, and says no more than the product does."""

import ast
import json
from pathlib import Path

import pytest

from research.coverage import contract as c
from research.coverage import registry as r
from research.coverage import scan_rule  # noqa: F401 - the port scan record names it
from research.detection.release_parity import module

TESTS = Path("research/coverage/tests")


def functions() -> set[str]:
    return {
        node.name
        for path in TESTS.glob("test_*.py")
        for node in ast.parse(path.read_text(encoding="utf-8")).body
        if isinstance(node, ast.FunctionDef)
    }


@pytest.mark.parametrize("work", r.WORK, ids=lambda w: w.threat)
def test_a_record_names_code_and_three_tests_that_exist(work: r.Work) -> None:
    assert {work.positive, work.normal, work.missing} <= functions()
    file, name = work.research.split(".")
    tree = ast.parse(Path(f"research/coverage/{file}.py").read_text(encoding="utf-8"))
    assert name in {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    engine = module("live_ids", None)
    assert all(getattr(engine, name).name in engine.DETECTORS for name in work.product)
    rules = Path("apps/detector/config/detectors.toml").read_text(encoding="utf-8")
    rules += Path("apps/correlator/config/correlation.toml").read_text(encoding="utf-8")
    assert all(rule in rules for rule in work.main_system)


def test_the_thirteen_states_are_the_ones_the_product_shows() -> None:
    shown = module("threat_coverage", None).CLASSES
    assert [w.threat for w in r.WORK] == [row[0] for row in shown]
    assert [w.before for w in r.WORK] == [row[1] for row in shown]
    assert r.table().count("\n") == 2 + 13 + 3 + 13 - 1


def test_the_product_never_imports_the_research_package() -> None:
    for path in Path("deploy/professional-live").glob("*.py"):
        assert "research.coverage" not in path.read_text(encoding="utf-8")


def test_one_table_from_a_file_and_an_identity_in_it(tmp_path: Path) -> None:
    record = {"client": "client-000001", "peer": "peer-000001", "observedSeconds": 600,
              "starts": [i * 60 for i in range(8)], "declaredService": None}  # fmt: skip
    path = tmp_path / "table.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    answer = json.loads(r.main(["c2_beacon", str(path)]))[0]
    assert (answer["verdict"], answer["operational"]) == ("indicator", False)
    path.write_text(json.dumps(record | {"peer": "192.0.2.7"}), encoding="utf-8")
    with pytest.raises(c.InputError) as info:
        r.main(["c2_beacon", str(path)])
    assert "192.0.2.7" not in str(info.value)


def test_the_final_matrix_is_the_registry_and_the_evidence() -> None:
    text = Path("docs/v2/DETECTION_COVERAGE_MATRIX_FINAL.md").read_text(encoding="utf-8")
    assert r.table() in text
    seen = json.loads(Path("docs/evidence/master-final/ddos-vantage.json").read_text("utf-8"))
    assert seen["observationPoint"] == "participant"
    numbers = [seen["labelledPackets"]["from_device"]]
    numbers += [e["mostPacketsToOneTargetPerWindow"] for e in seen["episodes"]]
    assert all(f"{n:,}".replace(",", ".") in text for n in numbers)
    assert {e["mostSendersSeenAtOneTarget"] for e in seen["episodes"]} == {1}
    states = [w.before for w in r.WORK]
    counts = [states.count(s) for s in ("supported", "partial", "research", "unsupported")]
    assert " / ".join(map(str, counts)) in text
