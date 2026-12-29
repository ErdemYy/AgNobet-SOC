"""MASTER-12B: how this computer is connected right now: Wi-Fi, cable, mobile, a phone's hotspot, a
VPN, and when that changed.

Read from Windows' own list of adapters (``GetAdaptersAddresses``) and its routing table
(``GetBestInterface``, which looks a route up and sends nothing). No packet leaves, no name is
resolved, no Wi-Fi name is asked for. It runs only while somebody looks at the page or a network is
being monitored.

What Windows states (the kind of adapter) is told apart from what is only likely (a hotspot known by
its usual address, a VPN known by its driver's name). A VPN that hides behind an unknown driver, or
runs in the router, is not seen: "no VPN seen" is never "no VPN"."""

import ctypes
import ipaddress
import threading
import time
from collections import deque
from typing import NamedTuple

from network_inventory import SNAPSHOT_VALID, iso

READ_SECONDS = 5
WATCHED_SECONDS = 60  # how long one look at the page keeps the reading going
STEADY = 2  # readings in a row before a change counts: roaming flickers
HISTORY = 20
MAX_ADAPTERS = 64

# ipifcons.h, ifdef.h, iptypes.h (Windows SDK 10.0.26100)
ETHERNET, PPP, LOOPBACK, PROP_VIRTUAL, WIFI, TUNNEL = 6, 23, 24, 53, 71, 131
MOBILE = (243, 244)
TRANSITION_TUNNELS = (11, 13, 14, 15)  # 6to4, ISATAP, Teredo, IP-HTTPS: Windows' own, no VPN
IF_UP = 1
FLAGS = 0x0002 | 0x0004 | 0x0008 | 0x0080  # no anycast, multicast or DNS servers; with gateways
BUFFER_OVERFLOW, NO_DATA = 111, 232
AF_INET, AF_INET6 = 2, 23
ROUTE_PROBE = "192.0.2.1"  # documentation address: only looked up in the routing table

VPN_WORDS = (
    "vpn", "wireguard", "wintun", "tailscale", "zerotier", "openvpn", "tap-windows", "tap-win",
    "nordlynx", "anyconnect", "cisco secure client", "globalprotect", "pangp", "fortinet",
    "juniper", "pulse secure", "check point", "softether", "cloudflare warp", "netbird", "hamachi",
)  # fmt: skip
VIRTUAL_WORDS = (
    "hyper-v", "vethernet", "virtualbox", "vmware", "wsl", "docker", "virtual switch", "npcap",
    "loopback",
)  # fmt: skip
TETHER_WORDS = ("remote ndis", "apple mobile device ethernet", "usb tether")
# What a phone or Windows hands out by default when it shares its connection. A person can give a
# router the same range, so this is a likelihood and not a proof.
HOTSPOTS = {
    "172.20.10.1": "iphone",
    "192.168.43.1": "android",
    "192.168.137.1": "windows",
}


class WatchError(ValueError):
    pass


class _SocketAddress(ctypes.Structure):
    _fields_ = (("address", ctypes.c_void_p), ("length", ctypes.c_int32))


