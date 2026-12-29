"""AI-03: the shadow path beside V1. Synthetic packets only; nothing is captured or sent.

Test models are handed in through constructor arguments. The last tests show that the product has no
such way in."""

import ast
import ipaddress
import json
import random
import struct
import sys
import threading
import time
from io import BytesIO
from pathlib import Path

import ids_testkit as kit
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

import ai_shadow  # noqa: E402
import ai_shadow_models as models  # noqa: E402
import ai_shadow_worker as wire  # noqa: E402
from capture import Capture, endpoints  # noqa: E402
from test_live_network import server  # noqa: E402, F401 - fixture

from research.ai.fast import FastWindows  # noqa: E402
from research.ai.features2 import FEATURES, SCHEMA_SHA256  # noqa: E402

T0 = 1_800_000_000.0
HOST, SECOND = "10.9.0.20", "10.9.0.21"
LOCAL = frozenset(ipaddress.ip_address(a) for a in (HOST, SECOND, "fd00::20"))
SYN, SYNACK, ACK, RST = 2, 18, 16, 4


# ------------------------------------------------------------------ material
def ipv6(src, dst, sport, dport, flags=SYN):
    l4 = struct.pack("!HHIIBBHHH", sport, dport, 1, 0, 0x50, flags, 9, 0, 0)
    a, b = (ipaddress.ip_address(x).packed for x in (src, dst))
    return bytes(12) + b"\x86\xdd" + struct.pack("!IHBB", 6 << 28, len(l4), 6, 9) + a + b + l4


def odd(base, kind):
    if kind == "vlan":
        return base[:12] + b"\x81\x00\x00\x05" + base[12:]
    if kind == "fragment":
        return base[:20] + b"\x20\x00" + base[22:]
    if kind == "short":
        return base[:44]
    if kind == "unreadable":
        return base[:14] + b"\x41" + base[15:30]
    if kind == "arp":
        return bytes(12) + b"\x08\x06" + bytes(28)
    return base


def mixed(seed, count):
    rng, now, out = random.Random(seed), T0, []  # noqa: S311 - repeatable, not a secret
    for _ in range(count):
        now += rng.choice((0, 0.001, 0.02, 0.3, 1.5)) if rng.random() < 0.997 else 40
        stamp = now - (1.7 if rng.random() < 0.003 else 0)
        a, b = rng.choice((HOST, SECOND)), f"10.9.7.{rng.randrange(1, 40)}"
        if rng.random() < 0.5:
            a, b = b, a
        if rng.random() < 0.05:
            a, b = "10.9.8.1", "10.9.8.2"  # neither end is monitored
        ports = rng.choice((40000, 40001, 40002)), rng.choice((23, 80, 443))
        proto = rng.choice((6, 6, 6, 17, 1))
        f = kit.frame(a, b, *ports, flags=rng.choice((SYN, SYNACK, ACK, RST, 17)), proto=proto)
        if rng.random() < 0.05:
            f = ipv6("fd00::20", f"fd00::{rng.randrange(1, 9)}", *ports, rng.choice((SYN, ACK)))
        out.append(
            (
                stamp,
                len(f),
                odd(f, rng.choice(("",) * 12 + ("vlan", "fragment", "short", "unreadable", "arp"))),
            )
        )
    return out


def slow_scan(start=T0, seconds=150, per_second=2):
    """Unanswered connection attempts to ever new addresses: what the spread rule was made for."""
    rows = []
    for i in range(seconds * per_second):
        dst = f"10.{20 + i // 200}.3.{i % 200 + 1}"
        rows.append((start + i / per_second, kit.frame(HOST, dst, 40000 + i, 23, flags=SYN)))
        rows.append(
            (
                start + i / per_second + 0.1,
                kit.frame("10.9.1.1", HOST, 443, 50000, flags=ACK, payload=b"x"),
            )
        )
    return kit.records(rows)


def session(**over):
    options = {
        "command": [sys.executable, "-B", str(HERE / "ai_shadow_worker.py")],
        "reserve": lambda memory: None,
    }
    return ai_shadow.ShadowSession(
        "s" * 16, "live", sorted(LOCAL, key=lambda a: (a.version, int(a))), **(options | over)
    )


