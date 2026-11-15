"""Positive and false-positive-oriented negative tests for all six detectors.

All inputs are synthetic (``lab_simulation``) NetworkEvents from ``conftest``.
"""

from __future__ import annotations

import base64
import hashlib

import pytest

from agnobet_detector.config import LoadedConfig
from agnobet_detector.detectors.dga import DgaDetector
from agnobet_detector.engine import Engine, SignalOut
from agnobet_schema import NetworkEvent

from .conftest import by_rule, dns, flow, run_events, ssh


def _only(signals: list[SignalOut], rule_id: str) -> SignalOut:
    found = by_rule(signals, rule_id)
    assert len(found) == 1, [s.signal.rule_id for s in signals]
    return found[0]


def _conditions(s: SignalOut) -> dict[str, tuple[float, float, bool]]:
    ctx = s.signal.context
    assert ctx is not None
    return {c.id: (c.observed, c.threshold, c.met) for c in ctx.conditions}


# --------------------------------------------------------------------------- port scan


def test_vertical_scan_detected(engine: Engine) -> None:
    events = [
        flow("10.30.0.66", "10.30.0.80", p, 1 + i * 0.1, sport=40000 + i, state="REJ")
        for i, p in enumerate(range(20, 60))
    ]
    s = _only(run_events(engine, events), "port_scan.vertical")
    assert s.signal.mitre_techniques == ["T1046"]
    assert s.signal.severity.value == "medium"
    assert 0.5 <= s.signal.confidence <= 0.95
    assert _conditions(s)["distinct_ports_on_target"] == (40.0, 25.0, True)
    assert s.row["evidence_count"] == 40
    assert s.signal.context is not None
    assert "40" in s.signal.context.explanation.en
    assert "40" in s.signal.context.explanation.tr


def test_horizontal_scan_detected(engine: Engine) -> None:
    events = [
        flow("10.30.0.66", f"10.30.1.{i + 1}", 445, 2 + i * 0.1, sport=41000 + i, state="S0")
        for i in range(30)
    ]
    s = _only(run_events(engine, events), "port_scan.horizontal")
    assert s.row["dst_port"] == 445
    assert s.row["entity_kind"] == "host_service"
    assert _conditions(s)["failed_ratio"][0] == 1.0


def test_browsing_many_answered_connections_is_not_a_scan(engine: Engine) -> None:
    events = [
        flow("10.30.0.20", f"10.30.2.{i + 1}", 443, 15 + i * 0.5, sport=42000 + i, state="SF")
        for i in range(40)
    ]
    assert run_events(engine, events) == []


def test_vertical_below_threshold_is_quiet(engine: Engine) -> None:
    events = [
        flow("10.30.0.66", "10.30.0.80", p, 1 + i * 0.1, sport=40000 + i, state="REJ")
        for i, p in enumerate(range(20, 44))  # 24 ports < 25
    ]
    assert run_events(engine, events) == []


def test_scan_split_across_windows_is_not_merged(engine: Engine) -> None:
    # 20 ports in one minute, 20 in the next: neither window reaches 25.
    events = [
        flow(
            "10.30.0.66",
            "10.30.0.80",
            p,
            (0 if i < 20 else 60) + i * 0.1,
            sport=40000 + i,
            state="REJ",
        )
        for i, p in enumerate(range(20, 60))
    ]
    assert by_rule(run_events(engine, events), "port_scan.vertical") == []


def test_cross_engine_duplicates_are_merged_not_double_counted(engine: Engine) -> None:
    events: list[NetworkEvent] = []
    for i, p in enumerate(range(20, 50)):
        cid = f"1:scan{i}="
        events.append(
            flow(
                "10.30.0.66",
                "10.30.0.80",
                p,
                1 + i * 0.1,
                sport=40000 + i,
                state="REJ",
                community=cid,
            )
        )
        events.append(
            flow(
                "10.30.0.66",
                "10.30.0.80",
                p,
                1 + i * 0.1,
                sport=40000 + i,
                state="REJ",
                community=cid,
                engine="suricata",
            )
        )
    s = _only(run_events(engine, events), "port_scan.vertical")
    ctx = s.signal.context
    assert ctx is not None
    assert ctx.metrics["attempts"] == 30  # not 60
    assert s.row["evidence_count"] == 60  # both engines' observations are evidence
    assert len(s.row["sensor_ids"]) == 2


