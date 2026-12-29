"""MASTER-07: a deviation model through the product's own queue, process and view. Invented packets.

The small table below is written by hand and marked TEST-ONLY; it was not learned from anything.
``research/ai/tests`` covers trained tables. The product itself pins no model."""

import hashlib
import json
import re
import secrets
import shutil
import sys
import tempfile
import time
from pathlib import Path

import ai_deviation as deviation
import ai_shadow
import ai_shadow_models as models
import ai_shadow_worker
import ai_trial_models
import pytest
from capture import endpoints
from test_ai_shadow import (  # noqa: F401 - ``server`` is a fixture
    HERE,
    Switched,
    capture_run,
    fake,
    load,
    material,
    offer,
    run,
    server,
    session,
    slow_scan,
)

from research.ai.fast import FastWindows
from research.ai.features2 import SCHEMA_SHA256

TARGETS = deviation.NAMES.index("attempt_targets_10m")
SHARE = deviation.NAMES.index("attempts_answered_share_1m")


def table(**over):
    return {
        "schema": deviation.ISOLATION_SCHEMA,
        "id": "TEST-ONLY",
        "version": "1",
        "task": deviation.TASK,
        "scoreType": deviation.SCORE_TYPE,
        "featureSchemaSha256": SCHEMA_SHA256,
        "contractSha256": deviation.CONTRACT_SHA256,
        "features": list(deviation.NAMES),
        "threshold": 0.6,
        "subsample": 8,
        "trees": [
            {
                "f": [TARGETS, SHARE, -1, -1, -1],
                "t": [5.0, 0.5, 0.0, 0.0, 0.0],
                "l": [1, 2, 0, 0, 0],
                "r": [4, 3, 0, 0, 0],
                "m": [1, 0, 0, 0, 0],
                "n": [0, 0, 3, 4, 1],
            }
        ],
    } | over


@pytest.fixture
def folder():
    """A model folder with the ordinary rights of TEMP. pytest's own is closed to everybody but its
    owner and the administrators, so from an elevated shell the shadow process, which runs without
    those rights, could not read the model and the test would show a refusal."""
    path = Path(tempfile.gettempdir()) / f"agnobet-m07-{secrets.token_hex(8)}"
    path.mkdir()
    yield path
    shutil.rmtree(path)


def pinned(folder, data, **pin):
    raw = json.dumps(data).encode()
    (folder / "d.json").write_bytes(raw)
    return {
        "d.json": {
            "sha256": hashlib.sha256(raw).hexdigest(),
            "id": "TEST-ONLY",
            "version": "1",
            "task": deviation.TASK,
            "role": "shadow",
            "approval": "test",
        }
        | pin
    }


def command(folder, pins):
    """The product's worker with test pins: possible only because this test chooses the command."""
    code = (
        "import sys;"
        f"sys.path[:0]=[{str(HERE)!r},{str(HERE.parents[1])!r}];"
        "import ai_shadow_worker as w;"
        f"sys.exit(w.serve(sys.stdin.buffer,sys.stdout.buffer,pins={pins!r},folder={str(folder)!r}))"
    )
    return [sys.executable, "-B", "-c", code]


def layers(view):
    return {x["id"]: (x["state"], x["reason"]) for x in view["diagnosis"]["layers"]}


def status(view, pinned_models=True):
    return view | {"diagnosis": ai_shadow.diagnose(view, pinned=pinned_models)}


def model_rows(view):
    return [r for w in view["latest"] for r in w["results"] if r["kind"] == "model"]


# ------------------------------------------------------------------ a score, in the real process
def test_the_process_gives_the_same_scores_as_a_direct_computation(folder):
    records = slow_scan(seconds=700)
    view = run(session(command=command(folder, pinned(folder, table()))), records)
    assert view["state"] == "finished"
    direct = deviation.read_table(json.dumps(table()).encode(), schema_sha256=SCHEMA_SHA256)
    from test_ai_shadow import LOCAL

    machine = FastWindows(LOCAL, endpoints)
    vectors = [
        v
        for _, v in [
            *machine.run([(s, w, f[:128]) for s, w, f in records]),
            *machine.finish_pairs(),
        ]
    ]
    want = [direct.judge(v.named(), v.missing, v.quality["flags"]) for v in vectors]
    got = [(r["state"], r["reason"], r["score"]) for r in reversed(model_rows(view))]
    assert got == want[-len(got) :]
    scores = [s for _, _, s in want if s is not None]
    assert scores
    assert all(0 < s < 1 for s in scores)
    found = status(view)
    assert found["diagnosis"]["scoreAvailable"] is True
    assert found["diagnosis"]["stoppedAt"] is None
    assert all(r["scoreType"] == "deviation_score" for r in model_rows(view))
    assert {r["task"] for w in view["latest"] for r in w["results"]} == {
        "horizontal_scan",
        "own_behaviour_deviation",
    }


