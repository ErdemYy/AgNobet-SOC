"""MASTER-12: what a router's own, documented, read-only client list says, as an
``agnobet-client-list-v1``.

One provider per router family: which documented reads it needs and how their answers are
understood. This module opens no connection and holds no password. ``collect`` asks a *transport*
that somebody has to hand over; AğNöbet ships none, so today an answer arrives only as a file that
the administrator saved and gave to the application (``convert``). Reading the router directly
would need the person's permission, a tested transport and a place for the password that is not a
plain file.

**No provider was ever tried with a real router.** The shapes follow the makers' documentation and
are checked with invented answers (``verified`` is ``sample_only``).

Names, signal strengths and everything else in an answer are dropped: a hardware address, the IP
addresses and "connected or not" are all that is taken over."""

import ipaddress
from datetime import UTC, datetime
from typing import NamedTuple

SCHEMA = "agnobet-router-reply-v1"
CLIENT_LIST = "agnobet-client-list-v1"
WIFI, ROUTER = "wifi_clients_of_one_access_point", "clients_of_one_router"
MAX_ROWS = 1024


class RouterReplyError(ValueError):
    pass


def refuse(code="router_reply_invalid"):
    raise RouterReplyError(code)


def rows(value):
    if type(value) is not list or len(value) > MAX_ROWS or any(type(r) is not dict for r in value):
        refuse()
    return value


def hardware(row, field):
    """``aa:bb:cc:dd:ee:ff`` or None for an entry without one, which is no device to speak of."""
    text = row.get(field)
    if text in (None, ""):
        return None
    if type(text) is not str:
        refuse()
    digits = text.replace(":", "").replace("-", "").lower()
    if len(digits) != 12 or any(c not in "0123456789abcdef" for c in digits):
        refuse()
    return ":".join(digits[i : i + 2] for i in range(0, 12, 2))


def address(row, field):
    text = row.get(field)
    if text in (None, ""):
        return []
    try:
        return [str(ipaddress.ip_address(text))]
    except ValueError:
        return refuse()


def flag(value):
    """RouterOS writes true as "true", TR-064 as 1 or "1"."""
    known = {"true": True, "1": True, "false": False, "0": False}
    return known.get(str(value).lower()) if type(value) in (bool, int, str) else None


# ------------------------------------------------------------------------------ the providers
def openwrt(replies):
    """``results`` of ``iwinfo assoclist`` for each radio: stations that are associated now."""
    found = {}
    for reply in rows(replies["assoclist"]):
        for row in rows(reply.get("results")):
            if link := hardware(row, "mac"):
                found[link] = ([], True)
    return found, False  # another radio may exist: only the person knows that all were asked


def mikrotik(replies):
    """The registration table says who is connected; the leases only add IP addresses to it."""
    found = {}
    for row in rows(replies["registrationTable"]):
        if link := hardware(row, "mac-address"):
            found[link] = ([], True)
    for row in rows(replies.get("leases", [])):
        link = hardware(row, "active-mac-address") or hardware(row, "mac-address")
        if link in found:
            found[link][0].extend(address(row, "active-address") or address(row, "address"))
    return found, False


def fritzbox(replies):
    """Every ``GetGenericHostEntry``; complete when there are as many as the router counts."""
    found, entries = {}, rows(replies["hosts"])
    for row in entries:
        active, link = flag(row.get("NewActive")), hardware(row, "NewMACAddress")
        if active is None:
            refuse()
        if link:
            ips, was = found.get(link, ([], False))
            found[link] = ([*ips, *address(row, "NewIPAddress")], was or active)
    said = replies.get("numberOfEntries")
    return found, type(said) is int and said == len(entries)


class Provider(NamedTuple):
    id: str
    name: str
    scope: str
    reads: dict  # reply -> the documented call it comes from; every one only reads
    optional: tuple
    documentation: str
    understand: object
    verified: str = "sample_only"


PROVIDERS = {
    p.id: p
    for p in (
        Provider(
            "openwrt-ubus", "OpenWrt", WIFI,
            {"assoclist": "ubus call iwinfo assoclist"}, (),
            "https://openwrt.org/docs/guide-developer/ubus/iwinfo", openwrt,
        ),
        Provider(
            "mikrotik-rest", "MikroTik RouterOS", WIFI,
            {
                "registrationTable": "GET /rest/interface/wireless/registration-table",
                "leases": "GET /rest/ip/dhcp-server/lease",
            },
            ("leases",), "https://help.mikrotik.com/docs/display/ROS/REST+API", mikrotik,
        ),
        Provider(
            "fritzbox-tr064", "FRITZ!Box", ROUTER,
            {
                "hosts": "urn:dslforum-org:service:Hosts:1#GetGenericHostEntry",
                "numberOfEntries": "urn:dslforum-org:service:Hosts:1#GetHostNumberOfEntries",
            },
            ("numberOfEntries",),
            "https://fritz.com/fileadmin/user_upload/Global/Service/Schnittstellen/hostsSCPD.pdf",
            fritzbox,
        ),
    )
}  # fmt: skip
KEYS = {"schema", "provider", "exportedAt", "gatewayLinkAddress", "complete", "replies"}


def convert(body):
    """A saved answer, wrapped with what the answer does not say itself: when it was read, from
    which router, and whether every radio was asked."""
    if type(body) is not dict or set(body) != KEYS or body["schema"] != SCHEMA:
        refuse()
    provider = PROVIDERS.get(body["provider"]) if type(body["provider"]) is str else None
    if provider is None:
        refuse("router_provider_unknown")
    replies, said = body["replies"], body["complete"]
    needed = set(provider.reads) - set(provider.optional)
    if type(replies) is not dict or type(said) is not bool:
        refuse()
    if not needed <= set(replies) <= set(provider.reads):
        refuse()
    found, whole = provider.understand(replies)
    if provider.id == "fritzbox-tr064":
        said = said and whole  # the router gives the number itself; a claim cannot replace it
    return {
        "schema": CLIENT_LIST,
        "exportedAt": body["exportedAt"],
        "scope": provider.scope,
        "complete": said,
        "gatewayLinkAddress": body["gatewayLinkAddress"],
        "clients": [
            {"linkAddress": link, "addresses": sorted(set(ips))[:16], "kind": "association",
             "connected": connected}
            for link, (ips, connected) in found.items()
        ],
    }  # fmt: skip


def collect(provider_id, transport, gateway, *, complete=False, clock=None):
    """Reads through ``transport(call)``, which gets nothing but the documented calls of the
    provider. The transport signs in and keeps the password; neither passes through here."""
    provider = PROVIDERS.get(provider_id)
    if provider is None:
        refuse("router_provider_unknown")
    now = clock() if clock else datetime.now(UTC).timestamp()
    replies = {}
    for name, call in provider.reads.items():
        try:
            replies[name] = transport(call)
        except Exception as exc:  # its words could hold an address or a password
            if name not in provider.optional:
                raise RouterReplyError("router_read_failed") from exc
    return convert(
        {
            "schema": SCHEMA,
            "provider": provider_id,
            "exportedAt": datetime.fromtimestamp(now, UTC).isoformat(),
            "gatewayLinkAddress": gateway,
            "complete": complete,
            "replies": replies,
        }
    )
