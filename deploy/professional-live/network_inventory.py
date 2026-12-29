"""MASTER-07: which local devices can be shown, and on what evidence (``agnobet.inventory.v1``).

Three sources, each with its own permission, health and limits:

* ``traffic``            addresses in the running capture's own table, covered by its consent
* ``windows_neighbors``  the neighbour cache Windows already keeps, for the authorized adapter only
* ``router_client_list`` a client list the administrator exported and handed over, read-only

Nothing here sends a packet, resolves a name, scans or signs in anywhere. A snapshot is made by a
thread of its own while an authorized capture runs; a request only reads the last one. Addresses and
hardware addresses become tags keyed to the capture session before anything is kept, so nothing can
be followed from one session to the next. An address is not a device, a missing answer is not zero,
and a cache entry is not a connection: every item carries its evidence and what it does not say."""

import ctypes
import hashlib
import hmac
import ipaddress
import threading
import time
from collections import Counter
from datetime import UTC, datetime
from typing import NamedTuple

import device_kinds
import router_clients

CONTRACT = "agnobet.inventory.v1"
CLIENT_LIST = "agnobet-client-list-v1"
OPTIONAL = ("windows_neighbors", "router_client_list")
SOURCES = ("traffic", *OPTIONAL)
ACKNOWLEDGEMENTS = ("ownOrPermittedNetwork", "householdInformed", "readOnlyNoScan")
MAX_ITEMS = 256  # per section
MAX_NEIGHBORS = 1024  # rows of the authorized adapter kept from one reading
MAX_TABLE = 65_536  # rows looked at in one reading
MAX_CLIENTS = 256
MAX_LIST_BYTES = 64 * 1024
RECENT_SECONDS = 60  # traffic: "spoke within the last minute"
NEIGHBOR_SECONDS = 10  # how often the cache is read
NEIGHBOR_VALID = 30  # how long one reading may be shown as current
LIST_VALID = 120  # how long an exported list may speak about "now"
SNAPSHOT_VALID = 10  # a snapshot older than this is not served
CLOCK_TOLERANCE = 5
PRINTER_SECONDS = 60
# Hardware addresses that a standard gives to every router pair (VRRP, HSRP): the same in many
# networks, so such a gateway alone does not say which network this is.
SHARED_GATEWAYS = ("00005e0001", "00005e0002", "00000c07ac", "00000c9ff")
ACTIVE = ("starting", "running")
STATES = ("connected_confirmed", "observed_recently", "cache_only", "historical", "unknown")


class InventoryError(ValueError):
    pass


# ------------------------------------------------------------------------------- address scopes
class Scopes:
    """Where an address belongs, seen from one adapter. Decided once for each new address."""

    def __init__(self, prefixes):
        self.nets = {4: [], 6: []}
        for text in prefixes or ():
            net = ipaddress.ip_network(text)
            self.nets[net.version].append(
                (int(net.network_address), int(net.netmask), int(net.broadcast_address))
            )

    def of(self, ip):
        if ip.is_loopback or ip.is_unspecified:
            return "loopback"
        if ip.is_multicast:
            return "multicast"
        number = int(ip)
        if ip.version == 4 and number == 0xFFFFFFFF:
            return "broadcast"
        for base, mask, last in self.nets[ip.version]:
            if number & mask == base:
                # The two ends of a real IPv4 subnet are no host; a /31 or /32 has no such ends.
                ends = ip.version == 4 and last - base > 1 and number in (base, last)
                return "broadcast" if ends else "on_link"
        if ip.is_link_local:
            return "on_link"
        if not self.nets[ip.version]:
            return "internet" if ip.is_global else "unknown"
        # A private address outside this network is a VPN, another subnet or a remote site.
        return "internet" if ip.is_global else "other_network"


NOT_DEVICES = ("multicast", "broadcast", "loopback")


# ------------------------------------------------------------------- source 2: the Windows cache
class Neighbor(NamedTuple):
    ip: object
    link: bytes
    state: str
    router: bool


NEIGHBOR_STATES = (
    "unreachable",
    "incomplete",
    "probe",
    "delay",
    "stale",
    "reachable",
    "permanent",
)
AF_UNSPEC, AF_INET, AF_INET6 = 0, 2, 23
ERROR_NOT_FOUND = 1168


class _Row(ctypes.Structure):
    """MIB_IPNET_ROW2 (netioapi.h): 88 bytes. The address union is kept as raw bytes."""

    _fields_ = (
        ("address", ctypes.c_uint32 * 7),
        ("index", ctypes.c_uint32),
        ("luid", ctypes.c_uint64),
        ("link", ctypes.c_ubyte * 32),
        ("link_length", ctypes.c_uint32),
        ("state", ctypes.c_int32),
        ("flags", ctypes.c_ubyte),
        ("reachability", ctypes.c_uint32),
    )


class _Table(ctypes.Structure):
    _fields_ = (("count", ctypes.c_uint32), ("rows", _Row * 1))


class _Guid(ctypes.Structure):
    _fields_ = (("data", ctypes.c_ubyte * 16),)


def _iphlpapi():
    """The system library with the three documented calls; replaced as a whole in tests."""
    api = ctypes.WinDLL("iphlpapi.dll", winmode=0x800)  # System32 only
    api.ConvertInterfaceGuidToLuid.argtypes = (
        ctypes.POINTER(_Guid),
        ctypes.POINTER(ctypes.c_uint64),
    )
    api.ConvertInterfaceGuidToLuid.restype = ctypes.c_uint32
    api.GetIpNetTable2.argtypes = (ctypes.c_uint16, ctypes.POINTER(ctypes.POINTER(_Table)))
    api.GetIpNetTable2.restype = ctypes.c_uint32
    api.FreeMibTable.argtypes = (ctypes.c_void_p,)
    api.FreeMibTable.restype = None
    return api


