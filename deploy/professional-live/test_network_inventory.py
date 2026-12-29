"""MASTER-07: the device inventory. No test reads this computer's neighbour cache or its network.

Packets are header bytes in memory, the Windows library is a double that fills buffers, addresses
come from private and documentation ranges and hardware addresses from the documentation block
(00-00-5E-00-53-xx) or are locally administered."""

import ctypes
import http.client
import ipaddress
import json
import struct
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import ids_testkit as kit
import live_network as ln
import network_inventory as ni
import pytest
from capture import MAX_DEVICES, Capture
from test_live_network import (  # noqa: F401 - ``server`` is a fixture
    GUID,
    HOST,
    KEY,
    LAB,
    PHYSICAL,
    RAW_NETWORK,
    _audit,
    _run_physical,
    server,
)

T0 = 1_800_000_000.0
GATEWAY = bytes.fromhex("020000000001")  # RAW_NETWORK's gateway
A, B, C = (bytes.fromhex(f"00005e0053{n:02x}") for n in (1, 2, 3))
RANDOM = bytes.fromhex("0a005e005304")  # locally administered bit set
ADAPTER = PHYSICAL | {
    "addresses": frozenset(ipaddress.ip_address(a) for a in (HOST, "2001:db8:1::20")),
    "network": RAW_NETWORK | {"prefixes": [f"{HOST}/24", "2001:db8:1::20/64", "fe80::1/64"]},
}
YES = dict.fromkeys(ni.ACKNOWLEDGEMENTS, True)
ON = {"enabled": True, "sources": list(ni.OPTIONAL), "acknowledgements": YES}


@pytest.fixture(autouse=True)
def no_real_cache(monkeypatch):
    def refuse():
        raise AssertionError("a test must never open the system's neighbour cache")

    monkeypatch.setattr(ni, "_iphlpapi", refuse)


def neighbor(ip, link, state="reachable", router=False):
    return ni.Neighbor(ipaddress.ip_address(ip), link, state, router)


class World:
    """One running physical capture, one fake cache and a clock that the test moves."""

    def __init__(self, source="live"):
        self.time, self.rows, self.refused, self.reads, self.fault = T0, [], None, 0, None
        self.step = 0.0  # how far the wall clock was set, beside the time that passed
        self.cap = cap = Capture()
        cap.network_key = KEY
        with patch("capture.discover", return_value=[ADAPTER, LAB]):
            cap.refresh()
        cap.selected = GUID
        cap.lab = source != "live"
        cap.scopes = ni.Scopes(cap.adapters[0]["prefixes"])
        cap.state, cap.started, cap.started_at = "running", time.monotonic(), T0
        self.inv = ni.Inventory(
            cap.inventory_input,
            lambda: self.refused,
            neighbors=self,
            clock=lambda: self.time + self.step,
            steady=lambda: self.time - T0,
        )

    def read(self, interface):
        assert interface == GUID
        self.reads += 1
        if self.fault:
            raise self.fault
        return list(self.rows), 0

    def packet(self, src, dst, at=None, count=1):
        if ":" in src:
            l4 = struct.pack("!HHIIBBHHH", 1000, 443, 1, 0, 0x50, 16, 9, 0, 0)
            ips = b"".join(ipaddress.ip_address(x).packed for x in (src, dst))
            head = struct.pack("!IHBB", 6 << 28, len(l4), 6, 9)
            f = bytes(12) + b"\x86\xdd" + head + ips + l4
        else:
            f = kit.frame(src, dst, 1000, 443, flags=16)
        for _ in range(count):
            stamp = self.time if at is None else at
            self.cap.observe((stamp, len(f), f), ADAPTER["addresses"], time.monotonic())

    def view(self, role="admin", alive=lambda token: True):
        return self.inv.view(role, self.cap.inventory_session, alive)

    def on(self, *sources):
        code, _ = self.inv.switch(ON | {"sources": list(sources or ni.OPTIONAL)}, "token")
        assert code == 200
        return self

    def look(self, role="admin"):
        self.inv.tick()
        return self.view(role)


def devices(view):
    return view["sections"]["networkDevices"]["items"]


def clients(*rows, exported=T0, complete=True, gateway=GATEWAY, **over):
    return {
        "schema": ni.CLIENT_LIST,
        "exportedAt": datetime.fromtimestamp(exported, UTC).isoformat(),
        "scope": "wifi_clients_of_one_access_point",
        "complete": complete,
        "gatewayLinkAddress": gateway.hex("-"),
        "clients": [
            {
                "linkAddress": link.hex(":"),
                "addresses": list(ips),
                "kind": kind,
                "connected": connected,
            }
            for link, ips, kind, connected in rows
        ],
    } | over


def on_air(link, *ips, connected=True):
    return link, ips, "association", connected


