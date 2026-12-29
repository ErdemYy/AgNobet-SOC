"""MASTER-12B: what kind of device something is, on what evidence and how sure.

Everything comes from what AğNöbet may already see; nothing is asked of a device or of the network:

* the person who wrote it                                       ``certain``
* the network's own way out (gateway)                           ``certain``
* a network printer that is set up in this Windows              ``strong``
* a service this computer used on the device (header numbers)   ``probable``
* the kind that a given client list states                      ``probable``
* the maker, read from a fixed hardware address                 ``guess``

A guess is never the kind: it is shown as a guess beside "not known". Sources that disagree at the
same strength give no kind at all. Ports that several kinds of device answer on are not used, and
neither are makers of many kinds of device: AğNöbet then says that it does not know."""

import contextlib
import ipaddress
import subprocess
import threading

KINDS = ("phone", "computer", "tablet", "tv", "printer", "router", "smart_home", "other")
LEVELS = ("certain", "strong", "probable", "guess")
BASES = {
    "person": "certain", "gateway": "certain", "windows_printer": "strong",
    "service": "probable", "client_list": "probable", "maker": "guess",
}  # fmt: skip
# TCP ports that nearly only one kind of device answers on. SMB, web, AirPlay and Cast are left out:
# computers, storage boxes, speakers and televisions share them.
SERVICES = {515: "printer", 631: "printer", 9100: "printer", 3389: "computer"}
# Makers whose networked products are nearly all of one kind. Apple, Samsung, Google, Xiaomi, HP,
# Canon and the like make several kinds and therefore say nothing.
MAKERS = {
    "espressif": "smart_home", "tuya smart": "smart_home", "signify": "smart_home",
    "philips lighting": "smart_home", "shelly": "smart_home", "sonos": "smart_home",
    "roku": "tv", "vizio": "tv",
    "brother industries": "printer", "seiko epson": "printer", "lexmark": "printer",
}  # fmt: skip
MAX_MAKER = 60


def judge(claims):
    """``claims``: (basis, kind) pairs. The strongest level decides; a guess only stands apart."""
    found = {}
    for basis, kind in claims:
        found.setdefault(BASES[basis], {}).setdefault(kind, []).append(basis)
    out = {"kind": None, "confidence": None, "basis": [], "conflict": False, "guess": None}
    for level in LEVELS[:-1]:
        kinds = found.get(level)
        if not kinds:
            continue
        if len(kinds) > 1:
            return out | {"conflict": True, "basis": sorted({b for v in kinds.values() for b in v})}
        ((kind, why),) = kinds.items()
        return out | {"kind": kind, "confidence": level, "basis": sorted(set(why))}
    kinds = found.get("guess", {})
    return out | {"guess": next(iter(kinds))} if len(kinds) == 1 else out


# --------------------------------------------------------------- services this computer used
def services(capture):
    """``{(tag of the other side, kind)}`` from the running capture's own flow table: only TCP
    connections on which the device answered from a port of ``SERVICES``."""
    out = set()
    with capture.lock:
        flows = [item for _, item in capture.flows.values()]
    for f in flows:
        flow = f.get("flow") or {}
        if f["protocol"] != "TCP" or not (
            flow.get("originPackets") and flow.get("responsePackets")
        ):
            continue
        for end, port, other in (("source", "sourcePort", "destinationPort"),
                                 ("destination", "destinationPort", "sourcePort")):  # fmt: skip
            kind = SERVICES.get(f[port])
            if kind and " peer " in f[end] and f[other] not in SERVICES:
                out.add((f[end][-8:], kind))
    return frozenset(out)


def observed(capture):
    """What the inventory may use of the running capture, with the services beside it."""
    seen = capture.inventory_input()
    return None if seen is None else seen | {"services": services(capture)}


# --------------------------------------------------------------- printers set up in Windows
PORTS = r"SYSTEM\CurrentControlSet\Control\Print\Monitors\Standard TCP/IP Port\Ports"


def _printer_ports():
    """The addresses written in Windows' own list of network printer ports (registry, read only)."""
    import winreg

    out = []
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, PORTS) as ports:
        for number in range(256):
            try:
                name = winreg.EnumKey(ports, number)
            except OSError:
                break
            with winreg.OpenKey(ports, name) as port:
                for field in ("IPAddress", "HostName"):
                    with contextlib.suppress(OSError):
                        out.append(winreg.QueryValueEx(port, field)[0])
    return out


def printers():
    """IP addresses of printers that somebody set up on this computer. Names are not resolved."""
    found = set()
    with contextlib.suppress(OSError, ImportError):  # no such list: no network printer
        for text in (t for t in _printer_ports() if type(t) is str):
            with contextlib.suppress(ValueError):
                ip = ipaddress.ip_address(text)
                if not (ip.is_unspecified or ip.is_loopback):
                    found.add(ip)
    return frozenset(found)


# --------------------------------------------------------------- makers of hardware addresses
def _manuf():
    """The maker list that the installed Wireshark carries. An offline print-out, no capture."""
    from capture import OPTIONS, WIRESHARK

    done = subprocess.run(  # noqa: S603 - fixed program and arguments, no shell
        [str(WIRESHARK / "tshark.exe"), "-G", "manuf"], stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=30, check=True, **OPTIONS,
    )  # fmt: skip
    return done.stdout.decode("utf-8", "replace")


class Makers:
    """Who made a device with a fixed hardware address. The list is read once, on a thread of its
    own, when a source is turned on; until then, and for a private address, the answer is None."""

    def __init__(self, load=None):
        self.load, self.table, self.thread = load or (lambda: _manuf()), None, None
        self.lock = threading.Lock()

    def prepare(self):
        with self.lock:
            if self.thread is None:
                self.thread = threading.Thread(target=self._read, daemon=True)
                self.thread.start()

    def _read(self):
        table = {}
        try:
            for line in self.load().splitlines():
                prefix, _, rest = line.partition("\t")
                digits, _, bits = prefix.strip().partition("/")
                digits, bits = digits.replace(":", "").lower(), int(bits or 24)
                name = rest.split("\t")[-1].strip()
                if name and bits in (24, 28, 36) and len(digits) >= 6:
                    table[digits.ljust(12, "0")[: bits // 4]] = name[:MAX_MAKER]
        except (OSError, ValueError, subprocess.SubprocessError):
            table = {}  # a list that cannot be read names nobody
        self.table = table

    def name(self, raw):
        if not self.table or len(raw) != 6 or raw[0] & 3:
            return None
        digits = raw.hex()
        return next((self.table[digits[:n]] for n in (9, 7, 6) if digits[:n] in self.table), None)


def of_maker(name):
    low = (name or "").lower()
    return next((kind for word, kind in MAKERS.items() if low.startswith(word)), None)
