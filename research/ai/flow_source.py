"""MASTER-06. Bounded reader for the two approved AIT flow archives. Flow starts only.

Nothing is extracted. Only the three expected CSV members are streamed, and of each row only the
columns in ``NEEDED`` are kept: no total, duration or answer count can reach a feature, because it
is never read. Addresses serve as grouping keys in memory; what leaves this module carries a number
per environment instead. The other six environments of the data set are refused by name.
"""

import csv
import io
import math
import zipfile
from collections import Counter, defaultdict, deque
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from ipaddress import ip_address
from itertools import pairwise
from pathlib import Path
from typing import Any, BinaryIO

from research.ai.features import WINDOW_SECONDS
from research.ai.flow_contract import ORDER, SPREAD_MINUTES, label_class, window_role

RECORD = "10.5281/zenodo.13168643"
ARCHIVES = {
    "russellmitchell": "760e37d2c862c72604920cc1334768d8e582056b6979a3b160923b73525b0186",
    "fox": "e2bfacdfe9822109c807300f941d0a0c9fa1b370bcf2822fd12f27ed23928381",
}
SET_ASIDE = ("harrison", "santos", "shaw", "wardbeck", "wheeler", "wilson")
MEMBERS = {"tcp_complete.csv": "tcp", "tcp_nocomplete.csv": "tcp", "udp_complete.csv": "udp"}
NEEDED = {
    "tcp": ("c_ip", "c_port", "s_ip", "s_port", "first", "network_cli", "network_serv", "label"),
    "udp": ("c_ip", "c_port", "s_ip", "s_port", "c_first_abs", "network_cli", "network_serv",
            "label"),
}  # fmt: skip
INSIDE = ("dmz", "firewall", "intranet")
MAX_MEMBER, MAX_RATIO, MAX_ROWS = 200 * 2**20, 100, 1_000_000
SAME_FLOW_SECONDS = 2.0  # one connection seen at two probes: same end points, starts this close
SHORT, LONG = 60 // WINDOW_SECONDS, SPREAD_MINUTES * 60 // WINDOW_SECONDS
MEMORY_SECONDS = LONG * WINDOW_SECONDS


class SourceError(ValueError):
    """The archive is not what was approved. Reading stops; nothing is repaired."""


@dataclass(slots=True)
class Flow:
    start: float
    proto: str
    client: str
    server: str
    port: int
    key: tuple[str, ...]
    client_inside: bool
    server_inside: bool
    kind: str


@dataclass
class Window:
    environment: str
    device: int
    start: int
    row: list[float]
    missing: dict[str, str]
    role: str


@dataclass
class Counts:
    """Every row is in exactly one of read-and-kept, duplicate or corrupt."""

    rows: Counter[str] = field(default_factory=Counter)
    labels: Counter[str] = field(default_factory=Counter)
    windows: Counter[str] = field(default_factory=Counter)

    def agrees(self) -> bool:
        r = self.rows
        return r["read"] == r["kept"] + r["duplicate"] + r["corrupt"]


class _Limited(io.RawIOBase):
    """Stops when a member gives more than it declared."""

    def __init__(self, raw: BinaryIO, size: int) -> None:
        self.raw, self.left = raw, size

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int:
        data = self.raw.read(min(len(buffer), 2**16))
        self.left -= len(data)
        if self.left < 0:
            raise SourceError("member_larger_than_declared")
        buffer[: len(data)] = data
        return len(data)


def environment_of(path: Path) -> str:
    name = path.name.removesuffix("_netflows.zip")
    if name in SET_ASIDE or name not in ARCHIVES:
        raise PermissionError("this environment is not approved")
    return name


def check_archive(archive: zipfile.ZipFile) -> None:
    infos = archive.infolist()
    if sorted(i.filename for i in infos) != sorted(MEMBERS):
        raise SourceError("unexpected_members")
    for i in infos:
        if i.flag_bits & 1:
            raise SourceError("encrypted_member")
        if (i.external_attr >> 16) & 0o170000 not in (0, 0o100000):
            raise SourceError("not_a_plain_file")
        if i.file_size > MAX_MEMBER or i.file_size > MAX_RATIO * max(1, i.compress_size):
            raise SourceError("expands_too_much")


