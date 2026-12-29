"""MASTER-09. The one-minute score, the whole-day threshold, the mixtures and the decision."""

import hashlib
import json
import math
import random
import struct
from types import SimpleNamespace

import pytest

from research.ai import deviation as first
from research.ai import deviation2 as dv
from research.ai import deviation_data as data
from research.ai import deviation_mix as mix
from research.ai.features2 import FEATURES


def window(start, missing=None, flags=(), **values):
    missing = missing or {}
    row = [None if n in missing else float(values.get(n, 0.5)) for n in FEATURES]
    return {"start": start, "values": row, "missing": missing, "quality": {"flags": list(flags)}}


def test_no_input_looks_back_ten_minutes():
    names = [n for n, _ in dv.INPUTS]
    assert len(names) == len(set(names)) == 22
    assert set(names) <= set(FEATURES)
    assert not {"attempt_targets_10m", "log_packets_1m_vs_10m", "new_target_share"} & set(names)
    assert not any(n.startswith("z_") for n in names)


def test_silence_is_a_missing_value_and_a_gap_is_no_window():
    silent = {"attempts_out_unanswered_share": "no_connection_attempt"}
    silent["syn_repeat_share"] = "no_syn"
    rows, why = dv.judge([
        window(0, silent), window(10, {"packets_per_second": "ip_length_missing"}),
        window(20, flags=["sensor_loss"]), window(30, {"long_flow_share": "history_too_short"}),
        window(40, {"attempt_targets_10m": "history_too_short"}, packets_per_second=math.e - 1),
    ])  # fmt: skip
    assert [at for at, _ in rows] == [0, 40]
    assert sum(math.isnan(v) for v in rows[0][1]) == 2
    assert rows[1][1][0] == pytest.approx(1.0)  # log1p
    assert why == {"ip_length_missing": 1, "sensor_loss": 1, "history_too_short": 1}


def test_minute_score_needs_three_windows_and_forgets_after_a_minute():
    times = [0, 10, 20, 30, 40, 50, 60, 200, 210, 220]
    got = dict(dv.minute(times, [6, 0, 0, 0, 0, 0, 0, 3, 3, 9]))
    assert got[20] == 2
    assert got[50] == 1
    assert got[60] == 0  # the window at 0 is sixty seconds old and no longer counts
    assert 200 not in got
    assert 210 not in got
    assert got[220] == 5


def test_threshold_never_uses_a_blocks_own_windows_or_its_surroundings():
    rows = [(10 * i, [float(i)]) for i in range(1200)]
    asked = []

    def make(away):
        used = {int(v[0]) for v in away}

        def score(x):
            asked.append((used, [int(v[0]) for v in x]))
            return [v[0] for v in x]

        return score

    limit = dv.threshold(rows, make, dv.day_blocks(rows))
    assert len(asked) == dv.BLOCKS
    for used, part in asked:
        assert min(abs(u - p) for u in used for p in (part[0], part[-1])) * 10 > dv.GUARD - 10
    assert sorted(i for _, part in asked for i in part) == list(range(1200))
    assert 1100 < limit < 1200
    with pytest.raises(ValueError, match="too few"):
        dv.threshold(rows[:50], make, dv.day_blocks(rows[:50]))


def test_sessions_are_eight_separate_half_hours():
    rows = [(10 * i, [0.0]) for i in range(3000)]
    parts = dv.sessions(rows)
    assert len(parts) == 8
    assert all(len(p) == 180 for p in parts)
    assert parts[0][0] == 0
    assert len({i for p in parts for i in p}) == 8 * 180


def test_forest_and_reference_score_a_strange_row_higher():
    rng = random.Random(1)  # noqa: S311 - repeatable, not a secret
    rows = [[rng.gauss(0, 1) for _ in dv.INPUTS] for _ in range(400)]
    strange = [[8.0] * len(dv.INPUTS)]
    for make in dv.METHODS.values():
        score = make(rows)
        assert score(strange)[0] > max(score(rows[:50]))


def mixed_case(malware, later, rules, forest, robust=0):
    seen = {"robust": robust, "isolation_forest": forest, "forest_from_sessions": forest}
    about = {"segment": 0, "malware": malware, "later": later, "ruleAlertsAdded": rules}
    return about | {"spreadRuleWindows": 0} | {k: {"flagged": v} for k, v in seen.items()}


def measured(auc, share=0.01):
    return {"flaggedShare": share, "episodesPerHour": 1.0, "aucOwnAgainstOtherDevices": auc,
            "seedSpearman": [0.95, 0.95]}  # fmt: skip


