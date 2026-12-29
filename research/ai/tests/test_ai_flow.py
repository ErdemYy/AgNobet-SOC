"""MASTER-06. Flow archive reader, feature contract and the registered experiment.

Every archive here is invented and built in memory; the approved files are never opened."""

import io
import json
import math
import sys
import zipfile
from pathlib import Path

import pytest

from research.ai import features2, flow_contract, flow_pilot, flow_source, models
from research.ai.flow_contract import ORDER, POSITIVE
from research.ai.flow_source import Counts, Flow, SourceError

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "deploy/professional-live"))
import ai_shadow_models as product  # noqa: E402

T0 = 1_700_000_000
TCP = "#15#c_ip:1,c_port:2,c_pkts_all:3,s_ip:15,s_port:16,first:29,network_cli,network_serv,label"
UDP = "#1#c_ip:1,c_port:2,c_first_abs:3,s_ip:10,s_port:11,network_cli,network_serv,label"


def tcp(start: float, client="10.0.0.1", port=1000, server="10.0.0.2", to=80, label="HTTP",
        nets=("dmz", "internet")) -> str:  # fmt: skip
    return f"{client},{port},9,{server},{to},{start * 1000},{nets[0]},{nets[1]},{label}"


def archive(complete=(), nocomplete=(), udp=(), head=TCP, extra=None) -> io.BytesIO:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("tcp_complete.csv", "\n".join([head, *complete]) + "\n")
        z.writestr("tcp_nocomplete.csv", "\n".join([TCP, *nocomplete]) + "\n")
        z.writestr("udp_complete.csv", "\n".join([UDP, *udp]) + "\n")
        if extra:
            z.writestr(*extra)
    out.seek(0)
    return out


def flow(at: float, server="b", port=80, kind="benign", client="a", inside=(True, False)) -> Flow:
    key = ("tcp", client, str(at), server, str(port))
    return Flow(T0 + at, "tcp", client, server, port, key, *inside, kind)


def rows_of(flows: list[Flow]) -> list:
    return list(flow_source.windows("env", sorted(flows, key=lambda f: f.start), Counts()))


# ------------------------------------------------------------------------------------- the archive
def test_reads_only_starts_and_merges_a_connection_seen_at_two_probes():
    counts = Counts()
    found = flow_source.flows(
        archive([tcp(T0), tcp(T0 + 1), tcp(T0 + 50)], [tcp(T0 + 5, port=1001)]), counts
    )
    assert [f.start - T0 for f in found] == [0, 5, 50]
    assert counts.rows == {"read": 4, "duplicate": 1, "kept": 3}
    assert counts.agrees()
    assert not {"c_pkts_all", "durat", "last", "s_syn_cnt"} & set(flow_source.NEEDED["tcp"])


def test_two_probes_with_two_labels_make_the_label_unknown():
    counts = Counts()
    found = flow_source.flows(archive([tcp(T0), tcp(T0, label="dirb_scan")]), counts)
    assert [f.kind for f in found] == ["unknown"]
    assert counts.rows["duplicate_with_other_label"] == 1


def test_a_broken_row_is_counted_and_too_many_stop_the_reading():
    good = [tcp(T0 + i, port=i + 1) for i in range(2000)]
    counts = Counts()
    flow_source.flows(archive([*good, "1,2,3"]), counts)
    assert counts.rows["corrupt"] == 1
    assert counts.agrees()
    with pytest.raises(SourceError, match="too_many_corrupt_rows"):
        flow_source.flows(archive([tcp(T0), "1,2,3"]), Counts())


@pytest.mark.parametrize("row", [
    tcp(T0, client="host"), tcp(T0, port=70000), tcp(-1), tcp(math.nan), tcp(T0, to="=1+1"),
])  # fmt: skip
def test_impossible_values_are_corrupt_not_repaired(row):
    with pytest.raises(SourceError, match="too_many_corrupt_rows"):
        flow_source.flows(archive([row]), Counts())


def test_unexpected_archives_are_refused(monkeypatch):
    for extra in (("run.py", "x"), ("../out.csv", "x")):
        with pytest.raises(SourceError, match="unexpected_members"):
            flow_source.flows(archive(extra=extra), Counts())
    with pytest.raises(SourceError, match="columns"):
        flow_source.flows(archive(head=TCP.replace("first", "begin")), Counts())
    with pytest.raises(SourceError, match="expands_too_much"):
        flow_source.flows(archive([tcp(T0, label="x" * 3_000_000)]), Counts())
    monkeypatch.setattr(flow_source, "MAX_ROWS", 1)
    with pytest.raises(SourceError, match="too_many_rows"):
        flow_source.flows(archive([tcp(T0), tcp(T0 + 9)]), Counts())


def test_an_encrypted_member_is_refused():
    with zipfile.ZipFile(archive([tcp(T0)])) as z:
        z.infolist()[0].flag_bits |= 1
        with pytest.raises(SourceError, match="encrypted_member"):
            flow_source.check_archive(z)


def test_a_member_larger_than_declared_stops():
    with pytest.raises(SourceError, match="member_larger_than_declared"):
        flow_source._Limited(io.BytesIO(b"x" * 100), 10).readinto(bytearray(64))


