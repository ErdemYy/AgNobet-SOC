"""MASTER-13. Model trials: one analysis for the command line, the process and the application.

Traffic and models here are invented; the last tests use the real pinned files when this computer
has them."""

import hashlib
import json
import sys
import threading
import time
from ipaddress import ip_address
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "professor-demo"), str(HERE.parents[1])]

import ai_shadow  # noqa: E402
import ai_shadow_models  # noqa: E402
import ai_trial  # noqa: E402
import ai_trial_catalog as catalog  # noqa: E402
import ai_trial_models as models  # noqa: E402
import ai_trial_run  # noqa: E402
import ai_trial_worker as worker  # noqa: E402
import pytest  # noqa: E402
from test_live_network import server  # noqa: E402, F401 - fixture

from research.ai import deviation2, deviation_check, deviation_data, three_models  # noqa: E402

HOST = deviation_check.SYNTHETIC_HOST
PATH = "/api/v1/ml/trials"
ASK = {"model": "m-one", "recording": "r-odd"}
WRAPPER = """
import json, sys
sys.path[:0] = {paths!r}
import ai_trial_catalog as catalog
known = json.loads(open({known!r}, encoding="utf-8").read())
catalog.MODELS, catalog.RECORDINGS = known["models"], known["recordings"]
import ai_trial_worker
ai_trial_worker.main(sys.stdin.readline(1024))
"""


def fitted(name="robust"):
    rows = [json.loads(deviation_data.line(v)) for v in ai_trial.windows(
        deviation_check.ordinary(5, 3000), HOST)]  # fmt: skip
    train, _ = deviation2.judge(rows)
    x = [v for _, v in train]
    model = three_models.OWN[name](x)
    scores = sorted(s for _, s in deviation2.minute([t for t, _ in train], model.score(x)))
    return three_models.export(model, x, name="TEST-ONLY", version="1", threshold=scores[-1] * 1.1)


class Shelf:
    """The two pinned folders with invented files, and the process that reads the same pins."""

    def __init__(self, root):
        self.root, self.known = root, {"models": {}, "recordings": {}}

    def put(self, kind, name, raw, **more):
        path = self.root / "AgNobet" / "model-trials" / kind / (name + catalog.ENDINGS[kind])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        item = {"id": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} | more
        self.known[kind][name] = item
        (self.root / "known.json").write_text(json.dumps(self.known), encoding="utf-8")
        return path

    def recording(self, name, rows):
        path = self.root / "tmp.pcap"
        count = deviation_data.pcap(path, rows)
        return self.put("recordings", name, path.read_bytes(), host=HOST, packets=count)

    def command(self):
        script = self.root / "wrapper.py"
        script.write_text(WRAPPER.format(
            paths=[str(p) for p in (HERE, HERE.parent / "professor-demo", HERE.parents[1])],
            known=str(self.root / "known.json")), encoding="utf-8")  # fmt: skip
        return [sys.executable, "-B", str(script)]


@pytest.fixture(scope="module")
def raw_model():
    return fitted()


@pytest.fixture
def shelf(tmp_path, monkeypatch, raw_model):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    made = Shelf(tmp_path)
    monkeypatch.setattr(catalog, "MODELS", made.known["models"])
    monkeypatch.setattr(catalog, "RECORDINGS", made.known["recordings"])
    made.put("models", "m-one", raw_model, family="robust")
    made.recording("r-calm", list(deviation_check.ordinary(5, 900)))
    made.recording("r-odd", list(deviation_check.ordinary(5, 900, strange_from=600)))
    return made


def runtime(shelf, command=None, **more):
    return ai_trial_run.TrialRuntime(
        lambda memory: None, command=command or shelf.command(), **more
    )


def finished(trials, token, seconds=40):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        trial = trials.view(token)["trial"]
        if trial is None or trial["state"] != ai_trial_run.RUNNING:
            return trial
        time.sleep(0.05)
    raise AssertionError("the trial did not end")


def numbers(result):
    return {k: v for k, v in result.items() if k != "timing"}


# --------------------------------------------------------------------------------- the analysis
def test_training_and_product_share_one_contract():
    assert tuple(deviation2.INPUTS) == models.INPUTS
    assert tuple(n for n, _ in deviation2.INPUTS) == models.NAMES
    assert models.QUIET == deviation2.QUIET
    assert (models.KEEP_SECONDS, models.KEEP_LEAST) == (
        deviation2.KEEP_SECONDS, deviation2.KEEP_LEAST)  # fmt: skip