class WindowsNeighbors:
    """``GetIpNetTable2``: a copy of the cache. It never asks the network to fill a gap in it
    (``ResolveIpNetEntry2`` would, and is not used)."""

    id = "windows_neighbors"

    def __init__(self, load=None):
        self.load, self.api = load or (lambda: _iphlpapi()), None

    def read(self, interface):
        """``(rows of this adapter, rows left out)``. Rows of other adapters are not looked into."""
        from uuid import UUID

        try:
            self.api = self.api or self.load()
            guid = _Guid.from_buffer_copy(UUID(interface).bytes_le)
        except (AttributeError, OSError) as exc:
            raise InventoryError("api_unavailable") from exc
        except ValueError as exc:
            raise InventoryError("adapter_unknown") from exc
        luid = ctypes.c_uint64()
        if self.api.ConvertInterfaceGuidToLuid(ctypes.byref(guid), ctypes.byref(luid)):
            raise InventoryError("adapter_unknown")
        table = ctypes.POINTER(_Table)()
        code = self.api.GetIpNetTable2(AF_UNSPEC, ctypes.byref(table))
        if code == ERROR_NOT_FOUND:
            return [], 0
        if code or not table:
            raise InventoryError("read_failed")
        try:
            count = table.contents.count
            if count > MAX_TABLE:
                raise InventoryError("table_too_large")
            rows = (_Row * count).from_address(
                ctypes.addressof(table.contents) + _Table.rows.offset
            )
            out, left = [], 0
            for row in rows:
                if row.luid != luid.value:
                    continue
                found = self._row(row)
                if found is None:
                    continue
                if len(out) >= MAX_NEIGHBORS:
                    left += 1
                else:
                    out.append(found)
            return out, left
        finally:
            self.api.FreeMibTable(table)

    @staticmethod
    def _row(row):
        raw = bytes(row.address)
        family = int.from_bytes(raw[:2], "little")
        if family == AF_INET:
            ip = ipaddress.IPv4Address(raw[4:8])
        elif family == AF_INET6:
            ip = ipaddress.IPv6Address(raw[8:24])
        else:
            return None
        if not 0 <= row.state < len(NEIGHBOR_STATES):
            return None
        link = bytes(row.link)[: row.link_length] if row.link_length <= 32 else b""
        return Neighbor(ip, link, NEIGHBOR_STATES[row.state], bool(row.flags & 1))


# ------------------------------------------------------------------- source 3: an exported list
class ClientList(NamedTuple):
    exported: float
    scope: str
    complete: bool
    gateway: bytes
    clients: tuple


LIST_SCOPES = ("wifi_clients_of_one_access_point", "clients_of_one_router")
LIST_KEYS = {"schema", "exportedAt", "scope", "complete", "gatewayLinkAddress", "clients"}
CLIENT_KEYS = {"linkAddress", "addresses", "kind", "connected"}
OPTIONAL_CLIENT_KEYS = {"deviceKind"}  # what the maker of the list says the device is


def link_address(text):
    if not isinstance(text, str):
        raise InventoryError("client_list_invalid")
    digits = text.replace(":", "").replace("-", "")
    try:
        raw = bytes.fromhex(digits)
    except ValueError as exc:
        raise InventoryError("client_list_invalid") from exc
    if len(digits) != 12 or not usable_link(raw):
        raise InventoryError("client_list_invalid")
    return raw


def usable_link(raw):
    """A hardware address of one station: no group address and not all zero."""
    return len(raw) == 6 and any(raw) and not raw[0] & 1


def read_client_list(data):
    """AğNöbet's own exchange format; no router brand is claimed to produce it. Unknown fields are
    refused, so a device name can never be carried along by accident."""
    if type(data) is not dict or set(data) != LIST_KEYS or data["schema"] != CLIENT_LIST:
        raise InventoryError("client_list_invalid")
    if data["scope"] not in LIST_SCOPES or type(data["complete"]) is not bool:
        raise InventoryError("client_list_invalid")
    if type(data["clients"]) is not list:
        raise InventoryError("client_list_invalid")
    if len(data["clients"]) > MAX_CLIENTS:
        raise InventoryError("client_list_too_large")
    try:
        exported = datetime.fromisoformat(data["exportedAt"])
    except (TypeError, ValueError) as exc:
        raise InventoryError("client_list_invalid") from exc
    if exported.tzinfo is None:
        raise InventoryError("client_list_time_zone_missing")
    clients, seen = [], set()
    for row in data["clients"]:
        if (
            type(row) is not dict
            or not CLIENT_KEYS <= set(row) <= CLIENT_KEYS | OPTIONAL_CLIENT_KEYS
        ):
            raise InventoryError("client_list_invalid")
        said = row.get("deviceKind")
        if said is not None and said not in device_kinds.KINDS:
            raise InventoryError("client_list_invalid")
        link, kind, connected = link_address(row["linkAddress"]), row["kind"], row["connected"]
        # A lease says which address was handed out, never that somebody is connected.
        if (kind, type(connected)) not in (("association", bool), ("dhcp_lease", type(None))):
            raise InventoryError("client_list_invalid")
        if type(row["addresses"]) is not list or len(row["addresses"]) > 16:
            raise InventoryError("client_list_invalid")
        try:
            ips = tuple(ipaddress.ip_address(a) for a in row["addresses"] if type(a) is str)
        except ValueError as exc:
            raise InventoryError("client_list_invalid") from exc
        if len(ips) != len(row["addresses"]) or (link, kind) in seen:
            raise InventoryError("client_list_invalid")
        seen.add((link, kind))
        clients.append((link, ips, kind, connected, said))
    return ClientList(
        exported.timestamp(),
        data["scope"],
        data["complete"],
        link_address(data["gatewayLinkAddress"]),
        tuple(clients),
    )