def test_allow_listed_scanner_is_quiet(loaded: LoadedConfig, settings: object) -> None:
    from agnobet_detector.config import DetectorSettings

    cfg = loaded.config.model_copy(
        update={
            "detectors": loaded.config.detectors.model_copy(
                update={
                    "port_scan": loaded.config.detectors.port_scan.model_copy(
                        update={"allow_sources": ["10.30.0.66/32"]}
                    )
                }
            )
        }
    )
    eng = Engine(loaded.model_copy(update={"config": cfg}), DetectorSettings(_env_file=None))
    events = [
        flow("10.30.0.66", "10.30.0.80", p, 1 + i * 0.1, sport=40000 + i, state="REJ")
        for i, p in enumerate(range(20, 60))
    ]
    assert run_events(eng, events) == []


# --------------------------------------------------------------------------- ssh


def _ssh_sessions(n: int, success: bool | None, attempts: int | None = 1) -> list[NetworkEvent]:
    out: list[NetworkEvent] = []
    for i in range(n):
        out.append(flow("10.30.0.44", "10.30.0.22", 22, 70 + i * 5, sport=43000 + i, state="SF"))
        if success is not None or attempts is not None:
            out.append(
                ssh(
                    "10.30.0.44",
                    "10.30.0.22",
                    70 + i * 5,
                    sport=43000 + i,
                    success=success,
                    attempts=attempts,
                )
            )
    return out


def test_ssh_inferred_failures_are_brute_force(engine: Engine) -> None:
    s = _only(run_events(engine, _ssh_sessions(12, False)), "ssh_bruteforce.failed_authentication")
    assert s.signal.mitre_techniques == ["T1110"]
    assert s.signal.severity.value == "medium"
    assert _conditions(s)["failed_attempts"] == (12.0, 10.0, True)
    assert s.signal.context is not None
    assert "inferred" in s.signal.context.explanation.en


def test_ssh_success_after_failures_raises_severity(engine: Engine) -> None:
    events = _ssh_sessions(11, False)
    events += [
        flow("10.30.0.44", "10.30.0.22", 22, 200, sport=43999),
        ssh("10.30.0.44", "10.30.0.22", 200, sport=43999, success=True, attempts=3),
    ]
    s = _only(run_events(engine, events), "ssh_bruteforce.failed_authentication")
    assert s.signal.severity.value == "high"
    assert _conditions(s)["failed_attempts"][0] == 13.0  # 11 + (3 - 1)


def test_ssh_burst_without_outcome_is_only_suspected(engine: Engine) -> None:
    s = _only(run_events(engine, _ssh_sessions(25, None, None)), "ssh_bruteforce.connection_burst")
    ctx = s.signal.context
    assert ctx is not None
    assert s.signal.mitre_techniques == []
    assert ctx.mitre_note is not None
    assert "T1110" in ctx.mitre_note.en
    assert s.signal.severity.value == "low"
    assert s.signal.confidence <= 0.45
    assert "NOT confirmed" in ctx.explanation.en


def test_ssh_successful_automation_is_quiet(engine: Engine) -> None:
    assert run_events(engine, _ssh_sessions(30, True)) == []


def test_ssh_few_failures_are_quiet(engine: Engine) -> None:
    assert run_events(engine, _ssh_sessions(5, False)) == []


# --------------------------------------------------------------------------- beaconing


def _beacons(
    times: list[float],
    *,
    dport: int = 8080,
    app: str | None = "http",
    sizes: list[int] | None = None,
) -> list[NetworkEvent]:
    return [
        flow(
            "10.30.0.55",
            "203.0.113.10",
            dport,
            t,
            sport=44000 + i,
            app=app,
            orig=(sizes[i] if sizes else 210),
        )
        for i, t in enumerate(times)
    ]


JITTER = [0.0, 0.9, -0.7, 0.4, -1.1, 0.6, -0.3, 1.0, -0.5, 0.2, -0.9, 0.7]


def test_periodic_beacon_detected(engine: Engine) -> None:
    times = [400 + i * 60 + JITTER[i] for i in range(12)]
    s = _only(run_events(engine, _beacons(times)), "beaconing.periodic")
    assert s.signal.mitre_techniques == ["T1071"]
    ctx = s.signal.context
    assert ctx is not None
    assert ctx.metrics["connections"] == 12
    assert 59.0 <= float(ctx.metrics["mean_interval_seconds"]) <= 61.0
    assert "size_cv" in _conditions(s)


