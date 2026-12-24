"""MASTER-FINAL 07. For each class: a positive contract, a normal look-alike and broken input.

The tables are invented. They show how the arithmetic and the refusals work, never how often a
rule finds anything.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from research.coverage import availability, gateway, identity, names, periodic, volume
from research.coverage import contract as c

BASE = datetime(2026, 12, 1, 8, tzinfo=UTC)


def at(seconds: float) -> str:
    return (BASE + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def t(kind: str, n: int = 1) -> str:
    return f"{kind}-{n:06x}"


# --------------------------------------------------------------------------------- contract


@pytest.mark.parametrize(
    "bad", ["192.0.2.7", "fe80::1", "02:00:5e:10:00:01", "mail.example.org", "at 192.0.2.7 now"]
)
def test_an_identity_anywhere_refuses_the_whole_table(bad: str) -> None:
    for table in ({"a": bad}, {"a": [{"b": bad}]}, {bad: 1}):
        with pytest.raises(c.InputError, match="identity_in_table") as info:
            c.refuse_identity(table)
        assert bad not in str(info.value)


def test_an_answer_never_confirms_an_attack_and_insufficient_says_why() -> None:
    answer = c.Assessment("dos", "indicator", ("x",)).public()
    assert answer["verifiedClass"] is None
    assert answer["operational"] is False
    with pytest.raises(ValueError, match="names what is missing"):
        c.Assessment("dos", "insufficient")
    with pytest.raises(ValueError, match="names what is missing"):
        c.Assessment("dos", "nothing_seen", missing=("x",))
    with pytest.raises(ValueError, match="unknown verdict"):
        c.Assessment("dos", "attack")


@pytest.mark.parametrize("bad", ["2026-12-01T08:00:00", "2026-12-01T08:00:00+03:00", "x", 5, None])
def test_only_utc_times_are_comparable(bad: object) -> None:
    with pytest.raises(c.InputError, match="time_not_utc"):
        c.moment(bad)


# --------------------------------------------------------------------------------- 1 DoS

HEALTHY = {"health": "healthy", "clockSynced": True}
DOWN = {"health": "unavailable", "clockSynced": True}
DOS = {
    "start": at(0), "seconds": 10, "complete": True, "packets": 6000, "attempts": 900,
    "repeatedSyn": 100, "evaluable": 800, "replied": 40, "reverseSeen": True, "service": DOWN,
    "declared": None,
}  # fmt: skip


def dos(**change: Any) -> c.Assessment:
    return availability.assess_dos(DOS | change)


def test_dos_volume_and_a_service_in_trouble_agree() -> None:
    a = dos()
    assert a.verdict == "corroborated"
    assert a.values["replyShare"] == 0.05
    assert "most_attempts_unanswered" in a.reasons


def test_dos_busy_but_healthy_service_is_no_attack() -> None:
    busy = dos(service=HEALTHY, replied=800)
    assert (busy.verdict, busy.values["replyShare"]) == ("indicator", 1.0)
    assert "service_stayed_healthy" in busy.reasons
    assert dos(service=HEALTHY, declared="backup").verdict == "expected"
    # The owner's word does not cover up trouble that the service itself recorded.
    assert dos(declared="backup").verdict == "corroborated"
    assert dos(packets=900).verdict == "nothing_seen"


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"reverseSeen": False}, "reverse_direction_not_seen"),
        ({"evaluable": 0, "replied": 0}, "no_evaluable_attempt"),
        ({"evaluable": None, "replied": None}, "replies_not_measured"),
        ({"attempts": 0, "evaluable": 0, "replied": 0}, "no_attempt"),
        ({"attempts": None, "evaluable": None, "replied": None}, "attempts_not_measured"),
    ],
)
def test_dos_a_reply_share_nobody_could_see_is_null_and_not_zero(
    change: dict[str, Any], why: str
) -> None:
    a = dos(**change)
    assert a.values["replyShare"] is None
    assert a.values["replyShareUnavailable"] == why


def test_dos_missing_parts_are_named() -> None:
    assert dos(complete=False).missing == ("complete_window",)
    assert dos(attempts=None, evaluable=None, replied=None).missing == ("attempts",)
    assert "service_effect_not_measured" in dos(service=None).reasons
    unsynced = dos(service=DOWN | {"clockSynced": False})
    assert unsynced.verdict == "indicator"
    assert unsynced.values["serviceEffect"] is None
    for bad in ({"replied": 801}, {"evaluable": 901}):
        with pytest.raises(c.InputError, match="inconsistent_counts"):
            dos(**bad)
    with pytest.raises(c.InputError, match="unexpected_fields"):
        dos(comment="free text")


def test_b14_stays_undecided_with_what_live03_kept() -> None:
    """3,940 packets in 10 s is all that remains of B14: no attempts, no replies, no service log."""
    b14 = dos(packets=3940, attempts=None, repeatedSyn=None, evaluable=None, replied=None,
              reverseSeen=False, service=None)  # fmt: skip
    assert (b14.verdict, b14.missing) == ("insufficient", ("attempts",))
    assert b14.values["replyShare"] is None


# --------------------------------------------------------------------------------- 2 DDoS

DDOS = {
    "start": at(0), "seconds": 10, "complete": True, "vantage": "target", "visibleSources": 60,
    "priorContactSources": 0, "unsolicitedPackets": 9000, "allPackets": 9500,
    "topSourcePackets": 300, "sharedAddressPossible": None, "service": DOWN, "declared": None,
}  # fmt: skip


def ddos(**change: Any) -> c.Assessment:
    return availability.assess_ddos(DDOS | change)


def test_ddos_many_new_sources_and_a_service_in_trouble_agree() -> None:
    a = ddos()
    assert a.verdict == "corroborated"
    assert a.values["independentSources"] is None
    assert a.values["sourceCountReliable"] is False


def test_ddos_a_crowd_of_known_visitors_is_named() -> None:
    a = ddos(priorContactSources=50, service=HEALTHY)
    assert a.verdict == "indicator"
    assert "most_sources_known_before" in a.reasons
    assert ddos(service=HEALTHY, declared="broadcast_event").verdict == "expected"
    assert ddos(topSourcePackets=8000).verdict == "nothing_seen"


def test_ddos_one_participant_cannot_judge_the_whole() -> None:
    """The IoT-23 case: the recording was made at one infected sender, not at the target."""
    a = ddos(vantage="participant", visibleSources=1, topSourcePackets=9000)
    assert (a.verdict, a.missing) == ("insufficient", ("view_from_the_target",))
    assert ddos(vantage="unknown").missing == ("known_observation_point",)
    assert ddos(complete=False).missing == ("complete_window",)
    with pytest.raises(c.InputError, match="inconsistent_counts"):
        ddos(priorContactSources=61)


# --------------------------------------------------------------------------------- 4, 12 logins

CLIENT, SERVER, OTHER = t("client"), t("server"), t("server", 2)
ALARM = {"start": at(60), "end": at(120), "service": "ssh", "client": CLIENT, "server": SERVER,
         "connections": 30}  # fmt: skip


def log(*events: tuple[float, str], server: str = SERVER, synced: bool = True,
        end: float = 7200) -> identity.LoginLog:  # fmt: skip
    rows = [{"time": at(s), "service": "ssh", "outcome": o, "client": CLIENT, "server": server}
            for s, o in events]  # fmt: skip
    return identity.read_log({"clockSynced": synced, "covers": {"start": at(0), "end": at(end)},
                              "events": rows})  # fmt: skip


def test_auth_failed_logins_in_the_server_record_support_the_alarm() -> None:
    a = identity.assess_auth(ALARM, log(*[(60 + i, "failed") for i in range(9)], (75, "accepted")))
    assert a.verdict == "corroborated"
    assert (a.values["failed"], a.values["accepted"]) == (9, 1)
    assert "a_login_was_accepted_too" in a.reasons


def test_auth_many_accepted_logins_are_ordinary_use() -> None:
    a = identity.assess_auth(ALARM, log(*[(60 + i, "accepted") for i in range(30)]))
    assert a.verdict == "expected"
    assert identity.assess_auth(ALARM, log((70, "failed"))).reasons == ("few_failed_logins",)
    assert identity.assess_auth(ALARM, log((300, "failed"))).reasons == (
        "connections_without_a_login_result",
    )


def test_auth_without_a_usable_record_there_is_no_label() -> None:
    a = identity.assess_auth(ALARM, None)
    assert (a.verdict, a.missing) == ("insufficient", ("server_login_record",))
    assert a.values["failed"] is None  # not measured, not zero
    assert identity.assess_auth(ALARM, log(synced=False)).missing == ("synchronised_clock",)
    assert identity.assess_auth(ALARM, log(end=90)).missing == ("login_record_for_this_time",)


def test_auth_an_exported_sshd_log_is_read_without_names_or_addresses(tmp_path: Path) -> None:
    path = tmp_path / "auth.log"
    path.write_text(
        "2026-12-01T08:01:00.123456+00:00 box sshd[7]: Failed password for invalid user ayse "
        "from 192.0.2.7 port 4022 ssh2\n"
        "2026-12-01T11:01:05+03:00 box sshd-session[8]: Accepted publickey for ayse from "
        "2001:db8::7 port 4023 ssh2: ED25519 SHA256:abc\n"
        "Dec  1 08:01:07 box sshd[9]: Failed password for root from 192.0.2.7 port 4024 ssh2\n"
        "2026-12-01T08:01:09+00:00 box cron[10]: something else\n",
        encoding="utf-8",
    )
    before = path.read_bytes()
    table, skipped = identity.read_openssh(path, key=b"k" * 32, server=SERVER)
    assert path.read_bytes() == before
    text = json.dumps(table)
    assert "ayse" not in text
    assert "192.0.2.7" not in text
    assert "2001:db8" not in text
    assert [e["outcome"] for e in table["events"]] == ["failed", "accepted"]
    assert dict(skipped) == {"no_zone": 1, "other": 1}
    assert table["clockSynced"] is False  # the log cannot say it; the owner has to
    assert identity.read_log(table).events[1].at - identity.read_log(table).events[0].at < 5
    with pytest.raises(c.InputError, match="no_login_result"):
        identity.read_openssh(_empty(tmp_path), key=b"k" * 32, server=SERVER)


def _empty(folder: Path) -> Path:
    path = folder / "empty.log"
    path.write_text("", encoding="utf-8")
    return path


SCAN = {"start": at(0), "end": at(60), "client": CLIENT, "targets": [SERVER, OTHER]}
KNOWN = [CLIENT, SERVER, OTHER]


def test_lateral_an_accepted_login_after_the_scan_agrees() -> None:
    a = identity.assess_lateral(SCAN, log((200, "failed"), (210, "accepted")), internal=KNOWN)
    assert a.verdict == "corroborated"
    assert identity.assess_lateral(SCAN, log((200, "failed")), internal=KNOWN).reasons == (
        "no_login_accepted",
    )


def test_lateral_announced_maintenance_and_wrong_order_are_not_findings() -> None:
    work = [{"start": at(-600), "end": at(3600), "client": CLIENT}]
    logins = log((210, "accepted"))
    assert identity.assess_lateral(SCAN, logins, internal=KNOWN, maintenance=work).verdict == (
        "expected"
    )
    late = [{"start": at(100), "end": at(3600), "client": CLIENT}]
    assert identity.assess_lateral(SCAN, logins, internal=KNOWN, maintenance=late).verdict == (
        "corroborated"
    )
    before = SCAN | {"start": at(600), "end": at(660)}
    assert identity.assess_lateral(before, logins, internal=KNOWN).verdict == "nothing_seen"
    elsewhere = log((210, "accepted"), server=t("server", 9))
    assert identity.assess_lateral(SCAN, elsewhere, internal=KNOWN).verdict == "nothing_seen"


def test_lateral_one_computer_does_not_see_the_network() -> None:
    a = identity.assess_lateral(SCAN, log((210, "accepted")), internal=[CLIENT])
    assert (a.verdict, a.missing) == ("insufficient", ("view_of_both_devices",))
    assert identity.assess_lateral(SCAN, None, internal=KNOWN).missing == ("server_login_record",)


def test_lateral_window_is_the_main_systems_rule() -> None:
    text = Path("apps/correlator/config/correlation.toml").read_text(encoding="utf-8")
    block = next(b for b in text.split("[[rules]]") if 'id = "recon_to_ssh"' in b)
    assert f"max_gap_seconds = {identity.FOLLOW_SECONDS:g}" in block


# --------------------------------------------------------------------------------- 5, 6 DNS

DNS = {
    "start": at(0), "seconds": 60, "client": CLIENT, "queries": 40, "truncatedNames": 0,
    "responsesSeen": True, "encryptedResolver": False, "nxdomainNames": 0,
    "nxdomainEntropy": None, "searchSuffixMistake": False,
    "suffixes": [{"suffix": t("suffix"), "encodedNames": 30, "distinctNames": 30,
                  "declaredService": None}],
}  # fmt: skip


def dns(**change: Any) -> tuple[c.Assessment, c.Assessment]:
    return names.assess_dns(DNS | change)


def group(**change: Any) -> list[dict[str, Any]]:
    return [DNS["suffixes"][0] | change]  # type: ignore[index]


def test_dns_encoded_names_are_an_anomaly_and_not_a_proven_tunnel() -> None:
    tunnel, dga = dns()
    assert tunnel.verdict == "indicator"
    assert "general_dns_anomaly_not_a_proven_tunnel" in tunnel.reasons
    assert dga.verdict == "nothing_seen"


def test_dns_long_cdn_names_are_ordinary() -> None:
    assert dns(suffixes=group(declaredService="cdn"))[0].verdict == "expected"
    assert dns(suffixes=group(encodedNames=14))[0].verdict == "nothing_seen"


def test_dns_encrypted_or_cut_names_give_no_answer() -> None:
    for change, missing in (
        ({"encryptedResolver": True}, "clear_text_dns"),
        ({"truncatedNames": 21}, "whole_names"),
        ({"queries": 0}, "dns_queries"),
        ({"seconds": 20}, "complete_window"),
    ):
        pair = dns(**change)
        assert all(a.verdict == "insufficient" and missing in a.missing for a in pair)
        assert names.findings(pair) == 0


def test_dga_random_missing_names_have_no_family() -> None:
    _, dga = dns(nxdomainNames=25, nxdomainEntropy=3.6)
    assert dga.verdict == "indicator"
    assert dga.values["family"] is None


def test_dga_a_wrong_search_suffix_and_ordinary_names_are_not_dga() -> None:
    assert dns(nxdomainNames=25, nxdomainEntropy=3.6, searchSuffixMistake=True)[1].verdict == (
        "expected"
    )
    assert dns(nxdomainNames=25, nxdomainEntropy=2.1)[1].reasons == ("names_look_ordinary",)


def test_dga_needs_response_codes_and_variety() -> None:
    assert dns(responsesSeen=False)[1].missing == ("response_codes",)
    assert dns(nxdomainNames=25)[1].missing == ("name_variety",)


def test_one_dns_signal_counts_once() -> None:
    assert names.findings(dns(nxdomainNames=25, nxdomainEntropy=3.6)) == 1


# --------------------------------------------------------------------------------- 7, 8 periodic


def beacon(starts: list[float], declared: str | None = None) -> c.Assessment:
    record = {"client": CLIENT, "peer": t("peer"), "observedSeconds": 900}
    return periodic.assess_beacon(record | {"starts": starts, "declaredService": declared})


def test_beacon_eight_starts_are_seven_intervals() -> None:
    a = beacon([i * 60.0 for i in range(8)])
    assert a.verdict == "indicator"
    assert (a.values["intervals"], a.values["intervalsNeeded"]) == (7, 7)
    assert "regular_is_not_proof_of_control" in a.reasons


def test_beacon_a_declared_update_service_is_ordinary() -> None:
    regular = [i * 60.0 for i in range(12)]
    assert beacon(regular, "update").verdict == "expected"
    assert beacon([0, 9, 80, 95, 300, 340, 600, 601, 880]).verdict == "nothing_seen"


def test_beacon_a_short_session_waits() -> None:
    a = beacon([i * 60.0 for i in range(7)])
    assert (a.verdict, a.missing) == ("insufficient", ("enough_connection_starts",))
    assert (a.values["starts"], a.values["startsNeeded"]) == (7, 8)
    with pytest.raises(c.InputError, match="starts_not_in_order"):
        beacon([60.0, 0.0])


def sign(device: int, source: str, kind: str = "periodic_connection", peer: int = 1,
         start: float = 0) -> dict[str, Any]:  # fmt: skip
    return {"device": t("device", device), "kind": kind, "source": source, "peer": t("peer", peer),
            "start": at(start), "end": at(start + 60)}  # fmt: skip


def test_botnet_devices_and_independent_sources_must_agree() -> None:
    a = periodic.assess_botnet(
        [sign(1, "network_sensor"), sign(2, "resolver_log", "missing_name_burst", start=600)],
        devices_in_view=5,
    )
    assert a.verdict == "corroborated"
    assert a.values["membership"] is None
    assert "membership_needs_endpoint_evidence" in a.reasons


def test_botnet_one_device_or_one_sign_is_never_membership() -> None:
    two = [sign(1, "network_sensor"), sign(1, "endpoint_agent", "endpoint_alert")]
    assert periodic.assess_botnet(two, devices_in_view=5).verdict == "indicator"
    apart = [sign(1, "network_sensor"), sign(2, "resolver_log", start=30 * 3600)]
    assert periodic.assess_botnet(apart, devices_in_view=5).verdict == "indicator"
    peers = [sign(1, "network_sensor"), sign(2, "resolver_log", peer=2)]
    assert periodic.assess_botnet(peers, devices_in_view=5).verdict == "indicator"


def test_botnet_one_computer_or_one_source_gives_no_answer() -> None:
    one = [sign(1, "network_sensor"), sign(2, "network_sensor")]
    assert periodic.assess_botnet(one, devices_in_view=1).missing == ("several_devices",)
    assert periodic.assess_botnet(one, devices_in_view=5).missing == ("second_independent_source",)


# --------------------------------------------------------------------------------- 9 upload

UPLOAD = {"start": at(0), "seconds": 60, "device": t("device"), "peer": t("peer"),
          "peerExternal": True, "outBytes": 40 << 20, "inBytes": 200_000, "bothDirections": True,
          "declared": None}  # fmt: skip


def upload(**change: Any) -> c.Assessment:
    return volume.assess_upload(UPLOAD | change)


def test_upload_a_large_one_sided_transfer_says_nothing_about_content() -> None:
    a = upload()
    assert a.verdict == "indicator"
    assert a.values["contentSeen"] is False
    assert "content_and_permission_unknown" in a.reasons


def test_upload_a_declared_backup_is_ordinary() -> None:
    assert upload(declared="backup").verdict == "expected"
    assert upload(inBytes=30 << 20).verdict == "nothing_seen"
    assert upload(peerExternal=False).verdict == "nothing_seen"


def test_upload_half_a_conversation_and_free_text_are_refused() -> None:
    assert upload(bothDirections=False).missing == ("both_directions",)
    assert upload(inBytes=None).missing == ("both_directions",)
    with pytest.raises(c.InputError, match="unknown_word"):
        upload(declared="photos of my family")


# --------------------------------------------------------------------------------- 10 ARP

GATE, HOST, REAL, SPARE, ODD = t("ip"), t("ip", 2), t("hw"), t("hw", 2), t("hw", 9)
DAY = 86400.0


def owner(when: float, address: str, hardware: str, why: str = "learned") -> dict[str, Any]:
    return {"time": at(when), "address": address, "hardware": hardware,
            "role": "gateway" if address == GATE else "host", "why": why}  # fmt: skip


HISTORY = [owner(-2 * DAY, GATE, REAL), owner(-2 * DAY + 1, HOST, ODD)]


def arp(*rows: dict[str, Any], history: list[dict[str, Any]] = HISTORY) -> c.Assessment:
    return gateway.assess_neighbours([*history, *rows], start=at(0), end=at(3600))


def test_arp_one_device_claims_the_gateway_too() -> None:
    a = arp(owner(100, GATE, ODD, "unknown"))
    assert a.verdict == "corroborated"
    assert "one_device_claims_gateway_and_host" in a.reasons
    quick = arp(owner(100, GATE, REAL), owner(160, GATE, t("hw", 7), "unknown"))
    assert "owners_alternate_quickly" in quick.reasons


def test_arp_dhcp_and_a_known_standby_gateway_are_ordinary() -> None:
    assert arp(owner(100, HOST, t("hw", 5), "dhcp_renewal")).verdict == "expected"
    assert arp(owner(100, GATE, SPARE, "failover")).verdict == "expected"
    known = [*HISTORY, owner(-DAY, GATE, SPARE, "failover"), owner(-DAY / 2, GATE, REAL)]
    assert arp(owner(100, GATE, SPARE, "unknown"), history=known).verdict == "expected"
    assert arp().verdict == "nothing_seen"


def test_arp_without_history_there_is_no_answer() -> None:
    for history in ([], [owner(-60, GATE, REAL)]):
        a = arp(owner(100, GATE, ODD, "unknown"), history=history)
        assert (a.verdict, a.missing) == ("insufficient", ("neighbour_history",))
    with pytest.raises(c.InputError, match="changes_not_in_order"):
        arp(owner(100, GATE, REAL), owner(50, GATE, REAL))


# --------------------------------------------------------------------------------- 11 MITM

CONTEXT: dict[str, list[str]] = {"knownProxyIssuers": [], "networkChanges": []}


def cert(when: float, service: int = 1, **change: Any) -> dict[str, Any]:
    return {"time": at(when), "service": t("svc", service), "issuer": t("ca", 8),
            "previousIssuer": t("ca"), "key": t("key", 8), "previousKey": t("key"),
            "trust": "untrusted", "network": t("net")} | change  # fmt: skip


def mitm(certs: list[dict[str, Any]], neighbours: c.Assessment | None = None,
         changes: tuple[float, ...] = (100,), **context: Any) -> c.Assessment:  # fmt: skip
    seen = neighbours or arp(owner(100, GATE, ODD, "unknown"))
    return gateway.assess_mitm(certs, seen, [at(s) for s in changes], CONTEXT | context)


def test_mitm_certificates_and_gateway_change_together() -> None:
    a = mitm([cert(120), cert(130, 2)])
    assert a.verdict == "corroborated"
    assert "gateway_changed_at_the_same_time" in a.reasons


def test_mitm_renewal_proxy_and_network_change_are_ordinary() -> None:
    quiet = arp()
    renewed = cert(120, issuer=t("ca"), trust="trusted")
    assert mitm([renewed], quiet, ()).verdict == "expected"
    proxy = [cert(120), cert(130, 2)]
    assert mitm(proxy, quiet, (), knownProxyIssuers=[t("ca", 8)]).verdict == "expected"
    moved = cert(120, trust="trusted")
    assert mitm([moved], quiet, (), networkChanges=[at(60)]).verdict == "expected"


def test_mitm_one_change_alone_decides_nothing() -> None:
    assert mitm([cert(120), cert(130, 2)], arp(), ()).reasons == ("one_side_changed_only",)
    same = cert(120, issuer=t("ca"), key=t("key"), trust="trusted")
    assert mitm([same]).reasons == ("gateway_changed_only",)
    assert mitm([cert(5000), cert(5010, 2)]).verdict == "indicator"  # hours apart
    assert mitm([cert(120)]).verdict == "indicator"  # one service only


def test_mitm_without_histories_there_is_no_answer() -> None:
    new = cert(120, previousIssuer=None, previousKey=None)
    assert mitm([new]).missing == ("certificate_history",)
    assert mitm([]).missing == ("certificate_history",)
    blind = arp(history=[])
    assert mitm([cert(120)], blind).missing == ("gateway_history",)


# --------------------------------------------------------------------------------- 13 behaviour


def window(day: int, value: float | None, quality: str = "ok", role: str = "workstation",
           hour: int = 0) -> dict[str, Any]:  # fmt: skip
    return {"start": at(day * DAY + hour * 3600), "role": role, "value": value,
            "quality": quality}  # fmt: skip


PAST = [window(-d, 100.0 + d % 5) for d in range(1, 22)]


def test_behaviour_a_value_far_from_its_own_past_is_only_an_indicator() -> None:
    a = volume.assess_behaviour(PAST, window(0, 900.0))
    assert a.verdict == "indicator"
    assert "different_is_not_harmful" in a.reasons
    base = a.values["baseline"]
    assert base["windows"] == a.values["comparableWindows"] >= volume.MIN_COMPARABLE
    assert base["lowest"] <= base["median"] <= base["highest"]


def test_behaviour_an_ordinary_day_and_another_time_of_day() -> None:
    assert volume.assess_behaviour(PAST, window(0, 103.0)).verdict == "nothing_seen"
    night = volume.assess_behaviour(PAST, window(0, 900.0, hour=12))
    assert night.missing == ("same_time_of_day_and_week",)


def test_behaviour_waits_until_there_is_a_baseline() -> None:
    a = volume.assess_behaviour(PAST[:3], window(0, 900.0))
    assert a.verdict == "insufficient"
    assert a.missing[0] == "two_weeks_of_history"
    assert (a.values["days"], a.values["daysNeeded"]) == (3, 14)
    assert a.values["baseline"] is None
    other = volume.assess_behaviour(PAST, window(0, 900.0, role="camera"))
    assert "two_weeks_of_history" in other.missing  # another role's past does not count
    poor = [window(-d, 100.0, "degraded" if d % 3 == 0 else "ok") for d in range(1, 31)]
    assert "reliable_measurements" in volume.assess_behaviour(poor, window(0, 1.0)).missing
    assert volume.assess_behaviour(PAST, window(0, None)).missing == ("a_reliable_current_value",)
    with pytest.raises(c.InputError, match="history_is_not_older"):
        volume.assess_behaviour([window(1, 5.0)], window(0, 1.0))


def test_behaviour_a_history_without_variation_has_no_scale() -> None:
    flat = [window(-d, 100.0) for d in range(1, 22)]
    assert volume.assess_behaviour(flat, window(0, 100.0)).verdict == "nothing_seen"
    assert volume.assess_behaviour(flat, window(0, 101.0)).missing == ("variation_in_the_history",)
