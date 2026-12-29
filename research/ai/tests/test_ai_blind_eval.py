"""MASTER-06. The AI-02C evaluation contract, on small tables that can be checked by hand."""

import hashlib
import json
from pathlib import Path

import pytest

from research.ai import blind_eval as blind
from research.validation import offline_events

FEATURES = ["f1", "f2"]


def candidate(**more):
    return {"id": "m", "sha256": "a" * 64, "verdict": "RESEARCH_ONLY", "scope": blind.FLOW_ONLY,
            "features": FEATURES, "schemaSha256": "s", "threshold": 0.5} | more  # fmt: skip


def plan(**more):
    return {"schema": blind.SCHEMA, "status": "APPROVED", "approvalReference": "test",
            "path": "research", "question": "test", "toleranceSeconds": 0,
            "candidate": candidate(), "code": blind.code_sha256()} | more  # fmt: skip


def source(name="t", use="evaluation", **more):
    return {"id": name, "record": f"r-{name}", "family": f"f-{name}", "environment": name,
            "groups": [f"{name}1", f"{name}2"], "use": use, "seenIn": [],
            "labelMethod": "independent_event_log", "license": "CC0", "permission": "test",
            "labels": {"file": f"{name}-l.json", "sha256": "0" * 64},
            "scores": {"file": f"{name}-s.json", "sha256": "0" * 64}} | more  # fmt: skip


def manifest(*sources):
    return {"schema": blind.SCHEMA, "sources": [source("old", "train"), *(sources or [source()])]}


def label(i, truth, group="t1", event=None, complete=True, start=None):
    return {"unit": f"u{i}", "group": group, "start": i * 10 if start is None else start,
            "label": truth, "complete": complete, "event": event}  # fmt: skip


def score(i, value, known=None, start=None):
    begin = i * 10 if start is None else start
    return {"unit": f"u{i}", "start": begin, "score": value,
            "knownAt": begin + 10 if known is None else known}  # fmt: skip


def tables(labels, scores, **more):
    head = {"features": FEATURES, "schemaSha256": "s", "candidateSha256": "a" * 64}
    return {"windows": labels}, head | {"windows": scores} | more


def joined(labels, scores, **more):
    return blind.join(*tables(labels, scores, **more), candidate(), source())


def test_the_written_out_rules_are_those_of_the_validation_tool(tmp_path):
    for name in ("LABEL_METHODS", "RESERVED"):
        assert getattr(blind, name) == getattr(offline_events, name)
    (tmp_path / "attack-lab.json").write_text("{}", encoding="utf-8")
    for tool in (blind, offline_events):
        with pytest.raises(PermissionError):
            tool.refuse_evaluation_data(tmp_path / "x.json")


# ----------------------------------------------------------------------------- before any data file
def test_a_complete_description_is_ready_and_no_file_is_looked_for(monkeypatch):
    given, sources = plan(), manifest()
    monkeypatch.setattr(blind, "code_sha256", lambda: given["code"])
    for name in ("open", "stat", "read_bytes"):
        monkeypatch.setattr(Path, name, lambda *a, **k: pytest.fail("a file was touched"))
    found = blind.preflight(given, sources, True)
    monkeypatch.undo()
    assert found == []


@pytest.mark.parametrize(("change", "reason"), [
    ({"status": "DRAFT"}, "plan_is_a_draft"),
    ({"approvalReference": ""}, "plan_is_a_draft"),
    ({"code": "0" * 64}, "plan_belongs_to_other_code"),
    ({"path": "product"}, "research_model_on_the_product_path"),
    ({"candidate": candidate(verdict="REJECTED")}, "candidate_was_rejected"),
    ({"candidate": candidate(sha256="")}, "candidate_not_frozen"),
    ({"candidate": candidate(threshold=None)}, "threshold_not_fixed"),
    ({"candidate": candidate(features=["f1", "f1"])}, "features_not_fixed"),
])  # fmt: skip
def test_an_unfinished_plan_is_refused(change, reason):
    assert blind.preflight(plan(**change), manifest(), True) == [reason]


def test_an_uncommitted_plan_is_refused():
    assert blind.preflight(plan(), manifest(), False) == ["plan_not_committed"]