# ---------------------------------------------------------------- what an address is, and is not
@pytest.mark.parametrize(
    ("ip", "scope"),
    [
        ("10.9.0.7", "on_link"),
        ("10.9.0.255", "broadcast"),
        ("10.9.0.0", "broadcast"),
        ("255.255.255.255", "broadcast"),
        ("224.0.0.251", "multicast"),
        ("ff02::fb", "multicast"),
        ("127.0.0.1", "loopback"),
        ("::1", "loopback"),
        ("10.8.0.6", "other_network"),  # a VPN peer: private, yet no neighbour
        ("192.168.1.5", "other_network"),
        ("100.64.0.9", "other_network"),
        ("fd00::5", "other_network"),
        ("169.254.3.3", "on_link"),
        ("fe80::1234", "on_link"),
        ("2001:db8:1::77", "on_link"),
        ("8.8.8.8", "internet"),
        ("2606:4700::1111", "internet"),
    ],
)
def test_every_address_gets_one_scope(ip, scope):
    assert ni.Scopes(["10.9.0.0/24", "2001:db8:1::/64"]).of(ipaddress.ip_address(ip)) == scope


def test_without_prefixes_a_private_address_is_unknown_not_local():
    assert ni.Scopes([]).of(ipaddress.ip_address("10.9.0.7")) == "unknown"
    assert ni.Scopes([]).of(ipaddress.ip_address("8.8.8.8")) == "internet"
    assert ni.Scopes(["10.0.0.2/31"]).of(ipaddress.ip_address("10.0.0.3")) == "on_link"


def test_internet_vpn_and_group_addresses_are_never_devices():
    w = World().on("windows_neighbors")
    for ip in ("8.8.8.8", "10.8.0.6", "224.0.0.251", "10.9.0.255", "10.9.0.7"):
        w.packet(HOST, ip)
    w.rows = [
        neighbor("224.0.0.251", bytes.fromhex("01005e0000fb"), "permanent"),
        neighbor("10.9.0.255", b"\xff" * 6, "permanent"),
        neighbor("10.8.0.6", A),  # listed on this adapter, but outside its network
    ]
    view = w.look()
    parts = {k: s["listed"] for k, s in view["sections"].items()}
    assert parts == {
        "networkDevices": 0,
        "localEndpoints": 1,
        "internetEndpoints": 1,
        "otherNetworks": 1,
    }
    assert view["notDevices"] == {"multicast": 1, "broadcast": 1, "loopback": 0}
    assert view["sources"]["windows_neighbors"]["outsideThisNetwork"] == 1


# ---------------------------------------------------------------- silence is not zero
def test_no_client_is_never_reported_as_zero_connected():
    w = World()
    idle = w.view()
    assert (idle["state"], idle["reason"]) == ("waiting", "no_snapshot_yet")
    assert idle["sections"] is None
    view = w.on().look()
    assert view["sections"]["networkDevices"]["listed"] == 0
    assert view["sections"]["networkDevices"]["complete"] is False
    assert view["connectedClients"]["total"] is None
    assert view["connectedClients"]["reason"] == "no_client_list"
    w.cap.state = "stopped"
    ended = w.view()
    assert (ended["state"], ended["sections"]) == ("idle", None)
    assert ended["connectedClients"] == {"total": None, "reason": "no_capture_session"}


def test_zero_only_from_a_current_and_complete_list():
    w = World().on()
    w.inv.tick()
    assert w.inv.import_clients(clients(), "token")[0] == 200
    assert w.look()["connectedClients"]["total"] == 0
    assert w.view()["connectedClients"]["scope"] == "wifi_clients_of_one_access_point"
    for given, reason in (
        (clients(complete=False), "list_incomplete"),
        (clients((A, ("10.9.0.7",), "dhcp_lease", None)), "leases_are_no_connections"),
    ):
        assert w.inv.import_clients(given, "token")[0] == 200
        got = w.look()["connectedClients"]
        assert (got["total"], got["reason"]) == (None, reason)
    assert w.inv.import_clients(clients(on_air(A, "10.9.0.7")), "token")[0] == 200
    assert w.look()["connectedClients"]["total"] == 1
    w.time += ni.LIST_VALID + 1
    got = w.look()["connectedClients"]
    assert (got["total"], got["reason"]) == (None, "list_expired")


# ---------------------------------------------------------------- joining what belongs together
def test_one_device_with_ipv4_and_ipv6_is_one_item():
    w = World().on("windows_neighbors")
    w.rows = [neighbor("10.9.0.7", A), neighbor("fe80::7", A), neighbor("2001:db8:1::7", A)]
    w.packet("10.9.0.7", HOST, count=3)
    w.packet("2001:db8:1::7", "2001:db8:1::20", count=2)
    (item,) = devices(w.look())
    assert [a["version"] for a in item["addresses"]].count(6) == 2
    assert item["traffic"]["packets"] == 5
    assert item["identity"] == {
        "basis": "hardware_address",
        "randomized": False,
        "ambiguity": None,
        "conflict": None,
    }
    assert item["state"] == "observed_recently"
    assert w.view()["sections"]["localEndpoints"]["listed"] == 0


def test_two_unclear_endpoints_stay_two():
    w = World().on("windows_neighbors")
    w.rows = [neighbor("10.9.0.7", A), neighbor("10.9.0.8", A), neighbor("10.9.0.9", B)]
    items = devices(w.look())
    shared = [i for i in items if i["identity"]["ambiguity"] == "shared_hardware_address"]
    assert (len(items), len(shared)) == (3, 2)
    assert len({i["id"] for i in items}) == 3
    # By traffic alone two addresses are two endpoints, even when they behave alike.
    w = World()
    w.packet("10.9.0.7", HOST)
    w.packet("10.9.0.8", HOST)
    view = w.look()
    assert view["sections"]["networkDevices"]["listed"] == 0
    assert view["sections"]["localEndpoints"]["listed"] == 2