def offer(tap, records, now=None):
    for r in records:
        tap.offer(r[0], r[0] - T0 if now is None else now, r[2][:128], endpoints(r[2][:128], r[1]))


def run(tap, records, timeout=30):
    """Feed at a pace that never fills the queue, then let the session end by itself."""
    tap.start()
    for i, r in enumerate(records):
        offer(tap, (r,))
        while len(tap.queue) > ai_shadow.QUEUE_ITEMS // 2 and tap.state != "failed":
            time.sleep(0.002)
        if i % 2000 == 0 and tap.state == "failed":
            break
    tap.finish()
    tap.driver.join(timeout)
    assert not tap.driver.is_alive()
    return tap.view()


def fake(body, *, evaluators="[Fake()]"):
    """A worker with a test evaluator: possible only because this test chooses the command
    itself."""
    code = f"""
import sys, time, os
sys.path[:0] = [{str(HERE)!r}, {str(HERE.parents[1])!r}]
import ai_shadow_worker as w, ai_shadow_models as m
class Fake:
    id, version, kind, task = "TEST-ONLY", "0", "model", "horizontal_scan"
    score_type = "uncalibrated_probability"
    def evaluate(self, vector):
{chr(10).join("        " + line for line in body.splitlines())}
raise SystemExit(w.serve(sys.stdin.buffer, sys.stdout.buffer, evaluators={evaluators}))
"""
    return [sys.executable, "-B", "-c", code]


# ------------------------------------------------------------------ the same numbers
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_queue_items_give_the_same_windows_as_the_frames(seed):
    records = mixed(seed, 4000)
    direct = FastWindows(LOCAL, endpoints)
    expected = [b for _, b in direct.run([(s, w, f[:128]) for s, w, f in records])] + [
        b for _, b in direct.finish_pairs()
    ]
    names = [ip.packed for ip in sorted(LOCAL, key=lambda a: (a.version, int(a)))]

    tap = session()
    offer(tap, records)
    assert not tap.skipped
    assert not tap.gaps
    masked = FastWindows(
        [ipaddress.ip_address(bytes.fromhex(a)) for a in tap.scope], lambda _, h: h
    )
    got = [b for _, b in masked.run(wire.records(b"".join(tap.queue)))] + [
        b for _, b in masked.finish_pairs()
    ]
    # Only the order of the monitored addresses may differ: masks sort differently.
    order = {n: names.index(p) for p, n in ((unmask(tap, p), n) for p, n in masked.local.items())}
    key = lambda v: (v.start, v.host)  # noqa: E731
    got = sorted(
        ((v.start, order[v.host], v.values, v.missing, v.quality) for v in got), key=lambda r: r[:2]
    )
    assert got == [
        (v.start, v.host, v.values, v.missing, v.quality) for v in sorted(expected, key=key)
    ]
    assert len(got) > 50
    assert masked.stats == direct.stats


def unmask(tap, mask):
    return next(ip.packed for ip in LOCAL if ai_shadow.permute(tap.key, ip.packed) == mask)


def test_masks_are_one_to_one_and_keyed():
    key = b"k" * 32
    seen = {ai_shadow.permute(key, struct.pack("!I", n)) for n in range(70_000)}
    assert len(seen) == 70_000
    assert all(len(m) == 4 for m in seen)
    assert ai_shadow.permute(b"x" * 32, bytes(4)) != ai_shadow.permute(key, bytes(4))
    assert len(ai_shadow.permute(key, bytes(16))) == 16


def test_the_queue_holds_no_address_payload_or_mac():
    secret = b"GET /secret HTTP/1.1"
    f = (
        b"\xaa\xbb\xcc\xdd\xee\x01"
        + b"\xaa\xbb\xcc\xdd\xee\x02"
        + kit.frame(HOST, "10.9.7.7", 40000, 80, payload=secret)[12:]
    )
    tap = session()
    offer(tap, [(T0, len(f), f)])
    item = bytes(tap.queue[0])
    for part in (
        ipaddress.ip_address(HOST).packed,
        ipaddress.ip_address("10.9.7.7").packed,
        secret[:6],
        f[:6],
        f[6:12],
    ):
        assert part not in item
    assert len(item) == wire.ITEM.size