@pytest.mark.parametrize("name", [*flow_source.SET_ASIDE, "other"])
def test_environments_that_were_not_approved_are_refused_by_name(name, tmp_path):
    with pytest.raises(PermissionError):
        flow_source.environment_of(tmp_path / f"{name}_netflows.zip")


# ------------------------------------------------------------------------------ labels and windows
def test_every_label_has_one_class_and_an_unlisted_one_is_unknown():
    lists = (*flow_contract.BENIGN, *flow_contract.DOUBTFUL, *flow_contract.OTHER)
    assert len(lists) == len(set(lists)) == len(flow_contract.LABELS) - 1
    assert flow_contract.label_class("host_discover_local") == POSITIVE
    assert flow_contract.label_class("host_discover_dmz") == "other_malicious"
    assert flow_contract.label_class("never seen") == "unknown"


def test_window_roles():
    role = flow_contract.window_role
    assert role({POSITIVE, "benign"}, {"benign"}) == "scan"
    assert role({"benign"}, {POSITIVE}) == "other"  # the target of a scan is not the scanner
    assert role({POSITIVE, "other_malicious"}, set()) == "abstain:mixed_activity"
    assert role({"benign", "unknown"}, set()) == "abstain:unknown_label"
    assert role(set(), set()) == "abstain:no_flow"


def test_partial_windows_abstain_and_only_inside_devices_are_monitored():
    rows = rows_of([flow(0), flow(10, client="x", inside=(False, True)), flow(25)])
    assert [r.role for r in rows] == ["abstain:partial_window", "benign", "abstain:partial_window"]
    assert len({r.device for r in rows}) == 2


def test_no_value_depends_on_a_later_flow():
    past = [flow(i * 3, server=f"s{i % 7}", port=80 + i % 3) for i in range(300)]
    later = [flow(900 + i / 10, server=f"new{i}") for i in range(200)]
    a, b = rows_of(past), rows_of(past + later)
    for x, y in zip(a[:-1], b, strict=False):
        assert x.start == y.start
        assert list(map(repr, x.row)) == list(map(repr, y.row))


def test_hand_counted_window():
    history = [flow(i * 10) for i in range(61)]
    now = [flow(610 + i, server=f"t{i % 3}", port=80) for i in range(4)] + [flow(630)]
    row = dict(zip(ORDER, rows_of(history + now)[61].row, strict=True))
    assert row["tcp_starts_out"] == 4
    assert row["targets"] == 3
    assert row["target_ports"] == 1
    assert row["targets_per_port_max"] == 3
    assert row["ports_per_target_max"] == 1
    assert row["attempt_targets_10m"] == 4
    assert row["attempt_targets_1m"] == 4
    assert row["new_target_share"] == 1.0
    assert row["start_gap_mean_ms"] == 1000
    assert row["start_gap_cv"] == pytest.approx(0)
    assert row["peak_second_start_share"] == 0.25
    assert row["target_entropy_bits"] == pytest.approx(1.5)
    assert row["log_starts_1m_vs_10m"] == pytest.approx(math.log((9 / 6 + 1) / (63 / 60 + 1)))


def test_missing_values_have_a_reason_and_are_never_zero():
    first = rows_of([flow(0), flow(5000)])[0]
    assert all(math.isnan(first.row[ORDER.index(n)]) for n in first.missing)
    assert first.missing["start_gap_cv"] == "too_few_starts"
    assert first.missing["new_target_share"] == "history_too_short"


# ------------------------------------------------------------------------------------- the contract
def test_parity_covers_every_product_feature_and_claims_no_exact_match():
    table = flow_contract.parity()
    assert len(table) == 46  # 37 of v1 and 9 added by v2, which dropped 3 of v1
    assert [r["name"] for r in table if r["v1Order"]] == list(flow_contract.V1)
    chosen = sorted((r["v2SelectedOrder"], r["name"]) for r in table if r["v2SelectedOrder"])
    assert [n for _, n in chosen] == list(features2.SELECTED)
    assert len(chosen) == 42
    assert {r["level"] for r in table} == {"APPROXIMATE", "UNAVAILABLE", "LEAKAGE_RISK"}


def test_product_path_is_incompatible_and_says_why():
    answer = flow_contract.product_path()
    assert answer["status"] == "INCOMPATIBLE"
    assert len(answer["notExact"]) == 42
    assert flow_contract.product_path(["never_heard_of"])["status"] == "INCOMPATIBLE"
    assert flow_contract.product_path([])["status"] == "INCOMPATIBLE"


# ----------------------------------------------------------------------------------- the experiment
def _windows(environment: str, role: str, n: int, begin: int = 0) -> list[flow_source.Window]:
    return [flow_source.Window(environment, 1, (begin + i) * 10, [float(i)] * len(ORDER), {}, role)
            for i in range(n)]  # fmt: skip