def _columns(head: list[str], proto: str) -> list[int]:
    names = [h.split(":")[0].split("#")[-1] for h in head]
    if len(set(names)) != len(names) or not set(NEEDED[proto]) <= set(names):
        raise SourceError("columns")
    return [names.index(n) for n in NEEDED[proto]]


def flows(source: Path | BinaryIO, counts: Counts) -> list[Flow]:
    """All flow starts in time order, each connection once."""
    found: list[Flow] = []
    with zipfile.ZipFile(source) as archive:
        check_archive(archive)
        for name, proto in MEMBERS.items():
            info = archive.getinfo(name)
            with archive.open(info) as raw:
                limited = io.BufferedReader(_Limited(raw, info.file_size))  # type: ignore[arg-type]
                table = csv.reader(io.TextIOWrapper(limited, "utf-8", newline=""))
                head = next(table, [])
                at = _columns(head, proto)
                for row in table:
                    counts.rows["read"] += 1
                    if counts.rows["read"] > MAX_ROWS:
                        raise SourceError("too_many_rows")
                    flow = _flow(row, at, proto) if len(row) == len(head) else None
                    if flow is None:
                        counts.rows["corrupt"] += 1
                    else:
                        found.append(flow)
                        counts.labels[row[at[-1]]] += 1
    if counts.rows["corrupt"] * 1000 > counts.rows["read"]:
        raise SourceError("too_many_corrupt_rows")
    found.sort(key=lambda f: f.start)
    return _once(found, counts)


def _flow(row: list[str], at: list[int], proto: str) -> Flow | None:
    c_ip, c_port, s_ip, s_port, first, net_c, net_s, label = (row[i] for i in at)
    try:
        start = float(first) / 1000
        ports = int(c_port), int(s_port)
        ip_address(c_ip), ip_address(s_ip)
    except ValueError:
        return None
    if not math.isfinite(start) or start <= 0 or not all(0 <= p <= 65535 for p in ports):
        return None
    return Flow(start, proto, c_ip, s_ip, ports[1], (proto, c_ip, c_port, s_ip, s_port),
                net_c in INSIDE, net_s in INSIDE, label_class(label))  # fmt: skip


def _once(ordered: Iterable[Flow], counts: Counts) -> list[Flow]:
    last: dict[tuple[str, ...], Flow] = {}
    out = []
    for flow in ordered:
        before = last.get(flow.key)
        if before is not None and flow.start - before.start <= SAME_FLOW_SECONDS:
            counts.rows["duplicate"] += 1
            if before.kind != flow.kind:  # two probes, two labels: nobody knows
                before.kind = "unknown"
                counts.rows["duplicate_with_other_label"] += 1
            continue
        last[flow.key] = flow
        out.append(flow)
    counts.rows["kept"] = len(out)
    return out


# --------------------------------------------------------------------------------------- windows
@dataclass
class _Past:
    targets: dict[str, int] = field(default_factory=dict)  # target -> last window it was tried in
    ports: dict[int, int] = field(default_factory=dict)
    starts: deque[tuple[int, int]] = field(default_factory=deque)

    def trim(self, index: int) -> None:
        for table in (self.targets, self.ports):
            for key in [k for k, w in table.items() if w <= index - LONG]:
                del table[key]  # type: ignore[arg-type]
        while self.starts and self.starts[0][0] <= index - LONG:
            self.starts.popleft()


def _entropy(some: Counter[str]) -> float:
    total = some.total()
    return -sum(n / total * math.log2(n / total) for n in some.values()) or 0.0