@pytest.mark.parametrize(("change", "reason"), [
    ({"permission": None}, "no_permission:t"),
    ({"seenIn": ["AI-02B"]}, "already_seen:t"),
    ({"license": ""}, "licence_not_recorded:t"),
    ({"labelMethod": "schedule"}, "label_not_independent:t"),
    ({"labels": None}, "files_not_fixed:t"),
    ({"family": "f-old"}, "same_family_as_training:t"),
    ({"groups": ["old1"]}, "group_on_both_sides:t"),
    ({"groups": []}, "groups_not_listed:t"),
])  # fmt: skip
def test_an_unsuitable_source_is_refused(change, reason):
    assert blind.preflight(plan(), manifest(source(**change)), True) == [reason]


def test_ait_under_another_name_stays_one_family():
    old = source("old", "train", record="10.5281/zenodo.13168643", family="flows")
    new = source(record="10.5281/zenodo.19483937", family="packets", environment="closed-one")
    found = blind.preflight(plan(), {"schema": blind.SCHEMA, "sources": [old, new]}, True)
    assert found == ["same_family_as_training:t"]
    used = source(record="10.5281/zenodo.5789064", environment="fox")
    assert "already_seen:t" in blind.preflight(plan(), manifest(used), True)
    records = {"x": "10.5281/zenodo.5789064", "y": "10.5281/zenodo.19483937"}
    twice = [source(n, record=r, environment="one", groups=[n]) for n, r in records.items()]
    assert blind.preflight(plan(), manifest(*twice), True) == ["same_recording_twice:x:y"]


def test_wrong_shapes_are_named():
    assert blind.preflight({}, manifest(), True) == ["plan_shape"]
    assert blind.preflight(plan(), {}, True) == ["manifest_shape"]
    broken = source()
    del broken["license"]
    assert blind.preflight(plan(), manifest(broken), True) == ["source_1_shape"]
    assert "duplicate_source_id" in blind.preflight(plan(), manifest(source(), source()), True)


# -------------------------------------------------------------------------- labels against scores
def test_hand_counted_windows():
    labels = [label(0, "positive", event="e"), label(1, "positive", event="e"),
              label(2, "negative"), label(3, "negative"), label(4, "strange"),
              label(5, "positive", complete=False)]  # fmt: skip
    scores = [score(0, 0.9), score(1, 0.5), score(2, 0.8), score(3, None), score(4, 0.9),
              score(5, 0.9)]  # fmt: skip
    rows, wrong = joined(labels, scores)
    assert wrong == []
    assert [r.candidate for r in rows] == [True, False, True, None, True, True]  # 0.5 is not above
    assert [r.truth for r in rows] == ["positive"] * 2 + ["negative"] * 2 + ["uncertain"] * 2
    cell = blind.judge(rows)["recordings"]["t"]
    assert (cell["windows"], cell["evaluable"], cell["abstained"]) == (6, 4, 1)
    assert cell["flaggedWithNegativeLabel"] == 1
    assert "v1Only" not in cell


def test_a_repeated_event_counts_once_and_no_event_gives_no_share():
    labels = [label(i, "positive", event="e") for i in range(3)] + [label(3, "negative")]
    given = tables(labels, [score(i, 0.9) for i in range(4)])
    rows, _ = blind.join(*given, candidate(), source())
    found = blind.events(given[0], rows, "t")
    assert (found["events"], found["found"], found["repeatedSignals"]) == (1, 1, 2)
    empty = blind.events({"windows": labels[3:]}, rows[3:], "t")
    assert empty["events"] == 0
    assert empty["foundShare"] is None


@pytest.mark.parametrize(("labels", "scores", "more", "reason"), [
    ([label(0, "positive")], [score(0, 1, known=14)], {}, "score_used_later_information"),
    ([label(0, "positive")], [score(0, 1, start=10)], {}, "clock_shift_between_labels_and_scores"),
    ([label(0, "positive", start=3)], [score(0, 1, start=3)], {}, "label_window_not_on_the_grid"),
    ([label(0, "positive")] * 2, [score(0, 1)], {}, "duplicate_label_unit"),
    ([label(0, "positive")], [score(1, 1)], {}, "units_differ"),
    ([label(0, "positive")], [score(0, float("nan"))], {}, "score_not_finite"),
    ([label(0, "positive", group="z")], [score(0, 1)], {}, "group_not_in_manifest"),
    ([label(0, "positive")], [score(0, 1)], {"features": ["f2", "f1"]}, "feature_order"),
    ([label(0, "positive")], [score(0, 1)], {"features": ["f1"]}, "feature_missing_or_unknown"),
    ([label(0, "positive")], [score(0, 1)], {"schemaSha256": "x"}, "feature_schema"),
    ([label(0, "positive")], [score(0, 1)], {"candidateSha256": "x"},
     "scores_of_another_candidate"),
])  # fmt: skip
def test_files_that_do_not_belong_together_are_refused(labels, scores, more, reason):
    rows, wrong = joined(labels, scores, **more)
    assert rows == []
    assert reason in wrong