# ------------------------------------------------------------------ the product's own worker
def test_a_slow_scan_becomes_a_shadow_candidate_with_its_reason():
    view = run(session(), slow_scan())
    assert view["state"] == "finished"
    assert view["reason"] is None
    assert view["coverage"]["windows"] == 15
    assert view["coverage"]["candidate"] >= 8
    assert view["coverage"]["abstained"] == 1  # the last window is not complete
    rule, slot = view["evaluators"]
    assert (rule["id"], rule["kind"], rule["scoreType"], rule["state"]) == (
        "spread-rule",
        "rule",
        "none",
        "ready",
    )
    assert (slot["state"], slot["reason"]) == ("no_model", "no_approved_candidate")
    newest, before = view["latest"][:2]
    assert newest["results"][0]["state"] == "abstained"
    assert newest["results"][0]["reason"] == "partial_window"
    result = before["results"][0]
    assert result["state"] == "candidate"
    assert result["score"] is None
    assert (
        result["values"]["attempt_targets_10m"] > result["threshold"]["attempt_targets_10m"] == 86
    )
    assert view["featureSchemaSha256"] == SCHEMA_SHA256
    assert view["featureCount"] == len(FEATURES)
    text = json.dumps(view)
    assert HOST not in text
    assert "10.20." not in text


def test_ordinary_traffic_is_clear_and_nothing_is_called_zero_risk():
    rows = kit.records(
        kit.web_sessions(src=HOST, start=T0) + kit.web_sessions(src=HOST, start=T0 + 30)
    )
    view = run(session(), rows)
    assert view["coverage"]["candidate"] == 0
    assert view["coverage"]["windows"] == 2
    assert all(r["score"] is None for w in view["latest"] for r in w["results"])


# ------------------------------------------------------------------ V1 stays as it is
class Proc:
    def __init__(self, records):
        out = [struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 128, 1)]
        for stamp, wire_length, f in records:
            sec = int(stamp)
            out.append(
                struct.pack("<IIII", sec, round((stamp - sec) * 1e6), len(f[:128]), wire_length)
                + f[:128]
            )
        self.stdout = BytesIO(b"".join(out))

    def poll(self):
        return 0

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


def capture_run(records, shadow, monkeypatch):
    """The capture's own consumer on a prepared stream, with fixed keys so that two runs can be
    compared."""
    cap, signals = Capture(flow_features=False), []
    cap.key, cap.state, cap.started = b"k" * 32, "starting", time.monotonic()
    cap.ids_sink, cap.shadow = signals.append, shadow
    base = time.monotonic()
    stamps = iter([r[0] for r in records])
    real = cap.observe
    # The prepared stream arrives at once; the capture's steady clock follows its packet time, as it
    # does live.
    monkeypatch.setattr(
        cap,
        "observe",
        lambda record, addresses, now, *rest: real(
            record, addresses, base + next(stamps) - T0, *rest
        ),
    )
    cap.consume(Proc(records), LOCAL)
    for s in signals:
        s.pop("timing", None)
    keep = (
        "packets",
        "bytes",
        "protocols",
        "state",
        "reason",
        "pps",
        "liveIds",
        "packetsRecent",
        "flowFeatures",
    )
    status = {k: v for k, v in cap.status().items() if k in keep}
    return cap, signals, status


class Switched(ai_shadow.ShadowAnalysis):
    def __init__(self, on=True, **over):
        super().__init__(lambda memory: None, **over)
        if on:
            assert self.switch({"enabled": True, "acknowledged": True}, "token")[0] == 200


def material():
    rows = [(r[0], r[2]) for r in slow_scan(seconds=130)] + kit.vertical_scan(
        "10.9.0.66", HOST, T0 + 20.0
    )
    return kit.records(sorted(rows, key=lambda r: r[0]))


