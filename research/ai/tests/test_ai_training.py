"""AI-01A: labels, splits, real fits on small constructed data, artefacts and resource guards."""

import json
import math
import os
import random
import re
import struct
import sys
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from research.ai import artefacts, experiment, models, resources
from research.ai import dataset2018 as data
from research.ai import features as f
from research.ai.experiment import Unit
from research.ai.leakage import Sample, schema_problems
from research.detection.flood_benchmark import METRIC_GATE
from research.validation import preregistration as pr

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")
ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / "docs/v2/AI_01A_MODEL_REGISTRY.json"
OK = {"status": "ok", "flags": [], "baselineWindows": 60}
YES = models.TrainingApproval(True, "test")
FAMILIES = list(models.SETTINGS)


def unit(block: str, start: int, bad: bool, rng: random.Random) -> Unit:
    values: list[float | None] = [rng.gauss(5 if bad else 0, 1) for _ in f.FEATURES]
    missing = {}
    if rng.random() < 0.3:
        values[9], missing[f.FEATURES[9]] = None, "fewer_than_three_packets"
    vector = f.WindowVector(0, start, tuple(values), missing, OK)
    day = next(b.group for b in data.BLOCKS if b.name == block)
    return Unit(block, Sample(vector, bad, "cse-cic-ids2018", day), 0)


def units() -> list[Unit]:
    rng = random.Random(1)  # noqa: S311
    out = []
    for block in data.BLOCKS:
        for i in range(400):
            out.append(unit(block.name, i * 10, block.event is not None and i >= 300, rng))
    return out


def test_labels_need_the_schedule_and_the_published_attacker_to_agree() -> None:
    bot = next(b for b in data.BLOCKS if b.name == "bot_am_h29")
    assert bot.attack is not None
    begin, end = (data._utc(t) for t in bot.attack)
    assert data.label(bot, begin, 5) == "attack"
    assert data.label(bot, begin, 0) == "ambiguous"
    assert data.label(bot, begin - 10, 5) == data.label(bot, end, 0) == "embargo"
    assert data.label(bot, begin - 600, 0) == "benign"
    assert data.label(bot, end + 600, 3) == "ambiguous"  # the bot kept talking after the schedule
    quiet = data.BLOCKS[0]
    assert (data.label(quiet, 0, 0), data.label(quiet, 0, 1)) == ("benign", "ambiguous")


def test_blocks_of_one_host_never_overlap_and_events_are_held_out_whole() -> None:
    hosts: dict[str, list[tuple[int, int]]] = {}
    for b in data.BLOCKS:
        hosts.setdefault(b.host, []).append((data._utc(b.begin), data._utc(b.end)))
    for spans in hosts.values():
        spans.sort()
        assert all(a[1] + 600 <= b[0] for a, b in pairwise(spans))
    for event in experiment.QUIET:
        held = experiment.FOLDS[event]
        assert {b.name for b in data.BLOCKS if b.event == event} <= set(held)
    days = [set(experiment.FOLDS[d]) for d in ("day_02-21", "day_03-02")]
    assert not days[0] & days[1]
    assert days[0] | days[1] == {b.name for b in data.BLOCKS}


def _frame(src: str, dst: str, sport: int, dport: int, flags: int) -> bytes:
    ip = [bytes(int(p) for p in a.split(".")) for a in (src, dst)]
    tcp = struct.pack("!HHIIBBHHH", sport, dport, 1, 0, 0x50, flags, 1024, 0, 0)
    head = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(tcp), 0, 0, 64, 6, 0, *ip)
    return b"\0" * 12 + b"\x08\x00" + head + tcp


def test_label_facts_are_counted_beside_the_vector_and_never_inside() -> None:
    block = next(b for b in data.BLOCKS if b.name == "bot_am_h29")
    begin, bot = data._utc(block.begin), next(iter(block.attackers))
    rows = []
    for second in range(0, 7200, 2):
        peer = bot if second >= 5460 else "93.184.216.34"
        frame = _frame(peer, block.host, 40000 + second % 9000, 80, 0x02)
        rows.append((float(begin + second), len(frame), frame))
    out = data.extract_block(block, iter(rows))
    inside = next(r for r in out if r["start"] == begin + 5700)
    assert (inside["label"], inside["attackerPacketShare"]) == ("attack", 1.0)
    before = next(r for r in out if r["start"] == begin + 3000)
    assert (before["label"], before["outsideAttempts"], before["excluded"]) == ("benign", 5, None)
    assert out[0]["excluded"] == "baseline_warmup"
    # Same packets from another peer: another label, the same model input.
    other = replace(block, attackers=frozenset({"198.51.100.7"}))
    plain = data.extract_block(other, iter(rows))
    assert [r["values"] for r in plain] == [r["values"] for r in out]
    assert len(inside["values"]) == len(f.FEATURES)
    assert schema_problems() == []


def test_calibration_and_training_never_share_history() -> None:
    parts = experiment.split(units(), experiment.FOLDS["bot_am"])
    assert {u.block for u in parts["test"]} == set(experiment.FOLDS["bot_am"])
    assert not {u.block for u in parts["train"]} & {u.block for u in parts["test"]}
    assert not any(u.sample.positive for u in parts["validation"])
    for block in {u.block for u in parts["validation"]}:
        times = [u.sample.vector.start for u in parts["validation"] if u.block == block]
        for u in parts["train"]:
            if u.block == block:
                gap = min(abs(u.sample.vector.start - t) for t in times)
                assert gap > f.BASELINE_MAX * f.WINDOW_SECONDS