# ------------------------------------------------------------------------------- the inventory
def iso(stamp):
    return None if stamp is None else datetime.fromtimestamp(stamp, UTC).isoformat()


def source(state, reason=None, **more):
    return {
        "state": state,
        "reason": reason,
        "readAt": None,
        "validUntil": None,
        "scope": None,
        "unit": None,
        "complete": False,
        "listed": None,
        "left": None,
    } | more


class Inventory:
    """Permission, readings and the last snapshot. ``tick`` runs on one thread; ``view`` reads.

    ``observe`` is ``Capture.inventory_input``: what the running capture shows the inventory.
    ``permit`` gives a reason why nothing may be read about its network right now, or None."""

    def __init__(self, observe, permit, *, neighbors=None, clock=time.time, steady=time.monotonic,
                 marker=None, gateways=None, makers=None, printers=None):  # fmt: skip
        self.observe, self.permit = observe, permit
        self.neighbors = WindowsNeighbors() if neighbors is None else neighbors
        self.clock, self.steady = clock, steady
        self.lock = threading.Lock()
        self.owner, self.wanted = None, frozenset()
        self.closed_by = None
        self.generation = 0
        # MASTER-12: turns a hardware address into the device memory's keyed mark, never shown.
        self.marker = marker
        # MASTER-12B: which way out the adapter has right now (``NetworkWatch.gateways``), who made
        # a hardware address, and which printers Windows knows. Each may be missing.
        self.gateways, self.makers, self.printers = gateways, makers, printers
        self.ended = []  # anonymous counts of sessions that ended, for the audit
        self._forget()

    # --------------------------------------------------------------- memory and permission
    def _forget(self):
        """Everything learned about a network, gone. The caller holds the lock (or is __init__)."""
        self.generation += 1
        self.session = self.snapshot = self.scopes = self.gateway_of = self.gateway_tag = None
        self.key = b""
        self.offset = 0.0  # wall clock minus steady clock when the session began
        self.cache = None  # (rows as tags, rows left out, steady time of the reading)
        self.cache_error, self.cache_due = None, 0.0
        self.binding = {}  # address tag -> (link tag, changed)
        self.clients = None  # (ClientList as tags, session)
        self.first = {}  # link tag -> session time of the first reading that listed it
        self.since = {}  # address tag -> number of the reading that first listed it
        self.shared = set()  # link tags seen answering for two IPv4 addresses at once
        self.marks = {}  # link tag -> mark of the device memory
        self.readings = dict.fromkeys(OPTIONAL, 0)
        self.left_network = (
            False  # another gateway answers: nothing read now belongs to the session
        )
        self.shared_gateway = False
        self.made_by = {}  # link tag -> maker or None
        self.served = {}  # address tag -> kinds whose services this computer used there
        self.printer_tags, self.printers_due = frozenset(), 0.0
        self.sighted = []  # the devices of the last snapshot, with marks; for the memory only

    def switch(self, body, token):
        """``{"enabled": true, "sources": [...], "acknowledgements": {...}}`` or
        ``{"enabled": false}``. Opens the two optional sources for this sign-in only."""
        if type(body) is not dict or type(body.get("enabled")) is not bool:
            return 422, {"error": "invalid_input"}
        if not body["enabled"]:
            if set(body) != {"enabled"}:
                return 422, {"error": "invalid_input"}
            self._close("switched_off")
            return 200, self.access()
        wanted, said = body.get("sources"), body.get("acknowledgements")
        if (
            set(body) != {"enabled", "sources", "acknowledgements"}
            or type(wanted) is not list
            or not wanted
            or any(w not in OPTIONAL for w in wanted)
        ):
            return 422, {"error": "invalid_input"}
        if (
            type(said) is not dict
            or set(said) != set(ACKNOWLEDGEMENTS)
            or any(said[a] is not True for a in ACKNOWLEDGEMENTS)
        ):
            return 422, {"error": "acknowledgement_required", "required": list(ACKNOWLEDGEMENTS)}
        with self.lock:
            self._forget()
            self.owner, self.wanted, self.closed_by = token, frozenset(wanted), None
        if self.makers is not None:
            self.makers.prepare()
        return 200, self.access()

    def access(self):
        with self.lock:
            return {"enabled": self.owner is not None, "sources": sorted(self.wanted)}

    def _close(self, why):
        with self.lock:
            if self.owner is not None:
                self.closed_by = why
                self._note(why)
            self.owner, self.wanted = None, frozenset()
            self._forget()

    def signed_out(self, alive):
        if self.owner is not None and not alive(self.owner):
            self._close("sign_in_ended")

    def close(self):
        self._close("server_shutdown")

    def import_clients(self, body, token):
        """One exported list, kept in memory for this capture session. A saved answer of a router
        that ``router_clients`` knows is turned into such a list first."""
        try:
            if type(body) is dict and body.get("schema") == router_clients.SCHEMA:
                body = router_clients.convert(body)
            given = read_client_list(body)
        except (InventoryError, router_clients.RouterReplyError) as exc:
            return 422, {"error": str(exc)}
        seen, refused = self.observe(), self.permit()
        with self.lock:
            if self.owner is None or token != self.owner:
                return 409, {"error": "source_not_enabled"}
            if "router_client_list" not in self.wanted:
                return 409, {"error": "source_not_enabled"}
            if seen is None or seen["state"] not in ACTIVE or seen["source"] != "live":
                return 409, {"error": "no_authorized_session"}
            if refused is not None:
                return 409, {"error": refused}
            if self.session != seen["session"]:
                self._begin(seen)
            if self.left_network:
                return 409, {"error": "network_changed"}
            if given.exported > self._now() + CLOCK_TOLERANCE:
                return 422, {"error": "client_list_from_the_future"}
            if seen["gatewayTag"] is None or not hmac.compare_digest(
                seen["gateway"](given.gateway), seen["gatewayTag"]
            ):
                # The gateway is the only proof that the list speaks about this very network.
                return 409, {"error": "client_list_other_network"}
            self._judge_gateway(given.gateway)
            self.clients = given._replace(
                gateway=b"",
                clients=tuple(
                    (self._link(link), tuple(self._entry(ip) for ip in ips), kind, connected, said)
                    for link, ips, kind, connected, said in given.clients
                ),
            )
            self.readings["router_client_list"] += given.complete
            return 200, {"accepted": len(given.clients), "exportedAt": iso(given.exported)}

    # --------------------------------------------------------------- the lifecycle thread
    def _begin(self, seen):
        self._forget()
        self.session = seen["session"]
        self.key, self.scopes = seen["key"], seen["scopes"]
        self.gateway_of, self.gateway_tag = seen["gateway"], seen["gatewayTag"]
        self.offset = self.clock() - self.steady()

    def _now(self):
        """Session time: starts at the wall clock and then only moves forward."""
        return self.steady() + self.offset

    def _link(self, raw):
        """(tag, randomized)"""
        tag = hmac.new(self.key, b"link|" + raw, hashlib.sha256).hexdigest()[:12]
        if self.marker is not None and tag not in self.marks:
            self.marks[tag] = self.marker(raw)
        if self.makers is not None and self.made_by.get(tag) is None:
            self.made_by[tag] = self.makers.name(raw)
        return tag, bool(raw[0] & 2)

    def _entry(self, ip):
        """(tag, version, scope); the tag is the one the capture's own table uses."""
        tag = hmac.new(self.key, ip.packed, hashlib.sha256).hexdigest()[:8]
        return tag, ip.version, self.scopes.of(ip) if self.scopes else "unknown"

    def tick(self):
        """One step: end, begin or go on."""
        seen = self.observe()
        with self.lock:
            if seen is None or seen["state"] not in ACTIVE:
                if self.session is not None:
                    self._note("capture_ended")
                    self._forget()
                return
            if self.session != seen["session"]:
                self._note("capture_ended")
                self._begin(seen)
            reading = "windows_neighbors" in self.wanted and seen["source"] == "live"
            generation = self.generation
            due = self.steady() >= self.cache_due
        refused = None
        if reading:
            refused = self.permit()
            if refused is None and due:
                self._read(seen["interface"], generation)
        with self.lock:
            if self.generation != generation:
                return  # the right ended while the cache was read: nothing of it stays
            if refused is not None:
                self.cache, self.cache_error, self.first = None, refused, {}
                self.binding, self.cache_due = {}, 0.0
                self.since, self.shared, self.marks = {}, set(), {}
                self.made_by, self.printer_tags, self.printers_due = {}, frozenset(), 0.0
            for tag, kind in seen.get("services", ()):
                self.served.setdefault(tag, set()).add(kind)
            self.snapshot = self._build(seen)

    def _read(self, interface, generation):
        """The only place that touches the system; no lock is held meanwhile."""
        error = rows = None
        left = 0
        try:
            rows, left = self.neighbors.read(interface)
        except InventoryError as exc:
            error = str(exc)
        except Exception:  # a provider's fault is its own state, never the inventory's end
            error = "read_failed"
        # Asked after the cache: rows of a network that was just joined always meet its gateway.
        ways = self.gateways(interface) if error is None and self.gateways else None
        known = None
        if error is None and self.printers is not None and self.steady() >= self.printers_due:
            known = self.printers()
        with self.lock:
            if self.generation != generation:
                return
            self.cache_due = self.steady() + NEIGHBOR_SECONDS
            self.cache_error = error or self._other_network(rows, ways)
            if self.cache_error is not None:
                return  # the older reading stays until it is no longer valid
            if known is not None:
                self.printers_due = self.steady() + PRINTER_SECONDS
                self.printer_tags = frozenset(self._entry(ip)[0] for ip in known)
            kept, unresolved = [], 0
            for n in rows:
                entry = self._entry(n.ip)
                if entry[2] in NOT_DEVICES:
                    continue
                if n.state in ("unreachable", "incomplete") or not usable_link(n.link):
                    unresolved += 1  # a question without an answer is no device
                    continue
                kept.append((entry, self._link(n.link), n.state, n.router, self.gateway(n.link)))
            now = self._now()
            self.readings["windows_neighbors"] += 1
            number, live = self.readings["windows_neighbors"], Counter()
            for entry, (link, _), state, *_ in kept:
                live[link] += entry[1] == 4 and state == "reachable"
                before = self.binding.get(entry[0])
                changed = before is not None and (before[0] != link or before[1])
                if changed:  # the services belonged to whoever had the address before
                    self.served.pop(entry[0], None)
                self.binding[entry[0]] = (link, changed)
                self.first.setdefault(link, now)
                self.since.setdefault(entry[0], number)
            self.shared |= {link for link, n in live.items() if n > 1}
            if len(self.binding) > 4 * MAX_NEIGHBORS:
                self.binding.clear()
                self.since.clear()
                self.made_by.clear()
                self.served.clear()
            if len(self.marks) > 4 * MAX_NEIGHBORS:
                listed = {link for _, (link, _), *_ in kept}
                listed |= {link for (link, _), *_ in self.clients.clients if self.clients}
                self.marks = {k: v for k, v in self.marks.items() if k in listed}
            if len(self.first) > 4 * MAX_NEIGHBORS:
                self.first.clear()
            self.cache = (kept, left, unresolved, self.steady())

    def _other_network(self, rows, ways):
        """MASTER-12B: why this reading does not belong to the session's network, or None. Between
        leaving a network and the end of the capture the cache already fills with the next one."""
        if ways is None or self.gateway_tag is None:
            return None
        if not ways:
            return "adapter_offline"
        ways = {w for w in ways if w.version == 4} or ways  # the session's gateway is the IPv4 one
        found = [n.link for n in rows if n.ip in ways and usable_link(n.link)
                 and n.state not in ("unreachable", "incomplete")]  # fmt: skip
        mine = next((raw for raw in found if self.gateway(raw)), None)
        if mine is not None:
            self.left_network = False
            self._judge_gateway(mine)
            return None
        if not found:
            return "network_not_confirmed"
        self.left_network = True
        self.cache = self.clients = None
        self.binding, self.since, self.first, self.shared = {}, {}, {}, set()
        self.marks, self.made_by, self.served = {}, {}, {}
        return "network_changed"

    def _judge_gateway(self, raw):
        self.shared_gateway = self.shared_gateway or raw.hex().startswith(SHARED_GATEWAYS)

    def network(self):
        """The keyed name of this network for the memory. A gateway address that many networks share
        is told apart by the network's own IPv4 range as well."""
        if self.gateway_tag is None or not self.shared_gateway or self.scopes is None:
            return self.gateway_tag
        return "|".join(
            [self.gateway_tag, *(f"{b}/{m}" for b, m, _ in sorted(self.scopes.nets[4]))]
        )

    def gateway(self, raw):
        tag = self.gateway_tag
        return tag is not None and hmac.compare_digest(self.gateway_of(raw), tag)

    # --------------------------------------------------------------- one snapshot
    def _build(self, seen):
        now = self._now()
        fresh = self.cache is not None and self.steady() - self.cache[3] <= NEIGHBOR_VALID
        endpoints = {}
        for d in seen["devices"]:
            endpoints[d["tag"][-8:]] = d
        own = {self._entry(ip)[0]: ip.version for ip in seen["addresses"]}
        rows = [r for r in self.cache[0] if r[0][0] not in own] if self.cache else []
        read_at = self.cache[3] + self.offset if self.cache else None
        off_link = sum(r[0][2] != "on_link" for r in rows)
        items, used, links, own_client = self._devices(
            [r for r in rows if r[0][2] == "on_link"], endpoints, read_at, fresh, now, own
        )
        self.sighted = [self._sighted(i, link) for i, link in zip(items, links, strict=True)]
        parts = {"localEndpoints": [], "internetEndpoints": [], "otherNetworks": []}
        apart, unknown = Counter(), 0
        for tag, d in endpoints.items():
            if d["role"] == "local" or tag in used:
                continue
            scope = d["scope"] or "unknown"
            if scope in NOT_DEVICES:
                apart[scope] += 1
                continue
            name = {"on_link": "localEndpoints", "other_network": "otherNetworks"}.get(scope)
            if scope == "unknown":
                unknown += 1
                name = "otherNetworks"
            parts[name or "internetEndpoints"].append(self._endpoint(tag, d, scope, now))
        spoke = [d for d in endpoints.values() if d["role"] == "local"]
        this = {
            "id": "this-computer",
            "roles": ["this_computer"],
            "addresses": [
                {"tag": t, "version": v, "scope": "on_link"} for t, v in sorted(own.items())
            ],
            "evidence": [{"source": "own_adapter", "state": None, "readAt": iso(now)}],
            "traffic": traffic(spoke) if spoke else None,
            "trafficReason": None if spoke else "no_packet_yet",
            "inClientList": own_client,
        }
        evicted = seen["evicted"]
        return {
            "at": now,
            "madeAt": self.steady(),
            "session": {"id": self.session, "source": seen["source"], "startedAt": iso(seen["at"])},
            "sources": self._sources(seen, now, read_at, fresh, len(endpoints), off_link),
            "connectedClients": self._connected(now),
            "counts": counts(items, links),
            "onlyGateway": self._only_gateway(items, fresh),
            "thisComputer": this,
            "sections": {
                "networkDevices": section(items, "one_hardware_address_or_client_record"),
                **{k: section(v, "address", evicted) for k, v in parts.items()},
            },
            "notDevices": {k: apart[k] for k in NOT_DEVICES},
            "addressesOfUnknownScope": unknown,
        }

    def _only_gateway(self, items, fresh):
        """After some readings Windows still knows nobody but the gateway. That is so on an empty
        network, and also where the access point keeps its devices apart (guest networks)."""
        if not fresh or self.readings["windows_neighbors"] < 6 or self.clients is not None:
            return None
        return bool(items) and all("gateway" in i["roles"] for i in items)

    def sightings(self):
        """MASTER-12, for the device memory: who opened the sources, which network this is and what
        is on it, as marks. None while nothing is observed under somebody's permission."""
        with self.lock:
            made = self.snapshot
            if made is None or self.owner is None or made["session"]["source"] != "live":
                return None
            if self.left_network:
                return None
            return {
                "owner": self.owner,
                "session": self.session,
                "network": self.network(),
                "at": made["at"],
                "readings": dict(self.readings),
                "devices": [d for d in self.sighted if d["mark"] is not None],
            }

    def _sighted(self, item, link):
        here = [e for e in item["evidence"] if e["state"] in PRESENT]
        # A packet is tied to a device only by the cache or the list that names its address.
        named = {e["source"] for e in item["evidence"]} & set(OPTIONAL)
        return {
            "id": item["id"],
            "mark": self.marks.get(link),
            "present": bool(here),
            "via": named if any(e["source"] == "traffic" for e in here)
            else {e["source"] for e in here},
            "from": named,
            "randomized": item["identity"]["randomized"],
            "gateway": "gateway" in item["roles"],
            "class": item["classification"],
        }  # fmt: skip

    def _moved(self, rows, endpoints, fresh, now):
        """Whether one device changed its IPv4 address during this session: exactly one address is
        in use, it was listed after the others, and never were two in use at once. Anything less
        clear may be a repeater that answers for several devices, and stays apart."""
        four = [r for r in rows if r[0][1] == 4]
        if len(four) < 2 or rows[0][1][0] in self.shared or any(r[3] or r[4] for r in rows):
            return False
        live = [
            r for r in four
            if (fresh and r[2] == "reachable")
            or now - endpoints.get(r[0][0], {"lastSeen": 0})["lastSeen"] <= RECENT_SECONDS
        ]  # fmt: skip
        if len(live) != 1:
            return False
        began = self.since.get(live[0][0][0], 0)
        return all(self.since.get(r[0][0], began) < began for r in four if r is not live[0])

    def _devices(self, rows, endpoints, read_at, fresh, now, own):
        """Items with a hardware address behind them, the traffic tags they account for, the
        hardware address (tag) of each item, and whether the client list names this computer."""
        groups, bound = {}, {}
        for row in rows:
            groups.setdefault(row[1], []).append(row)
            bound[row[0][0]] = row[1][0]
        clients = {}
        own_links = {
            link
            for link, entries, *_ in (self.clients.clients if self.clients else ())
            if any(e[0] in own for e in entries)
        }
        for link, entries, kind, connected, said in self.clients.clients if self.clients else ():
            if link not in own_links:  # this computer is shown by itself, not as another device
                clients.setdefault(link, []).append((entries, kind, connected, said))
        age = now - self.clients.exported if self.clients else None
        current = age is not None and -CLOCK_TOLERANCE <= age <= LIST_VALID
        items, used, links = [], set(), []
        for link in [*groups, *(k for k in clients if k not in groups)]:
            mine, told = groups.get(link, []), clients.get(link, [])
            moved = self._moved(mine, endpoints, fresh, now)
            several = sum(r[0][1] == 4 for r in mine) > 1 and not moved
            # One hardware address with several IPv4 addresses can be a router answering for others:
            # its addresses are kept apart, and a client record is not glued to any of them.
            parts = [([r], []) for r in mine] if several else [(mine, told)]
            if several and told:
                parts.append(([], told))
            for own_rows, records in parts:
                item = self._device(link, own_rows, records, read_at, fresh, current)
                item["addressChanged"] = moved
                if several:
                    item["identity"]["ambiguity"] = "shared_hardware_address"
                    if own_rows:
                        item["id"] = f"ep-{own_rows[0][0][0]}"
                self._attach(item, own_rows, records, endpoints, used, bound, link, current, now)
                item["maker"] = self.made_by.get(link[0])
                item["classification"] = self._kind(item, records)
                items.append(item)
                links.append(link[0])
        return items, used, links, bool(own_links) if self.clients else None

    def _kind(self, item, records):
        """See ``device_kinds``. An address that changed hands proves nothing about its holder."""
        if item["identity"]["ambiguity"] or item["identity"]["conflict"]:
            return device_kinds.judge([("gateway", "router")] if "gateway" in item["roles"] else [])
        own = [a["tag"] for a in item["addresses"]
               if not self.binding.get(a["tag"], (None, False))[1]]  # fmt: skip
        claims = [("client_list", said) for *_, said in records if said]
        claims += [("service", kind) for tag in own for kind in self.served.get(tag, ())]
        claims += [("windows_printer", "printer") for tag in own if tag in self.printer_tags]
        if "gateway" in item["roles"]:
            claims.append(("gateway", "router"))
        maker = device_kinds.of_maker(item["maker"])
        return device_kinds.judge([*claims, *([("maker", maker)] if maker else [])])

    def _device(self, link, rows, records, read_at, fresh, current):
        evidence, addresses, roles = [], {}, set()
        for entry, _, state, router, gateway in rows:
            addresses[entry[0]] = entry
            if gateway:
                roles.add("gateway")
            elif router:
                roles.add("router")
            good = state == "reachable" and fresh
            evidence.append(
                {
                    "source": "windows_neighbors",
                    "state": "observed_recently"
                    if good
                    else "cache_only"
                    if fresh
                    else "historical",
                    "detail": state if fresh else "reading_expired",
                    "observedAt": None,  # Windows names a state, not a moment
                    "observedAtReason": "source_gives_no_time",
                    "readAt": iso(read_at),
                    "validUntil": iso(read_at + NEIGHBOR_VALID),
                }
            )
        for entries, kind, connected, _ in records:
            if current or not rows:
                for entry in entries:
                    addresses.setdefault(entry[0], entry)
            state, detail = "historical", "list_expired"
            if kind == "dhcp_lease":
                detail = "a_lease_is_no_connection"
            elif current:
                state = "connected_confirmed" if connected else "historical"
                detail = "reported_connected" if connected else "reported_not_connected"
            until = self.clients.exported + LIST_VALID
            evidence.append(
                {
                    "source": "router_client_list",
                    "state": state,
                    "detail": detail,
                    "observedAt": iso(self.clients.exported) if connected else None,
                    "observedAtReason": None if connected else "source_gives_no_time",
                    "readAt": iso(self.clients.exported),
                    "validUntil": iso(until),
                }
            )
        return {
            "id": f"dev-{link[0][:8]}",
            "kind": "device",
            "roles": sorted(roles),
            "addresses": [
                {"tag": t, "version": v, "scope": s} for t, v, s in sorted(addresses.values())
            ],
            "identity": {
                "basis": "hardware_address",
                "randomized": link[1],
                "ambiguity": None,
                "conflict": None,
            },
            "evidence": evidence,
            "firstListedAt": iso(self.first.get(link[0])),
        }

    def _attach(self, item, rows, records, endpoints, used, bound, link, current, now):
        """The traffic of an address goes to a device only while the address is surely its own."""
        found, why = [], None
        listed = {e[0] for entries, *_ in records for e in entries}
        for address in item["addresses"]:
            tag = address["tag"]
            holder = bound.get(tag)
            if holder is not None and holder != link[0]:
                item["identity"]["conflict"] = "address_reported_for_two_devices"
                why = "address_conflict"
                continue
            if self.binding.get(tag, (None, False))[1]:
                why = "address_reassigned"  # earlier packets may belong to somebody else
                continue
            d = endpoints.get(tag)
            if d is None or tag in used or d["role"] == "local":
                continue
            if holder is None and not (tag in listed and current):
                why = "mapping_expired"
                continue
            found.append(d)
            used.add(tag)
        disagree = any(e["detail"] == "reported_not_connected" for e in item["evidence"])
        for d in found:
            item["evidence"].append(spoke(d, now))
        if disagree and any(e["state"] == "observed_recently" for e in item["evidence"]):
            item["identity"]["conflict"] = item["identity"]["conflict"] or "sources_disagree"
        item["traffic"] = traffic(found) if found else None
        item["trafficReason"] = None if found else why or "none_seen_by_this_computer"
        rate(item)

    def _endpoint(self, tag, d, scope, now):
        changed = self.binding.get(tag, (None, False))[1]
        item = {
            "id": f"ep-{tag}",
            "kind": "endpoint",
            "roles": [],
            "addresses": [{"tag": tag, "version": d["version"], "scope": scope}],
            "identity": {
                "basis": "address",
                "randomized": None,
                "ambiguity": "address_reassigned" if changed else None,
                "conflict": None,
            },
            "evidence": [spoke(d, now)],
            "firstListedAt": None,
            "traffic": traffic([d]),
            "trafficReason": None,
            "maker": None,
            "classification": device_kinds.judge([]),
        }
        return rate(item)

    def _connected(self, now):
        """How many clients are connected: a number only if a current and complete list says so."""
        out = {"total": None, "unit": "client_record", "scope": None, "asOf": None, "reason": None}
        given = self.clients
        if given is None:
            off = "router_client_list" not in self.wanted
            return out | {"reason": "source_off" if off else "no_client_list"}
        out |= {"scope": given.scope, "asOf": iso(given.exported)}
        kinds = {kind for _, _, kind, *_ in given.clients}
        if not -CLOCK_TOLERANCE <= now - given.exported <= LIST_VALID:
            return out | {"reason": "list_expired"}
        if kinds == {"dhcp_lease"}:
            return out | {"reason": "leases_are_no_connections"}
        if not given.complete:
            return out | {"reason": "list_incomplete"}
        return out | {"total": sum(c is True for _, _, _, c, _ in given.clients)}

    def _sources(self, seen, now, read_at, fresh, addresses, off_link):
        out = {
            "traffic": source(
                "ok",
                readAt=iso(now),
                scope="packets_of_this_computer",
                unit="address",
                listed=addresses,
                left=seen["evicted"],
            )
        }
        scope = {"scope": "cache_of_the_authorized_adapter", "unit": "cache_entry"}
        if "windows_neighbors" not in self.wanted:
            found = source("off", "not_enabled", **scope)
        elif seen["source"] != "live":
            found = source("blocked", "isolated_lab", **scope)
        elif self.cache is None and self.cache_error is None:
            found = source("waiting", "not_read_yet", **scope)
        elif self.cache is None:
            bad = self.cache_error in PROVIDER_ERRORS
            found = source("unavailable" if bad else "blocked", self.cache_error, **scope)
        else:
            kept, left, unresolved, _ = self.cache
            found = source(
                "ok" if fresh and self.cache_error is None else "unavailable",
                self.cache_error or (None if fresh else "reading_expired"),
                readAt=iso(read_at),
                validUntil=iso(read_at + NEIGHBOR_VALID),
                listed=len(kept),
                left=left,
                unresolved=unresolved,
                outsideThisNetwork=off_link,
                **scope,
            )
        out["windows_neighbors"] = found
        if "router_client_list" not in self.wanted:
            out["router_client_list"] = source("off", "not_enabled", unit="client_record")
        elif self.clients is None:
            out["router_client_list"] = source("waiting", "no_client_list", unit="client_record")
        else:
            given = self.clients
            old = now - given.exported > LIST_VALID
            out["router_client_list"] = source(
                "expired" if old else "ok",
                "list_expired" if old else None,
                readAt=iso(given.exported),
                validUntil=iso(given.exported + LIST_VALID),
                scope=given.scope,
                unit="client_record",
                complete=given.complete,
                listed=len(given.clients),
                left=0,
            )
        return out

    def _note(self, why):
        """Counts and codes of an observation that used an optional source, for the audit."""
        if self.snapshot is not None and self.wanted:
            sections, used = self.snapshot["sections"], self.snapshot["sources"]
            self.ended.append(
                {
                    "reason": why,
                    "devices": sections["networkDevices"]["listed"],
                    "localEndpoints": sections["localEndpoints"]["listed"],
                    "sources": sorted(k for k, s in used.items() if s["state"] == "ok"),
                }
            )

    def take_ended(self):
        with self.lock:
            out, self.ended = self.ended, []
        return out

    # --------------------------------------------------------------- what a request reads
    def view(self, role, current, alive):
        """The last snapshot, if the session and the sign-in it was made under still hold. Starts
        nothing and asks neither the system nor the network."""
        self.signed_out(alive)
        with self.lock:
            made, owner, closed_by = self.snapshot, self.owner, self.closed_by
            wanted = sorted(self.wanted)
        head = {
            "contract": CONTRACT,
            "schemaVersion": 1,
            "generatedAt": iso(self.clock()),
            "state": "ready",
            "reason": None,
            "role": role,
            "restricted": role != "admin",
            "access": {
                "enabled": owner is not None,
                "sources": wanted,
                "available": list(OPTIONAL),
                "default": "off",
                "closedBy": closed_by,
                "acknowledgements": list(ACKNOWLEDGEMENTS),
            },
            "limits": {
                "itemsPerSection": MAX_ITEMS,
                "recentSeconds": RECENT_SECONDS,
                "cacheReadSeconds": NEIGHBOR_SECONDS,
                "cacheValidSeconds": NEIGHBOR_VALID,
                "listValidSeconds": LIST_VALID,
            },
        }
        running = current()
        if running is None:
            state = "idle", "no_capture_session"
        elif made is None or made["session"]["id"] != running:
            state = "waiting", "no_snapshot_yet"
        elif self.steady() - made["madeAt"] > SNAPSHOT_VALID:
            state = "unavailable", "snapshot_expired"
        else:
            state = None
        if state is not None:
            # No section at all: an empty list here would read as "no devices".
            return head | {
                "state": state[0],
                "reason": state[1],
                "session": None,
                "observedAt": None,
                "sources": None,
                "connectedClients": {"total": None, "reason": state[1]},
                "counts": None,
                "onlyGateway": None,
                "thisComputer": None,
                "sections": None,
                "notDevices": None,
                "addressesOfUnknownScope": None,
            }
        body = {k: v for k, v in made.items() if k not in ("at", "madeAt")}
        if role != "admin":
            body["thisComputer"] = None
            body["sections"] = {
                k: s | {"items": None, "shown": 0} for k, s in made["sections"].items()
            }
        return head | body | {"observedAt": iso(made["at"])}


