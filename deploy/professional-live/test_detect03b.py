"""DETECT-03B: the reply observation says what was seen and changes no decision. Packets exist in
memory only."""

import json
import subprocess
from pathlib import Path
from types import ModuleType

import ids_testkit as kit
import live_alerts
import live_ids
import pytest
import reply_observation as ro
from test_detect03a_reproduction import T0, push

ROOT = Path(__file__).resolve().parents[2]
BASE = "5f379a5"
SYN, SYNACK, ACK, RST = 0x02, 0x12, 0x10, 0x14
OWN, PEER = "10.9.0.20", "10.9.0.53"


def attempts(
    count,
    *,
    answer="data",
    port=443,
    start=T0,
    spacing=0.012,
    sport=20000,
    repeats=0,
    src=OWN,
    dst=PEER,
):
    """`count` connection starts and what comes back: none, syn, refuse, ack (handshake) or data."""
    rows = []
    for i in range(count):
        t, sp = start + i * spacing, sport + i
        rows += [
            (t + r / 10_000, kit.frame(src, dst, sp, port, flags=SYN)) for r in range(repeats + 1)
        ]
        if answer == "refuse":
            rows.append((t + 0.002, kit.frame(dst, src, port, sp, flags=RST)))
        elif answer != "none":
            rows.append((t + 0.002, kit.frame(dst, src, port, sp, flags=SYNACK)))
        if answer in ("ack", "data"):
            rows.append((t + 0.003, kit.frame(src, dst, sp, port, flags=ACK)))
        if answer == "data":
            rows.append((t + 0.004, kit.frame(dst, src, port, sp, flags=ACK, payload=b"x" * 20)))
    return rows


def filler(count=2000, *, src=OWN, dst=PEER, start=T0):
    """Packets that lift the pair over the unchanged packet condition without being attempts."""
    return [(start + i * 0.0045, kit.frame(src, dst, 5000, 6000, proto=17)) for i in range(count)]


def run(rows, module=live_ids, **kw):
    p = module.LiveIdsPipeline(
        source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64}, **kw
    )
    push(p, sorted(rows, key=lambda r: r[0]))
    p.finish()
    return p


def seen(rows, **kw):
    signals = [
        s
        for s in run(rows, **kw).signals
        if s["detector"] == "single_source_flood" and s["sourceEndpoint"] == OWN
    ]
    assert len(signals) == 1
    return signals[0]["replyObservation"]


@pytest.mark.parametrize("port", [53, 443, 8443])
def test_answered_attempts_are_counted_and_the_port_plays_no_part(port):
    v = seen(attempts(700, port=port) + filler())
    # 700 attempts over 8.4 s; the window ends 1 s of reply time after 9.0 s, so all are evaluable.
    assert (
        v["attempts"],
        v["evaluable"],
        v["replied"],
        v["accepted"],
        v["completed"],
        v["peerData"],
    ) == (700,) * 6
    assert v["refused"] == 0
    assert v["replyShare"] == 1.0
    assert v["unavailable"] is None
    assert v["usedInDecision"] is False


@pytest.mark.parametrize(
    ("answer", "accepted", "refused", "completed", "data"),
    [
        ("syn", 200, 0, 0, 0),
        ("refuse", 0, 200, 0, 0),
        ("ack", 200, 0, 200, 0),
        ("data", 200, 0, 200, 200),
    ],
)
def test_network_reply_handshake_and_returned_bytes_are_kept_apart(
    answer, accepted, refused, completed, data
):
    v = seen(attempts(200, answer=answer) + filler())
    assert (v["replied"], v["accepted"], v["refused"], v["completed"], v["peerData"]) == (
        200,
        accepted,
        refused,
        completed,
        data,
    )


def test_partly_answered_attempts_give_a_share_of_the_evaluable_ones():
    v = seen(attempts(300, answer="none") + attempts(100, answer="syn", sport=40000) + filler())
    assert (v["evaluable"], v["replied"], v["replyShare"]) == (400, 100, 0.25)


def test_repeated_packets_of_one_attempt_are_not_new_attempts():
    v = seen(attempts(150, answer="syn", repeats=4) + filler())
    assert (v["synPackets"], v["attempts"], v["repeatedSyn"], v["replied"]) == (750, 150, 600, 150)


def test_silence_without_any_reverse_packet_is_unknown_not_zero():
    v = seen(attempts(700, answer="none", repeats=3))
    assert v["unavailable"] == "reverse_direction_not_seen"
    assert v["replyShare"] is None
    assert v["replied"] is None
    assert v["attempts"] == 700
    assert v["evaluable"] == 700


def test_silence_beside_visible_reverse_traffic_is_a_measured_zero():
    v = seen(
        [*attempts(700, answer="none", repeats=3), (T0 + 1, kit.frame(PEER, OWN, 9, 9, proto=17))]
    )
    assert v["unavailable"] is None
    assert v["replied"] == 0
    assert v["replyShare"] == 0.0