def outcome(control=0, silent=20, loud=20, share=0.01):
    methods = {"robust": measured(0.5), "isolation_forest": measured(0.7, share),
               "forest_from_sessions": measured(0.7)}  # fmt: skip
    cases = [mixed_case(None, 0, 0, control), mixed_case("x", 0, 0, silent),
             mixed_case("y", 0, 5, loud, 9)]  # fmt: skip
    return dv.decide([{"status": "EVALUATED", "methods": methods, "cases": cases}] * 6)


def test_decision_wants_a_quiet_control_and_something_the_rules_miss():
    good = outcome()
    assert good["isolation_forest"] == "RESEARCH_CANDIDATE"
    assert good["K6"]["rulesSilent"] == good["K6"]["noticedByForest"] == ["x+0h"]
    assert outcome(control=3)["K5"]["met"] is False
    assert outcome(control=3)["isolation_forest"] == "NO_ADDED_VALUE"
    assert outcome(silent=2)["isolation_forest"] == "NO_ADDED_VALUE"  # says nothing new
    assert outcome(silent=0, loud=0)["K7"]["met"] is False
    assert outcome(share=0.06)["isolation_forest"] == "REJECTED_LOAD"


def test_limits_of_the_first_experiment_are_not_softened():
    assert {k: dv.LIMITS[k] for k in first.LIMITS} == first.LIMITS == {
        "devices": 6, "medianShare": 0.02, "worstShare": 0.05, "medianEpisodesPerHour": 2.0,
        "spearman": 0.9, "winShare": 2 / 3, "medianAucGain": 0.02,
    }  # fmt: skip
    assert not set(dv.DEVELOPMENT) & set(dv.CONFIRMATION)
    assert sorted(dv.DEVELOPMENT + dv.CONFIRMATION) == sorted(data.DEVICES)


def test_confirmation_needs_a_committed_plan_that_describes_this_code(monkeypatch, tmp_path):
    path = tmp_path / "plan.json"
    monkeypatch.setattr(first, "ROOT", tmp_path)
    monkeypatch.setattr(dv, "PLAN", path)
    path.write_text(first.text(dv.plan()), encoding="utf-8")
    with pytest.raises(SystemExit, match="commit"):
        dv.committed_plan()  # nothing is committed in this folder

    def committed(*_, **__):
        return SimpleNamespace(returncode=0, stdout=path.read_bytes())

    monkeypatch.setattr(dv.subprocess, "run", committed)
    assert len(dv.committed_plan()) == 64
    path.write_text(first.text(dv.plan() | {"trainDay": "friday"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="commit"):
        dv.committed_plan()  # committed, but of another method


def packet(src, dst):
    head = b"\0" * 12 + b"\x08\x00" + struct.pack("!BBHHHBBH", 69, 0, 40, 0, 0, 64, 6, 0)
    return head + src + dst + b"\1" * 20


def test_malware_packets_take_the_office_computers_address():
    bad, new, peer = bytes([192, 168, 1, 195]), data.packed("A"), bytes([9, 9, 9, 9])
    rows = [(1.5, 54, packet(bad, peer)), (2.0, 54, packet(peer, bad))]
    out = list(mix.moved(rows, "mirai", "A", 1000))
    assert [r[0] for r in out] == [1001.5, 1002.0]
    assert out[0][2][26:34] == new + peer
    assert out[1][2][26:34] == peer + new
    assert all(o[2][:26] == r[2][:26] and o[2][34:] == r[2][34:]
               for o, r in zip(out, rows, strict=True))  # fmt: skip


def test_every_mixture_has_its_own_control():
    todo = mix.cases("AB")
    assert len(todo) == len(set(todo)) == 2 * 2 * 11
    assert sum(c[2] is None for c in todo) == 4


def test_the_kept_result_belongs_to_the_plan_and_to_its_own_numbers():
    plan = dv.PLAN.read_bytes().replace(b"\r\n", b"\n")
    kept = json.loads(dv.RESULT.read_text(encoding="utf-8"))
    assert kept["planSha256"] == hashlib.sha256(plan).hexdigest()
    assert [r["device"] for r in kept["devices"]] == list(dv.CONFIRMATION)
    assert json.loads(first.text(dv.decide(kept["devices"]))) == kept["decision"]
    assert kept["decision"]["isolation_forest"] == "NO_ADDED_VALUE"
    assert kept["precision"] is kept["recall"] is None
    assert kept["activation"]["status"] == "BLOCKED"
