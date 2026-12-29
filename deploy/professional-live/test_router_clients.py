"""MASTER-12: router answers, all invented after the makers' documentation. No router was asked."""

import json
from pathlib import Path

import network_inventory as ni
import pytest
import router_clients as rc
from test_network_inventory import GATEWAY, A, B, World, devices

OPENWRT = {"assoclist": [{"results": [
    {"mac": A.hex(":").upper(), "signal": -52, "noise": -95, "inactive": 40},
    {"mac": B.hex(":").upper(), "signal": -70, "noise": -95, "inactive": 900},
]}]}  # fmt: skip
MIKROTIK = {
    "registrationTable": [{".id": "*1", "mac-address": A.hex(":").upper(), "interface": "wlan1"}],
    "leases": [
        {".id": "*2", "address": "10.9.0.7", "mac-address": A.hex(":").upper(),
         "host-name": "Ayse-telefon", "status": "bound"},
        {".id": "*3", "address": "10.9.0.8", "mac-address": B.hex(":").upper(), "status": "bound"},
    ],
}  # fmt: skip
FRITZ = {
    "hosts": [
        {"NewMACAddress": A.hex(":").upper(), "NewIPAddress": "10.9.0.7", "NewActive": "1",
         "NewHostName": "Ayse-telefon", "NewInterfaceType": "802.11"},
        {"NewMACAddress": B.hex(":").upper(), "NewIPAddress": "10.9.0.8", "NewActive": "0",
         "NewHostName": "yazici", "NewInterfaceType": "Ethernet"},
        {"NewMACAddress": "", "NewIPAddress": "10.8.0.9", "NewActive": "0", "NewHostName": "vpn"},
    ],
    "numberOfEntries": 3,
}  # fmt: skip


def wrapped(provider, replies, w, complete=True, **over):
    return {
        "schema": rc.SCHEMA, "provider": provider, "exportedAt": ni.iso(w.time),
        "gatewayLinkAddress": GATEWAY.hex(":"), "complete": complete, "replies": replies,
    } | over  # fmt: skip


@pytest.mark.parametrize(
    ("provider", "replies", "total", "listed"),
    [("openwrt-ubus", OPENWRT, 2, 2), ("mikrotik-rest", MIKROTIK, 1, 1),
     ("fritzbox-tr064", FRITZ, 1, 2)],
)  # fmt: skip
def test_a_saved_answer_becomes_a_list_without_names(provider, replies, total, listed):
    w = World().on()
    w.inv.tick()
    body = wrapped(provider, replies, w)
    assert "ayse" not in json.dumps(rc.convert(body)).lower()
    assert w.inv.import_clients(body, "token")[0] == 200
    view = w.look()
    assert view["connectedClients"]["total"] == total
    assert view["counts"]["confirmed"] == total
    assert len(devices(view)) == listed


def test_completeness_is_never_assumed():
    w = World().on()
    w.inv.tick()
    assert (
        w.inv.import_clients(wrapped("openwrt-ubus", OPENWRT, w, complete=False), "token")[0] == 200
    )
    got = w.look()["connectedClients"]
    assert (got["total"], got["reason"]) == (None, "list_incomplete")
    # The FRITZ!Box counts its entries itself; a claim that does not fit is not believed.
    for number in (4, None, "3"):
        replies = FRITZ | {"numberOfEntries": number}
        assert rc.convert(wrapped("fritzbox-tr064", replies, w))["complete"] is False


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"provider": "acme"}, "router_provider_unknown"),
        ({"provider": 3}, "router_provider_unknown"),
        ({"password": "x"}, "router_reply_invalid"),
        ({"replies": {}}, "router_reply_invalid"),
        ({"replies": OPENWRT | {"config": []}}, "router_reply_invalid"),
        ({"replies": {"assoclist": [{"results": [{"mac": "zz"}]}]}}, "router_reply_invalid"),
        ({"replies": {"assoclist": [{"results": "none"}]}}, "router_reply_invalid"),
        ({"complete": "yes"}, "router_reply_invalid"),
        ({"gatewayLinkAddress": A.hex(":")}, "client_list_other_network"),
        ({"exportedAt": "2030-01-01T00:00:00"}, "client_list_time_zone_missing"),
    ],
)
def test_a_doubtful_answer_is_refused_whole(change, code):
    w = World().on()
    w.inv.tick()
    status, answer = w.inv.import_clients(wrapped("openwrt-ubus", OPENWRT, w) | change, "token")
    assert status in (409, 422)
    assert answer == {"error": code}
    assert w.inv.clients is None


def test_a_transport_gets_only_documented_reads_and_its_fault_says_nothing():
    asked = []

    def transport(call):
        asked.append(call)
        if "lease" in call:
            raise OSError("http://admin:geheim@10.9.0.1")
        return MIKROTIK["registrationTable"]

    made = rc.collect("mikrotik-rest", transport, GATEWAY.hex(":"), clock=lambda: 1_800_000_000.0)
    assert asked == list(rc.PROVIDERS["mikrotik-rest"].reads.values())
    assert [c["addresses"] for c in made["clients"]] == [[]]  # leases are optional

    def broken(call):
        raise OSError("http://admin:geheim@10.9.0.1")

    with pytest.raises(rc.RouterReplyError) as told:
        rc.collect("openwrt-ubus", broken, GATEWAY.hex(":"))
    assert str(told.value) == "router_read_failed"


def test_the_module_opens_no_connection_and_claims_no_real_router():
    code = Path(rc.__file__).read_text(encoding="utf-8").split('"""', 2)[2]
    for word in ("socket", "urllib", "http.client", "requests", "subprocess", "open("):
        assert word not in code
    assert {p.verified for p in rc.PROVIDERS.values()} == {"sample_only"}
    for p in rc.PROVIDERS.values():
        assert p.documentation.startswith("https://")
        assert not any(w in " ".join(p.reads.values()).lower() for w in ("set", "post", "delete"))