def test_beacon_tolerates_one_missed_checkin(engine: Engine) -> None:
    times = [400 + i * 60 + JITTER[i % 12] for i in range(13) if i != 6]
    assert len(by_rule(run_events(engine, _beacons(times)), "beaconing.periodic")) == 1


def test_irregular_connections_are_quiet(engine: Engine) -> None:
    gaps = [5, 140, 20, 90, 300, 15, 60, 200, 35, 120, 10]
    times = [410.0]
    for g in gaps:
        times.append(times[-1] + g)
    assert run_events(engine, _beacons(times)) == []


def test_fast_bursts_are_not_beacons(engine: Engine) -> None:
    assert run_events(engine, _beacons([400.0 + i * 2 for i in range(12)])) == []


def test_allow_listed_ntp_is_quiet(engine: Engine) -> None:
    times = [400.0 + i * 60 for i in range(12)]
    assert run_events(engine, _beacons(times, dport=123)) == []


def test_beacon_without_app_protocol_asserts_no_technique(engine: Engine) -> None:
    times = [400 + i * 60 + JITTER[i] for i in range(12)]
    s = _only(run_events(engine, _beacons(times, app=None)), "beaconing.periodic")
    assert s.signal.mitre_techniques == []
    assert s.signal.context is not None
    assert s.signal.context.mitre_note is not None


def test_too_few_samples_are_quiet(engine: Engine) -> None:
    assert run_events(engine, _beacons([400.0 + i * 60 for i in range(7)])) == []


# --------------------------------------------------------------------------- dns tunneling


def _tunnel(n: int, qtype: str = "TXT") -> list[NetworkEvent]:
    out = []
    for i in range(n):
        label = base64.b32encode(hashlib.sha256(f"t{i}".encode()).digest()[:20]).decode()
        name = f"{label.lower().rstrip('=')}.{i:03d}.t.tunnel-lab.test"
        out.append(
            dns("10.30.0.77", name, 220 + i * 2, qtype=qtype, txid=0x3000 + i, sport=51000 + i)
        )
    return out


def test_dns_tunnel_detected(engine: Engine) -> None:
    s = _only(run_events(engine, _tunnel(40)), "dns_tunneling.encoded_queries")
    assert s.signal.mitre_techniques == ["T1071.004"]
    assert s.row["domain"] == "tunnel-lab.test"
    conds = _conditions(s)
    assert conds["queries"] == (40.0, 30.0, True)
    assert conds["subdomain_entropy"][2]
    assert conds["unusual_qtypes"][2]


def test_single_high_entropy_query_is_quiet(engine: Engine) -> None:
    assert run_events(engine, _tunnel(1)) == []


def test_below_query_volume_is_quiet(engine: Engine) -> None:
    assert run_events(engine, _tunnel(29)) == []


def test_ordinary_dns_is_quiet(engine: Engine) -> None:
    hosts = ["www", "mail", "intranet", "wiki", "files", "vpn", "calendar", "api"]
    events = [
        dns("10.30.0.20", f"{hosts[i % 8]}.example-lab.test", 205 + i, txid=i, sport=50000 + i)
        for i in range(60)
    ]
    assert run_events(engine, events) == []


# --------------------------------------------------------------------------- dga


def _rand_label(seed: str, n: int = 16) -> str:
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789"
    return "".join(alphabet[b % 36] for b in hashlib.sha256(seed.encode()).digest()[:n])


def test_dga_like_burst_with_nxdomain(engine: Engine) -> None:
    events = [
        dns(
            "10.30.0.88",
            f"{_rand_label(f'd{i}')}.test",
            320 + i * 3,
            rcode="NXDOMAIN",
            txid=0x4000 + i,
            sport=52000 + i,
        )
        for i in range(15)
    ]
    s = _only(run_events(engine, events), "dga.dga_like_burst")
    assert s.signal.mitre_techniques == ["T1568.002"]
    assert s.signal.severity.value == "medium"
    assert _conditions(s)["nxdomain"][2]