# --------------------------------------------- MASTER-13: a score is the mean of the last minute
def recent(**over):
    """The same tree on the second input contract."""
    names = list(ai_trial_models.NAMES)
    tree = table()["trees"][0]
    columns = [names.index("attempt_targets_1m"), names.index("attempts_answered_share_1m")]
    return (
        table()
        | {
            "contractSha256": ai_trial_models.CONTRACT_SHA256,
            "features": names,
            "trees": [tree | {"f": [*columns, -1, -1, -1]}],
            "usual": {},
        }
        | over
    )


def test_a_model_of_the_second_contract_gives_minute_means_in_the_process(folder):
    records = slow_scan(seconds=400)
    limit = 0.4
    data = recent(threshold=limit)
    view = run(session(command=command(folder, pinned(folder, data))), records)
    assert view["state"] == "finished"
    direct = ai_trial_models.read(json.dumps(data).encode(), schema_sha256=SCHEMA_SHA256)
    from test_ai_shadow import LOCAL

    machine = FastWindows(LOCAL, endpoints)
    cut = [(s, w, f[:128]) for s, w, f in records]
    minutes, want = {}, []
    for _, v in [*machine.run(cut), *machine.finish_pairs()]:
        values, _ = direct.row(v.named(), v.missing, v.quality["flags"])
        minute = minutes.setdefault(v.host, ai_trial_models.Minute())
        want.append(None if values is None else minute.add(v.start, direct.score(values)))
    got = [r["score"] for r in reversed(model_rows(view))]
    assert got == want[-len(got) :]
    assert sum(s is not None for s in got) > 10
    over = [r["state"] == "candidate" for r in reversed(model_rows(view))]
    assert over == [s is not None and s > limit for s in got]
    assert any(over)


class Seen:
    """A window as the evaluator reads it."""

    def __init__(self, start, host=0, flags=(), missing=None):
        self.start, self.host, self.missing = start, host, missing or {}
        self.quality = {"flags": list(flags)}

    def named(self):
        return {n: None if n in self.missing else 1.0 for n in ai_trial_models.NAMES}


def test_a_minute_belongs_to_one_device_and_ends_where_something_was_not_seen(folder):
    pins = pinned(folder, recent())
    model = models.load_model(
        folder, "d.json", pins["d.json"], schema_sha256=SCHEMA_SHA256, features=()
    )
    assert [model.evaluate(Seen(t))["score"] is None for t in (0, 10, 20)] == [True, True, False]
    other = model.evaluate(Seen(30, host=1))
    assert (other["state"], other["reason"]) == ("abstained", "too_few_in_last_minute")
    lost = model.evaluate(Seen(40, flags=["sensor_loss"]))
    assert (lost["state"], lost["reason"], lost["score"]) == ("abstained", "sensor_loss", None)
    model.restart()
    assert model.evaluate(Seen(50))["reason"] == "too_few_in_last_minute"
    # the worker restarts it at every gap
    analysis = ai_shadow_worker.Analysis(["0a090014"], [model])
    analysis.windows.report_loss(1)
    model.evaluate(Seen(60))
    model.evaluate(Seen(70))
    assert list(analysis.gap(1)) == []
    assert model.evaluate(Seen(80))["reason"] == "too_few_in_last_minute"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"contractSha256": "0" * 64}, "input_contract_mismatch"),
        ({"features": list(reversed(ai_trial_models.NAMES))}, "input_order_mismatch"),
        ({"featureSchemaSha256": "0" * 64}, "feature_schema_mismatch"),
        ({"usual": {"clock": [0, 1]}}, "model_format_invalid"),
    ],
)
def test_a_changed_model_of_the_second_contract_is_refused(folder, change, code):
    pins = pinned(folder, recent(**change))
    usable, rows = models.evaluators(folder, schema_sha256=SCHEMA_SHA256, features=(), pins=pins)
    assert [e.kind for e in usable] == ["rule"]
    assert (rows[1]["state"], rows[1]["reason"]) == ("refused", code)