class _Unicast(ctypes.Structure):
    _fields_ = (
        ("length", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("next", ctypes.c_void_p),
        ("address", _SocketAddress), ("prefix_origin", ctypes.c_int32),
        ("suffix_origin", ctypes.c_int32), ("dad_state", ctypes.c_int32),
        ("valid", ctypes.c_uint32), ("preferred", ctypes.c_uint32), ("lease", ctypes.c_uint32),
        ("prefix_length", ctypes.c_uint8),
    )  # fmt: skip


class _Gateway(ctypes.Structure):
    _fields_ = (
        ("length", ctypes.c_uint32), ("reserved", ctypes.c_uint32), ("next", ctypes.c_void_p),
        ("address", _SocketAddress),
    )  # fmt: skip


class _Adapter(ctypes.Structure):
    """IP_ADAPTER_ADDRESSES_LH up to TunnelType."""

    _fields_ = (
        ("length", ctypes.c_uint32), ("index", ctypes.c_uint32), ("next", ctypes.c_void_p),
        ("name", ctypes.c_char_p), ("unicast", ctypes.c_void_p), ("anycast", ctypes.c_void_p),
        ("multicast", ctypes.c_void_p), ("dns", ctypes.c_void_p), ("suffix", ctypes.c_wchar_p),
        ("description", ctypes.c_wchar_p), ("friendly", ctypes.c_wchar_p),
        ("physical", ctypes.c_uint8 * 8), ("physical_length", ctypes.c_uint32),
        ("flags", ctypes.c_uint32), ("mtu", ctypes.c_uint32), ("type", ctypes.c_uint32),
        ("status", ctypes.c_int32), ("index6", ctypes.c_uint32), ("zones", ctypes.c_uint32 * 16),
        ("prefix", ctypes.c_void_p), ("sent", ctypes.c_uint64), ("received", ctypes.c_uint64),
        ("wins", ctypes.c_void_p), ("gateway", ctypes.c_void_p), ("metric4", ctypes.c_uint32),
        ("metric6", ctypes.c_uint32), ("luid", ctypes.c_uint64), ("dhcp4", _SocketAddress),
        ("compartment", ctypes.c_uint32), ("network", ctypes.c_uint32 * 4),
        ("connection", ctypes.c_int32), ("tunnel", ctypes.c_int32),
    )  # fmt: skip


def _iphlpapi():
    """The system library with the two documented calls; replaced as a whole in tests."""
    api = ctypes.WinDLL("iphlpapi.dll", winmode=0x800)  # System32 only
    api.GetAdaptersAddresses.argtypes = (
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_uint32),
    )  # fmt: skip
    api.GetAdaptersAddresses.restype = ctypes.c_uint32
    api.GetBestInterface.argtypes = (ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32))
    api.GetBestInterface.restype = ctypes.c_uint32
    return api


class Adapter(NamedTuple):
    guid: str
    index: int
    type: int
    tunnel: int
    description: str
    name: str
    addresses: tuple  # ip_interface
    gateways: tuple  # ip_address


def _ip(sockaddr):
    """The address of one SOCKET_ADDRESS, or None for a family that is not looked at."""
    if not sockaddr.address or sockaddr.length < 16:
        return None
    raw = ctypes.string_at(sockaddr.address, min(sockaddr.length, 28))
    family = int.from_bytes(raw[:2], "little")
    if family == AF_INET:
        return ipaddress.IPv4Address(raw[4:8])
    if family == AF_INET6 and len(raw) >= 24:
        return ipaddress.IPv6Address(raw[8:24])
    return None


def _chain(first, kind, limit):
    while first and limit:
        row = kind.from_address(first)
        yield row
        first, limit = row.next, limit - 1


class WindowsAdapters:
    """The adapters that are up, and which of them the way to the internet leads through."""

    def __init__(self, load=None):
        self.load, self.api = load or (lambda: _iphlpapi()), None

    def read(self):
        """``(adapters, index of the adapter with the default route or None)``"""
        try:
            self.api = self.api or self.load()
        except (AttributeError, OSError) as exc:
            raise WatchError("api_unavailable") from exc
        size = ctypes.c_uint32(16 * 1024)
        for _ in range(3):  # the list can grow between two calls
            buffer = ctypes.create_string_buffer(size.value)
            code = self.api.GetAdaptersAddresses(0, FLAGS, None, buffer, ctypes.byref(size))
            if code != BUFFER_OVERFLOW:
                break
            if size.value > 4 * 1024 * 1024:
                raise WatchError("table_too_large")
        if code == NO_DATA:
            return [], None
        if code:
            raise WatchError("read_failed")
        out = []
        for row in _chain(ctypes.addressof(buffer), _Adapter, 4 * MAX_ADAPTERS):
            if row.length < ctypes.sizeof(_Adapter):
                raise WatchError("read_failed")  # not the structure this code was written for
            if row.status == IF_UP and row.type != LOOPBACK and len(out) < MAX_ADAPTERS:
                out.append(self._adapter(row))
        best = ctypes.c_uint32()
        number = int.from_bytes(ipaddress.IPv4Address(ROUTE_PROBE).packed, "little")
        found = self.api.GetBestInterface(number, ctypes.byref(best)) == 0
        return out, best.value if found else None

    @staticmethod
    def _adapter(row):
        own, ways = [], []
        for u in _chain(row.unicast, _Unicast, 64):
            ip = _ip(u.address)
            if ip is not None and u.prefix_length <= ip.max_prefixlen:
                own.append(ipaddress.ip_interface(f"{ip}/{u.prefix_length}"))
        for g in _chain(row.gateway, _Gateway, 16):
            ip = _ip(g.address)
            if ip is not None and not ip.is_unspecified:
                ways.append(ip)
        return Adapter(
            (row.name or b"").decode("ascii", "replace").strip("{}").upper(),
            row.index or row.index6, row.type, row.tunnel, row.description or "",
            row.friendly or "", tuple(own), tuple(ways),
        )  # fmt: skip