PRESENT = STATES[:2]
PROVIDER_ERRORS = ("api_unavailable", "adapter_unknown", "read_failed", "table_too_large")


def spoke(d, now):
    """Evidence from this computer's own packets."""
    last = d["lastSeen"]
    if last > now + CLOCK_TOLERANCE:
        state, detail = "unknown", "clock_inconsistent"
    elif now - last <= RECENT_SECONDS:
        state, detail = "observed_recently", "packet_seen"
    else:
        state, detail = "historical", "packet_seen_earlier"
    return {
        "source": "traffic",
        "state": state,
        "detail": detail,
        "observedAt": iso(last),
        "observedAtReason": None,
        "readAt": iso(now),
        "validUntil": iso(last + RECENT_SECONDS),
    }


def traffic(devices):
    """Only what passed through this computer; two other devices talking are never seen here.
    `sentBytes`: the part of `bytes` that the device sent. Absent when one of
    the rows does not know it."""
    sent = [d.get("sentBytes") for d in devices]
    return {
        "packets": sum(d["packets"] for d in devices),
        "bytes": sum(d["bytes"] for d in devices),
        "sentBytes": None if None in sent else sum(sent),
        "scope": "packets_of_this_computer",
    }


def rate(item):
    """The item's state is its strongest evidence; the moments come from the evidence as well."""
    best = min(item["evidence"], key=lambda e: STATES.index(e["state"]))
    seen = [e["observedAt"] for e in item["evidence"] if e["observedAt"]]
    item |= {
        "state": best["state"],
        "stateReason": best["detail"],
        "validUntil": best["validUntil"],
        "lastObservedAt": max(seen) if seen else None,
        "lastObservedAtReason": None if seen else "source_gives_no_time",
    }
    return item


