"""PAR-009A. Offline evidence, existing alarm decisions and loopback-only V1."""

import hashlib
import http.client
import json
import sys
from datetime import UTC, datetime, timedelta
from importlib import import_module
from io import BytesIO
from types import SimpleNamespace
from typing import Any

import pytest

from research.detection.flood_review import Coverage, UdpReview, review_udp
from research.detection.tests.test_par008 import local as local
from research.detection.tests.test_par008 import win as win

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")
type Rows = list[tuple[float, bytes]]
T0 = 1_700_000_000.0
TARGET = "10.20.0.5"


def audit(win: SimpleNamespace, rows: Rows, coverage: Coverage = "unknown") -> UdpReview:
    return review_udp(
        win.kit.records(rows),
        target=TARGET,
        start=T0,
        seconds=win.ids.DistributedFlood.seconds,
        endpoints=win.cap.endpoints,
        coverage=coverage,
    )


def replay(win: SimpleNamespace, rows: Rows) -> list[dict[str, Any]]:
    raw = win.kit.pcap_bytes(rows)
    pipe = win.ids.run_replay(
        BytesIO(raw),
        mask=str,
        evidence={"inputSha256": hashlib.sha256(raw).hexdigest(), "fixture": "synthetic"},
    )
    return [s for s in pipe.signals if s["detector"].endswith("_flood")]


def download(win: SimpleNamespace, requested: int, port: int = 443) -> Rows:
    """Fixed client/server tuples as in test_distributed_flood's solicited UDP control."""
    rows: Rows = []
    for i in range(32):
        peer = f"198.51.0.{i + 1}"
        if i < requested:
            rows.append((T0 - 1, win.kit.frame(TARGET, peer, 5000 + i, port, proto=17)))
        data = win.kit.frame(peer, TARGET, 443, 5000 + i, proto=17, payload=b"D" * 40)
        rows.extend((T0 + j * 0.07 + i * 1e-4, data) for j in range(100))
    return sorted(rows, key=lambda r: r[0])


def test_requested_udp_high_volume_negative(win: SimpleNamespace) -> None:
    rows = download(win, 32)
    assert not replay(win, rows)
    assert audit(win, rows, "both_directions") == UdpReview(
        3200, 3200, 0, "prior_reverse_observed", "prior_contact"
    )
    # Seeing some packets each way cannot attest to sensor coverage.
    for unknown in ("unknown", "incomplete"):
        assert audit(win, rows, unknown).disposition == "abstain"
    # Same inbound bytes, with only the earlier reverse direction removed.
    (candidate,) = replay(win, rows[32:])
    assert candidate["metrics"]["udpPackets"] == 3200
    assert audit(win, rows[32:], "incomplete").disposition == "abstain"


def test_healthy_sensor_cannot_supply_missing_direction(win: SimpleNamespace) -> None:
    quality = win.quality
    now = datetime.fromtimestamp(T0, UTC)
    # Synthetic fully instrumented provider. Real driver counters remain unavailable.
    samples = iter(
        quality.Sample("fixture", stamp, dict.fromkeys(quality.COUNTERS, 0), stamp, 1.0)
        for stamp in (now, now + timedelta(seconds=1))
    )
    monitor = quality.QualityMonitor(lambda: next(samples), stale_seconds=5)
    monitor.poll()
    assert monitor.poll()["health"] == "healthy"
    assert audit(win, download(win, 0)).disposition == "abstain"


def test_bad_review_inputs_fail_closed(win: SimpleNamespace) -> None:
    with pytest.raises(ValueError, match="invalid packet time"):
        audit(win, [(float("nan"), b"")])
    with pytest.raises(ValueError, match="invalid window"):
        review_udp([], target=TARGET, start=T0, seconds=0, endpoints=win.cap.endpoints)
    invalid: Any = "healthy"  # Sensor health supplied as a direction declaration.
    with pytest.raises(ValueError, match="unknown coverage"):
        audit(win, [], coverage=invalid)