@pytest.mark.parametrize("trouble", ["none", "crash", "hang", "queue"])
def test_v1_is_identical_with_the_shadow_off_on_and_broken(trouble, monkeypatch):
    records = material()
    _, before, status = capture_run(records, None, monkeypatch)
    assert any(s["detector"] == "portscan_behavior" for s in before)
    over = {
        "none": {},
        "queue": {},
        "crash": {"command": fake("os._exit(3)")},
        "hang": {"command": fake("time.sleep(60)")},
    }[trouble]
    if trouble == "queue":
        monkeypatch.setattr(ai_shadow, "QUEUE_ITEMS", 20)
    if trouble == "hang":
        monkeypatch.setattr(ai_shadow, "DEADLINE", 1.0)
    shadow = Switched(**over)
    _, after, status2 = capture_run(records, shadow, monkeypatch)
    assert after == before
    assert status2 == status
    tap = shadow.current
    tap.driver.join(30)
    view = shadow.status()
    if trouble == "none":
        assert view["state"] == "finished"
        assert view["coverage"]["candidate"] > 0
        assert view["coverage"]["observations"] == view["coverage"]["accepted"] == len(records)
    elif trouble == "queue":
        assert view["coverage"]["skipped"]["queue_full"] > 0
        assert (
            view["coverage"]["observations"]
            == view["coverage"]["accepted"] + view["coverage"]["skipped"]["queue_full"]
        )
    else:
        assert (view["state"], view["reason"]) == (
            "failed",
            "worker_exit" if trouble == "crash" else "worker_timeout",
        )
        assert view["coverage"]["candidate"] == 0
    shadow.close()


def test_a_full_queue_is_counted_marks_a_gap_and_starts_history_again(monkeypatch):
    monkeypatch.setattr(ai_shadow, "QUEUE_ITEMS", 100)
    tap, records = session(), slow_scan(seconds=60)
    offer(tap, records[:120])  # nobody reads yet: 100 fit
    assert tap.skipped["queue_full"] == 20
    assert tap.view()["queue"]["full"]
    tap.start()
    while tap.queue:
        time.sleep(0.01)
    for r in records[120:]:
        offer(tap, (r,))
        while len(tap.queue) > 50:
            time.sleep(0.001)
    tap.finish()
    tap.driver.join(20)
    view = tap.view()
    assert view["coverage"]["gaps"] == {"queue_full": 1}
    assert view["coverage"]["reasons"].get("sensor_loss", 0) >= 1
    assert {w["segment"] for w in view["latest"]} == {0, 1}
    assert not view["queue"]["full"]


def test_a_window_with_too_many_targets_is_given_up_and_the_session_goes_on(monkeypatch):
    """It used to fill the memory of the process, which ended the analysis of the whole session."""
    code = f"""
import sys
sys.path[:0] = [{str(HERE)!r}, {str(HERE.parents[1])!r}]
import ai_shadow_worker as w
w.MAX_OPEN = 1000
raise SystemExit(w.serve(sys.stdin.buffer, sys.stdout.buffer))
"""
    wide = [
        (
            T0 + 60 + i * 9 / 900,
            kit.frame(HOST, f"10.{30 + i // 250}.4.{i % 250 + 1}", 3000, 23, flags=SYN),
        )
        for i in range(900)
    ]
    records = [*slow_scan(seconds=60), *kit.records(wide), *slow_scan(T0 + 120, 150)]
    view = run(session(command=[sys.executable, "-c", code]), records)
    assert view["state"] == "finished"
    assert view["coverage"]["gaps"] == {"window_too_wide": 1}
    assert view["coverage"]["reasons"]["sensor_loss"] >= 1
    assert view["coverage"]["candidate"] > 0
    assert view["latest"][0]["segment"] == 1
    assert view["coverage"]["observations"] == view["coverage"]["accepted"] == len(records)


def test_a_clock_step_starts_history_again_and_the_open_window_is_not_judged():
    records = slow_scan(seconds=60)
    tap = session()
    for r in records[:60]:
        offer(tap, (r,))
    for r in records[60:]:
        tap.offer(r[0] + 900, r[0] - T0, r[2], endpoints(r[2], r[1]))
    tap.start()
    tap.finish()
    tap.driver.join(20)
    view = tap.view()
    assert view["coverage"]["gaps"] == {"time_inconsistent": 1}
    assert view["coverage"]["reasons"]["sensor_loss"] >= 1