def test_a_reassigned_address_does_not_inherit_the_earlier_traffic():
    w = World().on("windows_neighbors")
    w.rows = [neighbor("10.9.0.7", A)]
    w.packet("10.9.0.7", HOST, count=4)
    (before,) = devices(w.look())
    assert before["traffic"]["packets"] == 4
    w.time += ni.NEIGHBOR_SECONDS
    w.rows = [neighbor("10.9.0.7", B)]
    view = w.look()
    (after,) = devices(view)
    assert after["id"] != before["id"]
    assert (after["traffic"], after["trafficReason"]) == (None, "address_reassigned")
    (endpoint,) = view["sections"]["localEndpoints"]["items"]
    assert endpoint["identity"]["ambiguity"] == "address_reassigned"
    assert "left" not in json.dumps(after)  # no invented departure


def test_a_device_with_a_new_ipv4_address_is_one_device():
    w = World().on("windows_neighbors")
    w.rows = [neighbor("10.9.0.7", A)]
    w.packet("10.9.0.7", HOST, count=2)
    w.look()
    w.time += ni.RECENT_SECONDS + ni.NEIGHBOR_SECONDS
    w.rows = [neighbor("10.9.0.7", A, "stale"), neighbor("10.9.0.23", A)]
    w.packet("10.9.0.23", HOST, count=3)
    view = w.look()
    (item,) = devices(view)
    assert item["addressChanged"] is True
    assert item["identity"]["ambiguity"] is None
    assert item["traffic"]["packets"] == 5  # both addresses were its own all the time
    assert view["counts"] == {
        "unit": "hardware_address", "confirmed": 0, "present": 1, "unclear": 0, "listed": 1,
    }  # fmt: skip


def test_a_repeater_is_not_taken_for_a_device_that_moved():
    w = World().on("windows_neighbors")
    w.rows = [neighbor("10.9.0.7", A), neighbor("10.9.0.8", A)]
    view = w.look()
    assert (len(devices(view)), view["counts"]["listed"]) == (2, 1)
    for rows in (
        [neighbor("10.9.0.7", A, "stale"), neighbor("10.9.0.8", A)],  # two were in use at once
        [neighbor("10.9.0.7", A, "stale"), neighbor("10.9.0.8", A, "stale")],
    ):
        w.time += ni.NEIGHBOR_SECONDS
        w.rows = rows
        assert not any(i["addressChanged"] for i in devices(w.look()))
    # Already there with two addresses at the first reading: which came later is not known.
    w = World().on("windows_neighbors")
    w.rows = [neighbor("10.9.0.7", A, "stale"), neighbor("10.9.0.8", A)]
    view = w.look()
    assert (len(devices(view)), view["counts"]["present"]) == (2, 1)


def test_this_computer_in_the_client_list_is_no_other_device():
    w = World().on()
    w.inv.tick()
    given = clients(on_air(C, HOST), on_air(A, "10.9.0.7"))
    assert w.inv.import_clients(given, "token")[0] == 200
    view = w.look()
    assert view["thisComputer"]["inClientList"] is True
    assert len(devices(view)) == view["counts"]["listed"] == 1
    assert view["connectedClients"]["total"] == 2  # the access point counts this computer too


def test_randomized_addresses_the_gateway_and_static_rows():
    w = World().on("windows_neighbors")
    w.rows = [
        neighbor("10.9.0.1", GATEWAY, router=True),
        neighbor("fe80::1", GATEWAY, router=True),
        neighbor("10.9.0.9", RANDOM, "stale"),
        neighbor("10.9.0.10", C, "permanent"),
        neighbor("10.9.0.11", bytes(6), "incomplete"),
        neighbor("10.9.0.12", B, "unreachable"),
    ]
    view = w.look()
    items = devices(view)
    assert items[0]["roles"] == ["gateway"]
    assert len(items[0]["addresses"]) == 2
    by = {i["stateReason"]: i for i in items}
    assert by["stale"]["identity"]["randomized"] is True
    assert by["stale"]["state"] == by["permanent"]["state"] == "cache_only"
    assert view["sources"]["windows_neighbors"]["unresolved"] == 2
    assert len(items) == 3


def test_contradicting_sources_are_shown_not_settled():
    w = World().on()
    w.rows = [neighbor("10.9.0.7", A)]
    w.packet("10.9.0.7", HOST)
    w.inv.tick()
    told = clients(on_air(B, "10.9.0.7"), on_air(A, connected=False))
    assert w.inv.import_clients(told, "token")[0] == 200
    items = {i["state"]: i for i in devices(w.look())}
    assert items["connected_confirmed"]["identity"]["conflict"] == (
        "address_reported_for_two_devices"
    )
    assert items["connected_confirmed"]["traffic"] is None
    assert items["observed_recently"]["identity"]["conflict"] == "sources_disagree"


