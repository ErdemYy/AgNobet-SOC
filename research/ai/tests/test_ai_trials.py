"""MASTER-13. The catalogue tells what the evidence says, and the files give what it promises."""

import json
from importlib import import_module

import pytest

from research.ai import deviation2 as second
from research.ai import deviation_data as data
from research.ai import deviation_mix as mix
from research.ai import three, three_after, three_data, three_models, trials

catalog = import_module("ai_trial_catalog")


@pytest.fixture(scope="module")
def kept():
    return json.loads(three.RESULT.read_text("utf-8")), json.loads(
        three_after.RESULT.read_text("utf-8")
    )


def decided(result, model):
    """(summary behind the decision, gates, cases) for the first seed."""
    decision = result["decision"]
    if model["family"] != "lightgbm":
        one = decision["own"]["later"][model["family"]][0]
        return one["summary"], one["gates"], one["summary"]["laidOver"]["3"]
    one = decision["labelled"]["lightgbm"][0]
    folds = [f["laidOver"]["3"] for f in one["summaryOfFolds"].values()]
    cases = {k: sum(f[k] for f in folds) for k in ("both", "onlyModel", "onlyRules", "neither")}
    apart = {k: sum(f["cleanTwinAlreadyMarked"][k] for f in folds) for k in cases}
    return one["allFamilies"], one["gates"], cases | {"cleanTwinAlreadyMarked": apart}


@pytest.mark.parametrize("name", list(catalog.MODELS))
def test_the_catalogue_repeats_the_evidence(kept, name):
    model, (result, after) = catalog.MODELS[name], kept
    summary, gates, cases = decided(result, model)
    told = model["experiment"]
    assert told["cleanHours"] == summary["cleanHours"]
    assert told["episodesPerHour"] == summary["episodesPerHour"]
    assert told["ruleAlertsPerHour"] == summary["ruleAlertsPerHour"]
    assert [told["halfHoursMarked"], told["halfHours"]] == [
        summary["halfHoursNoticed"]["3"], summary["halfHours"]]  # fmt: skip
    assert [told["controlsMarked"], told["controls"]] == gates["noticed"]["control+0h"]
    assert {k: told[k] for k in ("both", "onlyModel", "onlyRules", "neither")} == {
        k: v for k, v in cases.items() if k != "cleanTwinAlreadyMarked"}  # fmt: skip
    assert told["apart"] == sum(cases["cleanTwinAlreadyMarked"].values())
    assert sum(told[k] for k in ("both", "onlyModel", "onlyRules", "neither", "apart")) == 120
    key = "lightgbm/none" if model["family"] == "lightgbm" else model["family"]
    beside = after["beside"][f"{key} {three_models.SEEDS[0]}"]
    assert told["onlyModelPerHour"] == beside["onlyModelPerHour"]
    failed = [k for k in ("K2", "K3", "K4", "K5", "K5b", "K6", "K7") if k in gates
              and not gates[k]["met"]]  # fmt: skip
    assert model["failed"] == failed


def test_the_catalogue_names_the_office_computer_and_known_sources():
    assert data.DEVICES[trials.COMPUTER] == catalog.OFFICE
    assert set(catalog.MODELS) == set(trials.SOURCES)
    assert set(catalog.RECORDINGS) == set(trials.RECIPES)
    for name, item in catalog.RECORDINGS.items():
        assert item["malware"] == trials.RECIPES[name][1]
    left_out = trials.SOURCES["lightgbm"].split("-")[2]
    assert left_out not in catalog.MODELS["lightgbm"]["trainedOn"]
    assert {left_out, *catalog.MODELS["lightgbm"]["trainedOn"]} == set(mix.FAMILIES)


def ready(model, recording):
    return catalog.present("models", catalog.MODELS[model]) and catalog.present(
        "recordings", catalog.RECORDINGS[recording]
    )


@pytest.mark.parametrize("model", list(catalog.MODELS))
@pytest.mark.parametrize("recording", ["mixed-hide-and-seek", "normal-2"])
def test_the_real_file_gives_the_scores_of_the_experiment(model, recording):
    """The recording file through the product's reader against the windows of the experiment."""
    if not ready(model, recording) or not three_data.store().exists():
        pytest.skip("run: python -m research.ai.trials prepare")
    result = import_module("ai_trial_worker").result(model, recording)
    table = three_models.read(catalog.opened("models", catalog.MODELS[model]))
    start, family, later = trials.RECIPES[recording]
    rows = three.laid((trials.COMPUTER, start, family, later), False)
    wanted = dict(second.minute([t for t, _ in rows], [table.score(values) for _, values in rows]))
    zero = start - mix.BEFORE
    got = {zero + p["at"]: p["score"] for p in result["series"] if p["score"] is not None}
    late = {t: s for t, s in got.items() if t >= start}
    assert late.keys() == {t for t in wanted if t >= start}
    assert all(abs(late[t] - wanted[t]) < 1e-5 for t in late)
    assert result["seconds"] == catalog.RECORDINGS[recording]["seconds"]
    assert result["packets"] == catalog.RECORDINGS[recording]["packets"]