def test_every_reason_of_a_deviation_model_has_words_in_both_languages():
    root = Path(HERE).parents[1] / "apps" / "web" / "src" / "i18n" / "shadow.ts"
    words = root.read_text(encoding="utf-8")
    codes = set()
    for name in ("ai_deviation", "ai_shadow_models", "ai_trial_models"):
        text = (Path(HERE) / f"{name}.py").read_text(encoding="utf-8")
        codes |= set(re.findall(r'(?:Error\(|reason=)"([a-z_]+)"', text))
        codes |= set(re.findall(r'"((?:deviation|too)_[a-z]+_[a-z_]+)"', text))
        codes |= set(re.findall(r'^ +need\(.*, "([a-z_]+)"\)$', text, re.MULTILINE))
    assert {"deviation_over_threshold", "too_few_in_last_minute", "input_order_mismatch"} <= codes
    assert [c for c in sorted(codes) if len(re.findall(rf"\b{c}: \"", words)) != 2] == []


def test_deviation_never_counts_as_a_scan_beside_v1():
    def row(start, task):
        return {"start": start, "results": [{"state": "candidate", "task": task}]}

    rows = [row(0, "own_behaviour_deviation"), row(10, "horizontal_scan")]
    out = ai_shadow.compare(rows, {0})
    assert (out["judged"], out["shadowOnly"], out["both"], out["v1NotJudged"]) == (1, 1, 0, 1)


@pytest.mark.parametrize("trouble", ["none", "queue", "hang", "bad_digest"])
def test_v1_is_identical_with_a_model_in_the_shadow(folder, trouble, monkeypatch):
    records = material()
    _, before, state = capture_run(records, None, monkeypatch)
    pins = pinned(folder, table())
    if trouble == "bad_digest":
        pins["d.json"]["sha256"] = "0" * 64
    over = {"command": fake("time.sleep(60)") if trouble == "hang" else command(folder, pins)}
    if trouble == "queue":
        monkeypatch.setattr(ai_shadow, "QUEUE_ITEMS", 20)
    if trouble == "hang":
        monkeypatch.setattr(ai_shadow, "DEADLINE", 1.0)
    shadow = Switched(**over)
    _, after, state2 = capture_run(records, shadow, monkeypatch)
    assert (after, state2) == (before, state)
    shadow.current.driver.join(30)
    if trouble == "hang":
        assert shadow.status()["reason"] == "worker_timeout"
    else:  # without this, a model that never loaded would pass as "changes nothing"
        states = {e["kind"]: e["state"] for e in shadow.status()["evaluators"]}
        assert states["model"] == ("refused" if trouble == "bad_digest" else "ready")
    begun = time.monotonic()
    shadow.close()
    assert time.monotonic() - begun < 6  # stopping never waits for a stuck model


# ------------------------------------------------------------------ each refusal has its own state
@pytest.mark.parametrize(
    ("change", "pin", "code", "stopped"),
    [
        ({}, {"sha256": "0" * 64}, "model_digest_mismatch", "model"),
        ({}, {"approval": ""}, "model_not_approved_for_shadow", "model"),
        ({}, {"role": "live"}, "model_not_approved_for_shadow", "model"),
        ({}, {"version": "2"}, "model_identity_mismatch", "model"),
        ({}, {"task": "horizontal_scan"}, "model_task_mismatch", "model"),
        ({"trees": []}, {}, "model_format_invalid", "model"),
        ({"subsample": 9}, {}, "model_structure_invalid", "model"),
        ({"featureSchemaSha256": "0" * 64}, {}, "feature_schema_mismatch", "schema"),
        ({"contractSha256": "0" * 64}, {}, "input_contract_mismatch", "schema"),
        ({"features": list(deviation.NAMES[::-1])}, {}, "input_order_mismatch", "schema"),
    ],
)
def test_a_refused_model_says_why_and_at_which_layer(tmp_path, change, pin, code, stopped):
    usable, rows = load(tmp_path, pinned(tmp_path, table(**change), **pin))
    assert [e.id for e in usable] == ["spread-rule"]
    assert (rows[1]["state"], rows[1]["reason"]) == ("refused", code)
    view = {"state": "running", "reason": None, "session": {}, "evaluators": rows, "latest": []}
    out = ai_shadow.diagnose(view, pinned=True)
    assert (out["scoreAvailable"], out["stoppedAt"], out["reason"]) == (False, stopped, code)


def test_a_missing_file_and_a_path_in_the_pin_are_refused(tmp_path):
    pins = pinned(tmp_path, table())
    (tmp_path / "d.json").unlink()
    assert load(tmp_path, pins)[1][1]["reason"] == "model_file_missing"
    assert load(tmp_path, {"../d.json": pins["d.json"]})[1][1]["reason"] == "model_name_invalid"