def test_missing_all_requests_preserves_v1_and_compares_abstention(win: SimpleNamespace) -> None:
    inbound = sorted(import_module("test_distributed_flood").flood(32, 100), key=lambda r: r[0])
    (signal,) = replay(win, inbound)
    assert signal["detector"] == "distributed_flood"
    assert signal["dataQuality"]["status"] == "ok"
    assert signal["evidence"]["windowSha256"] == (
        "86a9ee77fbab4c344d7ec3d54e87c95178326966cfd54620747b3e900fa4cc5f"
    )
    assert signal["dedupKey"] == "1a5d719ba5eef3a4885656f3"
    assert "UDP istekleri" in signal["reason"]["tr"]
    assert "Missing UDP requests" in signal["reason"]["en"]
    assert audit(win, inbound) == UdpReview(3200, 0, 0, "one_way_observed", "abstain")
    assert audit(win, inbound, "both_directions").disposition == "abstain"
    # Independent engines so that dedup never masks the quality decision.
    before = win.engine.AlertEngine(None)
    assert before.ingest(signal)["decision"] == "alerted"
    simulated = signal | {"dataQuality": {"status": "degraded", "flags": ["udp_direction_unknown"]}}
    after = win.engine.AlertEngine(None)
    assert after.ingest(simulated)["decision"] == "abstained"
    assert not after.alerts
    assert signal["dataQuality"]["status"] == "ok"
    assert signal["source"] == "offline_replay"


def test_partial_direction_is_per_peer(win: SimpleNamespace) -> None:
    rows = download(win, 1)
    (signal,) = replay(win, rows)
    assert signal["metrics"]["visibleSources"] == 31
    assert signal["metrics"]["udpPackets"] == 3100
    assert signal["dataQuality"]["status"] == "ok"
    assert audit(win, rows, "incomplete") == UdpReview(3200, 100, 0, "partial_reverse", "abstain")


def test_unrelated_reverse_ports_mask_a_candidate_in_v1(win: SimpleNamespace) -> None:
    rows = download(win, 32, port=444)
    assert not replay(win, rows)
    assert audit(win, rows, "both_directions") == UdpReview(
        3200, 0, 0, "unmatched_reverse", "abstain"
    )


def test_late_request_cannot_relabel_earlier_traffic(win: SimpleNamespace) -> None:
    rows = download(win, 0)
    requests = download(win, 32)[:32]
    late = [(T0 + 8, frame) for _, frame in requests]
    assert audit(win, rows + late, "both_directions").evidence == "unmatched_reverse"
    assert audit(win, rows + requests).evidence == "ambiguous_order"
    beyond = [(T0 + 10, frame) for _, frame in requests]
    assert audit(win, rows + beyond).evidence == "one_way_observed"
    assert audit(win, requests).evidence == "no_inbound"


def test_incomplete_headers_below_global_cutoff(win: SimpleNamespace) -> None:
    rows = download(win, 0)
    stamp, frame = rows[0]
    rows[0] = (stamp, frame[:36])
    (signal,) = replay(win, rows)
    assert signal["dataQuality"]["status"] == "ok"
    assert audit(win, rows, "both_directions") == UdpReview(
        3199, 0, 1, "incomplete_headers", "abstain"
    )


def test_udp_rate_warmup_does_not_prove_direction(win: SimpleNamespace) -> None:
    kit = import_module("test_threat_detection_phase5b")
    rows = sorted(kit.history() + kit.udp_flood(), key=lambda r: r[0])
    signals, _ = kit.run(rows)
    (signal,) = signals
    assert signal["rule"] == "unanswered_udp_rate"
    assert "Missing requests" in signal["reason"]["en"]
    assert "Eksik istekler" in signal["reason"]["tr"]
    review = review_udp(
        win.kit.records(rows),
        target=kit.TARGET,
        start=kit.FLOOD_AT,
        seconds=win.ids.UdpIcmpFlood.seconds,
        endpoints=win.cap.endpoints,
    )
    assert review.inbound == kit.N
    assert review.disposition == "abstain"