# ------------------------------------------------------------------ models
def table(**over):
    data = {
        "schema": models.MODEL_SCHEMA,
        "id": "TEST-ONLY",
        "version": "1",
        "task": "horizontal_scan",
        "featureSchemaSha256": SCHEMA_SHA256,
        "features": ["attempt_targets_10m", "attempts_answered_share_1m"],
        "link": "mean",
        "scoreType": "uncalibrated_probability",
        "float32": False,
        "base": 0.0,
        "threshold": 0.5,
        "trees": [
            {
                "f": [0, -1, 1, -1, -1],
                "t": [50.0, 0, 0.2, 0, 0],
                "l": [1, 0, 3, 0, 0],
                "r": [2, 0, 4, 0, 0],
                "m": [1, 0, 0, 0, 0],
                "v": [0, 0.1, 0, 0.9, 0.3],
            }
        ],
    }
    return data | over


def pinned(tmp_path, data, **pin):
    import hashlib

    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    (tmp_path / "m.json").write_bytes(raw)
    return {
        "m.json": {
            "sha256": hashlib.sha256(raw).hexdigest(),
            "id": "TEST-ONLY",
            "version": "1",
            "task": "horizontal_scan",
            "role": "shadow",
            "approval": "test",
        }
        | pin
    }


def load(tmp_path, pins):
    return models.evaluators(tmp_path, schema_sha256=SCHEMA_SHA256, features=FEATURES, pins=pins)


def test_a_pinned_table_is_read_and_scored(tmp_path):
    usable, rows = load(tmp_path, pinned(tmp_path, table()))
    assert rows[1]["state"] == "ready"
    assert usable[1].score([100.0, 0.1]) == 0.9
    assert usable[1].score([100.0, 0.5]) == 0.3
    assert usable[1].score([float("nan"), 0.1]) == 0.1


BAD_TREE = {
    "f": [0],
    "t": [1.0],
    "l": [0],
    "r": [0],
    "m": [0],
    "v": [0.0],
}  # points at itself: would never end


@pytest.mark.parametrize(
    ("data", "pin", "code"),
    [
        (table(), {"sha256": "0" * 64}, "model_digest_mismatch"),
        (table(), {"role": "operational"}, "model_not_approved_for_shadow"),
        (table(), {"approval": None}, "model_not_approved_for_shadow"),
        (table(), {"version": "2"}, "model_identity_mismatch"),
        (table(featureSchemaSha256="1" * 64), {}, "feature_schema_mismatch"),
        (table(features=["attempt_targets_10m", "label"]), {}, "feature_schema_mismatch"),
        (table(trees=[BAD_TREE]), {}, "model_format_invalid"),
        (table(trees=[]), {}, "model_format_invalid"),
        (table(threshold=float("nan")), {}, "model_format_invalid"),
        (
            b"\x80\x05cos\nsystem\n(S'echo'\ntR.",
            {},
            "model_format_invalid",
        ),  # a pickle is only bad JSON here
        (b"[]", {}, "model_identity_mismatch"),
    ],
)
def test_an_unsuitable_model_is_refused_with_its_real_reason(tmp_path, data, pin, code):
    usable, rows = load(tmp_path, pinned(tmp_path, data, **pin))
    assert [e.id for e in usable] == ["spread-rule"]
    assert (rows[1]["state"], rows[1]["reason"]) == ("refused", code)


def test_a_missing_file_or_a_path_is_refused(tmp_path):
    pins = pinned(tmp_path, table())
    assert load(tmp_path / "none", pins)[1][1]["reason"] == "model_file_missing"
    assert load(tmp_path, {"../m.json": pins["m.json"]})[1][1]["reason"] == "model_name_invalid"


def test_an_injected_test_model_runs_through_the_whole_path_and_missing_features_abstain():
    body = """gap = m.quality_problem(vector)
if gap: return m.opinion("abstained", reason=gap)
x = vector.named()["log_packets_1m_vs_10m"]
if x is None: return m.opinion("abstained", reason=vector.missing["log_packets_1m_vs_10m"])
return m.opinion("candidate", reason="score_over_threshold", score=0.75, threshold=0.5)"""
    view = run(session(command=fake(body)), slow_scan(seconds=200))
    assert [e["id"] for e in view["evaluators"]] == ["TEST-ONLY"]
    assert view["coverage"]["reasons"]["history_too_short"] == 12
    assert view["coverage"]["candidate"] == 7
    assert view["latest"][1]["results"][0]["score"] == 0.75