# ------------------------------------------------------------------ why there is no score
def test_the_switch_and_the_sign_in_are_different_answers():
    shadow = ai_shadow.ShadowAnalysis(lambda memory: None)
    view = shadow.status()
    assert layers(view)["setting"] == ("blocked", "switch_off")
    assert layers(view)["authorization"] == ("not_reached", None)
    # Known without any process: this source names no approved model.
    assert layers(view)["model"] == ("blocked", "no_approved_candidate")
    shadow.switch({"enabled": True, "acknowledged": True}, "token")
    view = shadow.status()
    assert (view["diagnosis"]["stoppedAt"], view["diagnosis"]["reason"]) == (
        "session",
        "no_capture_session",
    )
    shadow.signed_out(lambda token: False)
    assert layers(shadow.status())["authorization"] == ("blocked", "sign_in_ended")
    shadow.switch({"enabled": True, "acknowledged": True}, "token")
    shadow.switch({"enabled": False}, "token")
    assert layers(shadow.status())["authorization"] == ("not_reached", None)


def test_an_excluded_session_and_a_failed_process_are_different_answers(monkeypatch):
    shadow = Switched()
    shadow.begin("abc", "live", [], excluded="measurement_session")
    assert layers(shadow.status())["session"] == ("blocked", "measurement_session")
    shadow.close()
    broken = run(session(command=[sys.executable, "-c", "raise SystemExit(4)"]), slow_scan()[:4])
    out = status(broken)["diagnosis"]
    assert (out["stoppedAt"], out["reason"]) == ("process", "worker_exit")


def test_without_a_model_the_answer_is_the_missing_approval():
    view = status(run(session(), slow_scan(seconds=40)), pinned_models=False)
    assert (view["diagnosis"]["stoppedAt"], view["diagnosis"]["reason"]) == (
        "model",
        "no_approved_candidate",
    )
    assert layers(view)["process"] == ("ok", None)


def test_short_history_waits_and_lost_packets_block(folder, monkeypatch):
    use = command(folder, pinned(folder, table()))
    view = status(run(session(command=use), slow_scan(seconds=60)))
    assert all(r["score"] is None for r in model_rows(view))
    assert layers(view)["windows"] == ("waiting", "history_too_short")
    assert layers(view)["data"] == ("not_reached", None)

    tap = session(command=use)
    tap.start()
    for i, r in enumerate(slow_scan(seconds=60)):
        if i % 12 == 5:
            tap.lost, tap.pending = 1, "queue_full"  # one packet in twelve did not arrive
        offer(tap, (r,))
        while len(tap.queue) > 50:
            time.sleep(0.001)
    tap.finish()
    tap.driver.join(30)
    lossy = status(tap.view())
    assert layers(lossy)["data"] == ("blocked", "sensor_loss")
    assert lossy["diagnosis"]["scoreAvailable"] is False


def test_a_restart_after_a_crash_scores_again(folder):
    crashed = run(session(command=fake("os._exit(3)")), slow_scan(seconds=60))
    assert (crashed["state"], crashed["reason"]) == ("failed", "worker_exit")
    use = command(folder, pinned(folder, table()))
    first = run(session(command=use), slow_scan(seconds=700))
    second = run(session(command=use), slow_scan(seconds=700))
    scores = [[r["score"] for r in model_rows(v)] for v in (first, second)]
    assert scores[0] == scores[1]
    assert any(s is not None for s in scores[0])


# ------------------------------------------------------------------ the API
def test_both_roles_read_the_same_diagnosis_and_it_names_no_file(server):  # noqa: F811
    _, req, login, *_ = server
    for role in ("admin", "analyst"):
        cookie, _ = login(role)
        code, view, _ = req("GET", "/api/v1/ml/shadow", cookie=cookie)
        assert code == 200
        assert layers(view)["model"] == ("blocked", "no_approved_candidate")
        assert [x["id"] for x in view["diagnosis"]["layers"]] == [
            "setting",
            "authorization",
            "session",
            "process",
            "model",
            "schema",
            "windows",
            "data",
            "score",
        ]
        text = json.dumps(view)
        assert ".json" not in text
        assert "\\\\" not in text


def test_no_http_route_takes_a_model_a_score_or_a_file(server):  # noqa: F811
    _, req, login, *_ = server
    cookie, csrf = login("admin")
    for path in ("model", "models", "score", "scores", "import", "train", "evaluators"):
        code = req("POST", f"/api/v1/ml/shadow/{path}", {"file": "x"}, cookie, csrf)[0]
        assert code in (404, 405), (path, code)
    assert models.PINNED_MODELS == {}