# ------------------------------------------------------------------------------------------ the run
def _case(tmp_path, positives=30, negatives=30, method="independent_event_log"):
    labels, scores = [], []
    for i in range(positives + negatives):
        real = i < positives
        labels.append(label(i, "positive" if real else "negative", group=f"t{1 + i % 2}",
                            event=f"e{i // 3}" if real else None))  # fmt: skip
        scores.append(score(i, 0.9 if i % 10 else None))
    files = {}
    for key, table in zip(("labels", "scores"), tables(labels, scores), strict=True):
        raw = json.dumps(table).encode()
        (tmp_path / f"{key}.json").write_bytes(raw)
        files[key] = {"file": f"{key}.json", "sha256": hashlib.sha256(raw).hexdigest()}
    (tmp_path / "plan.json").write_text(json.dumps(plan()), encoding="utf-8")
    (tmp_path / "manifest.json").write_text(
        json.dumps(manifest(source(labelMethod=method, **files))), encoding="utf-8"
    )
    return tmp_path / "plan.json", tmp_path / "manifest.json", tmp_path / "out"


def _run(paths):
    return blind.run(*paths, committed=lambda _: True)


def test_the_gate_opens_only_with_enough_independent_windows(tmp_path):
    answer = _run(_case(tmp_path))["answer"]
    assert answer["gate"] == "MET"
    assert answer["metrics"]["recall"] == 27 / 30  # an abstention on an attack is a miss
    assert answer["metrics"]["precision"] == 0.5
    assert answer["metrics"]["rocAuc"] is None  # not every window has a score


def test_a_missing_class_gives_no_rate_and_no_division_by_zero(tmp_path):
    answer = _run(_case(tmp_path, positives=0))["answer"]
    assert answer["gate"] == "NOT_MET"
    assert set(answer["metrics"].values()) == {None}


def test_a_result_is_written_once(tmp_path):
    paths = _case(tmp_path)
    _run(paths)
    before = (paths[2] / "results.json").read_bytes()
    with pytest.raises(FileExistsError, match="once"):
        _run(paths)
    assert (paths[2] / "results.json").read_bytes() == before


def test_an_interrupted_run_goes_on_and_keeps_finished_parts(tmp_path, monkeypatch):
    paths = _case(tmp_path)
    real = blind.judge
    monkeypatch.setattr(blind, "judge", lambda _: (_ for _ in ()).throw(KeyboardInterrupt))
    with pytest.raises(KeyboardInterrupt):
        _run(paths)
    part = (paths[2] / "part-0.json").read_bytes()
    assert not (paths[2] / "results.json").exists()
    monkeypatch.setattr(blind, "judge", real)
    monkeypatch.setattr(blind, "one_source", lambda *_: pytest.fail("a finished part was redone"))
    assert _run(paths)["answer"]["gate"] == "MET"
    assert (paths[2] / "part-0.json").read_bytes() == part


def test_a_folder_of_another_run_or_with_foreign_files_is_left_alone(tmp_path):
    paths = _case(tmp_path)
    paths[2].mkdir()
    (paths[2] / "mine.txt").write_text("mine", encoding="utf-8")
    with pytest.raises(FileExistsError, match="something else"):
        _run(paths)
    (paths[2] / "run.json").write_text('{"identity": "other"}', encoding="utf-8")
    with pytest.raises(PermissionError, match="another plan"):
        _run(paths)
    assert (paths[2] / "mine.txt").read_text(encoding="utf-8") == "mine"


def test_a_changed_file_stops_the_whole_answer(tmp_path):
    paths = _case(tmp_path)
    (tmp_path / "scores.json").write_text("{}", encoding="utf-8")
    found = _run(paths)
    assert found["answer"] is None
    assert found["sourceProblems"] == {"t": ["scores:sha256_mismatch"]}


def test_publisher_labels_stop_the_run_before_a_file_is_opened(tmp_path, monkeypatch):
    paths = _case(tmp_path, method="schedule")
    monkeypatch.setattr(blind, "one_source", lambda *_: pytest.fail("opened"))
    with pytest.raises(PermissionError, match="label_not_independent"):
        _run(paths)
    assert not paths[2].exists()