@pytest.mark.parametrize("family", FAMILIES)
def test_every_family_really_fits_scores_and_reloads(family: str, tmp_path: Path) -> None:
    parts = experiment.split(units(), experiment.FOLDS["hoic"])
    rows = {k: experiment.matrix(v) for k, v in parts.items()}
    fitted = []
    for _ in range(2):
        model = models.build(family)
        models.fit(model, [u.sample for u in parts["train"]], YES)
        fitted.append(model)
    model = fitted[0]
    scores = model.score(rows["test"])
    assert scores == fitted[1].score(rows["test"])  # reproducible
    assert all(v is not None and math.isfinite(v) for v in scores)
    out = experiment.judge(model, parts, rows)
    assert out["counts"].get("tp", 0) == 100  # constructed data, far apart on purpose
    first, value = model.explain(rows["test"][-1])[0]
    assert first in f.FEATURES
    assert math.isfinite(value)
    entry = artefacts.save(tmp_path, model, out["threshold"])
    entry |= {"family": family, "activation": artefacts.ACTIVATION}
    again, threshold = artefacts.load(tmp_path, entry)
    assert again.score(rows["test"]) == scores
    assert threshold == out["threshold"]
    path = tmp_path / entry["file"]
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(artefacts.ArtefactError, match="digest_mismatch"):
        artefacts.load(tmp_path, entry)


def test_a_model_that_is_not_blocked_or_has_another_contract_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = models.RobustBehaviour(centre={n: (0.0, 1.0) for n in f.FEATURES})
    entry = artefacts.save(tmp_path, model, 1.0) | {"family": model.name}
    with pytest.raises(artefacts.ArtefactError, match="must_be_blocked"):
        artefacts.load(tmp_path, entry | {"activation": {"status": "ACTIVE"}})
    with pytest.raises(artefacts.ArtefactError, match="invalid_file_name"):
        artefacts.load(tmp_path, entry | {"file": "../x.json"})
    entry |= {"activation": artefacts.ACTIVATION}
    monkeypatch.setattr(artefacts, "SCHEMA_SHA256", "0" * 64)
    with pytest.raises(artefacts.ArtefactError, match="feature_contract"):
        artefacts.load(tmp_path, entry)


def test_missing_values_reach_the_models_as_missing() -> None:
    parts = experiment.split(units(), experiment.FOLDS["hoic"])
    column = [r[9] for r in experiment.matrix(parts["train"])]
    assert 0 < sum(math.isnan(v) for v in column) < len(column)
    assert 0.0 not in column
    hole = [math.nan] * len(f.FEATURES)
    model = models.build("robust_behaviour")
    models.fit(model, [u.sample for u in parts["train"]], YES)
    assert model.score([hole]) == [None]  # abstains instead of guessing


def test_schedule_labels_never_give_a_rate() -> None:
    gate = experiment.metric_gate(units())
    assert gate["status"] == "NOT_MET"
    assert gate["blockers"] == ["label_source_schedule_context"]
    assert METRIC_GATE["label_source"] == "independent"


def _short(value: int) -> int:
    return value + 1


def _hang() -> None:
    import time

    time.sleep(60)


def _fail() -> None:
    raise ValueError("inside")


def test_a_job_is_stopped_when_memory_or_time_runs_out(tmp_path: Path) -> None:
    result, cost = resources.guarded(_short, 1, ram=0)
    assert result == 2
    assert cost["peakRssMiB"] > 0
    with pytest.raises(resources.ResourceLimit, match="time limit"):
        resources.guarded(_hang, ram=0, max_seconds=0.5)
    with pytest.raises(resources.ResourceLimit, match="free RAM"):
        resources.guarded(_hang, ram=1 << 50)
    with pytest.raises(RuntimeError, match="ValueError: inside"):
        resources.guarded(_fail, ram=0)
    with pytest.raises(resources.ResourceLimit, match="disk"):
        resources.require(tmp_path, 0, 1 << 60)


def test_the_registry_blocks_activation_and_the_product_never_names_it() -> None:
    if REGISTRY.is_file():
        book = json.loads(REGISTRY.read_text(encoding="utf-8"))
        assert book["loadedByProduct"] is False
        assert [m["family"] for m in book["models"]] == FAMILIES
        for entry in book["models"]:
            assert entry["activation"]["status"] == "BLOCKED"
            assert entry["featureContract"]["sha256"] == f.SCHEMA_SHA256
            assert entry["reproduced"]["sameScores"] is True
    for path in (ROOT / "deploy/professional-live").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "ai-research" not in text
        # Since AI-03 the shadow process uses the extractor; no training or model code of it.
        for part in ("models", "artefacts", "experiment", "train2", "treetable", "external"):
            assert f"research.ai.{part}" not in text
    shadow = (ROOT / "deploy/professional-live/ai_shadow_models.py").read_text(encoding="utf-8")
    assert re.search(r"^PINNED_MODELS = \{\}", shadow, re.M)
    assert pr.seal_problems() == []


@pytest.mark.skipif(
    not REGISTRY.is_file() or not (data.store() / "models").is_dir(),
    reason="local research models are not in Git",
)
def test_the_registered_models_load_and_score() -> None:
    assert os.path.commonpath([ROOT, data.store()]) != str(ROOT)
    for entry in json.loads(REGISTRY.read_text(encoding="utf-8"))["models"]:
        model, threshold = artefacts.load(data.store() / "models", entry)
        assert threshold == entry["threshold"]
        value: Any = model.score([[1.0] * len(f.FEATURES)])[0]
        assert math.isfinite(value)
