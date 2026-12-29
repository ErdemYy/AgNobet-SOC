"""AI-02A: the fast extractor equals the frozen reference; v2 features; no look-ahead."""

import random
import struct
import sys
from ipaddress import ip_address
from typing import Any

import pytest

from research.ai import features as v1
from research.ai import features2 as v2
from research.ai import models, sensor
from research.ai.fast import FastWindows
from research.ai.leakage import schema_problems

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")
HOST, SECOND = "192.168.50.2", "192.168.50.3"
PEERS = [f"93.184.216.{i}" for i in range(1, 9)]
SYN, SYNACK, ACK, RST, FIN = 2, 18, 16, 4, 17


def ip4(text: str) -> bytes:
    return ip_address(text).packed


def frame(
    src: str, dst: str, sport: int = 1, dport: int = 2, *, proto: int = 6, flags: int = ACK,
    body: int = 0, odd: str = "",
) -> bytes:  # fmt: skip
    if proto == 6:
        l4 = struct.pack("!HHIIBBHHH", sport, dport, 1, 0, 0x50, flags, 9, 0, 0) + bytes(body)
    elif proto == 17:
        l4 = struct.pack("!HHHH", sport, dport, 8 + body, 0) + bytes(body)
    else:
        l4 = bytes(8 + body)
    fragment = {"fragment": 0x2000, "later": 0x0005}.get(odd, 0)
    options = bytes(4) if odd == "options" else b""
    head = struct.pack("!BBHHHBBH", 0x46 if options else 0x45, 0, 20 + len(options) + len(l4), 0,
                       fragment, 64, proto, 0) + ip4(src) + ip4(dst) + options  # fmt: skip
    kind = b"\x81\x00\x00\x05\x08\x00" if odd == "vlan" else b"\x08\x00"
    out = bytes(12) + kind + head + l4
    if odd == "ipv6":
        a, b = (ip_address("fd00::" + x.rsplit(".", 1)[1]).packed for x in (src, dst))
        out = (
            bytes(12) + b"\x86\xdd" + struct.pack("!IHBB", 6 << 28, len(l4), proto, 9) + a + b + l4
        )
    if odd == "short":
        return out[:44]
    return b"\0" * 12 + b"\x08\x06" + bytes(28) if odd == "arp" else out


def random_records(seed: int, count: int, *, ports: int = 6) -> list[v1.Record]:
    rng, now, out = random.Random(seed), 1000.0, []  # noqa: S311
    hosts = [HOST, SECOND]
    for _ in range(count):
        now += rng.choice((0, 0.001, 0.05, 0.4, 2.5)) if rng.random() < 0.995 else 45
        stamp = now - (1.7 if rng.random() < 0.004 else 0)
        a, b = rng.choice(hosts), rng.choice([*PEERS, *PEERS, *hosts])
        if rng.random() < 0.5:
            a, b = b, a
        if rng.random() < 0.02:
            a, b = PEERS[0], PEERS[1]  # not ours
        odd = rng.choice(("fragment", "later", "options", "vlan", "ipv6", "short", "arp"))
        data = frame(
            a, b, rng.randrange(1, ports), rng.randrange(1, ports), proto=rng.choice((6, 6, 17, 1)),
            flags=rng.choice((SYN, SYN, SYNACK, ACK, ACK, RST, FIN, RST | ACK)),
            body=rng.choice((0, 5, 200)), odd=odd if rng.random() < 0.15 else "",
        )  # fmt: skip
        out.append((stamp, len(data), data))
    return out


def reference(records: list[v1.Record], scope: list[str]) -> list[v1.WindowVector]:
    windows = sensor.extractor(scope)
    out = [v for r in records for v in windows.feed(r)]
    return out + windows.finish()


def fast(records: list[v1.Record], scope: list[str]) -> list[Any]:
    windows = FastWindows([ip_address(a) for a in scope], sensor.capture_module().endpoints)
    return list(windows.run(records)) + windows.finish_pairs()


@pytest.mark.parametrize("seed", range(12))
@pytest.mark.parametrize("scope", [[HOST], [HOST, SECOND], [HOST, SECOND, "fd00::2"]])
def test_every_v1_vector_equals_the_reference(seed: int, scope: list[str]) -> None:
    records = random_records(seed, 2500)
    old, new = reference(records, scope), fast(records, scope)
    assert len(old) > 40
    assert [a for a, _ in new] == old
    assert [b.start for _, b in new] == [v.start for v in old]