# ------------------------------------------------------------------------------- what it means
def medium(a):
    """``(kind of link, how sure)``. ``stated``: Windows says so. ``likely``: read from a name."""
    words = f"{a.description} {a.name}".lower()
    if a.type in (PPP, PROP_VIRTUAL, TUNNEL):
        if a.type == TUNNEL and a.tunnel in TRANSITION_TUNNELS:
            return "virtual", "stated"
        return "vpn", "likely"  # a dial-up line can look the same
    if any(w in words for w in VPN_WORDS):
        return "vpn", "likely"
    if any(w in words for w in VIRTUAL_WORDS):
        return "virtual", "likely"
    if a.type in MOBILE:
        return "mobile", "stated"
    if a.type == WIFI:
        return "wifi", "stated"
    if a.type == ETHERNET:
        return ("bluetooth", "likely") if "bluetooth" in words else ("ethernet", "stated")
    return "other", "stated"


def shares(a):
    """This computer gives its own connection to others (Windows' mobile hotspot)."""
    return not a.gateways and any(str(i.ip) == "192.168.137.1" for i in a.addresses)


def hotspot(a, kind):
    """Why the network of this adapter is probably a phone's or a computer's hotspot, or None."""
    if any(w in a.description.lower() for w in TETHER_WORDS):
        return "usb"
    if kind == "bluetooth":
        return "bluetooth"
    if kind != "wifi":
        return None
    return next((HOTSPOTS[str(g)] for g in a.gateways if str(g) in HOTSPOTS), None)


def describe(adapters, best):
    links, tunnels, route = [], [], None
    for a in adapters:
        kind, sure = medium(a)
        if a.index == best:
            route = kind
        if kind == "virtual":
            continue
        if kind == "vpn":
            if any(not i.ip.is_link_local for i in a.addresses):  # an idle tunnel has no address
                tunnels.append(a)
            continue
        own = [i for i in a.addresses if not i.ip.is_link_local]
        if not own and not a.gateways:
            continue
        links.append(
            {
                "guid": a.guid,
                "name": a.name,
                "medium": kind,
                "mediumBasis": sure,
                "hotspot": hotspot(a, kind),
                "sharing": shares(a),
                "gateway": bool(a.gateways),
                "ipv4": any(i.version == 4 for i in own),
                "ipv6": any(i.version == 6 for i in own),
                "internet": a.index == best,
                "ways": frozenset(g for g in a.gateways if g.version == 4) or frozenset(a.gateways),
                "nets": frozenset(str(i.network) for i in own if i.version == 4),
            }
        )
    links.sort(key=lambda x: (not x["internet"], not x["gateway"], x["name"]))
    return {
        "links": links,
        # all: the way to the internet leads through it; part: it is on, but not for everything.
        "vpn": None if not tunnels else "all" if route == "vpn" else "part",
        "route": route,
    }