def test_attempts_near_the_window_end_are_left_out_whether_answered_or_not():
    late = attempts(200, answer="syn", start=T0 + 9.2, spacing=0.003)
    v = seen(late + filler())
    assert v["attempts"] == 200
    assert v["evaluable"] == 0
    assert v["unavailable"] == "no_evaluable_attempt"
    assert v["replyShare"] is None
    v = seen(late + attempts(100, answer="none", sport=50000) + filler())
    assert (v["evaluable"], v["replied"]) == (100, 0)


def test_a_reply_after_the_window_closed_is_unseen_there_and_not_moved_to_the_next_window():
    early = attempts(200, answer="none", start=T0 + 7, spacing=0.005)
    answers = [
        (T0 + 10.5 + i / 1000, kit.frame(PEER, OWN, 443, 20000 + i, flags=SYNACK))
        for i in range(200)
    ]
    second = attempts(200, answer="none", start=T0 + 12, sport=40000)
    rows = [*early, *answers, *second, *filler(), *filler(start=T0 + 10)]
    rows.append((T0 + 1, kit.frame(PEER, OWN, 9, 9, proto=17)))  # the reverse direction is visible
    signals = [s for s in run(rows).signals if s["detector"] == "single_source_flood"]
    first, then = (s["replyObservation"] for s in signals if s["sourceEndpoint"] == OWN)
    assert (first["evaluable"], first["replied"]) == (200, 0)
    # A late reply belongs to no attempt of the later window: its share is not lifted by it.
    assert (then["attempts"], then["evaluable"], then["replied"]) == (200, 200, 0)


def test_an_attempt_exactly_one_second_before_the_end_is_the_last_one_counted():
    edge = attempts(1, answer="syn", start=T0 + 10 - ro.REPLY_WAIT)
    after = attempts(1, answer="syn", start=T0 + 10 - ro.REPLY_WAIT + 0.001, sport=30000)
    v = seen(
        edge
        + after
        + attempts(120, answer="none", start=T0 + 9.5, spacing=0.001, sport=40000)
        + filler()
    )
    assert (v["attempts"], v["evaluable"], v["replied"]) == (122, 1, 1)


def test_a_reply_without_an_attempt_and_a_reply_from_another_host_are_not_counted():
    rows = (
        attempts(150, answer="none")
        + filler()
        + [(T0 + 5, kit.frame(PEER, OWN, 443, 60000, flags=SYNACK))]
    )
    rows += [
        (T0 + 5, kit.frame("10.9.0.54", OWN, 443, 20000 + i, flags=SYNACK)) for i in range(150)
    ]
    assert seen(rows)["replied"] == 0


def test_a_full_table_gives_no_numbers_and_leaves_the_engine_budget_alone(monkeypatch):
    rows = attempts(700) + filler()
    plain = run(rows)
    monkeypatch.setattr(ro, "MAX_ATTEMPTS", 300)
    p = run(rows)
    v = next(s for s in p.signals if s["detector"] == "single_source_flood")["replyObservation"]
    assert v["unavailable"] == "capacity"
    assert v["synPackets"] == 700
    assert v["attempts"] is v["evaluable"] is v["replied"] is v["replyShare"] is None
    assert p.capacity_events == plain.capacity_events == 0
    assert p.lost == plain.lost
    assert [strip(s) for s in p.signals] == [strip(s) for s in plain.signals]


def test_the_table_is_bounded_and_goes_with_its_window():
    state = ro.ReplyObservation()
    row = type(
        "Row",
        (),
        {"src": 1, "dst": 2, "sport": 0, "dport": 0, "tcp_flags": SYN, "tcp_payload": False},
    )
    for i in range(ro.MAX_ATTEMPTS + 500):
        row.sport, row.dport, row.dst = i % 60_000, i // 60_000, 2 + i % 7
        state.packet(0.0, row)
    assert state.kept == ro.MAX_ATTEMPTS == sum(map(len, state.pairs.values()))
    p = run(attempts(700) + filler())
    assert next(d for d in p.detectors if d.name == "single_source_flood").windows == {}


def test_a_degraded_window_gives_no_share():
    rows = attempts(700) + filler()
    p = live_ids.LiveIdsPipeline(
        source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64}
    )
    push(p, sorted(rows, key=lambda r: r[0]))
    push(p, [(T0 + 3, kit.frame(OWN, PEER, 1, 2))])  # more than a second back in time
    p.finish()
    s = next(s for s in p.signals if s["detector"] == "single_source_flood")
    assert s["dataQuality"]["flags"] == ["timestamp_regression"]
    assert s["replyObservation"]["unavailable"] == "window_incomplete"
    assert s["replyObservation"]["replyShare"] is None