def features(
    out: list[Flow], incoming: list[Flow], past: _Past, index: int, age: int
) -> tuple[list[float], dict[str, str]]:
    """Values of one device window. ``age``: whole windows since the environment's first flow."""
    value: dict[str, float] = {}
    missing: dict[str, str] = {}
    tcp = [f for f in out if f.proto == "tcp"]
    value["tcp_starts_out"], value["udp_starts_out"] = len(tcp), len(out) - len(tcp)
    value["tcp_starts_in"] = sum(f.proto == "tcp" for f in incoming)
    value["udp_starts_in"] = len(incoming) - value["tcp_starts_in"]
    targets = Counter(f.server for f in tcp)
    pairs = {(f.server, f.port) for f in tcp}
    value["targets"], value["target_ports"] = len(targets), len({p for _, p in pairs})
    value["targets_per_port_max"] = max(Counter(p for _, p in pairs).values(), default=0)
    value["ports_per_target_max"] = max(Counter(t for t, _ in pairs).values(), default=0)
    past.trim(index)
    if not targets:
        missing["new_target_share"] = missing["target_entropy_bits"] = "no_connection_attempt"
    else:
        value["target_entropy_bits"] = _entropy(targets)
        if age < LONG:
            missing["new_target_share"] = "history_too_short"
        else:
            value["new_target_share"] = sum(t not in past.targets for t in targets) / len(targets)
    past.targets.update(dict.fromkeys(targets, index))
    past.ports.update(dict.fromkeys((p for _, p in pairs), index))
    past.starts.append((index, len(out)))
    value["attempt_targets_1m"] = sum(w > index - SHORT for w in past.targets.values())
    value["attempt_targets_10m"] = len(past.targets)
    value["attempt_ports_10m"] = len(past.ports)
    if out:
        value["peak_second_start_share"] = max(
            Counter(int(f.start) for f in out).values()
        ) / len(out)  # fmt: skip
    else:
        missing["peak_second_start_share"] = "no_outgoing_start"
    gaps = [(b.start - a.start) * 1000 for a, b in pairwise(out)]
    if len(gaps) < 2 or sum(gaps) <= 0:
        missing["start_gap_mean_ms"] = missing["start_gap_cv"] = "too_few_starts"
    else:
        mean = sum(gaps) / len(gaps)
        value["start_gap_mean_ms"] = mean
        value["start_gap_cv"] = math.sqrt(sum((g - mean) ** 2 for g in gaps) / len(gaps)) / mean
    if age < LONG:
        missing["log_starts_1m_vs_10m"] = "history_too_short"
    else:
        short = sum(n for w, n in past.starts if w > index - SHORT) / SHORT
        value["log_starts_1m_vs_10m"] = math.log(
            (short + 1) / (sum(n for _, n in past.starts) / LONG + 1)
        )
    return [float(value[n]) if n in value else math.nan for n in ORDER], missing


def windows(environment: str, ordered: list[Flow], counts: Counts) -> Iterator[Window]:
    """Device windows in time order. The first and the last window of the recording are partial."""
    if not ordered:
        return
    first = int(ordered[0].start) // WINDOW_SECONDS
    final = int(ordered[-1].start) // WINDOW_SECONDS
    number: dict[str, int] = {}
    past: dict[str, _Past] = defaultdict(_Past)
    at = 0
    while at < len(ordered):
        index = int(ordered[at].start) // WINDOW_SECONDS
        out: dict[str, list[Flow]] = defaultdict(list)
        incoming: dict[str, list[Flow]] = defaultdict(list)
        while at < len(ordered) and int(ordered[at].start) // WINDOW_SECONDS == index:
            flow = ordered[at]
            if flow.client_inside:
                out[flow.client].append(flow)
            if flow.server_inside:
                incoming[flow.server].append(flow)
            at += 1
        for device in [*out, *(d for d in incoming if d not in out)]:
            number.setdefault(device, len(number) + 1)
            mine, others = out.get(device, []), incoming.get(device, [])
            row, missing = features(mine, others, past[device], index, index - first)
            role = window_role({f.kind for f in mine}, {f.kind for f in others})
            if index in (first, final):
                role = "abstain:partial_window"
            counts.windows[role] += 1
            yield Window(environment, number[device], index * WINDOW_SECONDS, row, missing, role)