# ---------------------------------------------------------------- what each source can say
def test_reachable_is_near_evidence_without_a_moment():
    w = World().on("windows_neighbors")
    w.rows = [neighbor("10.9.0.7", A), neighbor("10.9.0.8", B, "stale")]
    first = {i["stateReason"]: i for i in devices(w.look())}
    assert first["reachable"]["state"] == "observed_recently"
    assert first["stale"]["state"] == "cache_only"
    for i in first.values():
        assert i["lastObservedAt"] is None
        assert i["lastObservedAtReason"] == "source_gives_no_time"
    w.time += ni.NEIGHBOR_SECONDS
    again = {i["stateReason"]: i for i in devices(w.look())}
    assert again["stale"]["evidence"][0]["readAt"] > first["stale"]["evidence"][0]["readAt"]
    assert again["stale"]["lastObservedAt"] is None  # a new reading is no new sighting
    assert again["stale"]["firstListedAt"] == first["stale"]["firstListedAt"]


def test_evidence_grows_old_without_an_invented_departure():
    w = World().on("windows_neighbors")
    w.rows = [neighbor("10.9.0.7", A)]
    w.packet("10.9.0.8", HOST)
    w.look()
    w.fault = ni.InventoryError("read_failed")
    w.time += ni.NEIGHBOR_VALID + 1
    view = w.look()
    (item,) = devices(view)
    assert (item["state"], item["stateReason"]) == ("historical", "reading_expired")
    source = view["sources"]["windows_neighbors"]
    assert (source["state"], source["reason"]) == ("unavailable", "read_failed")
    assert view["sections"]["localEndpoints"]["items"][0]["state"] == "observed_recently"
    w.time += ni.RECENT_SECONDS
    assert w.look()["sections"]["localEndpoints"]["items"][0]["state"] == "historical"


def test_a_listed_client_without_traffic_is_confirmed_only_while_the_list_is_new():
    w = World().on("router_client_list")
    w.inv.tick()
    code, answer = w.inv.import_clients(clients(on_air(A, "10.9.0.7")), "token")
    assert (code, answer["accepted"]) == (200, 1)
    (item,) = devices(w.look())
    assert item["state"] == "connected_confirmed"
    assert (item["traffic"], item["trafficReason"]) == (None, "none_seen_by_this_computer")
    assert item["lastObservedAt"] == datetime.fromtimestamp(T0, UTC).isoformat()
    assert w.reads == 0  # the other source was not opened
    w.time += ni.LIST_VALID + 1
    (item,) = devices(w.look())
    assert (item["state"], item["stateReason"]) == ("historical", "list_expired")


def test_a_lease_is_never_a_connection():
    w = World().on()
    w.inv.tick()
    lease = clients((A, ("10.9.0.7",), "dhcp_lease", None))
    assert w.inv.import_clients(lease, "token")[0] == 200
    (item,) = devices(w.look())
    assert (item["state"], item["stateReason"]) == ("historical", "a_lease_is_no_connection")


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (clients(name="x"), "client_list_invalid"),
        (clients(schema="other"), "client_list_invalid"),
        (clients(complete="yes"), "client_list_invalid"),
        (clients(exportedAt="2027-01-15T08:00:00"), "client_list_time_zone_missing"),
        (clients(exportedAt="yesterday"), "client_list_invalid"),
        (clients(exported=T0 + 60), "client_list_from_the_future"),
        (clients(gateway=C), "client_list_other_network"),
        (clients((A, (), "association", None)), "client_list_invalid"),
        (clients((A, (), "dhcp_lease", True)), "client_list_invalid"),
        (clients((A, ("10.9.0.7x",), "association", True)), "client_list_invalid"),
        (clients((b"\xff" * 6, (), "association", True)), "client_list_invalid"),
        (clients(on_air(A), on_air(A)), "client_list_invalid"),
        (clients(*[on_air(A)] * 257), "client_list_too_large"),
        ([], "client_list_invalid"),
    ],
)
def test_a_doubtful_list_is_refused_whole(body, code):
    w = World().on()
    w.inv.tick()
    assert w.inv.import_clients(body, "token")[1] == {"error": code}
    assert w.inv.clients is None


def test_a_device_name_in_the_list_is_refused():
    body = clients(on_air(A))
    body["clients"][0]["hostname"] = "somebody's phone"
    w = World().on()
    assert w.inv.import_clients(body, "token")[1] == {"error": "client_list_invalid"}


# ---------------------------------------------------------------- limits and clocks
def test_more_than_256_are_cut_off_and_say_so():
    w = World().on("windows_neighbors")
    w.rows = [
        neighbor(f"10.9.0.{n}", b"\x00\x00\x5e\x00\x54" + bytes([n]), "stale")
        for n in range(30, 230)
    ] + [
        neighbor(f"2001:db8:1::{n:x}", b"\x00\x00\x5e\x00\x55" + bytes([n]), "stale")
        for n in range(100, 200)
    ]
    w.rows.append(neighbor("10.9.0.7", A))  # the best evidence comes last
    for n in range(300):
        w.packet(HOST, f"203.0.{n // 200 + 1}.{n % 200 + 1}")
    view = w.look()
    part = view["sections"]["networkDevices"]
    assert (part["listed"], part["shown"], part["left"]) == (301, 256, 45)
    assert part["items"][0]["state"] == "observed_recently"  # what is cut off is the weakest part
    outside = view["sections"]["internetEndpoints"]
    assert outside["tableEvicted"] == view["sources"]["traffic"]["left"] > 0
    assert view["sources"]["traffic"]["listed"] == MAX_DEVICES
    assert len(json.dumps(view)) < 512 * 1024