def test_split_keeps_environments_apart_and_purges_longer_than_the_memory():
    train = _windows("a", "scan", 40, 9000) + _windows("a", "benign", 1000)
    parts = flow_pilot.split(train, _windows("b", "benign", 50) + _windows("b", "scan", 2))
    assert len(parts["calibration"]) == 200
    first = min(r.start for r in parts["train"] if r.role == "benign")
    assert first - parts["calibration"][-1].start > flow_source.MEMORY_SECONDS
    assert len(parts["dropped"]) == 2  # equal to held-out scan vectors
    assert flow_pilot.problems(parts) == []
    parts["calibration"] += _windows("b", "benign", 1)
    assert "environment_on_both_sides" in flow_pilot.problems(parts)


def test_thin_data_is_not_fitted_and_training_needs_approval():
    train = _windows("a", "scan", 29, 9000) + _windows("a", "benign", 1000)
    found = flow_pilot.direction(train, _windows("b", "benign", 50, 5000), None)
    assert found["problems"] == ["too_few:train:scan:29_of_30"]
    assert not found["fitted"]
    assert set(found["methods"]) == {"start_spread"}
    for wrong in (None, models.TrainingApproval(True, "x", "another schema")):
        with pytest.raises(models.TrainingNotApproved):
            flow_pilot.fit("logistic", [[0.0]], [0], 1, wrong)


@pytest.fixture(scope="module")
def synthetic():
    return flow_pilot.synthetic()


def test_the_whole_path_runs_on_invented_flows(synthetic):
    assert synthetic["use"].startswith("SYNTHETIC")
    fitted, thin = synthetic["directions"].values()
    assert fitted["fitted"]
    assert not thin["fitted"]
    assert all(v["sameScores"] for v in fitted["repeat"].values())
    assert fitted["methods"]["logistic"]["scan"]["windows"] == 40


def test_verdicts_follow_the_registered_rules(synthetic):
    base = synthetic["directions"]["a->b"]
    assert flow_pilot.verdicts({"a->b": base})["lightgbm"]["status"] == "REJECTED"

    def with_counts(windows, found, episodes, gain):
        d = json.loads(json.dumps(base))
        for family in flow_pilot.PLAN["families"]:
            m = d["methods"][family]
            m["scan"] |= {"windows": windows, "flagged": found, "notByRule": gain, "ruleOnly": 0}
            m["benign"]["episodes"] = episodes
            d["controls"][f"{family}:shuffled_labels"]["scan"]["flagged"] = 0
        d["methods"]["start_spread"]["benign"]["episodes"] = 1
        d["methods"]["one_column"]["scan"]["flagged"] = 0
        return d

    def status(*args):
        return flow_pilot.verdicts({"x": with_counts(*args)})["logistic"]

    assert status(40, 40, 1, 5)["status"] == "RESEARCH_ONLY"
    assert status(40, 40, 2, 5)["failedRules"] == ["2"]
    assert status(40, 40, 1, 0)["failedRules"] == ["1"]
    assert status(21, 21, 1, 5)["status"] == "INSUFFICIENT_DATA"
    both = {"x": with_counts(40, 40, 0, 5), "y": with_counts(40, 40, 0, -1)}
    assert flow_pilot.verdicts(both)["logistic"]["failedRules"] == ["1", "3"]


def test_the_product_cannot_load_a_flow_model(tmp_path):
    fitted, _ = (flow_source.windows(n, flow_pilot.invented(n, s, 40), Counts())
                 for n, s in (("a", 1), ("b", 2)))  # fmt: skip
    rows = [r for r in fitted if r.role in ("scan", "benign")]
    y = [int(r.role == "scan") for r in rows]
    for family in flow_pilot.PLAN["families"]:
        model = flow_pilot.fit(family, [r.row for r in rows], y, 1, flow_pilot.APPROVAL)
        table, _ = flow_pilot.export(family, model, 0.5)
        with pytest.raises(product.ShadowModelError):
            product.TreeTable(table, schema_sha256=features2.SCHEMA_SHA256,
                              features=features2.SELECTED)  # fmt: skip
    # The schema digest alone is enough: renamed to the product's digest, the names still refuse.
    forged = table | {"featureSchemaSha256": features2.SCHEMA_SHA256}
    with pytest.raises(product.ShadowModelError, match="feature_schema_mismatch"):
        product.TreeTable(forged, schema_sha256=features2.SCHEMA_SHA256,
                          features=features2.SELECTED)  # fmt: skip


def test_a_changed_plan_or_a_second_run_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(flow_pilot, "FREEZE", tmp_path / "plan.json")
    monkeypatch.setattr(flow_pilot, "RESULTS", tmp_path / "results.json")
    monkeypatch.setattr(flow_pilot.external, "committed", lambda _: True)
    flow_pilot.freeze()
    with pytest.raises(SystemExit, match="already frozen"):
        flow_pilot.freeze()
    flow_pilot.verify()
    (tmp_path / "results.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="already run"):
        flow_pilot.run()
    monkeypatch.setitem(flow_pilot.PLAN, "question", "another")
    with pytest.raises(PermissionError, match="plan"):
        flow_pilot.verify()
    monkeypatch.setattr(flow_pilot.external, "committed", lambda _: False)
    with pytest.raises(PermissionError, match="not committed"):
        flow_pilot.verify()