def test_an_evaluator_that_fails_is_an_error_not_a_clear_window():
    view = run(
        session(command=fake("raise ValueError('C:/Users/somebody/secret')")), slow_scan(seconds=40)
    )
    assert view["state"] == "finished"
    assert view["coverage"]["error"] == view["coverage"]["windows"] == 4
    assert view["coverage"]["reasons"] == {"evaluation_failed": 4}
    assert "somebody" not in json.dumps(view)


# ------------------------------------------------------------------ rights and sessions
def test_off_by_default_and_every_quiet_state_has_a_name():
    shadow = ai_shadow.ShadowAnalysis(lambda memory: None)
    assert shadow.begin("a", "live", LOCAL) is None
    assert shadow.status()["state"] == "off"
    assert shadow.status()["enabled"] is False
    for bad in (
        None,
        {},
        {"enabled": True},
        {"enabled": True, "acknowledged": 1},
        {"enabled": 1},
        {"enabled": False, "x": 1},
        {"enabled": True, "acknowledged": True, "model": "x"},
    ):
        assert shadow.switch(bad, "t")[0] == 422
    assert shadow.switch({"enabled": True, "acknowledged": True}, "t")[1]["enabled"]
    assert shadow.status()["state"] == "waiting"
    assert shadow.begin("a", "lab_live", LOCAL, "lab_measurement") is None
    assert (shadow.status()["state"], shadow.status()["reason"]) == ("excluded", "lab_measurement")


def test_too_little_memory_starts_nothing():
    def reserve(memory):
        raise ValueError("resource_pressure")

    view = run(session(reserve=reserve), slow_scan(seconds=20))
    assert (view["state"], view["reason"]) == ("failed", "resource_pressure")


def test_results_of_an_ended_right_never_appear_in_the_next_session():
    shadow = Switched(command=fake("time.sleep(.3)\nreturn m.opinion('candidate', reason='x')"))
    first = shadow.begin("first", "live", LOCAL)
    offer(first, slow_scan(seconds=100))
    while first.state == "starting":
        time.sleep(0.02)
    second = shadow.begin("second", "lab_live", LOCAL)
    first.driver.join(10)
    first._store(
        {"start": T0, "results": [], "missing": {}, "evaluationMs": 0}
    )  # an answer that comes too late
    assert first.view()["coverage"]["windows"] == len(first.rows)
    assert first.state == "stopped"
    assert not first.queue
    assert not second.rows
    view = shadow.status()
    assert view["session"]["id"] == "second"
    assert view["session"]["origin"] == "lab_live"
    assert view["latest"] == []
    alive = {"token"}
    shadow.signed_out(lambda t: t in alive)
    assert shadow.enabled()
    alive.clear()
    shadow.signed_out(lambda t: t in alive)
    second.driver.join(10)
    assert shadow.status()["state"] == "off"
    assert second.state == "stopped"
    shadow.close()
    assert not [t for t in threading.enumerate() if t.name.startswith("shadow-") and t.is_alive()]


def test_the_comparison_counts_windows_and_leaves_unjudged_ones_out():
    def row(start, state):
        return {"start": start, "results": [{"state": state}]}

    rows = [
        row(0, "candidate"),
        row(10, "candidate"),
        row(20, "clear"),
        row(30, "clear"),
        row(40, "abstained"),
    ]
    assert ai_shadow.compare(rows, {10, 20, 40}) == {
        "detector": "portscan_behavior",
        "judged": 4,
        "both": 1,
        "shadowOnly": 1,
        "v1Only": 1,
        "v1NotJudged": 1,
    }
    assert ai_shadow.compare(rows, None) is None