def test_a_clock_set_back_or_forward_does_not_move_the_evidence():
    w = World()
    w.packet("10.9.0.7", HOST)
    w.look()
    for step in (-3600, 7200):
        w.step = step
        item = w.look()["sections"]["localEndpoints"]["items"][0]
        assert item["state"] == "observed_recently"
    w.step = 0
    w.packet("10.9.0.8", HOST, at=T0 + 900)  # a stamp from the future
    items = w.look()["sections"]["localEndpoints"]["items"]
    late = next(i for i in items if i["stateReason"] == "clock_inconsistent")
    assert late["state"] == "unknown"


# ---------------------------------------------------------------- permission and memory
def test_the_cache_is_read_only_with_permission_and_not_more_often_than_planned():
    w = World()
    w.rows = [neighbor("10.9.0.7", A)]
    view = w.look()
    assert w.reads == 0
    off = view["sources"]["windows_neighbors"]
    assert (off["state"], off["reason"]) == ("off", "not_enabled")
    w.on("windows_neighbors")
    for _ in range(5):
        w.look()
    assert w.reads == 1
    for _ in range(50):
        w.view()
    assert w.reads == 1  # reading the view asks nobody
    w.refused = "authorization_revoked"
    w.time += ni.NEIGHBOR_SECONDS
    view = w.look()
    assert w.reads == 1
    assert devices(view) == []
    blocked = view["sources"]["windows_neighbors"]
    assert (blocked["state"], blocked["reason"]) == ("blocked", "authorization_revoked")


def test_the_isolated_lab_never_reads_the_cache():
    w = World(source="lab_live").on()
    view = w.look()
    assert w.reads == 0
    assert view["sources"]["windows_neighbors"]["reason"] == "isolated_lab"
    assert w.inv.import_clients(clients(), "token")[0] == 409


@pytest.mark.parametrize("end", ["sign_out", "switch_off", "stop", "new_session", "shutdown"])
def test_every_end_clears_the_memory(end):
    w = World().on()
    w.rows = [neighbor("10.9.0.7", A)]
    w.inv.tick()
    w.inv.import_clients(clients(on_air(B, "10.9.0.8")), "token")
    assert len(devices(w.look())) == 2
    if end == "sign_out":
        view = w.view(alive=lambda token: False)
        assert view["access"]["closedBy"] == "sign_in_ended"
        assert view["sections"] is None
    elif end == "switch_off":
        assert w.inv.switch({"enabled": False}, "token")[0] == 200
    elif end == "stop":
        w.cap.state = "stopped"
        assert w.view()["sections"] is None  # at once, before the next step
        w.inv.tick()
    elif end == "new_session":
        w.rows = []
        w.cap.key = b"n" * 32
        assert w.view()["sections"] is None
        assert devices(w.look()) == []
    else:
        w.inv.close()
    inv = w.inv
    assert inv.clients is None
    assert inv.binding == {}
    assert end == "new_session" or (inv.cache, inv.session, inv.key) == (None, None, b"")
    (ended,) = inv.take_ended()
    assert (ended["devices"], ended["localEndpoints"]) == (2, 0)
    assert set(ended) == {"reason", "devices", "localEndpoints", "sources"}


def test_a_reading_that_outlives_its_permission_is_dropped():
    w = World().on("windows_neighbors")
    inside, go = threading.Event(), threading.Event()

    class Slow:
        def read(self, interface):
            inside.set()
            go.wait(5)
            return [neighbor("10.9.0.7", A)], 0

    w.inv.neighbors = Slow()
    thread = threading.Thread(target=w.inv.tick)
    thread.start()
    assert inside.wait(5)
    begun = time.monotonic()
    assert w.view()["sections"] is None  # a reader never waits for the system
    w.inv.switch({"enabled": False}, "token")
    assert time.monotonic() - begun < 0.5
    go.set()
    thread.join(5)
    assert w.inv.cache is None
    assert w.inv.snapshot is None


def test_reading_and_closing_at_the_same_time():
    w = World().on("windows_neighbors")
    w.rows = [neighbor("10.9.0.7", A)]
    w.look()
    faults, done = [], threading.Event()

    def reader():
        while not done.is_set():
            try:
                view = w.view()
                if view["state"] == "ready" and view["sections"] is None:
                    faults.append("empty")
            except Exception as exc:  # collected: any fault in a reader fails the test
                faults.append(repr(exc))

    threads = [threading.Thread(target=reader) for _ in range(4)]
    for t in threads:
        t.start()
    for _ in range(60):
        w.inv.tick()
        w.inv.switch({"enabled": False}, "token")
        w.on("windows_neighbors")
    w.inv.close()
    done.set()
    for t in threads:
        t.join(5)
    assert faults == []


def test_an_old_snapshot_is_not_served():
    w = World()
    w.look()
    w.time += ni.SNAPSHOT_VALID + 1  # the thread that makes snapshots has stopped
    view = w.view()
    assert (view["state"], view["reason"]) == ("unavailable", "snapshot_expired")
    assert view["sections"] is None


def test_the_analyst_gets_counts_and_nothing_to_follow():
    w = World().on()
    w.rows = [neighbor("10.9.0.7", A)]
    w.packet("10.9.0.8", HOST)
    view = w.look("analyst")
    assert view["restricted"] is True
    assert view["sections"]["networkDevices"]["listed"] == 1
    assert all(s["items"] is None for s in view["sections"].values())
    assert view["thisComputer"] is None
    assert "tag" not in json.dumps(view)