def test_two_recordings_give_two_answers_and_no_address(shelf):
    calm, odd = (worker.result("m-one", r) for r in ("r-calm", "r-odd"))
    assert calm["marked"] == 0
    assert calm["unusual"] == []
    assert odd["marked"] > 0
    assert all(p["from"] >= 540 for p in odd["unusual"])  # nothing before the strange part
    assert odd["windows"] == len(odd["series"]) >= 90
    assert odd["scored"] + sum(odd["notScored"].values()) == odd["windows"]
    first = odd["series"][0]
    assert first["score"] is None
    assert first["reason"] in odd["notScored"]
    assert odd["timing"]["firstScoreAfterSeconds"] >= 30
    names = {d["name"] for p in odd["unusual"] for d in p["drivers"]}
    assert names <= set(models.NAMES)
    told = json.dumps([calm, odd])
    for word in ("10.9.0", "203.0.113", "198.51", str(int(deviation_check.START))[:6]):
        assert word not in told


def test_the_score_is_the_minute_mean_of_the_experiment(shelf, raw_model):
    table = three_models.read(raw_model)
    raw = catalog.opened("recordings", catalog.RECORDINGS["r-odd"])
    rows = [json.loads(deviation_data.line(v))
            for v in ai_trial.windows(worker.records(raw), HOST)]  # fmt: skip
    kept, _ = deviation2.judge(rows)
    wanted = deviation2.minute([t for t, _ in kept], [table.score(v) for _, v in kept])
    got = worker.result("m-one", "r-odd")
    zero = rows[0]["start"]
    mine = {p["at"]: p["score"] for p in got["series"] if p["score"] is not None}
    assert set(mine) == {t - zero for t, _ in wanted}
    assert all(mine[t - zero] == pytest.approx(s, abs=2e-6) for t, s in wanted)
    assert got["marked"] == sum(s > table.threshold for _, s in wanted)


def test_a_pause_in_the_recording_is_no_window_and_no_zero(shelf):
    rows = [r for r in deviation_check.ordinary(5, 900)
            if not 300 <= r[0] - deviation_check.START < 600]  # fmt: skip
    shelf.recording("r-gap", rows)
    out = worker.result("m-one", "r-gap")
    after = [p for p in out["series"] if p["at"] >= 590][:2]
    assert [p["score"] for p in after] == [None, None]  # the last minute is empty again
    assert all(p["score"] is None for p in out["series"] if 350 <= p["at"] < 590)


def test_rule_and_model_periods_are_counted_side_by_side():
    model = [{"from": 0, "to": 20}, {"from": 500, "to": 520}]
    rules = [{"from": 70, "to": 90}, {"from": 900, "to": 910}]
    assert ai_trial.compare(model, rules) == {
        "modelPeriods": 2, "rulePeriods": 2, "both": 1, "onlyModel": 1, "onlyRules": 1}  # fmt: skip


# --------------------------------------------------------------------------------- the files
def test_what_is_missing_changed_or_old_is_refused_with_a_reason(shelf, raw_model):
    path = shelf.put("models", "m-gone", raw_model, family="robust")
    path.unlink()
    assert not catalog.present("models", catalog.MODELS["m-gone"])
    broken = shelf.put("models", "m-broken", raw_model, family="robust")
    broken.write_bytes(raw_model[:-3] + b"9}}")
    swapped = json.loads(raw_model)
    swapped["features"][:2] = reversed(swapped["features"][:2])
    shelf.put("models", "m-order", json.dumps(swapped).encode(), family="robust")
    old = json.loads(raw_model) | {"contractSha256": "0" * 64}
    shelf.put("models", "m-old", json.dumps(old).encode(), family="robust")
    shelf.put("models", "m-other", raw_model, family="autoencoder")
    shelf.recording("r-empty", [])
    shelf.put("recordings", "r-noise", b"not a capture", host=HOST, packets=1)
    trials = runtime(shelf)
    wanted = {
        ("m-broken", "r-calm"): "file_changed", ("m-order", "r-calm"): "input_order_mismatch",
        ("m-old", "r-calm"): "input_contract_mismatch",
        ("m-other", "r-calm"): "model_family_mismatch",
        ("m-one", "r-empty"): "recording_has_no_window",
        ("m-one", "r-noise"): "recording_unreadable",
    }  # fmt: skip
    for (model, recording), why in wanted.items():
        assert trials.start({"model": model, "recording": recording}, "a")[0] == 202
        trial = finished(trials, "a")
        assert (trial["state"], trial["reason"], trial["result"]) == ("failed", why, None)
    code, answer = trials.start({"model": "m-gone", "recording": "r-calm"}, "a")
    assert (code, answer) == (409, {"error": "not_prepared"})


