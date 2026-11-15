"""Pure correlation core: relations, entity identity, time windows, scoring,
decisions and configuration validation. No database."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from agnobet_correlator import text
from agnobet_correlator.config import CorrelationConfig, load_config, parse_config
from agnobet_correlator.engine import decide, incident_key
from agnobet_correlator.entities import EntityResolver
from agnobet_correlator.model import Facts, Membership, SignalView
from agnobet_correlator.rules import evaluate_pair
from agnobet_correlator.scoring import Member, band, score

BASE = datetime(2026, 3, 1, 9, 0, 0, tzinfo=UTC)
CFG = load_config().config
ENT = EntityResolver(CFG.entity)
SCOPE = "lab:pcap:" + "a" * 64


def sig(
    detector: str,
    rule: str,
    src: str,
    *,
    start: float,
    end: float | None = None,
    dst: str | None = None,
    dport: int | None = None,
    severity: str = "medium",
    confidence: float = 0.6,
    events: tuple[UUID, ...] | None = None,
    scope: str = SCOPE,
    origin: str = "lab_simulation",
    window: float = 300,
    key: str | None = None,
) -> SignalView:
    end = start if end is None else end
    w0 = (start // window) * window
    return SignalView(
        id=uuid4(),
        detector=detector,
        rule=rule,
        severity=severity,
        confidence=confidence,
        entity_kind="host_pair" if dst else "host",
        entity_key=key or f"{src}>{dst}:{dport}",
        src_ip=src,
        dst_ip=dst,
        dst_port=dport,
        domain=None,
        window_start=BASE + timedelta(seconds=w0),
        window_end=BASE + timedelta(seconds=w0 + window),
        first_observed_at=BASE + timedelta(seconds=start),
        last_observed_at=BASE + timedelta(seconds=end),
        event_ids=events if events is not None else (uuid4(), uuid4()),
        sensor_ids=(uuid4(),),
        run_ids=(uuid4(),),
        origin=origin,
        mitre=(),
        scope_domain=scope,
    )


def scan(src: str = "10.40.0.66", dst: str | None = "10.40.0.80", at: float = 1) -> SignalView:
    return sig("port_scan", "vertical" if dst else "horizontal", src, start=at, dst=dst, window=60)


def ssh(src: str = "10.40.0.66", dst: str = "10.40.0.80", at: float = 120) -> SignalView:
    return sig("ssh_bruteforce", "connection_burst", src, start=at, end=at + 120, dst=dst,
               severity="low", confidence=0.27)  # fmt: skip


def beacon(src: str, dst: str = "203.0.113.20", at: float = 600) -> SignalView:
    return sig("beaconing", "periodic", src, start=at, end=at + 660, dst=dst, dport=8080,
               severity="low", confidence=0.87, window=3600)  # fmt: skip


def rules_of(s: SignalView, p: SignalView, facts: Facts | None = None) -> set[str]:
    return {h.rule.id for h in evaluate_pair(CFG, s, p, facts or Facts(), ENT)}


# --------------------------------------------------------------------------- relations


class TestRelations:
    def test_recon_then_ssh_to_the_scanned_target(self) -> None:
        assert rules_of(ssh(), scan()) == {"recon_to_ssh"}

    def test_independent_hosts_with_overlapping_time_do_not_correlate(self) -> None:
        assert (
            rules_of(ssh(src="10.40.0.32", dst="10.40.0.90"), scan("10.40.0.31", "10.40.0.90"))
            == set()
        )

    def test_ssh_to_a_host_that_was_not_scanned(self) -> None:
        assert rules_of(ssh(dst="10.40.0.96"), scan(dst="10.40.0.95")) == set()

    def test_horizontal_scan_needs_the_target_in_its_evidence(self) -> None:
        h = scan(dst=None)
        s = ssh(dst="10.40.1.7")
        assert rules_of(s, h) == set()
        facts = Facts(contacted={h.id: frozenset({"10.40.1.7", "10.40.1.8"})})
        assert rules_of(s, h, facts) == {"recon_to_ssh"}

    def test_order_matters_ssh_before_scan(self) -> None:
        assert rules_of(scan(at=600), ssh(at=120)) == set()

    def test_gap_beyond_the_rule_window_splits_the_sequence(self) -> None:
        # recon_to_ssh allows 3600 s between the end of the scan and the SSH start.
        assert rules_of(ssh(at=1 + 3600), scan()) == {"recon_to_ssh"}
        assert rules_of(ssh(at=1 + 3601), scan()) == set()

    def test_target_becomes_source(self) -> None:
        b = beacon("10.40.0.80")
        assert rules_of(b, ssh()) == {"ssh_to_beacon"}
        # beacon from an unrelated host, or before the SSH activity: no relation
        assert rules_of(beacon("10.40.0.81"), ssh()) == set()
        assert rules_of(beacon("10.40.0.80", at=0), ssh(at=120)) == set()

    def test_same_internal_host_requires_strong_identity(self) -> None:
        tunnel = sig("dns_tunneling", "encoded_queries", "10.40.0.77", start=300, end=380)
        up = sig("outbound_transfer", "unusual_upload", "10.40.0.77", start=900,
                 dst="198.51.100.40", dport=9443, window=3600)  # fmt: skip
        assert rules_of(up, tunnel) == {"dns_tunnel_to_outbound"}
        # public address: many machines may hide behind it
        t2 = replace(tunnel, src_ip="198.51.100.9", id=uuid4())
        u2 = replace(up, src_ip="198.51.100.9", id=uuid4())
        assert rules_of(u2, t2) == set()

    def test_shared_nat_address_is_never_an_anchor(self) -> None:
        cfg = CFG.model_copy(
            update={"entity": CFG.entity.model_copy(update={"shared_addresses": ["10.40.0.1/32"]})}
        )
        ent = EntityResolver(cfg.entity)
        assert ent.identity("10.40.0.1") == "refused"
        a, b = scan(src="10.40.0.1"), ssh(src="10.40.0.1")
        assert evaluate_pair(cfg, b, a, Facts(), ent) == []
        assert evaluate_pair(CFG, b, a, Facts(), ENT) != []  # same pair without the NAT entry

    def test_dga_to_beacon_needs_a_dns_answer_link(self) -> None:
        dga = sig("dga", "dga_like_burst", "10.40.0.88", start=2000, end=2045, window=600)
        b = beacon("10.40.0.88", dst="203.0.113.30", at=2100)
        assert rules_of(b, dga) == set()
        assert rules_of(b, dga, Facts(resolved={dga.id: frozenset({"203.0.113.30"})})) == {
            "dga_to_beacon"
        }
        assert rules_of(b, dga, Facts(resolved={dga.id: frozenset({"203.0.113.31"})})) == set()

    def test_repeated_activity_needs_a_different_window(self) -> None:
        first, again = ssh(), ssh(at=1800)
        assert "repeated_activity" in rules_of(again, first)
        same_window = replace(first, id=uuid4())
        assert rules_of(same_window, first) == set()  # a duplicate is not a repetition

    def test_lab_and_real_signals_never_meet(self) -> None:
        real = replace(ssh(), origin="derived", scope_domain="real:pcap:" + "a" * 64)
        assert rules_of(real, scan()) == set()

    def test_different_captures_never_meet(self) -> None:
        other = replace(ssh(), scope_domain="lab:pcap:" + "b" * 64)
        assert rules_of(other, scan()) == set()

    def test_explanations_never_claim_compromise(self) -> None:
        for h in evaluate_pair(CFG, beacon("10.40.0.80"), ssh(), Facts(), ENT):
            en, tr = text.explanation(h)
            for word in ("compromis", "confirmed", "breach", "blocked", "isolated", "exfiltrat"):
                assert word not in en.lower()
        en, tr = text.summary(evaluate_pair(CFG, ssh(), scan(), Facts(), ENT))
        assert "not a confirmed compromise" in en
        assert "doğrulanmış bir ihlal değildir" in tr  # noqa: RUF001
        assert "no containment" in en


# --------------------------------------------------------------------------- scoring


def members(*items: tuple[SignalView, str]) -> list[Member]:
    return [Member(s, role, None if role == "seed" else "recon_to_ssh", 1.0) for s, role in items]


class TestScoring:
    def test_breakdown_is_complete_and_deterministic(self) -> None:
        m = members((scan(), "seed"), (ssh(), "member"))
        a, b = score(m, True, CFG), score(list(reversed(m)), True, CFG)
        assert a.value == b.value
        assert a.breakdown == b.breakdown
        ids = [c["id"] for c in a.breakdown["components"]]
        assert ids == ["impact", "confidence", "independent", "diversity", "correlation",
                       "temporal", "repetition"]  # fmt: skip
        assert a.breakdown["basis"] == "heuristic"
        assert sum(c["points"] for c in a.breakdown["components"]) == pytest.approx(
            a.breakdown["raw"], abs=0.05
        )
        assert 0 <= a.value <= 100

    def test_duplicates_add_nothing(self) -> None:
        s, d = scan(), ssh()
        base = score(members((s, "seed"), (d, "member")), True, CFG)
        dup = replace(d, id=uuid4())
        again = score(members((s, "seed"), (d, "member"), (dup, "duplicate")), True, CFG)
        assert again.value == base.value
        assert again.independence[dup.id] == 0.0

    def test_shared_observations_are_not_double_counted(self) -> None:
        shared = (uuid4(), uuid4(), uuid4(), uuid4())
        a = scan()
        a = replace(a, event_ids=shared)
        overlapping = replace(ssh(), event_ids=(*shared[:2], uuid4(), uuid4()))
        disjoint = replace(ssh(), event_ids=(uuid4(), uuid4(), uuid4(), uuid4()))
        s_overlap = score(members((a, "seed"), (overlapping, "member")), True, CFG)
        s_disjoint = score(members((a, "seed"), (disjoint, "member")), True, CFG)
        assert s_overlap.independence[overlapping.id] == 0.5
        assert s_overlap.value < s_disjoint.value

    def test_fully_derived_signal_is_not_counted(self) -> None:
        a = scan()
        subset = replace(ssh(), event_ids=a.event_ids)
        s = score(members((a, "seed"), (subset, "member")), True, CFG)
        assert s.independence[subset.id] == 0.0
        assert next(c for c in s.breakdown["components"] if c["id"] == "independent")["points"] == 0

    def test_repetition_raises_score_bounded(self) -> None:
        base = score(members((scan(), "seed"), (ssh(), "member")), True, CFG)
        more = score(
            members((scan(), "seed"), (ssh(), "member"), (ssh(at=1800), "repeat")), True, CFG
        )
        assert more.value > base.value
        many = [(ssh(at=1800 + i * 600), "repeat") for i in range(20)]
        capped = score(members((scan(), "seed"), *many), True, CFG)
        rep = next(c for c in capped.breakdown["components"] if c["id"] == "repetition")
        assert rep["points"] == CFG.scoring.repetition_cap
        assert capped.value <= 100

    def test_external_anchor_is_dampened(self) -> None:
        m = members((scan(), "seed"), (ssh(), "member"))
        assert score(m, False, CFG).value < score(m, True, CFG).value

    def test_bands_are_configurable(self) -> None:
        assert [band(v, CFG) for v in (0, 19.9, 20, 40, 60, 80, 100)] == [
            "info", "info", "low", "medium", "high", "critical", "critical"]  # fmt: skip


# --------------------------------------------------------------------------- decisions


def membership(iid: UUID, status: str = "new", age: int = 0) -> Membership:
    return Membership(iid, status, BASE + timedelta(seconds=age))


class TestDecide:
    def test_no_partner_no_incident(self) -> None:
        assert decide(scan(), [], Facts(), {}, CFG, ENT).outcome == "no_correlation"

    def test_create_is_order_independent(self) -> None:
        a, b = scan(), ssh()
        in_order = decide(b, [a], Facts(), {}, CFG, ENT)
        late = decide(a, [b], Facts(), {}, CFG, ENT)  # the scan arrived after the SSH signal
        assert in_order.outcome == late.outcome == "created"
        assert in_order.incident_id == late.incident_id
        assert {x.signal.id: x.role for x in in_order.attach} == {
            x.signal.id: x.role for x in late.attach
        }

    def test_attach_to_the_oldest_open_incident(self) -> None:
        a, b, c = scan(), ssh(), ssh(at=1800)
        old, new = uuid4(), uuid4()
        ms = {a.id: [membership(new, age=10), membership(old, age=0)], b.id: [membership(old)]}
        d = decide(c, [a, b], Facts(), ms, CFG, ENT)
        assert d.outcome == "attached"
        assert d.incident_id == old
        assert [x.role for x in d.attach] == ["repeat"]

    def test_closed_incident_is_not_reopened(self) -> None:
        a, b = scan(), ssh(at=1800)
        closed = uuid4()
        d = decide(b, [a], Facts(), {a.id: [membership(closed, "closed")]}, CFG, ENT)
        assert d.outcome == "closed_related"
        assert d.related_incident_id == closed
        assert d.incident_id != closed

    def test_duplicate_goes_to_open_incidents_only(self) -> None:
        orig = ssh()
        dup = replace(orig, id=uuid4())
        open_i, closed_i = uuid4(), uuid4()
        ms = {orig.id: [membership(open_i), membership(closed_i, "resolved")]}
        d = decide(dup, [], Facts(), ms, CFG, ENT, duplicate_of=orig)
        assert d.outcome == "duplicate"
        assert d.duplicate_targets == [open_i]
        assert d.attach[0].role == "duplicate"

    def test_stale_signal(self) -> None:
        old = ssh(at=0)
        newest = old.last_observed_at + timedelta(seconds=CFG.processing.stale_after_seconds + 1)
        assert (
            decide(old, [scan()], Facts(), {}, CFG, ENT, newest_in_domain=newest).outcome == "stale"
        )
        fresh = newest - timedelta(seconds=CFG.processing.stale_after_seconds)
        assert (
            decide(old, [scan(at=0)], Facts(), {}, CFG, ENT, newest_in_domain=fresh).outcome
            == "created"
        )

    def test_capped_incident(self) -> None:
        a, b = scan(), ssh(at=1800)
        iid = uuid4()
        sizes = {iid: CFG.processing.max_signals_per_incident}
        d = decide(b, [a], Facts(), {a.id: [membership(iid)]}, CFG, ENT, incident_sizes=sizes)
        assert d.outcome == "capped"

    def test_incident_key_is_stable_and_versioned(self) -> None:
        a, b = scan(), ssh()
        hit = evaluate_pair(CFG, b, a, Facts(), ENT)[0]
        assert incident_key(hit) == incident_key(hit)
        bumped = replace(hit, rule=hit.rule.model_copy(update={"version": "2.0.0"}))
        assert incident_key(bumped) != incident_key(hit)

    def test_fingerprint_ignores_run_but_not_behavior(self) -> None:
        a = ssh()
        assert replace(a, id=uuid4(), run_ids=(uuid4(),)).fingerprint == a.fingerprint
        assert (
            replace(a, window_start=a.window_start + timedelta(seconds=300)).fingerprint
            != a.fingerprint
        )
        assert replace(a, scope_domain="lab:pcap:" + "c" * 64).fingerprint != a.fingerprint


# --------------------------------------------------------------------------- config


class TestConfig:
    RAW = load_config().path

    def _raw(self) -> str:
        from pathlib import Path

        return Path(self.RAW).read_text(encoding="utf-8")

    def test_shipped_config_is_valid(self) -> None:
        assert isinstance(CFG, CorrelationConfig)
        assert {r.id for r in CFG.rules} == {
            "recon_to_ssh", "recon_to_suspicious_comm", "ssh_to_beacon",
            "dns_tunnel_to_outbound", "dga_to_beacon", "repeated_activity",
            "intel_destination_corroboration", "intel_source_corroboration"}  # fmt: skip

    @pytest.mark.parametrize(
        ("old", "new"),
        [
            ('relation = "dns_resolution"', 'relation = "anything_goes"'),
            ('antecedent = ["dga.dga_like_burst"]', 'antecedent = ["dga.nope"]'),
            ("[entity]", "[entity]\nunknown_key = 1"),
            ("critical = 80.0", "critical = 10.0"),
            ("max_gap_seconds = 3600", "max_gap_seconds = 0"),
            ('id = "dga_to_beacon"', 'id = "recon_to_ssh"'),
            ("shared_addresses = []", 'shared_addresses = ["not-an-ip"]'),
        ],
    )
    def test_invalid_configs_are_rejected(self, old: str, new: str) -> None:
        raw = self._raw()
        assert old in raw
        with pytest.raises(ValueError):  # noqa: PT011 - pydantic and TOML errors share ValueError
            parse_config(raw.replace(old, new, 1).encode())

    def test_oversized_config_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="256 KiB"):
            parse_config(b"#" * (256 * 1024 + 1))


# --------------------------------------------------------------------------- Phase 3A


def intel(
    src: str,
    dst: str,
    *,
    rule: str = "listed_destination",
    at: float = 600,
    events: tuple[UUID, ...] | None = None,
) -> SignalView:
    return sig(
        "threat_intel",
        rule,
        src,
        start=at,
        end=at + 600,
        dst=dst,
        severity="low",
        confidence=0.45,
        window=3600,
        events=events,
    )


class TestIntelCorroboration:
    def test_destination_relation_needs_same_actor_and_destination(self) -> None:
        b = beacon("10.40.0.80", dst="203.0.113.20")
        assert rules_of(intel("10.40.0.80", "203.0.113.20"), b) == {
            "intel_destination_corroboration"
        }
        assert rules_of(intel("10.40.0.80", "203.0.113.99"), b) == set()  # other destination
        assert rules_of(intel("10.40.0.81", "203.0.113.20"), b) == set()  # other host

    def test_source_relation_links_the_listed_actor(self) -> None:
        s = scan(src="198.51.100.77", dst="10.40.0.95")
        listed = intel("198.51.100.77", "10.40.0.95", rule="listed_source", at=0)
        assert rules_of(listed, s) == {"intel_source_corroboration"}

    def test_intel_never_opens_a_case_from_one_behavioral_signal(self) -> None:
        b = beacon("10.40.0.89", dst="203.0.113.31")
        d = decide(intel("10.40.0.89", "203.0.113.31"), [b], Facts(), {}, CFG, ENT)
        assert d.outcome == "no_correlation"

    def test_intel_attaches_to_an_open_incident(self) -> None:
        b = beacon("10.40.0.80", dst="203.0.113.20")
        iid = uuid4()
        d = decide(intel("10.40.0.80", "203.0.113.20"), [b], Facts(), {b.id: [membership(iid)]},
                   CFG, ENT)  # fmt: skip
        assert (d.outcome, d.incident_id) == ("attached", iid)

    def test_intel_may_link_two_behavioral_signals_of_a_listed_actor(self) -> None:
        s = scan(src="198.51.100.77", dst="10.40.0.95", at=10)
        h = ssh(src="198.51.100.77", dst="10.40.0.96", at=120)
        assert rules_of(h, s) == set()  # without intel these are not related
        listed = intel("198.51.100.77", "10.40.0.95", rule="listed_source", at=0)
        d = decide(listed, [s, h], Facts(), {}, CFG, ENT)
        assert d.outcome == "created"
        assert {a.signal.id for a in d.attach} == {listed.id, s.id, h.id}

    def test_same_flow_adds_no_independent_evidence(self) -> None:
        flows = (uuid4(), uuid4())
        http_records = (uuid4(), uuid4())
        b = replace(beacon("10.40.0.80"), event_ids=flows)
        i = intel("10.40.0.80", "203.0.113.20", events=http_records, at=700)
        keys = {
            flows[0]: frozenset({"cid:A", "zeek:U1"}),
            flows[1]: frozenset({"cid:B", "zeek:U2"}),
            http_records[0]: frozenset({"zeek:U1"}),
            http_records[1]: frozenset({"cid:B"}),
        }
        members = [
            Member(b, "seed", None, None),
            Member(i, "member", "intel_destination_corroboration", 1.0),
        ]
        by_flow = score(members, True, CFG, keys)
        by_id = score(members, True, CFG)
        assert by_flow.independence[i.id] == 0.0  # the HTTP log lines describe the beacon flows
        assert by_id.independence[i.id] == 1.0  # model 1 would have counted them as new
        assert by_flow.value < by_id.value
        assert by_flow.breakdown["model"] == "agnobet-risk-2"


def test_behavioral_evidence_is_credited_before_intelligence() -> None:
    flows = (uuid4(), uuid4())
    b = replace(beacon("10.40.0.80"), event_ids=flows)
    i = intel("10.40.0.80", "203.0.113.20", events=flows, at=0)  # starts earlier, same flows
    members = [
        Member(i, "member", "intel_destination_corroboration", 1.0),
        Member(b, "seed", None, None),
    ]
    s = score(members, True, CFG)
    assert s.independence[b.id] == 1.0
    assert s.independence[i.id] == 0.0
    alone = score([Member(b, "seed", None, None)], True, CFG)
    assert s.value == alone.value  # reputation on the same traffic adds nothing