def test_no_address_hardware_address_or_guid_leaves():
    w = World().on()
    w.rows = [neighbor("10.9.0.7", A), neighbor("fe80::7", A), neighbor("10.9.0.1", GATEWAY)]
    w.packet("10.9.0.7", HOST)
    w.inv.tick()
    w.inv.import_clients(clients(on_air(B, "10.9.0.8")), "token")
    text = json.dumps(w.look()).lower()
    for raw in (A, B, GATEWAY):
        for sep in ("", ":", "-"):
            assert (raw.hex(sep) if sep else raw.hex()) not in text
    for word in ("10.9.0", "fe80", "2001:db8", "home-test", GUID.lower()):
        assert word not in text
    held = repr((w.inv.cache, w.inv.clients, w.inv.binding, w.inv.first))
    assert "10.9.0" not in held
    assert repr(A)[2:-1] not in held
    # Another session gives the same device another name.
    other = World().on("windows_neighbors")
    other.rows = w.rows
    assert {i["id"] for i in devices(other.look())}.isdisjoint(i["id"] for i in devices(w.view()))


@pytest.mark.parametrize(
    "body",
    [
        None,
        {},
        {"enabled": 1},
        {"enabled": True},
        ON | {"sources": []},
        ON | {"sources": ["traffic"]},
        ON | {"sources": "windows_neighbors"},
        ON | {"extra": 1},
        ON | {"acknowledgements": YES | {"householdInformed": False}},
        ON | {"acknowledgements": {}},
        {"enabled": False, "sources": []},
    ],
)
def test_the_switch_needs_every_acknowledgement(body):
    w = World()
    assert w.inv.switch(body, "token")[0] == 422
    assert w.inv.access() == {"enabled": False, "sources": []}


# ---------------------------------------------------------------- the Windows call, with a double
class FakeApi:
    LUID = 0x0006_0080_0000_0000

    def __init__(self, rows, code=0):
        self.code, self.freed, self.families = code, 0, []
        data = struct.pack("<I4x", len(rows)) + b"".join(rows)
        self.buffer = ctypes.create_string_buffer(data, len(data))

    def ConvertInterfaceGuidToLuid(self, guid, luid):  # noqa: N802 - the system's own name
        if bytes(guid._obj.data) != UUID(GUID).bytes_le:
            return 87
        luid._obj.value = self.LUID
        return 0

    def GetIpNetTable2(self, family, out):  # noqa: N802
        self.families.append(family)
        if self.code == 0:
            out._obj.contents = ni._Table.from_buffer(self.buffer)
        return self.code

    def FreeMibTable(self, table):  # noqa: N802
        self.freed += 1


def row(ip, link, state, luid=FakeApi.LUID, flags=0):
    """MIB_IPNET_ROW2 byte by byte, written from the SDK header and not with the reader's class."""
    ip = ipaddress.ip_address(ip)
    if ip.version == 4:
        address = struct.pack("<HH", 2, 0) + ip.packed + bytes(20)
    else:
        address = struct.pack("<HHI", 23, 0, 0) + ip.packed + bytes(4)
    return (
        address
        + struct.pack("<IQ", 5, luid)
        + link.ljust(32, b"\0")
        + struct.pack("<Ii", len(link), state)
        + struct.pack("<B3xI", flags, 1234)
    )


def test_the_windows_reader_keeps_only_the_authorized_adapter():
    rows = [
        row("10.9.0.7", A, 5),
        row("fe80::7", A, 4, flags=1),
        row("172.16.0.9", B, 5, luid=77),  # another adapter
        row("10.9.0.8", b"", 1),
        row("10.9.0.9", C, 9),  # a state this version does not know
    ]
    assert len(rows[0]) == ctypes.sizeof(ni._Row) == 88
    api = FakeApi(rows)
    found, left = ni.WindowsNeighbors(lambda: api).read(GUID)
    assert [(str(n.ip), n.link, n.state, n.router) for n in found] == [
        ("10.9.0.7", A, "reachable", False),
        ("fe80::7", A, "stale", True),
        ("10.9.0.8", b"", "incomplete", False),
    ]
    assert (left, api.freed, api.families) == (0, 1, [ni.AF_UNSPEC])


@pytest.mark.parametrize(("code", "want"), [(1168, []), (5, "read_failed"), (8, "read_failed")])
def test_an_empty_or_refused_cache_is_told_apart(code, want):
    reader = ni.WindowsNeighbors(lambda: FakeApi([], code))
    if want == []:
        assert reader.read(GUID) == ([], 0)
        return
    with pytest.raises(ni.InventoryError, match=want):
        reader.read(GUID)


def test_the_windows_reader_is_bounded_and_fails_closed(monkeypatch):
    monkeypatch.setattr(ni, "MAX_NEIGHBORS", 3)
    api = FakeApi([row(f"10.9.0.{n}", A, 4) for n in range(1, 9)])
    found, left = ni.WindowsNeighbors(lambda: api).read(GUID)
    assert (len(found), left) == (3, 5)
    monkeypatch.setattr(ni, "MAX_TABLE", 4)
    with pytest.raises(ni.InventoryError, match="table_too_large"):
        ni.WindowsNeighbors(lambda: api).read(GUID)
    assert api.freed == 2
    other = "00000000-0000-4000-8000-000000000000"
    with pytest.raises(ni.InventoryError, match="adapter_unknown"):
        ni.WindowsNeighbors(lambda: api).read(other)
    with pytest.raises(ni.InventoryError, match="adapter_unknown"):
        ni.WindowsNeighbors(lambda: api).read("not a guid")

    def missing():
        raise OSError

    with pytest.raises(ni.InventoryError, match="api_unavailable"):
        ni.WindowsNeighbors(missing).read(GUID)