# --------------------------------------------------------------------------------- the process
def test_command_line_process_and_application_give_the_same_numbers(shelf):
    trials = runtime(shelf)
    code, begun = trials.start(ASK, "a")
    assert (code, begun["state"], begun["result"]) == (202, "running", None)
    trial = finished(trials, "a")
    assert trial["state"] == "completed"
    assert numbers(trial["result"]) == numbers(worker.result(**ASK))
    assert trial["result"]["timing"]["peakMemoryMiB"] < ai_trial_run.MEMORY_MIB
    assert trials.start({"model": "m-one", "recording": "r-calm"}, "a")[0] == 202  # and again
    assert finished(trials, "a")["result"]["marked"] == 0


SLOW = (
    "import sys, time; sys.stdin.readline(); print('{\"packets\": 5}', flush=True); time.sleep(60)"
)


def test_one_trial_at_a_time_and_its_owner_can_stop_it(shelf):
    trials = runtime(shelf, [sys.executable, "-c", SLOW])
    assert trials.cancel("a") == (409, {"error": "nothing_running"})
    assert trials.start(ASK, "a")[0] == 202
    assert trials.start(ASK, "a") == (409, {"error": "trial_busy"})
    assert trials.start(ASK, "b") == (409, {"error": "trial_busy"})
    other = trials.view("b")
    assert (other["busy"], other["trial"]) == (True, None)
    assert trials.cancel("b") == (409, {"error": "nothing_running"})  # not somebody else's
    assert trials.cancel("a") == (200, {"stopping": True})
    trial = finished(trials, "a", 10)
    assert (trial["state"], trial["result"]) == ("cancelled", None)


def test_a_sign_out_or_closing_ends_the_process_and_forgets_the_answer(shelf):
    trials = runtime(shelf, [sys.executable, "-c", SLOW])
    for end in (lambda: trials.signed_out(lambda token: token != "a"), trials.close):  # noqa: S105
        trials.start(ASK, "a")
        while (process := trials.trials["a"].process) is None:
            time.sleep(0.01)
        end()
        assert process.wait(10) is not None
        assert trials.view("a")["trial"] is None
    assert trials.start(ASK, "a") == (503, {"error": "closing"})


def stays_free(kept):
    """A sign-out holds the server's lock when it asks; the guard asks for sign-ins at the same
    moment. Neither may wait for the other for ever."""
    server_lock, asked = threading.RLock(), threading.Event()

    def alive(token):
        asked.set()
        time.sleep(0.2)  # the sign-out is now waiting for `kept`, or has already passed it
        with server_lock:
            return token is not None

    def sign_out():
        with server_lock:
            asked.wait(5)
            kept.signed_out(lambda token: True)

    pair = [threading.Thread(target=sign_out, daemon=True),
            threading.Thread(target=kept.signed_out, args=(alive,), daemon=True)]  # fmt: skip
    for one in pair:
        one.start()
    for one in pair:
        one.join(5)
    return not any(one.is_alive() for one in pair)


def test_a_sign_out_and_the_guard_never_wait_for_each_other():
    trials = ai_trial_run.TrialRuntime(lambda memory: None)
    trials.trials["a"] = ai_trial_run.Trial("isolation-forest", "normal-2")
    assert stays_free(trials)
    assert set(trials.trials) == {"a"}
    shadow = ai_shadow.ShadowAnalysis(lambda memory: None)
    shadow.owner = "a"
    assert stays_free(shadow)
    assert shadow.owner == "a"


def test_a_reader_never_sees_a_finished_trial_without_its_answer():
    """The state is told last: what reads between two steps of the end still sees a running one."""
    seen, trial = [], ai_trial_run.Trial("isolation-forest", "normal-2")

    class Watched(ai_trial_run.Trial):
        def __setattr__(self, name, value):
            super().__setattr__(name, value)
            if hasattr(self, "lock"):
                seen.append(self.view())

    for result, reason in (({"windows": 1}, None), (None, "out_of_memory")):
        trial = Watched("isolation-forest", "normal-2")
        ai_trial_run.TrialRuntime._finish(trial, result, reason)
        assert trial.view()["state"] == ("completed" if result else "failed")
    assert len(seen) > 6
    assert all((v["result"] is not None) == (v["state"] == "completed") for v in seen)
    assert all((v["reason"] is not None) == (v["state"] == "failed") for v in seen)


@pytest.mark.parametrize(("code", "why"), [
    ("print('nonsense')", "worker_failed"),
    ("print('{\"error\": \"C:/secret/path\"}')", "worker_failed"),
    ("import time; time.sleep(30)", "trial_timeout"),
    ("x = bytearray(900 * 2**20)", "worker_failed"),
])  # fmt: skip
def test_a_process_that_misbehaves_ends_as_a_failed_trial(shelf, code, why):
    trials = runtime(shelf, [sys.executable, "-c", code], deadline=3)
    trials.start(ASK, "a")
    trial = finished(trials, "a", 15)
    assert (trial["state"], trial["reason"]) == ("failed", why)


