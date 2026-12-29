"""MASTER-14C: budgets, giving up after faults, explanations and the line over time.
Invented packets and hand-written tables; the product itself still pins no model."""

import json
import math
import time
from datetime import UTC, datetime, timedelta

import ai_explain
import ai_shadow
import ai_shadow_models as models
import ai_trial_models
import pytest
import windows_job
from capture import endpoints
from test_ai_deviation_shadow import Seen, command, folder, pinned, recent  # noqa: F401 - fixture
from test_ai_shadow import (  # noqa: F401 - ``server`` is a fixture
    LOCAL,
    Switched,
    capture_run,
    fake,
    material,
    offer,
    run,
    server,
    session,
    slow_scan,
)

from research.ai.fast import FastWindows
from research.ai.features2 import SCHEMA_SHA256

USUAL = {name: [0.0, 1.0] for name in ai_trial_models.NAMES}


def rows_of(view, kind="model"):
    return [r for w in view["latest"] for r in w["results"] if r["kind"] == kind]


# ---------------------------------------------------------------------- explanation, line over time
def test_the_process_explains_a_score_and_draws_the_line_it_scored(folder):  # noqa: F811
    records = slow_scan(seconds=400)
    data = recent(usual=USUAL)
    data["trees"][0]["t"] = [4.0, 0.5, 0.0, 0.0, 0.0]  # more than 54 addresses in a minute
    view = run(session(command=command(folder, pinned(folder, data))), records)
    assert view["state"] == "finished"
    table = ai_trial_models.read(json.dumps(data).encode(), schema_sha256=SCHEMA_SHA256)
    machine, minutes, seen, want = FastWindows(LOCAL, endpoints), {}, {}, []
    cut = [(s, w, f[:128]) for s, w, f in records]
    for _, v in [*machine.run(cut), *machine.finish_pairs()]:
        values, _ = table.row(v.named(), v.missing, v.quality["flags"])
        if values is None:
            want.append((v.start, None, None))
            continue
        kept = seen.setdefault(v.host, [])
        kept.append((v.start, values, ai_explain.parts(table, values)))
        kept[:] = [k for k in kept if k[0] > v.start - 60]
        mean = minutes.setdefault(v.host, ai_trial_models.Minute()).add(
            v.start, table.score(values)
        )
        told = ai_explain.tell(table, [k[1:] for k in kept])
        want.append((v.start, mean, None if mean is None else told))
    got = [r.get("contributions") for r in reversed(rows_of(view))]
    assert got == [told for _, _, told in want][-len(got) :]
    assert any(got)
    names = {c["name"] for told in got if told for c in told}
    assert names <= set(ai_trial_models.NAMES)
    (line,) = view["series"]
    begin = want[0][0]
    assert [(p["at"], p["score"]) for p in line["points"]] == [
        (start - begin, None if mean is None else round(mean, 6)) for start, mean, _ in want
    ]
    assert all((p["score"] is None) == (p["reason"] is not None) for p in line["points"])
    assert line["windows"] == len(want)
    assert line["scored"] == sum(mean is not None for _, mean, _ in want)
    assert line["threshold"] == 0.6
    assert {c["name"] for r in rows_of(view) if r["state"] == "candidate"
            for c in r["contributions"]} == {"attempt_targets_1m"}  # fmt: skip
    marked = sum(p["over"] for p in line["points"])
    assert marked == sum(u["windows"] for u in line["unusual"]) > 0
    assert line["besideRules"] is None  # nobody asked the rules here
    assert "10.9.0" not in json.dumps(view)


def test_an_explanation_that_fails_never_costs_the_score():
    class Broken:
        @staticmethod
        def parts(table, values):
            raise LookupError("anything")

    table = ai_trial_models.read(json.dumps(recent()).encode(), schema_sha256=SCHEMA_SHA256)
    model = models.MinuteModel(table, ai_trial_models.Minute, Broken)
    last = [model.evaluate(Seen(t)) for t in (0, 10, 20)][-1]
    assert last["score"] is not None
    assert "contributions" not in last


