"""Distributed flood detector and the upload direction of the monitored host (offline frames only)."""
import ids_testkit as kit
from live_ids import DETECTORS, LiveIdsPipeline

T0 = 1_700_000_000.0
TARGET = "10.20.0.5"


def run(rows, local=None):
    p = LiveIdsPipeline(source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64}, keep_raw=True,
                        local=local)
    for record in kit.records(sorted(rows, key=lambda r: r[0])):
        p.observe(record)
    p.finish()
    return p.signals


def flood(sources, per_source, *, proto=17, start=T0, seconds=9.0):
    rows = []
    for s in range(sources):
        src = f"198.51.{s // 200}.{s % 200 + 1}"
        for i in range(per_source):
            t = start + seconds * i / per_source + s * 1e-4
            flags = kit.SYN if proto == 6 else 0
            rows.append((t, kit.frame(src, TARGET, 40000 + i % 60000, 80, flags=flags, proto=proto, payload=b"x" * 32)))
    return rows


def found(signals):
    return [s for s in signals if s["detector"] == "distributed_flood"]


def test_many_sources_flooding_one_target_alert_live_as_unverified():
    signals = found(run(flood(40, 120)))
    assert len(signals) == 1
    s = signals[0]
    assert s["rule"] == "many_source_unsolicited_rate" and s["severity"] == "high"
    assert s["metrics"]["visibleSources"] == 40 and s["metrics"]["unsolicitedPackets"] == 4800
    assert DETECTORS["distributed_flood"]["liveAlert"] is True
    assert DETECTORS["distributed_flood"]["acceptance"]["liveVerified"] is False


def test_syn_floods_from_many_sources_count_too():
    assert found(run(flood(30, 120, proto=6)))


def test_one_source_or_few_sources_are_not_a_distributed_flood():
    assert not found(run(flood(1, 5000)))          # single source: single_source_flood's job
    assert not found(run(flood(10, 400)))          # too few visible sources
    assert not found(run(flood(40, 50)))           # below the rate floor


def test_udp_the_target_asked_for_is_not_unsolicited():
    rows = []
    for s in range(40):
        src = f"198.51.0.{s + 1}"
        rows.append((T0 - 1, kit.frame(TARGET, src, 5000 + s, 443, flags=0, proto=17, payload=b"q")))  # target opens
        rows += [(T0 + i * 0.07 + s * 1e-4, kit.frame(src, TARGET, 443, 5000 + s, flags=0, proto=17, payload=b"x" * 32))
                 for i in range(120)]
    assert not found(run(rows))


def test_an_upload_from_the_monitored_host_counts_even_outside_private_ranges():
    lab_target, sink = "127.77.0.20", "127.77.0.10"
    rows = [(T0 + i * 0.005, kit.frame(lab_target, sink, 50000, 443, flags=kit.ACK, payload=b"u" * 1400))
            for i in range(6500)]
    signals = run(rows, local={lab_target})
    assert [s["rule"] for s in signals if s["detector"] == "outbound_volume"] == ["large_asymmetric_upload"]
    assert not [s for s in run(rows) if s["detector"] == "outbound_volume"]   # no local host: both ends external