def test_repeat_syn_is_one_tuple_not_confirmed_connections(win: SimpleNamespace) -> None:
    kit = import_module("test_distributed_flood")
    distinct = kit.flood(1, 2000, proto=6)
    repeated = [(T0 + i / 1000, distinct[0][1]) for i in range(2000)]
    (signal,) = replay(win, repeated)
    assert signal["evidence"]["windowSha256"] == (
        "7f9074bde294ff8c81b6fc99f0c11b8ed584c59267041d333223338a7b97967e"
    )
    assert signal["dedupKey"] == "4336c3b243982d8e54a21188"
    assert signal["detector"] == "single_source_flood"
    assert "Repeats count" in signal["reason"]["en"]
    assert "Tekrarlar" in signal["reason"]["tr"]
    assert "yeni TCP" not in signal["reason"]["tr"]
    (other,) = replay(win, distinct)
    assert other["conditions"] == signal["conditions"]
    assert other["metrics"]["natSourceCountUncertain"]
    assert {c["metric"]: c["observed"] for c in signal["conditions"]} == {
        "packets_per_window": 2000,
        "new_tcp_connections": 2000,
    }
    assert [
        len({win.cap.endpoints(f, len(f)).sport for _, f in rows}) for rows in (repeated, distinct)
    ] == [1, 2000]


def test_visible_source_collapse_changes_class_not_attribution(win: SimpleNamespace) -> None:
    kit = import_module("test_distributed_flood")
    (many,) = replay(win, sorted(kit.flood(32, 100, proto=6), key=lambda r: r[0]))
    (one,) = replay(win, kit.flood(1, 3200, proto=6))
    assert many["metrics"]["synPackets"] == one["metrics"]["packets"] == 3200
    assert many["detector"] == "distributed_flood"
    assert "UDP" not in many["reason"]["en"]
    assert one["detector"] == "single_source_flood"
    assert many["metrics"]["spoofingOrNatUncertain"]
    assert one["metrics"]["natSourceCountUncertain"]


