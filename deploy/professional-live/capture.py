"""Bounded, metadata-only Windows Wi-Fi observation using dumpcap stdout."""

from collections import Counter, OrderedDict, deque
from datetime import UTC, datetime
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import struct
import subprocess
import tempfile
import threading
import time
from typing import Any, NamedTuple

from capture_quality import RuntimeQuality
from network_inventory import Scopes

WIRESHARK = Path(r"C:\Program Files\Wireshark")
POWERSHELL = Path(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe")
NPF = re.compile(r"\\Device\\NPF_\{([0-9A-Fa-f-]{36})\}")
MAX_SECONDS = 60
MAX_PACKETS = 100_000
MAX_CONSENTED_SECONDS = 3600      # hard ceiling for a consented benign measurement session
MAX_CONSENTED_PACKETS = 5_000_000
SNAPLEN = 128
WINDOW = 5
FLOW_TTL = 30
MAX_FLOWS = 256
SERIES_SECONDS = 120              # Live Network Studio: per-second packets/bytes kept for the charts
MAX_DEVICES = 256                 # distinct masked endpoints kept (LRU)
MAX_PPS = 15_000                  # a capture whose packet rate exceeds this in any second is stopped
DUMPCAP_JOB_MIB = 256             # job-object memory ceiling of dumpcap; the job kills it when the server exits
TCP_FIN, TCP_SYN, TCP_RST, TCP_ACK = 0x01, 0x02, 0x04, 0x10
# Isolated virtual lab: Npcap's loopback adapter, restricted to one private loopback subnet. Loopback
# traffic is delivered inside the Windows TCP/IP stack and never reaches a network adapter.
LAB_ADAPTER_ID = "AGNOBET-VIRTUAL-LAB-LOOPBACK"
LAB_DEVICE = r"\Device\NPF_Loopback"
LAB_NETWORK = ipaddress.ip_network("127.77.0.0/24")
LAB_TARGET = ipaddress.ip_address("127.77.0.20")
LAB_SCANNER = ipaddress.ip_address("127.77.0.10")
LAB_PURPOSE = "virtual_lab_portscan"
LAB_ATTACK_PURPOSE = "virtual_lab_attack"   # Attack Test Lab: same isolated adapter, one scenario per session
LAB_SOURCE = "lab_live"
LAB_EVIDENCE = {"captureScope": "isolated_virtual_lab", "acceptanceKind": "virtual_lab_validation",
                "network": "npcap_loopback_127.77.0.0/24", "physicalNetwork": False}
SPOOL_MAX_SNAPLEN = 1600          # capture_pipeline.MAX_SNAPLEN
NULL_HEADER = 4                   # DLT_NULL: 4-byte address family, host byte order
NULL_FAMILIES = {2: 0x0800, 23: 0x86dd, 24: 0x86dd, 28: 0x86dd, 30: 0x86dd}
OPTIONS = {"creationflags": subprocess.CREATE_NO_WINDOW, "stdin": subprocess.DEVNULL, "shell": False}
# Network identity facts (Phase 4K): read-only cmdlets, no packet is sent. Reduced to a keyed fingerprint in Python;
# the profile name and gateway MAC are never stored or returned. Shared by discovery and the running-capture guard.
NETWORK_FACTS = r"""
function Get-AgNetworkFacts([int]$index) {
    $own = @(Get-NetIPAddress -InterfaceIndex $index -AddressState Preferred -ErrorAction SilentlyContinue)
    $conn = Get-NetConnectionProfile -InterfaceIndex $index -ErrorAction SilentlyContinue | Select-Object -First 1
    $route = Get-NetRoute -InterfaceIndex $index -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
        Sort-Object RouteMetric | Select-Object -First 1
    $mac = $null
    if ($route -and $route.NextHop -and $route.NextHop -ne '0.0.0.0') {
        $mac = [string](Get-NetNeighbor -InterfaceIndex $index -IPAddress $route.NextHop -ErrorAction SilentlyContinue |
            Select-Object -First 1).LinkLayerAddress
    }
    @{
        category = [string]$conn.NetworkCategory; name = [string]$conn.Name; gatewayMac = $mac
        prefixes = @($own | ForEach-Object { "$($_.IPAddress)/$($_.PrefixLength)" })
    }
}
"""
ADAPTERS = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
""" + NETWORK_FACTS + r"""
$addresses = Get-NetIPAddress -AddressState Preferred
$adapters = Get-NetAdapter -Physical | Where-Object {
    $_.Status -eq 'Up' -and ($_.NdisPhysicalMedium -in 1,9 -or $_.PhysicalMediaType -match '802\.11|Wireless')
} | ForEach-Object {
    $index = $_.InterfaceIndex
    $own = @($addresses | Where-Object InterfaceIndex -eq $index)
    @{
        id = [string]$_.InterfaceGuid; name = $_.Name; description = $_.InterfaceDescription
        ips = @($own | ForEach-Object IPAddress)
        network = Get-AgNetworkFacts $index
    }
}
@{ adapters = @($adapters); npcap = [string](Get-Service npcap -ErrorAction SilentlyContinue).Status } |
    ConvertTo-Json -Compress -Depth 5
"""
# One adapter, re-read while a physical capture runs: is it still up, and on which network? ``__GUID__`` is replaced
# by a validated GUID (hex and dashes only), never by free text.
ADAPTER_NETWORK = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
""" + NETWORK_FACTS + r"""
$adapter = Get-NetAdapter -Physical | Where-Object { [string]$_.InterfaceGuid -eq '{__GUID__}' } | Select-Object -First 1
if (-not $adapter -or $adapter.Status -ne 'Up') { @{ up = $false } | ConvertTo-Json -Compress; return }
@{ up = $true; network = Get-AgNetworkFacts $adapter.InterfaceIndex } | ConvertTo-Json -Compress -Depth 4
"""
GUID_TEXT = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")


_POPEN = subprocess.Popen  # the real class, kept even when a test replaces subprocess.Popen with a double


class CaptureError(ValueError):
    pass


def bind_to_job(proc):
    """Put dumpcap in its own kill-on-close job object: if the server process ends for any reason, Windows closes the
    handle and terminates dumpcap, so no orphan capture survives. Test doubles without a process handle are skipped."""
    if not isinstance(proc, _POPEN) or os.name != "nt":
        return None
    handle = proc._handle
    import windows_job

    job = windows_job.create(DUMPCAP_JOB_MIB, kill_on_close=True)
    try:
        windows_job.assign(job, int(handle))
    except OSError:
        windows_job.API.CloseHandle(job)
        raise
    return job


def close_job(job: Any) -> None:
    if job is not None:
        import windows_job

        windows_job.API.CloseHandle(job)


def probe(*command):
    raw = subprocess.check_output(command, stderr=subprocess.DEVNULL, timeout=8, **OPTIONS)
    if len(raw) > 64 * 1024:
        raise CaptureError("discovery_output_limit")
    return raw.decode("utf-8", errors="replace")


def is_elevated() -> bool:
    """True when this process holds an elevated administrator token (read-only check, nothing is changed).

    With the reviewed Npcap configuration (AdminOnly=1) only an elevated process can open or even list the adapters,
    so a normal session sees no adapter at all. That is an operating-system permission, not a missing Wi-Fi."""
    if os.name != "nt":
        return False
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def discover():
    tshark, dumpcap = (WIRESHARK / name for name in ("tshark.exe", "dumpcap.exe"))
    if not tshark.is_file() or not dumpcap.is_file():
        raise CaptureError("wireshark_missing")
    if not is_elevated():
        # Npcap AdminOnly: without elevation the listing is empty; say why instead of "no Wi-Fi found".
        raise CaptureError("administrator_required")
    windows = json.loads(probe(POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", ADAPTERS))
    if windows["npcap"] != "Running":
        raise CaptureError("npcap_not_running")
    # One "tshark -D" per refresh: its listing serves both the physical adapters and the lab adapter (Phase 4J).
    listing = probe(tshark, "-D").splitlines()
    interfaces = {}
    for line in listing:
        entry = NPF.search(line)
        if entry:
            interfaces[entry.group(1).upper()] = entry.group(0)
    adapters = []
    for row in windows["adapters"]:
        guid = row["id"].strip("{}").upper()
        if guid not in interfaces:
            continue
        addresses = {ipaddress.ip_address(value.split("%")[0]) for value in row.pop("ips")}
        addresses = frozenset(ip for ip in addresses if not (ip.is_multicast or ip.is_unspecified or ip.is_loopback))
        if not 0 < len(addresses) <= 32:
            continue
        device = interfaces[guid]
        try:
            ethernet = any(line.strip().startswith("EN10MB ") for line in probe(dumpcap, "-i", device, "-L").splitlines())
        except (OSError, subprocess.SubprocessError):
            ethernet = False
        # Raw network facts; reduced to {category, fingerprint} by Capture.refresh before anything else sees them.
        adapters.append({**row, "id": guid, "device": device, "addresses": addresses, "ready": ethernet})
    lab = lab_adapter(listing, dumpcap)
    if lab is not None:
        adapters.append(lab)
    return adapters


def adapter_network(interface):
    """Re-read one physical adapter: ``None`` when it is gone or not Up, else its raw network facts (read-only)."""
    if not isinstance(interface, str) or not GUID_TEXT.fullmatch(interface):
        return None
    raw = json.loads(probe(POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                           ADAPTER_NETWORK.replace("__GUID__", interface)))
    if not isinstance(raw, dict) or raw.get("up") is not True:
        return None
    return raw.get("network") if isinstance(raw.get("network"), dict) else {}


def lab_adapter(listing, dumpcap):
    """The isolated lab adapter, offered only when Npcap loopback capture with DLT_NULL is available.

    It can only be started with a virtual_lab_portscan or virtual_lab_attack consent (see Capture.start). Its only monitored
    address is the lab target; the capture filter also requires both endpoints inside LAB_NETWORK.
    ``listing`` is the line list of the same refresh's ``tshark -D``; it is not run a second time.
    """
    try:
        if not any(line.split(". ", 1)[-1].startswith(LAB_DEVICE + " ") or line.endswith(LAB_DEVICE)
                   for line in listing):
            return None
        ready = any(line.strip().startswith("NULL ") for line in probe(dumpcap, "-i", LAB_DEVICE, "-L").splitlines())
    except (OSError, subprocess.SubprocessError, CaptureError):
        return None
    return {"id": LAB_ADAPTER_ID, "name": "AğNöbet virtual lab", "lab": True, "device": LAB_DEVICE,
            "description": f"Isolated virtual lab · Npcap loopback · {LAB_NETWORK} (no physical network)",
            "addresses": frozenset({LAB_TARGET}), "ready": ready}


def capture_args(adapter, seconds=MAX_SECONDS, packets=MAX_PACKETS, spool_snaplen=None):
    if not (1 <= seconds <= MAX_CONSENTED_SECONDS and 1 <= packets <= MAX_CONSENTED_PACKETS):
        raise CaptureError("capture_limit_invalid")
    if adapter.get("lab"):
        if adapter["device"] != LAB_DEVICE or set(adapter["addresses"]) != {LAB_TARGET}:
            raise CaptureError("interface_not_allowed")
        # Lab: IPv4 only, the lab target on one side and both endpoints inside the lab subnet. The
        # 4-byte NULL header plus 124 bytes equals the 128-byte Ethernet snaplen used everywhere else.
        # With a consented raw spool attached, the one capture keeps the spool's snaplen; the detector
        # still sees records cut back to the metadata snaplen (FanoutReader).
        snaplen = SNAPLEN - 14 + NULL_HEADER
        if spool_snaplen is not None:
            if not snaplen <= int(spool_snaplen) <= SPOOL_MAX_SNAPLEN:
                raise CaptureError("spool_snaplen_invalid")
            snaplen = int(spool_snaplen)
        return [str(WIRESHARK / "dumpcap.exe"), "-i", LAB_DEVICE, "-p", "-y", "NULL",
                "-B", "2", "-s", str(snaplen),
                "-f", f"ip and host {LAB_TARGET} and src net {LAB_NETWORK} and dst net {LAB_NETWORK}",
                "-a", f"duration:{int(seconds)}", "-c", str(int(packets)), "-q", "-P", "-w", "-"]
    if spool_snaplen is not None:
        raise CaptureError("spool_not_allowed")  # raw spool is lab-only until live acceptance
    hosts = " or ".join(f"host {ip}" for ip in sorted(map(str, adapter["addresses"])))
    # "-w -": records stream to stdout and are parsed in memory; no capture file is written.
    return [str(WIRESHARK / "dumpcap.exe"), "-i", adapter["device"], "-p", "-y", "EN10MB",
            "-B", "2", "-s", str(SNAPLEN), "-f", f"(ip or ip6) and ({hosts})",
            "-a", f"duration:{int(seconds)}", "-c", str(int(packets)), "-q", "-P", "-w", "-"]


DRIVER_LOSS = re.compile(rb"received/dropped on interface .*: (\d+)/(\d+)")


def last_words():
    """A temporary file for what dumpcap says at its end: two counts, no packet. Gone when closed."""
    try:
        return tempfile.TemporaryFile()
    except OSError:
        return None  # then the loss is not known; the capture itself needs nothing of it


def packet_records(stream, snaplen_limit=SNAPLEN, *, allow_null=False):
    """Parse only the record envelope from a single pcap pipe.

    Ethernet records pass unchanged. With allow_null (isolated lab only), DLT_NULL loopback records are
    re-framed as Ethernet: the 4-byte address family becomes a 14-byte header with zero MAC addresses
    and the matching EtherType, so every downstream parser sees the same frame layout and snaplen.
    """
    header = stream.read(24)
    formats = {b"\xd4\xc3\xb2\xa1": ("<", 1_000_000), b"\xa1\xb2\xc3\xd4": (">", 1_000_000),
               b"\x4d\x3c\xb2\xa1": ("<", 1_000_000_000), b"\xa1\xb2\x3c\x4d": (">", 1_000_000_000)}
    if len(header) != 24 or header[:4] not in formats:
        raise CaptureError("pcap_header")
    order, resolution = formats[header[:4]]
    major, minor, _, _, snaplen, link = struct.unpack(order + "HHIIII", header[4:])
    null = allow_null and link & 0xffff == 0
    if null:
        snaplen_limit = snaplen_limit - 14 + NULL_HEADER
    if (major, minor) != (2, 4) or not 0 < snaplen <= snaplen_limit or (link & 0xffff != 1 and not null):
        raise CaptureError("pcap_link_type")
    yield None
    while record := stream.read(16):
        if len(record) != 16:
            raise CaptureError("pcap_record")
        sec, fraction, size, wire = struct.unpack(order + "IIII", record)
        if size > min(snaplen, wire) or wire > 262_144 or fraction >= resolution:
            raise CaptureError("pcap_record")
        frame = stream.read(size)
        if len(frame) != size:
            raise CaptureError("pcap_record")
        if null:
            if size < NULL_HEADER:
                raise CaptureError("pcap_record")
            family = int.from_bytes(frame[:NULL_HEADER], "little")
            family = family if family in NULL_FAMILIES else int.from_bytes(frame[:NULL_HEADER], "big")
            kind = NULL_FAMILIES.get(family, 0)
            frame = bytes(12) + kind.to_bytes(2, "big") + frame[NULL_HEADER:]
            wire += 14 - NULL_HEADER
        yield sec + fraction / resolution, wire, frame


class FanoutReader:
    """One dumpcap stream, two consumers, every packet read once.

    ``read()`` yields the stream the metadata detector has always seen: the pcap snaplen field and every
    record cut back to ``meta_snaplen`` (wire length unchanged), so PortScan behaves exactly as with its own
    dumpcap at that snaplen. The untouched header and whole raw records go to ``tap`` (the raw-PCAP spool
    writer). A tap failure detaches the tap and is reported once; the detector stream never stops for it.
    Packets are counted by the capture only; the tap counts what it stored.
    """

    def __init__(self, raw, meta_snaplen: int, tap, on_tap_error=None):
        self.raw, self.limit, self.tap, self.on_tap_error = raw, int(meta_snaplen), tap, on_tap_error
        self.buf, self.order, self.started, self.done = bytearray(), None, False, False

    def _tap(self, method, data):
        if self.tap is None:
            return
        try:
            getattr(self.tap, method)(data)
            if not self.tap.running():
                self.tap = None  # quota reached or the writer failed: capture continues without it
        except Exception as exc:  # noqa: BLE001 - a spool fault never stops live detection
            self.tap = None
            if self.on_tap_error is not None:
                self.on_tap_error(type(exc).__name__)

    def _pass_rest(self):
        rest = self.raw.read()
        if rest:
            self.buf += rest  # malformed stream: hand it on unchanged so packet_records rejects it as before
        self.done = True

    def _fill(self):
        if not self.started:
            self.started = True
            header = self.raw.read(24)
            magic = {bytes.fromhex("d4c3b2a1"): "<", bytes.fromhex("a1b2c3d4"): ">",
                     bytes.fromhex("4d3cb2a1"): "<", bytes.fromhex("a1b23c4d"): ">"}
            if len(header) != 24 or header[:4] not in magic:
                self.buf += header
                self._pass_rest()
                return
            self.order = magic[header[:4]]
            self._tap("header", header)
            snap = struct.unpack(self.order + "I", header[16:20])[0]
            self.buf += header[:16] + struct.pack(self.order + "I", min(snap, self.limit)) + header[20:]
            return
        head = self.raw.read(16)
        if not head:
            self.done = True
            return
        if len(head) != 16:
            self.buf += head
            self._pass_rest()
            return
        sec, frac, incl, wire = struct.unpack(self.order + "IIII", head)
        data = self.raw.read(incl)
        if len(data) != incl:
            self.buf += head + data
            self._pass_rest()
            return
        self._tap("record", head + data)
        cut = min(incl, self.limit)
        self.buf += struct.pack(self.order + "IIII", sec, frac, cut, wire) + data[:cut]

    def read(self, n=-1):
        while not self.done and (n < 0 or len(self.buf) < n):
            self._fill()
        if n < 0:
            n = len(self.buf)
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def close(self):
        self.raw.close()


class PacketHeaders(NamedTuple):
    src: ipaddress.IPv4Address | ipaddress.IPv6Address
    dst: ipaddress.IPv4Address | ipaddress.IPv6Address
    sport: int | None
    dport: int | None
    protocol: str
    ip_bytes: int | None
    tcp_flags: int | None
    tcp_payload: int | None
    transport_complete: bool


def endpoints(frame, wire):
    if len(frame) < 14:
        return None
    kind = int.from_bytes(frame[12:14], "big")
    at = 14
    for _ in range(2):
        if kind not in (0x8100, 0x88a8) or len(frame) < at + 4:
            break
        kind = int.from_bytes(frame[at + 2:at + 4], "big")
        at += 4
    segment = frame[at:]
    l4 = None
    ip_bytes = None
    if kind == 0x0800 and len(segment) >= 20 and segment[0] >> 4 == 4:
        offset = (segment[0] & 15) * 4
        end = int.from_bytes(segment[2:4], "big")
        if not 20 <= offset <= end:
            return None
        flags_and_offset = int.from_bytes(segment[6:8], "big")
        fragment = flags_and_offset & 0x1fff
        src, dst, code = segment[12:16], segment[16:20], segment[9]
        if not fragment:
            l4 = segment[offset:end]
        if not flags_and_offset & 0x3fff and end <= wire - at:
            ip_bytes = end
    elif kind == 0x86dd and len(segment) >= 40 and segment[0] >> 4 == 6:
        src, dst, code = segment[8:24], segment[24:40], segment[6]
        end = 40 + int.from_bytes(segment[4:6], "big")
        l4 = segment[40:end]  # Extension headers remain explicit IP protocol observations.
        if code in (6, 17, 58) and 40 < end <= wire - at:
            ip_bytes = end
    else:
        return None
    sport = dport = tcp_flags = tcp_payload = None
    if code in (6, 17) and l4 is not None and len(l4) >= 4:
        sport, dport = struct.unpack("!HH", l4[:4])
    if code == 6 and ip_bytes is not None and l4 is not None and len(l4) >= 20:
        header_size = (l4[12] >> 4) * 4
        segment_size = ip_bytes - (offset if kind == 0x0800 else 40)
        if 20 <= header_size <= min(len(l4), segment_size):
            tcp_flags = l4[13]
            tcp_payload = segment_size - header_size
    udp_complete = (code == 17 and ip_bytes is not None and l4 is not None and len(l4) >= 8
                    and int.from_bytes(l4[4:6], "big") == end - (offset if kind == 0x0800 else 40))
    proto = {1: "ICMP", 6: "TCP", 17: "UDP", 58: "ICMPv6"}.get(code, f"IP-{code}")
    return PacketHeaders(ipaddress.ip_address(src), ipaddress.ip_address(dst), sport, dport, proto,
                         ip_bytes, tcp_flags, tcp_payload, tcp_flags is not None or udp_complete)


def flow_summary(previous, item, end, ip_bytes, tcp_flags, tcp_payload):
    """Observe both directions while retaining the first visible endpoint order."""
    source = [item["source"], item["sourcePort"]]
    destination = [item["destination"], item["destinationPort"]]
    if previous is None:
        flow = {"origin": source, "responder": destination, "first": end, "last": end,
                "originPackets": 0, "responsePackets": 0, "originIpBytes": 0, "responseIpBytes": 0}
    else:
        flow = previous.copy()
    forward = source == flow["origin"] and destination == flow["responder"]
    count = "originPackets" if forward else "responsePackets"
    size = "originIpBytes" if forward else "responseIpBytes"
    flow[count] += 1
    flow[size] = None if ip_bytes is None or flow[size] is None else flow[size] + ip_bytes
    flow["first"] = min(flow["first"], end)
    flow["last"] = max(flow["last"], end)
    flow["durationSeconds"] = round(flow["last"] - flow["first"], 6)
    if item["protocol"] == "TCP":
        prior = flow.get("tcp")
        tcp = prior.copy() if prior else {
            "originFlags": 0, "responseFlags": 0, "completeHeaders": True,
            "initialSyn": tcp_flags is not None and tcp_flags & (TCP_SYN | TCP_ACK | TCP_RST | TCP_FIN) == TCP_SYN,
            "lastThroughClose": end,
        }
        if tcp_flags is None or (previous is not None and end < previous["last"]):
            tcp["completeHeaders"] = False
        both_fin = bool(tcp["originFlags"] & tcp["responseFlags"] & TCP_FIN)
        if not (both_fin and tcp_flags == TCP_ACK and tcp_payload == 0):
            tcp["lastThroughClose"] = max(tcp["lastThroughClose"], end)
        key = "originFlags" if forward else "responseFlags"
        tcp[key] |= tcp_flags or 0
        clean_close = (tcp["completeHeaders"] and tcp["initialSyn"]
                       and tcp["originFlags"] & tcp["responseFlags"] & TCP_FIN
                       and not (tcp["originFlags"] | tcp["responseFlags"]) & TCP_RST)
        tcp["durationThroughCloseSeconds"] = (
            round(tcp["lastThroughClose"] - flow["first"], 6) if clean_close else None
        )
        flow["tcp"] = tcp
    return flow


class Capture:
    def __init__(self, flow_features=False):
        self.lock = threading.RLock()
        self.proc = None
        self.worker = None
        self.adapters = []
        self.dependency = "not_scanned"  # adapters are discovered only on an explicit refresh (Phase 4I-R)
        self.flow_features = flow_features
        self.ids_sink = None       # set by the server: accepts live IDS signals
        self.session_sink = None   # set by the server: called once when a consented session ends
        self.ids = None
        self.network_key = None    # profile key for network fingerprints (set by the server)
        self.shadow = None         # AI-03: set by the server; decides per session if it is analysed
        self.driver_words = None   # MASTER-14C: a temporary file, only while research measures
        # MASTER-15B: the same for any other session; one count is kept of it.
        self.own_words = None
        self.job = None
        self.reset()

    def reset(self):
        self.quality = RuntimeQuality(self._quality_input)
        self.parse_errors = 0
        self.key = secrets.token_bytes(32)
        self.packets = self.bytes = self.records_observed = 0
        self.outbound = [0, 0]     # packets, bytes sent by a monitored address
        self.inbound = [0, 0]      # sent to one; traffic between two monitored addresses is in neither
        self.flows = OrderedDict()
        self.recent = deque(maxlen=48)
        self.buckets = deque(maxlen=WINDOW + 1)
        self.series = deque(maxlen=SERIES_SECONDS)
        self.devices = OrderedDict()
        self.devices_evicted = 0
        self.rate_limited = False
        self.protocols = Counter()
        self.state = "idle"
        self.reason = None
        self.started = self.finished = self.started_at = None
        self.scopes = None  # MASTER-07: where an address belongs, from the adapter's own prefixes
        self.selected = None
        self.flow_complete = 0
        self.flow_abstained = 0
        self.flow_error = None
        self.complete_reasons = Counter()
        self.abstention_reasons = Counter()
        self.flow_table_evicted = 0
        self.target_windows = deque(maxlen=12)
        # Created in start() once the source is known; an idle or reset capture has no shadow source.
        self.ddos_shadow = None
        self.ids = None
        self.ids_errors = 0
        self.shadow_tap = None
        self.lesson_tap = None     # MASTER-15: the lesson demonstration; it ends with the session
        # MASTER-15B: (received, lost), told by the driver when a session ends by itself.
        self.driver_loss = None
        self.monitored = ()        # the addresses this session watches
        self.limit_seconds, self.limit_packets = MAX_SECONDS, MAX_PACKETS
        self.session = None        # consent-scoped session (purpose, consent id, granted limits)
        self.ledger = None         # BenignLedger during benign measurement sessions
        self.lab = False           # isolated virtual lab session (lab_live source, never "live")
        self.feature_packets = self.feature_dropped = self.feature_skipped = 0
        self.feature_total_ms = self.feature_max_ms = 0.0

    def _quality_input(self) -> dict[str, Any]:
        # Same counters as status(), without exposing payloads, adapter identities or peers.
        return {
            "capacityTelemetry": {
                "featureCapacityDrops": self.feature_dropped,
                "flowTableEvicted": self.flow_table_evicted,
            } if self.flow_features else None,
            "liveIds": self._ids_status(),
            "parseErrors": self.parse_errors if self.proc is not None else None,
        }

    def _ids_status(self) -> dict[str, Any] | None:
        if self.ids is None:
            return None
        return {**self.ids.status(), "errors": self.ids_errors}

    def _direction(self) -> dict[str, dict[str, int]] | None:
        """Split of the packets that were read, by the monitored computer's own addresses. The parts add up to the total."""
        if self.started is None:
            return None
        rest = [self.packets - self.outbound[0] - self.inbound[0], self.bytes - self.outbound[1] - self.inbound[1]]
        return {name: {"packets": v[0], "bytes": v[1]}
                for name, v in (("outbound", self.outbound), ("inbound", self.inbound), ("internal", rest))}

    def quality_tick(self) -> None:
        with self.lock:
            self.quality.tick(self.state)

    def quality_snapshot(self) -> dict[str, Any]:
        with self.lock:
            return self.quality.snapshot()

    def observe_features(self, extractor, stamp, header):
        from pcap_features import FeatureStreamError

        started = time.perf_counter()
        active_before = len(extractor.active)
        try:
            for flow in extractor.feed_header(stamp, header):
                with self.lock:
                    if flow.values is not None:
                        self.flow_complete += 1
                        self.complete_reasons[flow.end_reason] += 1
                    else:
                        self.flow_abstained += 1
                        self.abstention_reasons[flow.abstention or flow.end_reason] += 1
        except FeatureStreamError as exc:
            with self.lock:
                self.flow_error = str(exc)
                self.feature_dropped += active_before
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            with self.lock:
                self.feature_packets += 1
                self.feature_total_ms += elapsed
                self.feature_max_ms = max(self.feature_max_ms, elapsed)

    def refresh(self):
        with self.lock:
            if self.proc is not None:
                raise CaptureError("capture_busy")
            try:
                from live_network import reduce_network

                self.adapters = [a if a.get("lab") else reduce_network(a, self.network_key)
                                 for a in discover()]
                self.dependency = "ready" if any(a["ready"] for a in self.adapters) else "wifi_unavailable"
            except CaptureError as exc:
                self.adapters, self.dependency = [], str(exc)
            except (OSError, ValueError, subprocess.SubprocessError):
                self.adapters, self.dependency = [], "discovery_failed"

    def current_network(self, interface):
        """The network identity of a physical adapter *now* (``None``: the adapter is gone or down).

        Used while a physical capture runs: Wi-Fi can roam to another network without dumpcap noticing. A probe that
        cannot be read is reported as an unknown identity, so the caller fails closed."""
        from live_network import network_identity

        try:
            raw = adapter_network(interface)
        except (OSError, ValueError, CaptureError, subprocess.SubprocessError):
            return {"category": "Unknown", "fingerprint": None}
        if raw is None:
            return None
        return network_identity(raw, interface, self.network_key)

    def start(self, interface, consent=None, spool=None, verify=None):
        """Start a bounded capture. With a redeemed consent, its granted limits and purpose apply.

        ``spool`` is the raw-PCAP consumer returned by ``CapturePipeline.attach`` (its own raw_pcap_spool
        consent and gates were checked there). It rides on this one dumpcap; without it nothing is written."""
        with self.lock:
            if self.proc is not None:
                raise CaptureError("capture_busy")
            if not isinstance(interface, str) or not any(a["id"] == interface and a["ready"] for a in self.adapters):
                raise CaptureError("interface_not_allowed")
            self.refresh()
            adapter = next((a for a in self.adapters if a["id"] == interface and a["ready"]), None)
            if adapter is None:
                raise CaptureError("interface_not_allowed")
            if verify is not None:
                verify(adapter)  # the caller's gates again, on the adapter as discovered just now (Phase 4K)
            # The lab adapter starts only under a lab consent; a lab consent never starts a physical adapter.
            lab_consent = consent is not None and consent.get("purpose") in (LAB_PURPOSE, LAB_ATTACK_PURPOSE)
            if bool(adapter.get("lab")) != lab_consent:
                raise CaptureError("lab_consent_required" if adapter.get("lab") else "interface_not_allowed")
            if spool is not None and (not adapter.get("lab") or getattr(spool, "interface", None) != adapter["id"]
                                      or not spool.running()):
                raise CaptureError("spool_not_allowed")  # lab-only, bound to this adapter, attached and ready
            self.reset()
            self.spool, self.spool_error = spool, None
            self.lab = bool(adapter.get("lab"))
            if self.flow_features:
                from ddos_relative_window import DdosShadowDetector
                self.ddos_shadow = DdosShadowDetector(source=self.capture_source())
            if consent is not None:
                if consent["interface"] != adapter["id"]:
                    raise CaptureError("consent_interface_mismatch")
                self.limit_seconds = min(int(consent["grantedSeconds"]), MAX_CONSENTED_SECONDS)
                self.limit_packets = min(int(consent["maxPackets"]), MAX_CONSENTED_PACKETS)
                self.session = {"consentId": consent["id"], "sessionId": consent["sessionId"],
                                "purpose": consent["purpose"], "condition": consent["condition"],
                                "grantedSeconds": self.limit_seconds, "maxPackets": self.limit_packets,
                                "_consent": consent}
                if consent["purpose"] == "benign_measurement":
                    from live_measurement import BenignLedger

                    self.ledger = BenignLedger(
                        consent["condition"], ids_enabled=self.ids_sink is not None,
                        require_closed=True,
                    )
            self.selected = adapter["id"]
            self.scopes = Scopes(adapter.get("prefixes"))
            self.started, self.started_at = time.monotonic(), time.time()
            self.quality.start(self.capture_source())
            try:
                args = capture_args(adapter, self.limit_seconds, self.limit_packets,
                                    spool_snaplen=spool.snaplen if spool is not None else None)
                self.driver_words = self.shadow.driver_words() if self.shadow is not None else None
                self.own_words = last_words() if self.driver_words is None else None
                told = self.driver_words or self.own_words or subprocess.DEVNULL
                self.proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=told, **OPTIONS)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                reason = str(exc) if isinstance(exc, CaptureError) else "capture_start_failed"
                self._start_failed(reason)
                raise CaptureError(reason) from exc
            failure = "capture_job_unavailable"
            try:
                self.job = bind_to_job(self.proc)
                failure = "capture_worker_unavailable"
                self.state = "starting"
                self.worker = threading.Thread(
                    target=self.consume, args=(self.proc, adapter["addresses"], spool), daemon=True
                )
                self.worker.start()
            except (OSError, RuntimeError, ValueError, ImportError, KeyError) as exc:
                self._release_process(self.proc, force=True)
                self.proc = self.worker = None
                self._start_failed(failure)
                raise CaptureError(failure) from exc

    def _start_failed(self, reason: str) -> None:
        self.state, self.reason = "failed", reason
        self.finished = time.monotonic()
        self.quality.tick(self.state)

    def _hear_driver(self, proc: Any) -> None:
        """How many packets the driver lost in this session, from dumpcap's last words. It writes them
        after it has closed the stream, so its own end is awaited for a moment. A session that was
        stopped by hand has no last words: that is not known, and never a zero."""
        words, self.own_words = self.own_words, None
        if words is None:
            return
        try:
            with words:
                if self.state != "stopping":
                    proc.wait(timeout=2)
                words.seek(0)
                found = DRIVER_LOSS.findall(words.read(65_536))
        except (OSError, ValueError, subprocess.SubprocessError):
            return
        if found:
            self.driver_loss = int(found[-1][0]), int(found[-1][1])

    def loss_of(self, session: str) -> dict[str, Any]:
        """MASTER-15B: what the driver said about one session, or that this is not known (yet)."""
        with self.lock:
            same = hashlib.sha256(self.key).hexdigest()[:16] == session
            if same and self.state in ("starting", "running", "stopping"):
                return {"state": "waiting", "received": None, "lost": None}
            if not same or self.driver_loss is None:
                return {"state": "unknown", "received": None, "lost": None}
            received, lost = self.driver_loss
            return {"state": "measured", "received": received, "lost": lost}

    def _pass_on_driver_words(self, tap: Any) -> None:
        """What dumpcap said at its end, for a research measurement only. Never a reason to fail."""
        words, self.driver_words = self.driver_words, None
        if words is None:
            return
        try:
            with words:
                words.seek(0)
                tap.heard(words.read(65_536).decode("utf-8", "replace"))
        except (OSError, ValueError):
            pass

    def _release_process(self, proc: Any, *, force: bool = False) -> bool:
        """Release the pipe and kill-on-close job even when process cleanup fails."""
        clean = True
        try:
            if force or proc.poll() is None:
                proc.kill()
            proc.wait(timeout=3)
        except (OSError, subprocess.SubprocessError):
            clean = False
        finally:
            with self.lock:
                job, self.job = self.job, None
            try:
                close_job(job)
            except OSError:
                clean = False
            finally:
                if proc.stdout is not None:
                    try:
                        proc.stdout.close()
                    except OSError:
                        clean = False
        return clean

    def capture_source(self) -> str:
        """`lab_live` for the isolated virtual lab adapter, `live` only for an authorized physical adapter."""
        return LAB_SOURCE if self.lab else "live"

    def masked(self, ip, local):
        prefix = "IPv4" if ip.version == 4 else "IPv6"
        tag = hmac.new(self.key, ip.packed, hashlib.sha256).hexdigest()[:8]
        return f"{prefix} {'local' if local else 'peer'} · {tag}"

    def observe(self, record, addresses, now, extractor=None, window_stream=None):
        stamp, wire, frame = record
        # One complete pcap record delivered by the pipe, before IP and scope checks.
        with self.lock:
            self.records_observed += 1
        row = endpoints(frame, wire)
        if self.ledger is not None:
            self.ledger.packet(stamp)
        if self.ids is not None:
            try:
                self.ids.observe(record)
            except InterruptedError:
                if self.ledger is not None:
                    self.ledger.unavailable(self.ledger.ids)
            except (ValueError, KeyError, OSError):
                if self.ledger is not None:
                    self.ledger.unavailable(self.ledger.ids)
                with self.lock:
                    self.ids_errors += 1
        if extractor is not None:
            if extractor.finished:
                with self.lock:
                    self.feature_skipped += 1
            else:
                self.observe_features(extractor, stamp, row)
        if window_stream is not None:
            try:
                closed = window_stream.push(record)
                if closed:
                    with self.lock:
                        self.target_windows.extend(closed)
                        if self.ddos_shadow is not None:
                            for w in closed:
                                event = self.ddos_shadow.observe(w)
                                if self.ledger is not None:
                                    self.ledger.ddos_event(event)
            except ValueError:
                if self.ledger is not None:
                    self.ledger.unavailable(["ddos_relative_window"])
        if self.shadow_tap is not None:
            # Header numbers only; never waits, never raises.
            self.shadow_tap.offer(stamp, now, frame, row)
        lesson = self.lesson_tap  # read once: another thread may take it away
        if lesson is not None:
            lesson.offer(stamp, now, frame, row)
        if row is None:
            return
        src, dst, sport, dport, proto, ip_bytes, tcp_flags, tcp_payload, _ = row
        if src not in addresses and dst not in addresses:
            return
        src_local, dst_local = src in addresses, dst in addresses
        src_ip, dst_ip = src, dst
        src, dst = self.masked(src, src_local), self.masked(dst, dst_local)
        with self.lock:
            self.packets += 1
            self.bytes += wire
            way = None if src_local == dst_local else self.outbound if src_local else self.inbound
            if way is not None:
                way[0] += 1
                way[1] += wire
            self.protocols[proto] += 1
            sec = int(now)
            if not self.buckets or self.buckets[-1][0] != sec:
                self.buckets.append([sec, 0, 0])
            self.buckets[-1][1] += 1
            self.buckets[-1][2] += wire
            if not self.series or self.series[-1][0] != sec:
                self.series.append([sec, 0, 0, stamp, 0, 0])
            self.series[-1][1] += 1
            self.series[-1][2] += wire
            if way is not None:
                self.series[-1][4 if way is self.outbound else 5] += wire
            if self.series[-1][1] > MAX_PPS and not self.rate_limited:
                self.rate_limited = True
                self.stop("packet_rate_limit")
            self.device(src_ip, src, src_local, wire, stamp, True)
            self.device(dst_ip, dst, dst_local, wire, stamp, False)
            item = {"id": self.packets, "time": datetime.fromtimestamp(stamp, UTC).isoformat(),
                    "source": src, "destination": dst, "sourcePort": sport, "destinationPort": dport,
                    "protocol": proto, "wireBytes": wire}
            self.recent.append(item)
            if sport is not None and dport is not None:
                key = (proto, *sorted(((src, sport), (dst, dport))))
                previous = self.flows.pop(key, None)
                if previous and now - previous[0] > FLOW_TTL:
                    previous = None
                counts = flow_summary(previous[1]["flow"] if previous else None, item, stamp,
                                      ip_bytes, tcp_flags, tcp_payload)
                self.flows[key] = (now, {**item, "flow": counts})
                if len(self.flows) > MAX_FLOWS:
                    self.flows.popitem(last=False)
                    self.flow_table_evicted += 1

    def device(self, ip, tag, local, wire, stamp, sent):
        """One masked endpoint (called under the lock). Only the tag and its address class are kept.
        `sentBytes` is the part of `bytes` that this endpoint sent; the rest was sent to it."""
        from live_network import address_class

        entry = self.devices.pop(tag, None)
        if entry is None:
            entry = {"tag": tag, "role": "local" if local else "peer", "addressClass": address_class(ip),
                     "version": ip.version, "packets": 0, "bytes": 0, "sentBytes": 0, "firstSeen": stamp,
                     "scope": self.scopes.of(ip) if self.scopes is not None else None}
        entry["packets"] += 1
        entry["bytes"] += wire
        if sent:
            entry["sentBytes"] += wire
        entry["lastSeen"] = stamp
        self.devices[tag] = entry
        if len(self.devices) > MAX_DEVICES:
            self.devices.popitem(last=False)
            self.devices_evicted += 1

    def inventory_session(self):
        """Which session may be shown right now; memory only, no lock and no system call."""
        active, key = self.state in ("starting", "running"), self.key
        return hashlib.sha256(key).hexdigest()[:16] if active else None

    def inventory_input(self):
        """MASTER-07: what the device inventory may use of the running capture: a short copy."""
        from live_network import gateway_tag

        with self.lock:
            adapter = next((a for a in self.adapters if a["id"] == self.selected), None)
            if adapter is None or self.started is None:
                return None
            return {"session": hashlib.sha256(self.key).hexdigest()[:16], "key": self.key,
                    "state": self.state, "source": self.capture_source(),
                    "interface": self.selected, "at": self.started_at,
                    "addresses": adapter["addresses"], "scopes": self.scopes,
                    "gatewayTag": adapter.get("gatewayTag"),
                    "gateway": lambda raw, _key=self.network_key: gateway_tag(_key, raw.hex()),
                    "devices": [d.copy() for d in self.devices.values()],
                    "evicted": self.devices_evicted}

    def telemetry(self, admin=False):
        """Live Network Studio views of the current capture. Role-based: an analyst gets aggregates and roles."""
        with self.lock:
            now = time.monotonic()
            live = self.state == "running"
            current = int(now)
            # Complete seconds only (the current second is still filling).
            series = [{"t": int(row[0]), "packets": row[1], "bytes": row[2]} for row in self.series if row[0] < current]
            if series and self.started is not None:
                base = int(self.started)
                series = [r | {"offset": r["t"] - base} for r in series]
            total = sum(self.protocols.values())
            protocols = [{"protocol": k, "packets": v, "share": round(v / total, 4) if total else 0}
                         for k, v in self.protocols.most_common()]
            flows = [v[1] for v in reversed(self.flows.values())] if live else []
            connections = []
            for f in flows[:64]:
                flow = f.get("flow") or {}
                row = {"protocol": f["protocol"], "sourcePort": f["sourcePort"], "destinationPort": f["destinationPort"],
                       "packets": flow.get("originPackets", 0) + flow.get("responsePackets", 0),
                       "bytes": (flow.get("originIpBytes") or 0) + (flow.get("responseIpBytes") or 0),
                       "durationSeconds": flow.get("durationSeconds"), "lastSeen": f["time"]}
                if admin:
                    row |= {"source": f["source"], "destination": f["destination"]}
                else:
                    row |= {"source": f["source"].split(" · ")[0], "destination": f["destination"].split(" · ")[0]}
                connections.append(row)
            pair_counts = {}
            for f in flows:
                key = (f["source"], f["destination"])
                flow = f.get("flow") or {}
                agg = pair_counts.setdefault(key, {"connections": 0, "packets": 0})
                agg["connections"] += 1
                agg["packets"] += flow.get("originPackets", 0) + flow.get("responsePackets", 0)
            pairs = sorted(pair_counts.items(), key=lambda kv: -kv[1]["packets"])[:10]
            pairs = [({"source": s, "destination": d} if admin else
                      {"source": s.split(" · ")[0], "destination": d.split(" · ")[0]}) | agg for (s, d), agg in pairs]
            devices = sorted(self.devices.values(), key=lambda d: -d["packets"])
            by_class = {}
            peers = {}
            for d in devices:
                by_class[d["addressClass"]] = by_class.get(d["addressClass"], 0) + 1
                if d["role"] == "peer":
                    peers[d["addressClass"]] = peers.get(d["addressClass"], 0) + 1
            # Addresses seen in this computer's own traffic, never a count of devices. Once an entry had to leave the
            # table, the number of different addresses is no longer known (an evicted one may return).
            device_view = {"count": len(devices), "evicted": self.devices_evicted, "byClass": by_class,
                           "peerByClass": peers, "capacity": MAX_DEVICES,
                           "unique": None if self.devices_evicted else len(devices),
                           "local": sum(1 for d in devices if d["role"] == "local"),
                           "peer": sum(1 for d in devices if d["role"] == "peer"),
                           "restricted": not admin}
            if admin:
                device_view["items"] = [{k: d[k] for k in ("tag", "role", "addressClass", "version", "packets", "bytes")}
                                        | {"lastSeen": datetime.fromtimestamp(d["lastSeen"], UTC).isoformat()}
                                        for d in devices[:40]]
            elapsed = round((self.finished or now) - self.started, 1) if self.started else None
            # Never reinterpret the monotonic rate clock as Unix time. Keep v1 unchanged.
            times = {sec: datetime.fromtimestamp(stamp, UTC).isoformat()
                     for sec, _, _, stamp, *_ in self.series if current - SERIES_SECONDS <= sec < current}
            ways = {row[0]: {"outboundBytes": row[4], "inboundBytes": row[5]} for row in self.series}
            return {"series": series, "seriesSeconds": SERIES_SECONDS, "protocols": protocols,
                    "seriesThrough": current - 1 if live and self.started is not None else None,
                    "direction": self._direction(), "bucketTimes": times, "bucketWays": ways,
                    "recordsObserved": self.records_observed,
                    "connections": {"active": len(flows), "items": connections, "restricted": not admin,
                                    "evicted": self.flow_table_evicted},
                    "pairs": pairs, "devices": device_view, "elapsedSeconds": elapsed, "snaplenBytes": SNAPLEN,
                    "limits": {"maxSeconds": self.limit_seconds, "maxPackets": self.limit_packets,
                               "maxPacketsPerSecond": MAX_PPS, "maxFlows": MAX_FLOWS, "maxDevices": MAX_DEVICES,
                               "seriesSeconds": SERIES_SECONDS, "snaplenBytes": SNAPLEN,
                               "dumpcapJobMiB": DUMPCAP_JOB_MIB}}

    def _prepare_capture(self, addresses: Any) -> tuple[Any, Any]:
        from cicids2017_target_windows import TargetWindowStream
        from pcap_features import FlowExtractor

        self.monitored = tuple(addresses)

        if self.ids_sink is not None:
            from live_ids import LiveIdsPipeline

            session = hashlib.sha256(self.key).hexdigest()[:16]
            sink, ledger = self.ids_sink, self.ledger
            if ledger is not None:
                from live_measurement import redact_for_measurement

                # Benign measurement: the ledger counts the window; the alert store gets no ports, no
                # endpoint tags and hashes keyed to this session only.
                salt = secrets.token_bytes(32)

                def sink(signal, _forward=self.ids_sink, _salt=salt, _ledger=ledger):
                    outcome = _forward(redact_for_measurement(signal, _salt))
                    _ledger.signal(signal, outcome)
                    return outcome
            if not self.lab:
                from live_network import redact_dns_content

                # Physical networks: DNS names never reach a store, a ledger or the UI. Outermost wrapper, so
                # everything downstream sees only the session-keyed suffix tag.
                def sink(signal, _forward=sink, _key=self.key):
                    return _forward(redact_dns_content(signal, _key))
            evidence = {"captureSession": session}
            if self.session is not None:
                evidence["validationSession"] = self.session["sessionId"]
            if self.lab:
                evidence |= LAB_EVIDENCE
            pipeline = LiveIdsPipeline(source=self.capture_source(),
                                       mask=lambda ip: self.masked(ip, ip in addresses),
                                       evidence=evidence, local=set(addresses), sink=sink,
                                       window_sink=ledger.window_closed if ledger else None, timing=True)
            with self.lock:
                self.ids = pipeline
        if self.shadow is not None:
            purpose = self.session["purpose"] if self.session is not None else None
            # Measurements keep the conditions they were planned for: no second process beside them.
            excluded = {"benign_measurement": "measurement_session",
                        LAB_ATTACK_PURPOSE: "lab_measurement"}.get(purpose)
            try:
                session = hashlib.sha256(self.key).hexdigest()[:16]
                source = self.capture_source()
                self.shadow_tap = self.shadow.begin(session, source, addresses, excluded)
            except (OSError, RuntimeError, ValueError):
                self.shadow_tap = None  # V1 goes on without it
        extractor = FlowExtractor(self.key.hex(), addresses) if self.flow_features else None
        window_stream = TargetWindowStream(addresses) if self.flow_features and addresses else None
        return extractor, window_stream

    def lesson_source(self) -> dict[str, Any] | None:
        """The running session a lesson demonstration may listen to, or None. It names what the
        demonstration is bound to; when any of it changes, the demonstration ends."""
        with self.lock:
            purpose = self.session["purpose"] if self.session is not None else None
            measured = purpose in ("benign_measurement", LAB_ATTACK_PURPOSE)  # as planned, alone
            if self.state != "running" or not self.monitored or measured:
                return None
            return {"session": hashlib.sha256(self.key).hexdigest()[:16], "adapter": self.selected,
                    "origin": self.capture_source(), "addresses": self.monitored,
                    "secondsLeft": max(0.0, self.limit_seconds - (time.monotonic() - self.started))}

    def consume(self, proc: Any, addresses: Any, spool: Any = None) -> None:
        error = extractor = window_stream = None
        timer = threading.Timer(self.limit_seconds + 5, self.stop, args=("watchdog_timeout", proc))
        try:
            timer.start()
            extractor, window_stream = self._prepare_capture(addresses)
            self.quality_tick()
            stream = proc.stdout
            if spool is not None:
                def tap_failed(code):
                    with self.lock:
                        self.spool_error = code

                stream = FanoutReader(proc.stdout, SNAPLEN - 14 + NULL_HEADER if self.lab else SNAPLEN, spool,
                                      on_tap_error=tap_failed)
            for record in packet_records(stream, allow_null=self.lab):
                if record is None:
                    with self.lock:
                        if self.state == "starting":
                            self.state = "running"
                            self.quality.tick(self.state)
                else:
                    self.observe(record, addresses, time.monotonic(), extractor, window_stream)
            if proc.wait(timeout=3) != 0:
                error = "capture_failed"
        except CaptureError:
            with self.lock:
                if self.state != "stopping":
                    self.parse_errors += 1
            error = "capture_failed"
        except (OSError, ValueError, subprocess.SubprocessError):
            error = "capture_failed"
        except Exception:
            # A failed worker must always close the session and release the process.
            error = "capture_worker_failed"
        finally:
            timer.cancel()
            self._hear_driver(proc)
            if self.shadow_tap is not None:
                self._pass_on_driver_words(self.shadow_tap)
                self.shadow_tap.finish()
            if not self._release_process(proc):
                error = "capture_cleanup_failed"
            if spool is not None:
                try:
                    spool.stop()  # closes the newest chunk so the pipeline can seal it
                except (OSError, RuntimeError, ValueError) as exc:
                    with self.lock:
                        self.spool_error = self.spool_error or type(exc).__name__
            if self.ids is not None:
                try:
                    self.ids.finish()
                except (ValueError, KeyError, OSError, RuntimeError, TypeError):
                    if self.ledger is not None:
                        self.ledger.unavailable(self.ledger.ids)
                    with self.lock:
                        self.ids_errors += 1
            with self.lock:
                try:
                    if extractor is not None and not extractor.finished:
                        for flow in extractor.finish():
                            if flow.values is not None:
                                self.flow_complete += 1
                                self.complete_reasons[flow.end_reason] += 1
                            else:
                                self.flow_abstained += 1
                                self.abstention_reasons[flow.abstention or flow.end_reason] += 1
                    if window_stream is not None:
                        flushed = window_stream.flush()
                        self.target_windows.extend(flushed)
                        if self.ddos_shadow is not None:
                            for w in flushed:
                                event = self.ddos_shadow.observe(w)
                                if self.ledger is not None:
                                    self.ledger.ddos_event(event)
                except (ValueError, KeyError, OSError, RuntimeError, TypeError):
                    error = "capture_flush_failed"
                # Only an expected pipe/process exit is normal during a requested stop.
                if self.state == "stopping" and error == "capture_failed":
                    error = None
                if error:
                    self.flow_error = error
                if error or self.state != "stopping":
                    self.state = "failed" if error else "stopped"
                    self.reason = error or "capture_limit"
                else:
                    self.state = "stopped"
                self.finished = time.monotonic()
                if self.rate_limited or self.reason in ("watchdog_timeout", "guard_unavailable"):
                    self.quality.gap = True
                self.quality.tick(self.state)
                if self.ledger is not None and self.quality.gap:
                    self.ledger.interrupt()
                self.proc = None
                session, ledger, reason, packets = self.session, self.ledger, self.reason, self.packets
            if session is not None and self.session_sink is not None:
                try:
                    self.session_sink(session["_consent"], ledger, reason, packets)
                except (OSError, ValueError, KeyError) as exc:
                    with self.lock:
                        self.flow_error = self.flow_error or f"session_record_failed:{type(exc).__name__}"

    def stop(self, reason: str = "user_stopped", expected_process: Any = None) -> None:
        with self.lock:
            proc, worker = self.proc, self.worker
            if expected_process is not None and proc is not expected_process:
                return
            if proc is not None and self.state != "stopping":
                self.state, self.reason = "stopping", reason
                if proc.poll() is None:
                    try:
                        proc.kill()
                    except OSError:
                        # Job ownership is exclusive. Closing it terminates a stuck dumpcap.
                        if self.job is None:
                            raise
                        job, self.job = self.job, None
                        close_job(job)
        if proc is not None and worker is not None and worker is not threading.current_thread():
            worker.join(5)

    def status(self):
        with self.lock:
            now = time.monotonic()
            if self.finished is not None and now - self.finished > 120:
                self.reset()
            while self.flows and now - next(iter(self.flows.values()))[0] > FLOW_TTL:
                self.flows.popitem(last=False)
            # Report complete 1s buckets in the previous five seconds.
            window = [b for b in self.buckets if int(now) - WINDOW <= b[0] < int(now)]
            seconds = min(WINDOW, max(0, int(now) - int(self.started))) if self.started else 0
            live = self.state == "running"
            elapsed = round((self.finished or now) - self.started, 3) if self.started else None
            return {
                "source": "local_wifi_metadata", "synthetic": False, "classification": "unanalysed_observation",
                "captureScope": "isolated_virtual_lab" if self.lab else "physical_adapter",
                "captureSource": self.capture_source() if self.started else None,
                "engine": "not_started_quota_unverified", "detections": 0,
                "dependency": self.dependency, "state": self.state, "reason": self.reason,
                "selected": self.selected, "limitSeconds": self.limit_seconds, "packets": self.packets,
                "rawSpool": None if getattr(self, "spool", None) is None else
                            self.spool.public() | {"tapError": self.spool_error},
                "session": {k: v for k, v in self.session.items() if not k.startswith("_")} if self.session else None,
                "measurement": {"ledgerRows": self.ledger.rows, "truncated": self.ledger.truncated,
                                "ddosWarmupWindows": self.ledger.ddos_warmup} if self.ledger is not None else None,
                "bytes": self.bytes, "pps": round(sum(b[1] for b in window) / seconds, 1) if live and seconds else 0,
                "bps": round(sum(b[2] for b in window) / seconds, 1) if live and seconds else 0,
                "protocols": dict(self.protocols), "packetsRecent": list(reversed(self.recent)),
                "active": [v[1] for v in reversed(self.flows.values())] if live else [],
                "flowFeatures": {"complete": self.flow_complete, "abstained": self.flow_abstained,
                                 "error": self.flow_error} if self.flow_features else None,
                "featureTelemetry": {
                    "snaplenBytes": SNAPLEN, "processedRecords": self.feature_packets,
                    "discardedActiveFlows": self.feature_dropped, "skippedRecords": self.feature_skipped,
                    "meanMs": round(self.feature_total_ms / self.feature_packets, 5) if self.feature_packets else None,
                    "maxMs": round(self.feature_max_ms, 5) if self.feature_packets else None,
                    "elapsedSeconds": elapsed,
                } if self.flow_features else None,
                "featureBreakdown": {
                    "completeReasons": dict(self.complete_reasons),
                    "abstentionReasons": dict(self.abstention_reasons),
                    "vectorsPerSecond": round(self.flow_complete / elapsed, 4) if elapsed and elapsed > 0 else 0,
                } if self.flow_features else None,
                "capacityTelemetry": {
                    "maxFlows": MAX_FLOWS,
                    "maxPackets": self.limit_packets,
                    "maxSeconds": self.limit_seconds,
                    "snaplenBytes": SNAPLEN,
                    "activeFlowCount": len(self.flows) if live else 0,
                    "flowTableEvicted": self.flow_table_evicted,
                    "featureCapacityDrops": self.feature_dropped,
                    "observationPolicy": "strict_complete_flows_only",
                    "natSourceCountUncertain": True,
                } if self.flow_features else None,
                "targetWindows": list(self.target_windows) if self.flow_features else [],
                "ddosShadow": self.ddos_shadow.summary() if self.ddos_shadow is not None else None,
                "liveIds": self._ids_status(),
                "adapters": [{k: a[k] for k in ("id", "name", "description", "ready")} for a in self.adapters],
            }