def test_the_source_names_no_call_that_could_ask_the_network():
    text = Path(ni.__file__).read_text(encoding="utf-8")
    code = text.split('"""', 2)[2]
    for word in ("SendARP", "socket", "subprocess", "FlushIpNetTable", "getaddrinfo", "urllib"):
        assert word not in code
    assert code.count("ResolveIpNetEntry2") == 1  # only the sentence that says it is not used
    assert "NotifyIpInterfaceChange" not in code


# ---------------------------------------------------------------- the API
PATH = "/api/v1/network/inventory"


def physical(srv, req, login, monkeypatch, rows=()):
    """A physical capture with a dumpcap double and a fake cache."""
    auth, _, admin, csrf = _run_physical(srv, req, login, monkeypatch)

    class Fake:
        reads = 0

        def read(self, interface):
            self.reads += 1
            return list(rows), 0

    srv.inventory.neighbors = Fake()
    deadline = time.monotonic() + 5
    while srv.capture.packets == 0 and time.monotonic() < deadline:
        time.sleep(0.01)
    return auth, admin, csrf


def test_the_route_is_read_only_role_bound_and_off_by_default(server):  # noqa: F811
    srv, req, login, *_ = server
    assert req("GET", PATH)[0] == 401
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    for cookie, role in ((admin, "admin"), (analyst, "analyst")):
        code, view, _ = req("GET", PATH, cookie=cookie)
        assert code == 200
        assert (view["contract"], view["role"]) == (ni.CONTRACT, role)
        assert view["access"]["enabled"] is False
        assert (view["state"], view["sections"]) == ("idle", None)
    assert srv.capture.status()["state"] == "idle"
    switch = PATH + "/switch"
    assert req("POST", switch, ON, analyst, analyst_csrf)[0] == 403
    assert req("POST", switch, ON, admin)[0] == 403  # CSRF missing
    assert req("POST", switch, ON, admin, csrf, origin="https://evil.example")[0] == 403
    assert req("POST", switch, {"enabled": True}, admin, csrf)[0] == 422
    assert req("POST", PATH, ON, admin, csrf)[0] not in (200, 204)
    assert req("POST", PATH + "/client-list", clients(), analyst, analyst_csrf)[0] == 403
    code, answer, _ = req("POST", PATH + "/client-list", clients(), admin, csrf)
    assert (code, answer) == (409, {"error": "source_not_enabled"})
    outcomes = [(e["action"], e["outcome"]) for e in srv.soc.audit_entries]
    assert ("inventory.enable", "denied") in outcomes
    assert ("inventory.client_list", "denied") in outcomes


def test_reads_are_rate_limited(server):  # noqa: F811
    srv, req, login, *_ = server
    cookie, _ = login("analyst")
    srv.studio.rate = ln.RateLimiter(capacity=2, rate=0.001)
    assert [req("GET", PATH, cookie=cookie)[0] for _ in range(3)] == [200, 200, 429]


@pytest.mark.parametrize("end", ["logout", "revoke", "setting_off", "demote", "roam"])
def test_every_lost_right_empties_the_answer_and_the_memory(server, monkeypatch, end):  # noqa: F811
    srv, req, login, *_ = server
    try:
        auth, admin, csrf = physical(
            srv, req, login, monkeypatch, [neighbor("10.9.0.7", A, "stale")]
        )
        srv.inventory_step()
        assert srv.inventory.neighbors.reads == 0  # a running capture alone opens nothing
        assert req("POST", PATH + "/switch", ON, admin, csrf)[0] == 200
        srv.inventory_step()
        analyst, _ = login("analyst")
        view = req("GET", PATH, cookie=admin)[1]
        assert [i["state"] for i in devices(view)] == ["cache_only"]
        assert view["sources"]["windows_neighbors"]["state"] == "ok"
        assert req("GET", PATH, cookie=analyst)[1]["sections"]["networkDevices"]["items"] is None
        if end == "logout":
            assert req("POST", "/api/v1/auth/logout", {}, admin, csrf)[0] == 204
        elif end == "revoke":
            path = f"/api/v1/live/authorizations/{auth['id']}/revoke"
            assert req("POST", path, {}, admin, csrf)[0] == 200
        elif end == "setting_off":
            path = "/api/v1/live/settings/physical"
            assert req("POST", path, {"enabled": False}, admin, csrf)[0] == 200
        elif end == "demote":
            with srv.lock:
                srv.sessions.clear()  # what a changed role does to the sessions of the account
            analyst, _ = login("analyst")
        else:
            moved = ln.network_identity(RAW_NETWORK | {"name": "cafe"}, GUID, KEY)
            monkeypatch.setattr(srv.capture, "current_network", lambda interface: moved)
            srv.network_checked = -1e18
            assert srv.live_guard() == "network_changed"
        view = req("GET", PATH, cookie=analyst)[1]
        assert view["sections"] is None
        srv.inventory_step()
        assert srv.inventory.cache is None
        ended = _audit(srv, "inventory.ended")
        assert len(ended) == 1
        assert ended[0]["details"]["devices"] == 1
        text = json.dumps([e for e in srv.soc.audit_entries if "inventory" in e["action"]])
        assert "10.9.0" not in text
        assert "5e00" not in text.lower()
    finally:
        patch.stopall()
        srv.capture.stop("test_done")