def picture(now):
    """What has to stay the same for "nothing changed". IPv6 is left out: its prefixes rotate."""
    links = [x for x in now["links"] if not x["sharing"]]
    return (
        frozenset((x["guid"], x["medium"], x["ways"], x["nets"]) for x in links if x["gateway"]),
        now["vpn"],
    )


class NetworkWatch:
    """``tick`` runs on one thread; ``view`` and ``gateways`` may be asked from any."""

    def __init__(self, adapters=None, clock=time.time, steady=time.monotonic):
        self.adapters = WindowsAdapters() if adapters is None else adapters
        self.clock, self.steady = clock, steady
        self.lock = threading.Lock()
        self.now, self.error, self.read_at = None, None, None
        self.due, self.until = 0.0, None
        self.settled, self.next, self.times = None, None, 0
        self.changes = deque(maxlen=HISTORY)

    def tick(self, busy=False):
        """One reading every few seconds, only while it is needed."""
        now = self.steady()
        if not busy and (self.until is None or now > self.until):
            with self.lock:  # a gap: what comes later is no change that was watched
                self.settled = self.next = None
            return
        if now < self.due:
            return
        self.due = now + READ_SECONDS
        try:
            found, error = describe(*self.adapters.read()), None
        except WatchError as exc:
            found, error = None, str(exc)
        except Exception:  # a fault of the reading is its own state, never the inventory's
            found, error = None, "read_failed"
        with self.lock:
            self.error = error
            if found is None:
                return
            self.now, self.read_at = found, now
            self._compare(picture(found))

    def _compare(self, seen):
        if self.settled is None:
            self.settled, self.next = seen, None
            return
        if seen == self.settled:
            self.next = None
            return
        if seen != self.next:
            self.next, self.times = seen, 1
            return
        self.times += 1
        if self.times < STEADY:
            return
        (before, vpn_before), (after, vpn_after) = self.settled, seen
        if before != after:
            what = "offline" if not after else "online" if not before else "network_changed"
            self.changes.append((self.clock(), what))
        if vpn_before != vpn_after:
            what = "vpn_off" if vpn_after is None else "vpn_on" if vpn_before is None \
                else "vpn_changed"  # fmt: skip
            self.changes.append((self.clock(), what))
        self.settled, self.next = seen, None

    def gateways(self, interface):
        """The way out of one adapter, read now: a set of addresses, empty when it has none or is
        not connected, or None when Windows gave no answer."""
        try:
            adapters, _ = self.adapters.read()
        except Exception:  # not known is not "changed"
            return None
        a = next((a for a in adapters if a.guid == interface.strip("{}").upper()), None)
        return frozenset(a.gateways) if a else frozenset()

    def link(self, interface):
        """Kind of link and likely hotspot of one adapter, from the last reading."""
        with self.lock:
            links = self.now["links"] if self.now else ()
        x = next((x for x in links if x["guid"] == str(interface).upper()), None)
        return {"medium": x["medium"], "hotspot": x["hotspot"]} if x else None

    def view(self, role, watched=None):
        """No address, adapter identity or gateway leaves. An analyst gets no adapter names."""
        now = self.steady()
        self.until = now + WATCHED_SECONDS
        with self.lock:
            fresh = self.read_at is not None and now - self.read_at <= READ_SECONDS + SNAPSHOT_VALID
            state = "ok" if fresh else "unavailable" if self.error else "waiting"
            out = {
                "state": state,
                "reason": None if fresh else self.error or "not_read_yet",
                "readAt": iso(self.clock() - (now - self.read_at)) if fresh else None,
                "links": None,
                "vpn": None,
                "changes": [{"at": iso(at), "what": what} for at, what in reversed(self.changes)],
            }
            if not fresh:
                return out
            hide = ("guid", "ways", "nets") if role == "admin" else ("guid", "ways", "nets", "name")
            out["links"] = [
                {k: v for k, v in x.items() if k not in hide}
                | {"watched": watched is not None and x["guid"] == str(watched).upper()}
                for x in self.now["links"]
            ]
            out["vpn"] = {"seen": self.now["vpn"] is not None, "carries": self.now["vpn"]}
            return out
