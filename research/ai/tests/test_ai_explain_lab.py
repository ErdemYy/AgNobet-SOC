"""MASTER-14D: the fast scores, every mix of inputs, and the second candidate's rules. Made-up
numbers only; nobody's traffic."""

import json
import math

import numpy as np
import pytest

from research.ai import explain_core as core
from research.ai import explain_methods as ways
from research.ai import own_second as second
from research.ai import three_models as models

RNG = np.random.default_rng(7)


def rows(count: int = 700) -> np.ndarray:
    x = RNG.normal(1.0, 0.4, (count, core.WIDTH))
    x[:, 1] = x[:, 0] * 2 + 0.01 * x[:, 2]  # the second input says what the first one says
    x[::9, 13] = math.nan
    return x


X = rows()


def table(kind: str) -> object:
    if kind == "lightgbm":
        y = (X[:, 5] + X[:, 7] > 2.3).astype(int)
        model = models.Boosted(X.tolist(), y.tolist(), [1.0] * len(X), 1, rounds=12)
        limit = 0.5
    else:
        model = models.OWN[kind](X.tolist(), 1)
        limit = 0.55 if kind == "isolation_forest" else 1.0
    return core.read(models.export(model, X.tolist(), name="t", version="t", threshold=limit))


@pytest.mark.parametrize("kind", ["isolation_forest", "lightgbm", "autoencoder",
                                  "linear_reconstruction", "robust"])  # fmt: skip
def test_fast_scores_and_every_mix_are_the_products_own_numbers(kind: str) -> None:
    t = table(kind)
    assert core.same(t, core.scorer(t), X) < 1e-9
    usual = core.level(t)
    for w in X[[0, 9, 40]]:
        mixed = core.mixes(t, w, usual)
        for mask in [0, core.ALL, *RNG.integers(0, core.ALL, 12).tolist()]:
            by_hand = [float(usual[i]) if mask >> i & 1 else float(w[i])
                       for i in range(core.WIDTH)]  # fmt: skip
            assert mixed.score([mask])[0] == pytest.approx(t.score(by_hand), abs=1e-9)


def test_a_minute_loses_its_whole_rise_when_everything_is_usual() -> None:
    t = table("isolation_forest")
    odd = X[:4] + 3.0
    rise = core.Rise(t, odd, core.level(t))
    assert rise.whole > 0
    assert rise.gone([core.ALL])[0] == pytest.approx(1.0)
    assert rise.gone([0])[0] == pytest.approx(0.0)


def test_chance_is_drawn_only_from_inputs_a_model_reads() -> None:
    kept = second.unlike(X)
    assert 0 in kept
    assert 1 not in kept
    model = second.Forest(X, kept)
    raw = models.export(model, X.tolist(), name="t", version="t", threshold=0.5)
    t = core.read(raw)
    assert set(ways.used(t)) <= set(kept)
    drawn = ways.counted(np.random.default_rng(1), 3, ways.used(t))
    assert drawn.bit_count() == 3
    assert not drawn >> 1 & 1
    assert t.score([float(v) for v in X[3]]) == pytest.approx(model.score(X[3:4])[0], abs=1e-9)


def test_the_marked_minutes_are_those_of_the_product() -> None:
    t = table("isolation_forest")
    made = [(10 * i, (X[i] + (3.0 if 20 <= i < 26 else 0.0)).tolist()) for i in range(60)]
    part = core.stretch("made-up", made, core.scorer(t))
    minute = core.models.Minute()
    want = [at for at, v in made if (m := minute.add(at, t.score(v))) is not None
            and m > t.threshold]  # fmt: skip
    cases = list(core.marked(part, t.threshold))
    assert [c.at for c in cases] == want
    assert want
    assert all(len(c.minute) <= 6 for c in cases)


def test_the_kept_limits_are_not_softer_than_the_sixth_check() -> None:
    from importlib import import_module

    live = import_module("ai_research").LIMITS
    assert second.LIMITS["riseRemoved"] == live["riseRemoved"] == 0.40
    assert second.LIMITS["timesRandom"] == live["timesRandom"] == 2.0
    assert core.offline.explain.MOST == 3


def test_a_day_that_is_too_short_tells_nothing(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(second, "folder", lambda: tmp_path)
    monkeypatch.setattr(second, "planned", lambda: None)
    monkeypatch.setattr(second, "fourth", lambda about, t: ([], 4))
    raw = models.export(models.Forest(X.tolist(), 1), X.tolist(), name="own", version="t",
                        threshold=0.5)  # fmt: skip
    (tmp_path / "model.json").write_bytes(raw)
    about = {"modelSha256": models.digest(raw), "lastSeenDay": 1}
    (tmp_path / "about.json").write_text(json.dumps(about), encoding="utf-8")
    told = second.evaluate()
    assert told["status"] == "MORE_VALID_TIME_NEEDED"
    assert not {"measured", "explained", "decision"} & set(told)
    (tmp_path / "model.json").write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="the_candidates_file_has_changed"):
        second.frozen()