@pytest.mark.parametrize("seed", range(8))
def test_equal_when_the_tables_are_full(seed: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(v1, "MAX_FLOWS", 12)
    monkeypatch.setattr(v1, "MAX_STATE", 60)
    records = random_records(100 + seed, 2500, ports=12)
    old = reference(records, [HOST, SECOND])
    assert any("state_capacity" in v.quality["flags"] for v in old)
    assert [a for a, _ in fast(records, [HOST, SECOND])] == old


def test_the_first_answer_marks_the_other_direction_as_seen() -> None:
    records = [(1000 + i / 10, 60, frame(*ends, 123, 123, proto=17))
               for i, ends in enumerate([(HOST, PEERS[0]), (PEERS[0], HOST)])]  # fmt: skip
    records += [(1020.0 + i, 60, frame(HOST, PEERS[1], 5, 6)) for i in range(3)]
    old = reference(records, [HOST])
    assert old[0].quality["bothDirectionsSeen"] is True
    assert [a for a, _ in fast(records, [HOST])] == old


def test_feeding_one_by_one_gives_the_same_pairs() -> None:
    records = random_records(5, 1500)
    windows = FastWindows([ip_address(HOST)], sensor.capture_module().endpoints)
    out = [p for r in records for p in windows.run((r,))] + windows.finish_pairs()
    assert out == fast(records, [HOST])


def test_no_later_packet_changes_a_closed_window() -> None:
    records = random_records(7, 3000)
    whole = fast(records, [HOST])
    for cut in (700, 1500, 2300):
        end = records[cut][0]
        part = {b.start: (a, b) for a, b in fast(records[:cut], [HOST])}
        done = [(a, b) for a, b in whole if a.start + 10 + v1.GRACE_SECONDS + 2 < end]
        assert len(done) > 10
        assert all(part[a.start] == (a, b) for a, b in done)


def test_addresses_and_clock_do_not_enter_a_v2_vector() -> None:
    a = [(1000 + i * 1.5, 54, frame(HOST, PEERS[i % 5], 1000 + i, 80, flags=SYN))
         for i in range(400)]  # fmt: skip
    b = [(t + 86_400 * 40, w, frame("10.9.8.7", f"198.51.100.{i % 5 + 1}", 1000 + i, 80, flags=SYN))
         for i, (t, w, _) in enumerate(a)]  # fmt: skip
    one, two = fast(a, [HOST]), fast(b, ["10.9.8.7"])
    assert [p[1].values for p in one] == [p[1].values for p in two]
    assert not schema_problems(v2.FEATURES)


def test_schema_v2_is_separate_and_v1_is_untouched() -> None:
    assert v1.SCHEMA_SHA256.startswith("656146b9")
    assert v2.SCHEMA_SHA256 != v1.SCHEMA_SHA256
    assert len(v2.FEATURES) == 34 + 9
    assert len(v2.SELECTED) == 42
    pair = fast(random_records(1, 1500), [HOST])[20]
    assert len(pair[1].row()) == len(v2.FEATURES)
    for name, value in pair[1].named().items():
        assert (value is None) == (name in pair[1].missing)
    # An AI-01A model checks the v1 digest of the whole approval and artefact; v2 has another.
    assert models.TrainingApproval(True, "x").schema_sha256 != pair[1].schema_sha256


def named(records: list[v1.Record]) -> list[dict[str, float | None]]:
    return [b.named() for _, b in fast(records, [HOST])]


def test_a_regular_contact_is_seen_and_an_irregular_one_is_not_called_regular() -> None:
    rng = random.Random(3)  # noqa: S311
    steady = [(1000 + 30.0 * i, 54, frame(HOST, PEERS[0], 2000 + i, 443, flags=SYN))
              for i in range(40)]  # fmt: skip
    loose, now = [], 1000.0
    for i in range(60):
        now += rng.expovariate(1 / 20) + 3
        loose.append((now, 54, frame(HOST, PEERS[0], 2000 + i, 443, flags=SYN)))
    assert named(steady)[-1]["contact_interval_cv_min"] == pytest.approx(0, abs=1e-6)
    value = named(loose)[-1]["contact_interval_cv_min"]
    assert value is not None
    assert value > 0.3
    assert named(steady)[2]["contact_interval_cv_min"] is None  # too few contacts, not zero


def sweep(count: int, step: float) -> list[v1.Record]:
    return [
        (1000 + step * i, 54, frame(HOST, f"93.184.{i // 250}.{i % 250 + 1}", 3000, 23, flags=SYN))
        for i in range(count)
    ]


def test_a_slow_sweep_is_visible_over_ten_minutes_only() -> None:
    last = named(sweep(300, 4.0))[-2]
    assert last["targets_per_port_max"] in (2.0, 3.0)
    assert last["attempt_targets_10m"] == pytest.approx(150, abs=3)
    assert last["new_target_share"] == 1.0
    assert last["attempts_answered_share_1m"] is None  # nothing ever came back: not observable


def test_flow_age_no_longer_grows_with_the_recording() -> None:
    long = [(1000.0 + i, 54, frame(HOST, PEERS[0], 1, 2, flags=SYN if i == 0 else ACK))
            for i in range(2000)]  # fmt: skip
    rows = named(long)
    assert rows[30]["long_flow_share"] == rows[-1]["long_flow_share"] == 1.0


def test_a_full_peer_memory_is_missing_not_small(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(v2, "MAX_TARGETS", 20)
    pair = fast(sweep(300, 1.0), [HOST])[-2][1]
    assert pair.missing["attempt_targets_10m"] == "peer_memory_capacity"