# ------------------------------------------------------------------ API
def test_api_is_read_only_for_both_roles_and_the_switch_is_an_audited_admin_action(server):  # noqa: F811
    srv, req, login, *_ = server
    path, switch = "/api/v1/ml/shadow", "/api/v1/ml/shadow/switch"
    on = {"enabled": True, "acknowledged": True}
    assert req("GET", path)[0] == 401
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    st, view, _ = req("GET", path, cookie=analyst)
    assert st == 200
    assert view["state"] == "off"
    assert view["default"] == "off"
    assert view["effects"] == "none"
    assert req("POST", switch, on, analyst, analyst_csrf)[0] == 403
    assert req("POST", switch, on, admin)[0] == 403  # CSRF missing
    assert req("POST", switch, on, admin, csrf, origin="https://evil.example")[0] == 403
    assert req("POST", path, on, admin, csrf)[0] not in (200, 204)  # the view takes no writes
    assert req("POST", switch, {"enabled": True}, admin, csrf)[0] == 422
    assert not srv.shadow.enabled()
    assert req("POST", switch, on, admin, csrf)[0] == 200
    assert req("GET", path, cookie=analyst)[1]["state"] == "waiting"
    assert srv.capture.status()["state"] == "idle"  # it starts no capture
    seen = [
        (e["action"], e["outcome"])
        for e in srv.soc.audit_entries
        if e["action"].startswith("ml.shadow")
    ]
    assert ("ml.shadow_enable", "success") in seen
    assert ("ml.shadow_enable", "denied") in seen
    assert req("POST", "/api/v1/auth/logout", None, admin, csrf)[0] == 204
    assert req("GET", path, cookie=analyst)[1]["state"] == "off"  # it ends with the sign-in


def test_a_session_reaches_the_api_and_writes_nothing_to_the_alarm_side(server, monkeypatch):  # noqa: F811
    srv, req, login, *_ = server
    admin, csrf = login("admin")
    req("POST", "/api/v1/ml/shadow/switch", {"enabled": True, "acknowledged": True}, admin, csrf)
    writes = []
    for owner, names in ((srv.ids, ("add", "ingest", "transition")), (srv.soc, ("record_audit",))):
        for name in names:
            if hasattr(owner, name):
                monkeypatch.setattr(owner, name, lambda *a, _n=name, **k: writes.append(_n))
    tap = srv.shadow.begin("abc", "live", LOCAL)
    offer(tap, slow_scan())
    tap.finish()
    tap.driver.join(30)
    view = req("GET", "/api/v1/ml/shadow", cookie=admin)[1]
    assert view["state"] == "finished"
    assert view["coverage"]["candidate"] > 0
    assert writes == []
    assert req("GET", "/api/v1/windows/live-ids/alerts", cookie=admin)[1].get("items", []) == []


# ------------------------------------------------------------------ no hidden way in
def test_the_product_has_no_pinned_model_and_no_way_to_name_one(monkeypatch):
    assert models.PINNED_MODELS == {}
    sources = {
        n: ast.parse((HERE / n).read_text(encoding="utf-8"))
        for n in (
            "ai_shadow.py",
            "ai_shadow_worker.py",
            "ai_shadow_models.py",
            "server.py",
            "capture.py",
        )
    }
    calls = [n for t in sources.values() for n in ast.walk(t) if isinstance(n, ast.Call)]
    made = [
        c
        for c in calls
        if getattr(c.func, "attr", getattr(c.func, "id", "")) in ("ShadowAnalysis", "serve")
    ]
    assert len(made) == 2
    assert all(not c.keywords for c in made)
    for name in ("ai_shadow.py", "ai_shadow_worker.py", "ai_shadow_models.py"):
        text = (HERE / name).read_text(encoding="utf-8")
        assert "getenv" not in text
        assert "pickle" not in text
        assert "argv" not in text
        assert "environ[" not in text
        imported = {
            a.name for n in ast.walk(sources[name]) if isinstance(n, ast.Import) for a in n.names
        } | {n.module for n in ast.walk(sources[name]) if isinstance(n, ast.ImportFrom)}
        assert not imported & {
            "live_alerts",
            "live_ids",
            "soc_api",
            "soc_engine",
            "live_network",
            "socket",
            "urllib",
        }