def test_dga_like_names_that_resolve_are_low(engine: Engine) -> None:
    events = [
        dns("10.30.0.88", f"{_rand_label(f'r{i}')}.test", 320 + i * 3, txid=i, sport=52000 + i)
        for i in range(15)
    ]
    s = _only(run_events(engine, events), "dga.dga_like_burst")
    assert s.signal.severity.value == "low"
    assert not _conditions(s)["nxdomain"][2]


@pytest.mark.parametrize(
    "name",
    [
        "d1a2b3c4d5e6f7.cloudfront.net",  # randomness in the subdomain (CDN)
        "a1b2c3.execute-api.eu-west-1.amazonaws.com",  # generated service name
        "thisisaverylongbutreadablename.com",  # long but pronounceable
        "customer-portal-staging.com",
        "img-cdn-01.mediahost.com",
        "bbc.co.uk",
        "wikipedia.org",
        "stackoverflow.com",
        "s3-eu-central-1.amazonaws.com",
    ],
)
def test_benign_names_are_not_dga_like(loaded: LoadedConfig, name: str) -> None:
    from agnobet_detector.features import split_domain

    det = DgaDetector(loaded.config.detectors.dga)
    parts = split_domain(name)
    assert parts is not None
    assert not det.is_dga_like(parts.label), (name, det.indicators(parts.label))


def test_few_dga_like_domains_are_quiet(engine: Engine) -> None:
    events = [
        dns(
            "10.30.0.88",
            f"{_rand_label(f'f{i}')}.test",
            320 + i,
            rcode="NXDOMAIN",
            txid=i,
            sport=52000 + i,
        )
        for i in range(9)
    ]
    assert run_events(engine, events) == []


# --------------------------------------------------------------------------- outbound


MIB = 1024 * 1024


def test_unusual_upload_detected(engine: Engine) -> None:
    events = [flow("10.30.0.99", "198.51.100.25", 9443, 1500, orig=12 * MIB, resp=3)]
    s = _only(run_events(engine, events), "outbound_transfer.unusual_upload")
    assert s.signal.mitre_techniques == ["T1048"]
    ctx = s.signal.context
    assert ctx is not None
    assert ctx.metrics["outbound_bytes"] == 12 * MIB
    assert ctx.metrics["baseline_sufficient"] is False
    assert "12,582,912" in ctx.explanation.en
    assert "not proof" in ctx.explanation.en


def test_large_download_is_quiet(engine: Engine) -> None:
    events = [flow("10.30.0.21", "198.51.100.26", 9443, 1600, orig=4, resp=12 * MIB)]
    assert run_events(engine, events) == []


def test_internal_transfer_is_quiet(engine: Engine) -> None:
    events = [flow("10.30.0.99", "10.30.0.200", 445, 1500, orig=500 * MIB, resp=10)]
    assert run_events(engine, events) == []


def test_upload_over_web_protocol_asserts_no_technique(engine: Engine) -> None:
    events = [flow("10.30.0.99", "198.51.100.25", 443, 1500, orig=12 * MIB, resp=900, app="ssl")]
    s = _only(run_events(engine, events), "outbound_transfer.unusual_upload")
    assert s.signal.mitre_techniques == []
    assert s.signal.context is not None
    assert s.signal.context.mitre_note is not None


def test_small_upload_is_quiet(engine: Engine) -> None:
    events = [flow("10.30.0.99", "198.51.100.25", 9443, 1500, orig=2 * MIB, resp=3)]
    assert run_events(engine, events) == []


def test_baseline_is_used_only_with_enough_history(engine: Engine) -> None:
    # 12 earlier hourly windows of small uploads, then an unusually large one,
    # all in one recording (time domain).
    events = [
        flow(
            "10.30.0.99",
            "198.51.100.25",
            9443,
            h * 3600 + 10,
            sport=46000 + h,
            orig=(200_000 + h * 1000),
            resp=50,
        )
        for h in range(12)
    ]
    events.append(
        flow(
            "10.30.0.99", "198.51.100.77", 9443, 12 * 3600 + 10, sport=46100, orig=40 * MIB, resp=50
        )
    )
    s = _only(run_events(engine, events), "outbound_transfer.unusual_upload")
    conds = _conditions(s)
    assert conds["baseline_z"][2] is True
    assert conds["new_destination"] == (1.0, 1.0, True)
    ctx = s.signal.context
    assert ctx is not None
    assert ctx.metrics["baseline_windows"] == 12