def test_direction_is_seen_from_this_computer():
    rows = attempts(200) + filler()
    assert seen(rows)["direction"] == "unknown"
    assert seen(rows, local=[OWN])["direction"] == "outbound"
    assert seen(rows, local=[PEER])["direction"] == "inbound"
    assert seen(rows, local=[OWN, PEER])["direction"] == "internal"


def test_the_field_holds_no_address_and_no_port():
    v = seen(attempts(200, port=54321) + filler())
    text = json.dumps(v)
    assert OWN not in text
    assert PEER not in text
    assert "54321" not in text
    assert "20000" not in text


# ------------------------------------------------------------------ parity
def strip(signal):
    return {k: v for k, v in signal.items() if k != "replyObservation"}


def before(name):
    source = subprocess.run(  # noqa: S603 - fixed arguments, this repository only
        ["git", "show", f"{BASE}:deploy/professional-live/{name}.py"],  # noqa: S607 - the developer's own git
        cwd=ROOT,
        capture_output=True,
    )
    if source.returncode:
        pytest.skip("the commit before DETECT-03B is not in this checkout")
    module = ModuleType(f"{name}_before")
    exec(compile(source.stdout, f"{name}_before.py", "exec"), module.__dict__)  # noqa: S102 - our own old source
    return module


def book(module, signals):
    """Decisions and stored alerts. Record ids and storage times differ between any two runs."""
    clock = [0.0]
    engine = module.AlertEngine(None, clock=lambda: clock[0])
    decisions = []
    for s in signals:
        clock[0] += 1
        out = engine.ingest(s)
        decisions.append(out["decision"])
    drop = {"id", "createdAt", "updatedAt", "history", "replyObservation"}
    rows = [{k: v for k, v in a.items() if k not in drop} for a in engine.list()["items"]]
    shadow = [{k: v for k, v in a.items() if k not in drop} for a in engine.shadow]
    return decisions, rows, shadow


def mixed():
    rows = []
    for w, answer in enumerate(("data", "none", "syn", "refuse", "data")):
        rows += attempts(700, answer=answer, start=T0 + w * 10, repeats=w % 3) + filler(
            start=T0 + w * 10
        )
    rows += kit.vertical_scan(start=T0 + 60) + kit.web_sessions(start=T0 + 70)
    rows += filler(src="10.9.0.99", start=T0 + 80) + attempts(120, src="10.9.0.99", start=T0 + 80)
    return rows


def test_signals_decisions_and_merges_equal_the_engine_before_it():
    now, old = run(mixed()), run(mixed(), before("live_ids"))
    assert len(now.signals) > 6
    assert [strip(s) for s in now.signals] == old.signals
    assert now.status() == old.status()
    assert book(live_alerts, now.signals) == book(before("live_alerts"), old.signals)


def test_the_result_is_the_same_when_the_observation_does_nothing(monkeypatch):
    now = run(mixed())
    monkeypatch.setattr(ro.ReplyObservation, "packet", lambda *_: None)
    monkeypatch.setattr(ro.ReplyObservation, "view", lambda *_, **__: None)
    off = run(mixed())
    assert [strip(s) for s in now.signals] == off.signals
    assert not any("replyObservation" in s for s in off.signals)
    assert book(live_alerts, now.signals) == book(live_alerts, off.signals)


# ------------------------------------------------------------------ records
def flood(start, answer):
    return next(
        s
        for s in run(attempts(700, answer=answer, start=start) + filler(start=start)).signals
        if s["detector"] == "single_source_flood" and s["sourceEndpoint"] == OWN
    )


def test_an_alert_shows_the_replies_of_the_window_it_shows():
    engine = live_alerts.AlertEngine(None)
    engine.ingest(flood(T0, "data"))
    engine.ingest(flood(T0 + 20, "refuse"))
    (a,) = engine.list()["items"]
    assert a["occurrences"] == 2
    assert a["replyObservation"]["refused"] == 700
    assert a["window"]["start"] == flood(T0 + 20, "refuse")["window"]["start"]


def test_stored_records_without_the_field_still_load_and_gain_it_only_from_a_newer_window(tmp_path):
    path = tmp_path / "alerts.json"
    old = strip(flood(T0, "data"))
    live_alerts.AlertEngine(path).ingest(old)
    engine = live_alerts.AlertEngine(path)
    (a,) = engine.list()["items"]
    assert "replyObservation" not in a
    engine.ingest(flood(T0 + 20, "data"))
    assert live_alerts.AlertEngine(path).list()["items"][0]["replyObservation"]["replied"] == 700
    engine.ingest(strip(flood(T0 + 40, "data")))  # an older engine's window replaces it as a whole
    assert "replyObservation" not in engine.list()["items"][0]