def test_the_line_stands_beside_the_times_of_the_rules_and_calls_neither_right():
    t0 = 1_800_000_000
    points = [(t0 + 10 * i, 0.9 if 6 <= i < 9 else 0.1, 0.5, "", None) for i in range(60)]
    points = [
        (a, s, t, "candidate" if s > t else "clear", None, [{"name": str(a)}] if s > t else None)
        for a, s, t, _, _ in points
    ]
    spoke = [
        {"detector": "portscan_behavior", "from": t0 + 70, "to": t0 + 80},
        {"detector": "dns_anomaly", "from": t0 + 500, "to": t0 + 500},
        {"detector": "dns_anomaly", "from": t0 + 5000, "to": t0 + 5001},  # after the line's end
    ]
    line = ai_shadow.line((0, "m"), points, spoke)
    assert line["besideRules"] == {
        "modelPeriods": 1, "rulePeriods": 2, "both": 1, "onlyModel": 0, "onlyRules": 1,
    }  # fmt: skip
    assert (line["unusual"][0]["windows"], line["unusual"][0]["peak"]) == (3, 0.9)
    assert line["unusual"][0]["contributions"] == [{"name": str(t0 + 60)}]  # the first highest one
    assert datetime.fromisoformat(line["to"]) - datetime.fromisoformat(line["from"]) == timedelta(
        minutes=10
    )
    many = {(d, "m"): points[: d + 1] for d in range(9)}
    shown = ai_shadow.busiest(many)
    assert [k[0] for k, _ in shown] == [8, 7, 6, 5]


# ------------------------------------------------------------------------------- fitness of a model
@pytest.mark.parametrize(
    ("last", "code"),
    [
        (datetime.now(UTC) - timedelta(minutes=1), "model_expired"),
        ("tomorrow", "model_expired"),
        ("2099-01-01T00:00:00", "model_expired"),  # without a time zone it says no moment
        (None, "model_expired"),
        (datetime.now(UTC) + timedelta(days=1), None),
    ],
)
def test_an_approval_that_has_ended_loads_nothing(folder, last, code):  # noqa: F811
    text = last.isoformat() if isinstance(last, datetime) else last
    pins = pinned(folder, recent(), notAfter=text)
    _, rows = models.evaluators(folder, schema_sha256=SCHEMA_SHA256, features=(), pins=pins)
    assert (rows[1]["state"], rows[1]["reason"]) == ("refused" if code else "ready", code)


def test_a_model_that_calls_its_own_usual_level_unusual_is_refused(folder):  # noqa: F811
    pins = pinned(folder, recent(usual=USUAL, threshold=0.1))
    usable, rows = models.evaluators(folder, schema_sha256=SCHEMA_SHA256, features=(), pins=pins)
    assert [e.kind for e in usable] == ["rule"]
    assert rows[1]["reason"] == "model_selfcheck_failed"


# ---------------------------------------------------------------------------------- faults, budgets
def beside_the_rule(body, before=""):
    """The research rule and a test evaluator in one worker."""
    whole = fake(body, evaluators="[m.SpreadRule(), Fake()]")
    return [*whole[:-1], whole[-1].replace("raise SystemExit", f"{before}\nraise SystemExit")]


@pytest.mark.parametrize(
    ("body", "before", "code"),
    [
        ("raise ValueError('x')", "", "suspended_after_errors"),
        (
            "time.sleep(0.01)\n"
            "return m.opinion('clear', reason='score_under_threshold', score=0.1, threshold=0.5)",
            "w.SLOW_MS = 1.0",
            "suspended_too_slow",
        ),
    ],
)
def test_a_failing_or_slow_model_is_given_up_and_everything_else_goes_on(body, before, code):
    view = run(session(command=beside_the_rule(body, before)), slow_scan(seconds=200))
    assert view["state"] == "finished"
    mine = list(reversed(rows_of(view)))
    assert len(mine) > 8
    assert [r["reason"] == code for r in mine] == [False] * 6 + [True] * (len(mine) - 6)
    assert all(r["score"] is None for r in mine[6:])
    others = rows_of(view, "rule")
    assert len(others) == len(mine)
    assert any(r["state"] == "candidate" for r in others)
    told = ai_shadow.diagnose(view, pinned=True)
    assert (told["stoppedAt"], told["reason"]) == ("score", code)
    assert told["scoreAvailable"] is False