def test_a_client_list_travels_through_the_route_and_a_hung_cache_stops_nobody(
    server,  # noqa: F811
    monkeypatch,
):
    srv, req, login, *_ = server
    go = threading.Event()
    try:
        _, admin, csrf = physical(srv, req, login, monkeypatch)
        assert req("POST", PATH + "/switch", ON, admin, csrf)[0] == 200
        now = time.time()
        body = clients(on_air(A, "10.9.0.7"), exported=now)
        code, answer, _ = req("POST", PATH + "/client-list", body, admin, csrf)
        assert (code, answer["accepted"]) == (200, 1)
        srv.inventory_step()
        view = req("GET", PATH, cookie=admin)[1]
        assert view["connectedClients"]["total"] == 1
        assert [i["state"] for i in devices(view)] == ["connected_confirmed"]

        class Hung:
            def read(self, interface):
                go.wait(20)
                return [], 0

        srv.inventory.neighbors, srv.inventory.cache_due = Hung(), 0.0
        thread = threading.Thread(target=srv.inventory_step, daemon=True)
        thread.start()
        begun = time.monotonic()
        assert req("GET", PATH, cookie=admin)[0] == 200
        srv.capture.stop("user_stopped")
        assert srv.capture.status()["state"] == "stopped"
        assert req("GET", PATH, cookie=admin)[1]["state"] == "idle"
        assert time.monotonic() - begun < 3
    finally:
        go.set()
        patch.stopall()
        srv.capture.stop("test_done")


def test_v1_views_keep_their_fields(server, monkeypatch):  # noqa: F811
    srv, req, login, *_ = server
    try:
        _, admin, _ = physical(srv, req, login, monkeypatch)
        view = req("GET", "/api/v1/live/connections", cookie=admin)[1]["devices"]
        assert set(view["items"][0]) == {
            "tag",
            "role",
            "addressClass",
            "version",
            "packets",
            "bytes",
            "lastSeen",
        }
        snapshot = req("GET", "/api/v1/live/snapshot", cookie=admin)[1]
        assert "scope" not in json.dumps(snapshot["devices"])
        for word in ("prefixes", "gatewayTag", "10.9.0"):
            assert word not in json.dumps(snapshot)
        assert "prefixes" not in json.dumps(srv.capture.status())
    finally:
        patch.stopall()
        srv.capture.stop("test_done")


def test_http_methods_other_than_get_change_nothing(server):  # noqa: F811
    srv, *_ = server
    port = srv.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("DELETE", PATH, headers={"Host": f"127.0.0.1:{port}"})
    assert conn.getresponse().status in (404, 405, 501)
    conn.close()
    assert srv.inventory.access()["enabled"] is False


# ------------------------------------------------------------------------- the two DEMO answers
def _demo():
    import sys

    root = Path(__file__).resolve().parents[2]
    if str(root / "scripts") not in sys.path:
        sys.path.insert(0, str(root / "scripts"))
    import inventory_examples

    return root / "docs" / "evidence" / "master-07", inventory_examples


def test_the_demo_answers_are_what_the_product_code_gives_and_say_demo():
    folder, demo = _demo()
    for name, answer in demo.examples().items():
        assert json.loads((folder / name).read_text(encoding="utf-8")) == answer
        assert (answer["demo"], answer["label"]) == (True, "DEMO")
        text = json.dumps(answer)
        for private in ("192.0.2.", "2001:db8", "8.8.8.8", "00:00:5e", "00005e", "demo-key"):
            assert private not in text


def test_the_demo_device_memory_is_what_the_product_code_gives():
    _, demo = _demo()
    answer = demo.remembered()
    assert json.loads(demo.MEMORY.read_text(encoding="utf-8")) == answer
    assert sorted(i["review"] for i in answer["items"]).count("new") == 1
    text = json.dumps(answer)
    for private in ("192.0.2.", "2001:db8", "8.8.8.8", "00:00:5e", "00005e", "demo-key"):
        assert private not in text


def test_the_demo_answers_show_one_device_per_kind_of_evidence():
    _, demo = _demo()
    mixed, expired = demo.examples().values()
    states = mixed["sections"]["networkDevices"]["byState"]
    assert states == {"connected_confirmed": 1, "observed_recently": 2, "cache_only": 1}
    assert mixed["connectedClients"]["total"] == 1
    assert expired["connectedClients"]["total"] is None  # expired is unknown, never zero
    assert set(expired["sections"]["networkDevices"]["byState"]) == {"historical"}


def test_nothing_of_the_product_reads_the_demo_answers():
    here = Path(__file__).parent
    for path in here.glob("*.py"):
        if not path.name.startswith("test_"):
            assert "inventory-demo" not in path.read_text(encoding="utf-8"), path.name
            assert "inventory_examples" not in path.read_text(encoding="utf-8"), path.name