def counts(items, links):
    """MASTER-12: devices by hardware address, so that one that shows up under two addresses counts
    once. A repeater can hide several devices behind one address: these are what is seen, not how
    many there are."""
    best = {}
    for item, link in zip(items, links, strict=True):
        rank = STATES.index(item["state"])
        best[link] = min(rank, best.get(link, rank))
    states = Counter(STATES[rank] for rank in best.values())
    present = sum(states[s] for s in PRESENT)
    return {
        "unit": "hardware_address",
        "confirmed": states["connected_confirmed"],
        "present": present,
        "unclear": len(best) - present,
        "listed": len(best),
    }


def section(items, unit, evicted=0):
    # Newest first inside each state, strongest state first: what is cut off is the weakest part.
    items.sort(key=lambda i: i["id"])
    items.sort(key=lambda i: i["lastObservedAt"] or "", reverse=True)
    items.sort(key=lambda i: ("gateway" not in i["roles"], STATES.index(i["state"])))
    return {
        "listed": len(items),
        "shown": min(len(items), MAX_ITEMS),
        "left": max(0, len(items) - MAX_ITEMS),
        "tableEvicted": evicted,
        "complete": False,
        "unit": unit,
        "byState": {s: n for s in STATES if (n := sum(i["state"] == s for i in items))},
        "items": items[:MAX_ITEMS],
    }
