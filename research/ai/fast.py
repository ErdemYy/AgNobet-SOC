"""AI-02A. A faster extractor: the same v1 vectors, plus the v2 additions. Research only.

``features.py`` is frozen by the AI-01B record and stays the reference. This module changes how the
numbers are gathered, never what they mean: every window is closed by the reference code itself,
from the same counters. Speed comes from three things:

- an IPv4 header is read with one ``struct`` call and addresses stay bytes; an address object is
  never built. Anything unusual (options, fragments, IPv6, VLAN, short frames) goes to the sensor's
  own decoder, so odd packets cannot be read differently;
- each direction of a flow has one table entry; per-window counts live there and are summed once,
  when the window closes;
- expired flows are recognised when touched and swept once per window.

No packet is skipped and no feature is approximated.
"""

import struct
from collections import Counter, OrderedDict, deque
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

from research.ai import features as v1
from research.ai import features2 as v2
from research.ai.features import SNAPLEN, US, WINDOW_SECONDS, Decoder, FeatureWindows, Record

_IPV4 = struct.Struct("!HBxH2xHxB")  # from byte 12: EtherType, version+IHL, length, fragment, proto
_UDP = struct.Struct("!H")
_PORTS = struct.Struct("!HH")
FOLD = 8192  # packets between two folds of the arrival times; bounds their memory
EXPIRED = v1.FLOW_TTL_SECONDS * US
QUIET = v2.QUIET_SECONDS * US
WINDOW = WINDOW_SECONDS * US
GRACE = v1.GRACE_SECONDS * US


@dataclass(slots=True)
class _Part:
    """One flow (or one peer without ports) inside one window; d is the direction."""

    remote_of: tuple[tuple["_HostWindow", int, bytes], ...]  # (host window, side of d0, remote)
    times: tuple[list[int], ...]
    proto: str
    flow: bool
    n: list[int] = field(default_factory=lambda: [0, 0])
    size: list[int] = field(default_factory=lambda: [0, 0])
    first: int = 0
    last: int = 0
    known: bool = False
    todo: bool = True  # not every set entry could be reserved yet
    own: bool = False  # the host talks to itself
    held: set[int] = field(default_factory=set)  # hosts whose flow entry has its reservation
    owner: "_Slot | None" = None  # the flow still writing here; it knows the last packet


@dataclass(slots=True)
class _HostWindow:
    number: int
    times: list[int] = field(default_factory=list)
    host: v1._Host = field(default_factory=v1._Host)
    parts: list[_Part] = field(default_factory=list)
    last_second: int = -1
    keys: set[Any] = field(default_factory=set)  # flow keys that hold a reservation
    tried: set[tuple[bytes, int]] = field(default_factory=set)  # attempted (remote, port)
    events: set[bytes] = field(default_factory=set)  # peers with a contact event


@dataclass(slots=True)
class _Open:
    index: int
    meta: v1._Window = field(default_factory=v1._Window)
    hosts: dict[int, _HostWindow] = field(default_factory=dict)
    loose: dict[Any, _Part] = field(default_factory=dict)
    removed: dict[tuple[str, bytes], _Part] = field(default_factory=dict)
    closed: bool = False


@dataclass(slots=True)
class _Slot:
    """One flow, reachable through one table entry per direction."""

    keys: tuple[bytes, bytes]
    table: dict[bytes, tuple["_Slot", int]]
    local: tuple[tuple[int, int, bytes, int], ...]  # host, side of d0, remote, remote port
    proto: str
    origin: int
    first: int
    last: int
    seq: int
    known: bool
    attempt: _Open | None
    window: _Open
    part: _Part
    outcome: str | None = None
    closed: bool = False
    own: bool = False
    ports: tuple[int, ...] = ()  # per local host, see _ports