def test_too_little_memory_refuses_before_a_process_starts(shelf):
    def reserve(memory):
        raise ValueError("resource_pressure")

    trials = ai_trial_run.TrialRuntime(reserve, command=shelf.command())
    assert trials.start(ASK, "a") == (503, {"error": "resource_pressure"})
    assert trials.trials == {}


# --------------------------------------------------------------------------------- the server
def test_the_api_keeps_sessions_roles_and_live_state_apart(shelf, server):  # noqa: F811
    srv, req, login, *_ = server
    srv.trials.command = shelf.command()
    run, cancel = PATH + "/run", PATH + "/cancel"
    assert req("GET", PATH)[0] == 401
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    before = (srv.ids.summary(), len(srv.ids.alerts), srv.capture.status()["state"],
              srv.shadow.status()["state"], len(srv.soc.incidents_by_id))  # fmt: skip
    for _ in range(3):
        code, view, _ = req("GET", PATH, cookie=analyst)
        assert (code, view["trial"], view["busy"]) == (200, None, False)  # reading starts nothing
    assert "host" not in json.dumps(view)
    assert view["models"][0]["ready"] is True
    assert req("POST", run, ASK, analyst)[0] == 403  # CSRF missing
    assert req("POST", run, ASK, analyst, analyst_csrf, origin="https://evil.example")[0] == 403
    wrong = [ASK | {"path": "C:/x"}, ASK | {"model": "../m"}, ASK | {"model": ["m-one"]}]
    for bad in ({}, {"model": "m-one"}, *wrong, [ASK]):
        assert req("POST", run, bad, analyst, analyst_csrf)[0] == 422
    assert srv.trials.trials == {}
    assert req("POST", run, ASK, analyst, analyst_csrf)[0] == 202
    trial = finished(srv.trials, analyst)
    assert trial["state"] == "completed"
    assert req("GET", PATH, cookie=analyst)[1]["trial"]["result"]["marked"] > 0
    assert req("GET", PATH, cookie=admin)[1]["trial"] is None  # another sign-in sees none of it
    assert req("POST", cancel, {}, admin, csrf)[0] == 409
    after = (srv.ids.summary(), len(srv.ids.alerts), srv.capture.status()["state"],
             srv.shadow.status()["state"], len(srv.soc.incidents_by_id))  # fmt: skip
    assert after == before
    assert ai_shadow_models.PINNED_MODELS == {}
    seen = [(e["action"], e["outcome"]) for e in srv.soc.audit_entries if "trial" in e["action"]]
    assert ("ml.trial_run", "success") in seen
    assert ("ml.trial_run", "denied") in seen
    assert ("ml.trial_cancel", "denied") in seen
    assert req("POST", "/api/v1/auth/logout", {}, analyst, analyst_csrf)[0] == 204
    assert srv.trials.trials == {}


def test_a_changed_role_and_a_tablet_get_nothing(shelf, server):  # noqa: F811
    srv, req, login, *_ = server
    srv.trials.command = shelf.command()
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    assert req("POST", PATH + "/run", ASK, analyst, analyst_csrf)[0] == 202
    finished(srv.trials, analyst)
    user = next(u for u in srv.users.values() if u["username"] == "analyst")
    with srv.lock:  # what the server does with every sign-in of a person whose role changes
        for token in [k for k, (_, s) in srv.sessions.items() if s["user"]["id"] == user["id"]]:
            del srv.sessions[token]
    srv.trials.signed_out(srv.signed_in)
    assert srv.trials.trials == {}
    with srv.lock:
        srv.sessions[admin][1]["device"] = "tablet-1"
    code, answer, _ = req("POST", PATH + "/run", ASK, admin, csrf)
    assert (code, answer["error"]) == (403, "computer_only")
    assert srv.trials.trials == {}


# --------------------------------------------------------------------------------- the real files
def test_the_catalogue_is_complete_and_apart_from_the_live_list():
    assert ai_shadow_models.PINNED_MODELS == {}
    office = deviation_data.DEVICES["H"]
    for kind, known in (("models", catalog.MODELS), ("recordings", catalog.RECORDINGS)):
        for name, item in known.items():
            assert item["id"] == name
            assert len(item["sha256"]) == 64
            assert 0 < item["bytes"] <= catalog.MAX_BYTES[kind]
    assert all(r["host"] == office for r in catalog.RECORDINGS.values())
    assert all(ip_address(r["host"]).is_private for r in catalog.RECORDINGS.values())