@pytest.mark.parametrize(
    ("case", "packets", "expected", "syn_total", "unique"),
    [
        ("dos", 335, [(162, 17, 17, 1, 17, 162), (82, 14, 14, 1, 14, 82)], 31, 21),
        (
            "ddos",
            17033,
            [(6716, 830, 834, 2, 830, 6756), (3394, 441, 441, 1, 441, 3398)],
            1275,
            1273,
        ),
    ],
)
def test_recorded_window_limits(
    win: SimpleNamespace,
    case: str,
    packets: int,
    expected: list[tuple[int, ...]],
    syn_total: int,
    unique: int,
) -> None:
    path = import_module("test_live_ids").REPLAY_INPUTS / f"{case}.pcap"
    if not path.is_file():
        pytest.skip(f"private {case} excerpt unavailable")
    policy = import_module("package_policy")
    digest = policy.sha256(path)
    assert policy.WITHHELD_PCAPS[digest] == (f"cicids2017-{case}", path.stat().st_size)
    ids = win.ids
    pipe = ids.LiveIdsPipeline(
        source="offline_replay",
        mask=ids.hmac_mask(b"private-replay"),
        evidence={"inputSha256": digest},
    )
    by_name = {d.name: d for d in pipe.detectors}
    single = by_name["single_source_flood"]
    many = by_name["distributed_flood"]
    assert single.seconds == many.seconds == 10
    assert (single.MIN_PACKETS, single.MIN_NEW_CONNECTIONS) == (2000, 100)
    assert (many.MIN_PACKETS, many.MIN_SOURCES, many.MIN_UNSOLICITED_SHARE, many.MAX_TOP_SHARE) == (
        3000,
        20,
        0.6,
        0.5,
    )
    # Retain only these two small fixture windows. Observe the real detectors' counters,
    # including rejected windows which never reach emit(). No raw identifiers are exported.
    windows: dict[int, tuple[Any, Any]] = {}
    tuples = set()
    with path.open("rb") as stream:
        for record in ids.replay_records(stream, budget_packets=packets):
            pipe.observe(record)
            key = int(pipe.max_stamp // single.seconds)
            if key in single.windows and key not in windows:
                windows[key] = (single.windows[key][0], many.windows[key][0])
            row = ids.endpoints(record[2], record[1])
            if (
                row
                and row.tcp_flags is not None
                and row.tcp_flags & (ids.TCP_SYN | ids.TCP_ACK) == ids.TCP_SYN
            ):
                tuples.add((key, row.src, row.dst, row.sport, row.dport))
    pipe.finish()
    assert pipe.packets == pipe.parsed == packets
    assert pipe.capacity_events == pipe.incomplete == pipe.regressions == 0
    assert len(tuples) == unique
    assert sum(s["syn"].total() for s, _ in windows.values()) == syn_total
    observed = []
    for s, m in windows.values():
        pair, count = s["packets"].most_common(1)[0]
        assert s["syn"][pair] == max(s["syn"].values())
        target = max(m["targets"].values(), key=lambda t: t["sources"].total())
        counts = target["sources"]
        assert counts.total() == target["syn"] + target["udp"] + target["icmp"]
        assert len(counts) == max(len(t["sources"]) for t in m["targets"].values())
        assert counts.total() < many.MIN_PACKETS
        assert len(counts) < many.MIN_SOURCES
        assert counts.most_common(1)[0][1] / counts.total() > many.MAX_TOP_SHARE
        assert counts.total() / target["total"] < many.MIN_UNSOLICITED_SHARE
        observed.append(
            (
                count,
                s["syn"][pair],
                counts.total(),
                len(counts),
                counts.most_common(1)[0][1],
                target["total"],
            )
        )
    assert observed == expected
    assert [signal["detector"] for signal in pipe.signals] == (
        ["single_source_flood"] * 2 if case == "ddos" else []
    )


@pytest.mark.parametrize("role", ["admin", "analyst"])
def test_v1_authority_is_not_sensor_readiness(
    local: SimpleNamespace, win: SimpleNamespace, role: str
) -> None:
    assert local.request("/live/stream")[0] == 401
    token, csrf = local.login(role)
    code, snapshot, _ = local.request("/live/snapshot", token)
    assert code == 200
    assert snapshot["mode"] == "idle"
    assert snapshot["session"]["captureSource"] is None
    assert "captureLoss" not in snapshot["session"]
    assert snapshot["authorization"]["canStart"] is (role == "admin")
    assert snapshot["authorization"]["npcap"] == "FAIL"
    assert snapshot["authorization"]["physicalLive"] == "BLOCKED"
    assert local.request("/live/authorizations", token)[0] == (200 if role == "admin" else 403)
    conn = http.client.HTTPConnection("127.0.0.1", local.server.server_address[1], timeout=5)
    try:
        conn.request(
            "GET", "/api/v1/live/stream", headers={"Cookie": token, "Host": win.server.API_HOST}
        )
        response = conn.getresponse()
        assert response.status == 200
        assert response.readline() == b"retry: 2000\n"
        assert response.readline() == b"\n"
        assert response.readline() == b"event: snapshot\n"
        event = json.loads(response.readline().removeprefix(b"data: "))
        assert response.readline() == b"\n"
        for field in ("contract", "schemaVersion", "mode", "authorization", "session", "events"):
            assert event[field] == snapshot[field]
        assert local.request("/auth/logout", token, {}, csrf)[0] == 204
        assert response.readline() == b"event: end\n"
        assert json.loads(response.readline().removeprefix(b"data: ")) == {
            "reason": "session_ended"
        }
        assert local.request("/live/snapshot", token)[0] == 401
    finally:
        conn.close()


def test_loss_missing_unsupported_and_measured_zero(win: SimpleNamespace) -> None:
    project = win.quality.proposed_capture_loss
    counts = dict.fromkeys(win.quality.COUNTERS)
    snapshot = {"measuredAt": "2026-01-01T00:00:00+00:00", "counters": counts}
    assert project(snapshot) is None
    counts["flowTableEvicted"] = 0
    assert project(snapshot) is None
    counts["featureCapacityDrops"] = 0
    assert project(snapshot) == {
        "kernelDropped": None,
        "interfaceDropped": None,
        "flowTableEvicted": 0,
        "featureCapacityDrops": 0,
        "measuredAt": snapshot["measuredAt"],
    }
    counts["kernelDropped"] = 0
    assert project(snapshot)["kernelDropped"] == 0
    assert project(snapshot)["interfaceDropped"] is None