class FastWindows(FeatureWindows):
    """``run`` takes records and yields (v1 vector, v2 vector) pairs as windows close."""

    def __init__(
        self, scope: Iterable[Any], decode: Decoder, *, snaplen: int | None = SNAPLEN
    ) -> None:
        super().__init__(scope, decode)
        self.cut = snaplen
        self.local = {ip.packed: n for ip, n in self.scope.items()}
        self.tcp: dict[bytes, tuple[_Slot, int]] = {}
        self.udp: dict[bytes, tuple[_Slot, int]] = {}
        self.slots = 0
        self.victims: deque[tuple[_Slot, int]] = deque()
        self.open: OrderedDict[int, _Open] = OrderedDict()
        self.memory = {n: v2.HostMemory() for n in self.scope.values()}
        self.pairs: list[tuple[v1.WindowVector, v2.WindowVector2]] = []
        self.count = 0

    # ------------------------------------------------------------------------------------ input
    def feed(self, record: Record) -> list[v1.WindowVector]:
        return [a for a, _ in self.run((record,))]

    def feed_header(self, stamp: float, header: Any, *, undecodable: bool = False) -> Any:
        raise v1.FeatureError("records only; the reference extractor accepts headers")

    def report_loss(self, records: int) -> None:
        super().report_loss(records)
        for w in self.open.values():
            w.meta.lost += records

    def finish(self) -> list[v1.WindowVector]:
        return [a for a, _ in self.finish_pairs()]

    def finish_pairs(self) -> list[tuple[v1.WindowVector, v2.WindowVector2]]:
        if self.finished:
            raise v1.FeatureError("feature stream closed")
        self.finished = True
        while self.open:
            self._close_oldest()
        out, self.pairs = self.pairs, []
        return out

    def run(self, records: Iterable[Record]) -> Iterator[tuple[v1.WindowVector, v2.WindowVector2]]:
        if self.finished:
            raise v1.FeatureError("feature stream closed")
        ipv4, udp_length = _IPV4.unpack_from, _UDP.unpack_from
        cut, tcp, udp = self.cut, self.tcp, self.udp
        n = self.count
        last = -1 if self.last is None else self.last
        window = next(reversed(self.open.values())) if self.open else None
        until = (window.index + 1) * WINDOW if window else -1
        closes = self._next_close()
        for stamp, wire, frame in records:
            n += 1
            if not 0 <= stamp < 1e15:
                raise v1.FeatureError("invalid timestamp")
            now = round(stamp * US)
            regressed = False
            if now < last:
                regressed = last - now > v1.REGRESSION_SECONDS * US
                now = last
            last = now
            if now >= closes:
                self.last, self.count = now, n
                self._advance_open(now)
                closes = self._next_close()
                if self.pairs:
                    out, self.pairs = self.pairs, []
                    yield from out
            if now >= until or window is None:
                self.last, self.count = now, n
                self.first = now if self.first is None else self.first
                self._sweep(now)
                window = _Open(now // WINDOW)
                self.open[window.index] = window
                until, closes = (window.index + 1) * WINDOW, self._next_close()
            if regressed:
                window.meta.regressions += 1
            if not n % FOLD:
                self._fold()

            # The common case, read without building any object.
            if cut is not None and len(frame) > cut:
                frame = frame[:cut]
            size = len(frame)
            table = None
            flags = 0
            if size >= 42:
                kind, version, total, fragment, proto = ipv4(frame, 12)
                if (
                    kind == 0x0800
                    and version == 0x45
                    and not fragment & 0x3FFF
                    and 20 <= total <= wire - 14
                ):
                    have = (total if total < size - 14 else size - 14) - 20
                    if proto == 6 and have >= 20:
                        head = (frame[46] >> 4) * 4
                        if 20 <= head <= have:
                            table, flags = tcp, frame[47]
                    elif proto == 17 and have >= 8 and udp_length(frame, 38)[0] == total - 20:
                        table = udp
            if table is None:
                self.last = now
                self._other(now, n, wire, frame, window)
                continue
            entry = table.get(frame[26:38])
            if entry is None:
                a, b = self.local.get(frame[26:30]), self.local.get(frame[30:34])
                if a is None and b is None:
                    self.stats["outside_scope"] += 1
                    continue
                self.last = now
                name = "TCP" if proto == 6 else "UDP"
                sport, dport = _PORTS.unpack_from(frame, 34)
                self._packet(now, n, window, name, frame[26:30], frame[30:34], sport, dport,
                             total, flags if proto == 6 else None)  # fmt: skip
                continue
            slot, d = entry
            part = slot.part
            if (
                flags & 7
                or now - slot.last >= QUIET
                or slot.window is not window
                or part.todo
                or not part.n[d]  # the first packet of a direction also marks it as seen
            ):
                self.last = now
                self._known(now, n, window, slot, d, total, flags if proto == 6 else None)
                continue
            slot.last, slot.seq = now, n
            part.n[d] += 1
            part.size[d] += total
            for times in part.times:
                times.append(now)
        if n > self.count:
            self.count, self.last = n, last

    # ------------------------------------------------------------------------------- slower paths
    def _other(self, now: int, n: int, wire: int, frame: bytes, window: _Open) -> None:
        h = self.decode(frame, wire)
        if h is None:
            if len(frame) >= 14 and frame[12:14] in (b"\x08\x00", b"\x86\xdd"):
                window.meta.undecodable += 1
            self.stats["not_ip_or_undecodable"] += 1
            return
        source, target = h.src.packed, h.dst.packed
        if source not in self.local and target not in self.local:
            self.stats["outside_scope"] += 1
            return
        proto = "ICMP" if h.protocol == "ICMPv6" else h.protocol
        ports = proto in ("TCP", "UDP")
        if ports and h.sport is not None and h.dport is not None:
            size, whole = h.ip_bytes, h.transport_complete
            self._packet(now, n, window, proto, source, target, h.sport, h.dport, size,
                         h.tcp_flags, whole=whole)  # fmt: skip
            return
        # No ports to follow: counted per peer, outside the flow table.
        key = proto, source, target
        part = window.loose.get(key)
        if part is None:
            part = self._part(window, self._sides(source, target, 0, 0), proto, flow=False)
            window.loose[key] = part
        self._see(self._sides(source, target, 0, 0), 0)
        if part.todo:
            self._register(window, part, b"", ())
        self._add(part, 0, now, h.ip_bytes)
        for hw, _, _ in part.remote_of:
            hw.host.transport += ports
            hw.host.incomplete += ports and not h.transport_complete

    def _sides(
        self, source: bytes, target: bytes, sport: int, dport: int
    ) -> tuple[tuple[int, int, bytes, int], ...]:
        a, b = self.local.get(source), self.local.get(target)
        out = [] if a is None else [(a, 0, target, dport)]
        if b is not None and a != b:
            out.append((b, 1, source, sport))
        return tuple(out)

    def _see(self, sides: tuple[tuple[int, int, bytes, int], ...], d: int) -> None:
        for number, side, *_ in sides:
            self.seen[number][side ^ d] = True

    def _host(self, window: _Open, number: int) -> _HostWindow:
        hw = window.hosts.get(number)
        if hw is None:
            hw = window.hosts[number] = _HostWindow(number)
        return hw

    def _part(
        self, window: _Open, sides: tuple[tuple[int, int, bytes, int], ...], proto: str, *,
        flow: bool,
    ) -> _Part:  # fmt: skip
        if len(sides) == 1:  # one local end: by far the most common case
            number, side, remote, _ = sides[0]
            hw = window.hosts.get(number) or self._host(window, number)
            part = _Part(((hw, side, remote),), (hw.times,), proto, flow)
            hw.parts.append(part)
            return part
        links = tuple((self._host(window, h), side, remote) for h, side, remote, _ in sides)
        part = _Part(links, tuple(hw.times for hw, *_ in links), proto, flow)
        for hw, *_ in links:
            hw.parts.append(part)
        return part

    def _add(self, part: _Part, d: int, now: int, size: int | None) -> None:
        part.n[d] += 1
        if size is None:
            for hw, *_ in part.remote_of:
                hw.host.no_length += 1
        else:
            part.size[d] += size
        for times in part.times:
            times.append(now)

    def _take(self, window: _Open, hw: _HostWindow) -> bool:
        if self.state >= v1.MAX_STATE:
            hw.host.capped = True
            return False
        self.state += 1
        window.meta.items += 1
        return True

    def _register(self, window: _Open, part: _Part, key: bytes, ports: tuple[int, ...]) -> None:
        """The reference's reservations, in its order; retried until each one succeeded."""
        done = True
        for (hw, _, remote), port in zip(part.remote_of, ports or (0, 0), strict=False):
            s = hw.host
            if remote in s.remotes or self._take(window, hw):
                s.remotes.setdefault(remote, 0)
            else:
                done = False
            if not part.flow:
                continue
            if (part.proto, key) in hw.keys or self._take(window, hw):
                hw.keys.add((part.proto, key))
                part.held.add(hw.number)
            else:
                done = False
            if not part.known:
                continue
            groups: list[tuple[set[Any], Any]] = (
                [(s.contacted, remote), (s.ports_out, (part.proto, port))]
                if port >= 0
                else [(s.ports_in, (part.proto, ~port))]
            )
            for group, item in groups:
                if item not in group:
                    if self._take(window, hw):
                        group.add(item)
                    else:
                        done = False
        # Talking to itself, a host uses both ports as targets; each packet is looked at.
        part.todo = part.own or not done

    @staticmethod
    def _ports(slot: _Slot, d: int) -> tuple[int, ...]:
        """Per local host: the remote port if the host opened the flow, else ~(own port)."""
        first, second = _PORTS.unpack(slot.keys[0][-4:])
        if slot.own:
            return (first if d else second,)
        return tuple(
            port if slot.origin == side else ~(second if side else first)
            for _, side, _, port in slot.local
        )

    def _packet(
        self, now: int, n: int, window: _Open, proto: str, source: bytes, target: bytes,
        sport: int, dport: int, size: int | None, flags: int | None, *, whole: bool = True,
    ) -> None:  # fmt: skip
        """A packet with ports whose flow may be new. ``flags`` None on TCP: header incomplete."""
        table = self.tcp if proto == "TCP" else self.udp
        key = source + target + _PORTS.pack(sport, dport)
        entry = table.get(key)
        if entry is None:
            slot, d = self._new(now, n, window, table, key, proto, flags)
            self._count_known(now, n, window, slot, d, size, flags, repeat=False, fresh=True)
        else:
            slot, d = entry
            slot = self._known(now, n, window, slot, d, size, flags)
        if not whole:
            for hw, *_ in slot.part.remote_of:
                hw.host.incomplete += 1

    def _new(
        self, now: int, n: int, window: _Open, table: dict[bytes, tuple[_Slot, int]], key: bytes,
        proto: str, flags: int | None,
    ) -> tuple[_Slot, int]:  # fmt: skip
        self._room(now, window)
        source, target, sport, dport = _ends(key)
        back = target + source + _PORTS.pack(dport, sport)
        d = 0
        part = window.removed.pop((proto, key), None)
        if part is None and (proto, back) in window.removed:  # evicted earlier in this window
            part, d = window.removed.pop((proto, back)), 1
            key, back = back, key
            source, target, sport, dport = target, source, dport, sport
        sides = self._sides(source, target, sport, dport)
        if part is None:
            part = self._part(window, sides, proto, flow=True)
        slot = _Slot((key, back), table, sides, proto, d, now, now, n, False, None, window, part)
        slot.own = source == target
        part.owner, part.own = slot, slot.own
        table[back] = slot, 1
        table[key] = slot, 0
        self.slots += 1
        self._begin(now, window, slot, d, flags)
        return slot, d

    def _begin(self, now: int, window: _Open, slot: _Slot, d: int, flags: int | None) -> None:
        """A new flow in this slot: the first one, or a new connection on the same ports."""
        initial = flags is not None and flags & 0x17 == v1.SYN
        by_peer = flags is not None and flags & 0x12 == 0x12
        warm = self.first is not None and now - self.first >= EXPIRED
        slot.origin = d ^ 1 if by_peer else d
        slot.first, slot.known = now, initial if slot.proto == "TCP" else warm
        slot.attempt, slot.outcome, slot.closed = window if initial else None, None, False
        slot.ports = self._ports(slot, d)
        part = slot.part
        part.first, part.known, part.todo = now, slot.known, True
        if initial:
            self._tally(window, slot, "attempts")
            for number, side, remote, port in slot.local:
                hw = self._host(window, number)
                if (side == d or slot.own) and len(hw.tried) < v2.MAX_TRIED:
                    hw.tried.add((remote, port))

    def _tally(self, window: _Open, slot: _Slot, what: str) -> None:
        """One connection attempt or its result, for the client and for the server."""
        for number, side, *_ in slot.local:
            tally = getattr(self._host(window, number).host, what)
            if slot.own:
                tally[0] += 1
                tally[1] += 1
            else:
                tally[0 if side == slot.origin else 1] += 1

    def _known(
        self, now: int, n: int, window: _Open, slot: _Slot, d: int, size: int | None,
        flags: int | None,
    ) -> _Slot:  # fmt: skip
        if now - slot.last >= EXPIRED:
            self._drop(slot)
            slot, d = self._new(now, n, window, slot.table, slot.keys[d], slot.proto, flags)
            self._count_known(now, n, window, slot, d, size, flags, repeat=False, fresh=True)
            return slot
        repeat = fresh = False
        same_side = d == slot.origin or slot.keys[0] == slot.keys[1]
        if flags is not None and flags & 7:
            if flags & 0x17 == v1.SYN:
                if slot.closed or not same_side or slot.attempt is None:
                    fresh = True
                else:
                    repeat = True
            elif (
                not same_side
                and slot.attempt is not None
                and slot.outcome is None
                and (flags & 0x12 == 0x12 or flags & v1.RST)
            ):
                slot.outcome = "refused" if flags & v1.RST else "answered"
                if not slot.attempt.closed:
                    self._tally(slot.attempt, slot, slot.outcome)
        if fresh:
            self._turn(window, slot)
            self._room(now, window, keep=slot)
            self._begin(now, window, slot, d, flags)
        self._count_known(now, n, window, slot, d, size, flags, repeat=repeat, fresh=fresh)
        return slot

    def _turn(self, window: _Open, slot: _Slot) -> None:
        """The flow's first packet in a newer window: leave the old part, start another."""
        if slot.window is window:
            return
        slot.part.last = slot.last
        part = self._part(window, slot.local, slot.proto, flow=True)
        part.first, part.known, part.owner = slot.first, slot.known, slot
        part.own = slot.own
        slot.window, slot.part = window, part

    def _count_known(
        self, now: int, n: int, window: _Open, slot: _Slot, d: int, size: int | None,
        flags: int | None, *, repeat: bool, fresh: bool,
    ) -> None:  # fmt: skip
        self._turn(window, slot)
        self._see(slot.local, 0 if slot.own else d)
        if flags is not None and flags & 7:
            if flags & (v1.RST | v1.FIN) and slot.outcome != "refused":
                slot.closed = True
            for hw, *_ in slot.part.remote_of:
                hw.host.resets += bool(flags & v1.RST)
                if flags & 0x17 == v1.SYN:
                    hw.host.syn += 1
                    hw.host.syn_repeat += repeat
        if not repeat and (fresh or now - slot.last >= QUIET):
            for hw, side, remote in slot.part.remote_of:
                if side == slot.origin:
                    self.memory[hw.number].contact(remote, now)
                    hw.events.add(remote)
        part = slot.part
        if part.todo:
            one, two = slot.keys
            self._register(window, part, one if one < two else two,
                           self._ports(slot, d) if slot.own else slot.ports)  # fmt: skip
        slot.last, slot.seq = now, n
        self._add(part, d, now, size)

    # ------------------------------------------------------------------------------- flow table
    def _drop(self, slot: _Slot) -> None:
        slot.part.last = slot.last
        slot.part.owner = None
        slot.window.removed[slot.proto, slot.keys[0]] = slot.part
        for key in set(slot.keys):
            del slot.table[key]
        self.slots -= 1

    def _sweep(self, now: int) -> None:
        for table in (self.tcp, self.udp):
            old = {id(s): s for s, _ in table.values() if now - s.last >= EXPIRED}
            for slot in old.values():
                self._drop(slot)

    def _room(self, now: int, window: _Open, keep: _Slot | None = None) -> None:
        """At the flow limit the reference drops the least recently used flow; so does this."""
        while self.slots - (keep is not None) >= v1.MAX_FLOWS:
            if not self.victims:
                unique = {id(s): s for t in (self.tcp, self.udp) for s, _ in t.values()}
                order = sorted(unique.values(), key=lambda s: s.seq)
                self.victims.extend((s, s.seq) for s in order)
            slot, seq = self.victims.popleft()
            alive = slot.table.get(slot.keys[0])
            if slot is keep or alive is None or alive[0] is not slot or slot.seq != seq:
                continue
            if now - slot.last < EXPIRED:
                window.meta.evicted += 1
            self._drop(slot)

    # ------------------------------------------------------------------------------- closing
    def _next_close(self) -> float:
        if not self.open:
            return float("inf")
        return (next(iter(self.open)) + 1) * WINDOW + GRACE

    def _advance_open(self, now: int) -> None:
        while self.open and now >= self._next_close():
            self._close_oldest()

    def _fold(self) -> None:
        for window in self.open.values():
            for hw in window.hosts.values():
                _fold(hw)

    def _close_oldest(self) -> None:
        index, window = self.open.popitem(last=False)
        window.closed = True
        for hw in window.hosts.values():
            _fold(hw)
        extras = {}
        for number, hw in window.hosts.items():
            _settle(hw)
            window.meta.hosts[number] = hw.host
            extras[number] = hw
        self.windows[index] = window.meta
        vectors = super()._close()
        known = {v.host: v for v in vectors}
        assert self.first is not None  # noqa: S101 - set with the first window
        for number, memory in self.memory.items():
            idle = _HostWindow(number)
            values = memory.close(index, extras.get(number, idle), self.first, self.seen[number])
            if number in known:
                self.pairs.append((known[number], v2.vector(known[number], *values)))
        for hw in window.hosts.values():  # break the cycles; nothing waits for the collector
            for part in hw.parts:
                part.owner = None
            hw.parts.clear()


def _ends(key: bytes) -> tuple[bytes, bytes, int, int]:
    half = (len(key) - 4) // 2
    sport, dport = _PORTS.unpack(key[-4:])
    return key[:half], key[half : 2 * half], sport, dport


def _fold(hw: _HostWindow) -> None:
    """The reference's running mean and variance, in arrival order, over the waiting times."""
    times, s = hw.times, hw.host
    if not times:
        return
    last, gaps, mean, m2, longest = s.last, s.gaps, s.gap_mean, s.gap_m2, s.gap_max
    second, run = times[0] // US, 0
    edge = (second + 1) * US
    for now in times:
        if now >= edge:
            s.seconds[second] += run
            second, run = now // US, 0
            edge = (second + 1) * US
        run += 1
        if last is not None:
            gap = now - last
            gaps += 1
            delta = gap - mean
            mean += delta / gaps
            m2 += delta * (gap - mean)
            if gap > longest:
                longest = gap
        last = now
    s.seconds[second] += run
    s.last, s.gaps, s.gap_mean, s.gap_m2, s.gap_max = last, gaps, mean, m2, longest
    times.clear()


def _settle(hw: _HostWindow) -> None:
    """Sum the parts into the reference's own per-host counters."""
    s = hw.host
    protocols: Counter[str] = s.protocols
    for i, part in enumerate(hw.parts):
        side, remote = next((side, r) for h, side, r in part.remote_of if h is hw)
        if part.owner is not None and part.owner.part is part:
            part.last = part.owner.last
        if part.own:  # one side only, as in the reference
            part.n[0], part.n[1] = sum(part.n), 0
            part.size[0], part.size[1] = sum(part.size), 0
        out, inn = part.n[side], part.n[1 - side]
        s.packets[0] += out
        s.packets[1] += inn
        s.size[0] += part.size[side]
        s.size[1] += part.size[1 - side]
        protocols[part.proto] += out + inn
        if remote in s.remotes:
            s.remotes[remote] += out + inn
        if part.flow:
            s.transport += out + inn
            if hw.number in part.held:
                s.flows[i] = part.first, part.last, part.known