@pytest.mark.parametrize("trouble", ["fails", "slow"])
def test_v1_is_identical_while_a_model_fails_or_is_given_up(trouble, monkeypatch):
    records = material()
    _, before, status = capture_run(records, None, monkeypatch)
    assert any(s["detector"] == "portscan_behavior" for s in before)
    body = "raise ValueError('x')" if trouble == "fails" else (
        "time.sleep(0.02)\nreturn m.opinion('clear', reason='score_under_threshold', score=0.1)"
    )  # fmt: skip
    limit = "" if trouble == "fails" else "w.SLOW_MS = 1.0"
    shadow = Switched(command=beside_the_rule(body, limit))
    _, after, status2 = capture_run(records, shadow, monkeypatch)
    assert after == before
    assert status2 == status
    shadow.current.driver.join(30)
    assert any(r["reason"] in ai_shadow.SUSPENDED for r in rows_of(shadow.status()))
    shadow.close()


def test_the_process_is_bounded_in_memory_and_processor_and_yields_to_the_capture():
    tap = session()
    tap.start()
    until = time.monotonic() + 15
    while tap.state == "starting" and time.monotonic() < until:
        time.sleep(0.02)
    assert tap.state == "running"
    told = windows_job._CpuRate()
    query = windows_job.API.QueryInformationJobObject
    assert query(tap.job, 15, windows_job.c.byref(told), windows_job.c.sizeof(told), None)
    cores = windows_job.os.cpu_count()
    assert told.flags == 0x5
    assert told.rate == min(10_000, round(10_000 * ai_shadow.CPU_CORES / cores))
    kernel = windows_job.c.WinDLL("kernel32")
    kernel.GetPriorityClass.argtypes = [windows_job.w.HANDLE]
    assert kernel.GetPriorityClass(int(tap.process._handle)) in (ai_shadow.BELOW_NORMAL, 0x40)
    offer(tap, slow_scan(seconds=60))
    tap.finish()
    tap.join(20)
    used = tap.view()["resources"]
    assert 0 < used["cpuSeconds"] < 30
    assert 5 < used["peakMemoryMiB"] < used["memoryLimitMiB"] == ai_shadow.MEMORY_MIB
    assert used["priority"] == "below_normal"


def test_a_limit_that_windows_refuses_starts_nothing(monkeypatch):
    def refuse(job, cores):
        raise OSError

    monkeypatch.setattr(ai_shadow, "limit_cpu", refuse)
    tap = session()
    tap.start()
    tap.join(10)
    assert (tap.state, tap.reason, tap.process) == ("failed", "worker_start_failed", None)


# ------------------------------------------------------------------------------------ whose results
def test_a_new_session_starts_with_an_empty_line(monkeypatch):
    say = "return m.opinion('clear', reason='score_under_threshold', score=0.1, threshold=0.5)"
    shadow = ai_shadow.ShadowAnalysis(lambda memory: None, command=fake(say))
    shadow.owner = "token"
    try:
        first = shadow.begin("first", "live", LOCAL)
        offer(first, slow_scan(seconds=60))
        first.finish()
        first.driver.join(20)
        assert shadow.status()["series"][0]["scored"] > 0
        second = shadow.begin("second", "live", LOCAL)
        view = shadow.status()
        assert (view["session"]["id"], view["series"], view["latest"]) == ("second", [], [])
        second.cancel()
        second.join(10)
        assert second.series == {}
    finally:
        shadow.close()


def test_only_alerts_of_the_same_session_stand_beside_the_line(server):  # noqa: F811
    srv, req, login, *_ = server
    cookie, _ = login("analyst")
    srv.shadow.owner = "token"
    tap = srv.shadow.begin("abc", "live", LOCAL)
    offer(tap, slow_scan(seconds=60))
    tap.finish()
    tap.driver.join(20)
    at = datetime.fromtimestamp(1_800_000_000, UTC).isoformat()

    def alert(name, of):
        return {"detector": name, "createdAt": at, "lastSeen": at, "status": "new",
                "evidence": {"captureSession": of}}  # fmt: skip

    kept = list(srv.ids.alerts)
    srv.ids.alerts[:] = [alert("dns_anomaly", "abc"), alert("portscan_behavior", "other")]
    try:
        view = srv.shadow_status()
        assert view["rulePeriods"] == [{"detector": "dns_anomaly", "from": at, "to": at}]
        assert len(srv.ids.alerts) == 2
    finally:
        srv.ids.alerts[:] = kept
    view = req("GET", "/api/v1/ml/shadow", cookie=cookie)[1]
    assert view["rulePeriods"] == []
    assert view["series"] == []  # no approved model, so there is no line and none is invented
    assert not math.isnan(view["resources"]["cpuSeconds"])
