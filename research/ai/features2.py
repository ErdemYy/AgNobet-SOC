"""AI-02A. Feature schema v2: what one 10 s window cannot show. Research only, no model uses it.

v1 stays as it is, with its digest and its models. v2 keeps the v1 features that do not depend on
the length of a recording or on the network's position, and adds behaviour over 1 and 10 minutes.
A v2 vector has its own digest, so no AI-01A model can be given one by mistake.

Every value uses packets up to the end of its window (answers up to 3 s later, as in v1); nothing
later can reach it. Addresses are used to tell peers apart and never leave this module.
"""

import hashlib
import json
import math
from collections import Counter, OrderedDict, deque
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

from research.ai.features import FEATURES as V1_FEATURES
from research.ai.features import SCHEMA_SHA256 as V1_SHA256
from research.ai.features import US, WINDOW_SECONDS, WindowVector

SCHEMA = "agnobet-live-window-v2"
SHORT, LONG = 6, 60  # windows: 1 and 10 minutes
QUIET_SECONDS = 2  # a flow silent this long starts a new contact when it speaks again
MIN_CONTACTS, KEEP_CONTACTS = 8, 16  # as in V1's periodicity rule
SPARE = 8  # room for contacts that arrive before the window is closed, so none is pushed out
LONG_FLOW_SECONDS = 60  # flow age is cut here, so a longer recording cannot give a larger value
MAX_TRIED = 50_000  # attempted (peer, port) pairs in one window
MAX_TARGETS = 65_536  # attempted peers remembered for 10 minutes
MAX_ONCE, MAX_REGULAR = 65_536, 4_096  # peers seen once are kept apart from returning peers
CONTACT_TTL = 3600 * US
# Not carried into v2, with the reason.
DROPPED = {
    "flow_age_mean_s": "grows with the recording; replaced by long_flow_share",
    "flow_age_max_s": "grows with the recording; replaced by long_flow_share",
    "local_ports_targeted": "shows whether the device is reachable from outside, not behaviour",
}
ADDED = {
    "contact_interval_cv_min": "ratio",
    "targets_per_port_max": "count",
    "attempt_targets_1m": "count",
    "attempt_targets_10m": "count",
    "new_target_share": "share",
    "attempts_answered_share_1m": "share",
    "one_way_peer_share": "share",
    "long_flow_share": "share",
    "log_packets_1m_vs_10m": "ln ratio",
}
KEPT = tuple(n for n in V1_FEATURES if n not in DROPPED)
FEATURES = (*KEPT, *ADDED)
# Measured, then left out by the rule fixed beforehand (docs/evidence/ai-02a/features-v2.json).
REDUNDANT = {"targets_per_port_max": "follows tcp_attempts_out (Spearman 0.96)"}
SELECTED = tuple(n for n in FEATURES if n not in REDUNDANT)  # what a later training may use
_CONSTANTS = [SHORT, LONG, QUIET_SECONDS, MIN_CONTACTS, KEEP_CONTACTS, LONG_FLOW_SECONDS,
              MAX_TRIED, MAX_TARGETS, MAX_ONCE, MAX_REGULAR]  # fmt: skip
SCHEMA_SHA256 = hashlib.sha256(
    json.dumps([SCHEMA, V1_SHA256, FEATURES, ADDED, _CONSTANTS], separators=(",", ":")).encode()
).hexdigest()


@dataclass(frozen=True)
class WindowVector2:
    host: int
    start: int
    values: tuple[float | None, ...]
    missing: dict[str, str]
    quality: dict[str, Any]
    schema: str = SCHEMA
    schema_sha256: str = SCHEMA_SHA256

    def row(self) -> list[float]:
        return [math.nan if v is None else v for v in self.values]

    def named(self) -> dict[str, float | None]:
        return dict(zip(FEATURES, self.values, strict=True))


def vector(base: WindowVector, added: dict[str, float], missing: dict[str, str]) -> WindowVector2:
    old = base.named()
    values = [old[n] for n in KEPT] + [added.get(n) for n in ADDED]
    gaps = {n: why for n, why in base.missing.items() if n not in DROPPED} | missing
    return WindowVector2(base.host, base.start, tuple(values), gaps, base.quality)


def interval_cv(times: list[int]) -> float | None:
    gaps = [b - a for a, b in pairwise(times)]
    mean = sum(gaps) / len(gaps)
    if mean <= 0:
        return None
    return math.sqrt(sum((g - mean) ** 2 for g in gaps) / len(gaps)) / mean


@dataclass
class HostMemory:
    """What one device did over the last minutes. Bounded; a full table is reported as missing."""

    once: OrderedDict[bytes, int] = field(default_factory=OrderedDict)
    regular: OrderedDict[bytes, deque[int]] = field(default_factory=OrderedDict)
    targets: OrderedDict[bytes, int] = field(default_factory=OrderedDict)
    outcomes: deque[tuple[int, int, int]] = field(default_factory=deque)  # window, tried, answered
    totals: deque[tuple[int, int]] = field(default_factory=deque)  # window, packets
    regular_lost: int = -LONG  # window of the last forced eviction
    targets_lost: int = -LONG
    first_window: int | None = None

    def contact(self, peer: bytes, now: int) -> None:
        """The device turned to this peer after silence. A burst within 1 s is one contact."""
        times = self.regular.get(peer)
        if times is not None:
            if now - times[-1] >= US:
                times.append(now)
            self.regular.move_to_end(peer)
            return
        before = self.once.pop(peer, None)
        if before is not None and now - before < US:
            self.once[peer] = before
            return
        if before is not None and now - before < CONTACT_TTL:
            self.regular[peer] = deque((before, now), KEEP_CONTACTS + SPARE)
            if len(self.regular) > MAX_REGULAR:
                _, gone = self.regular.popitem(last=False)
                if now - gone[-1] < CONTACT_TTL:
                    self.regular_lost = now // (WINDOW_SECONDS * US)
            return
        self.once[peer] = now
        if len(self.once) > MAX_ONCE:  # a peer seen once has no interval; losing it costs little
            self.once.popitem(last=False)

    def close(
        self, index: int, hw: Any, first: int, seen: list[bool]
    ) -> tuple[dict[str, float], dict[str, str]]:
        """Values of window ``index``; windows are closed in order."""
        s, end = hw.host, (index + 1) * WINDOW_SECONDS * US
        self.first_window = first // (WINDOW_SECONDS * US)
        age = index - self.first_window  # whole windows before this one
        out: dict[str, float] = {}
        missing: dict[str, str] = {}

        # Regularity of the most regular peer the device turned to in this window.
        if not hw.events:
            missing["contact_interval_cv_min"] = "no_contact"
        elif index - self.regular_lost < LONG:
            missing["contact_interval_cv_min"] = "peer_memory_capacity"
        else:
            found = []
            for peer in hw.events:
                times = [t for t in self.regular.get(peer, ()) if t < end][-KEEP_CONTACTS:]
                cv = interval_cv(times) if len(times) >= MIN_CONTACTS else None
                if cv is not None:
                    found.append(cv)
            if found:
                out["contact_interval_cv_min"] = min(found)
            else:
                missing["contact_interval_cv_min"] = "too_few_contacts"

        # Spread of connection attempts.
        while self.targets and next(iter(self.targets.values())) <= index - LONG:
            self.targets.popitem(last=False)
        tried = {peer for peer, _ in hw.tried}
        fresh = sum(peer not in self.targets for peer in tried)
        for peer in tried:
            self.targets.pop(peer, None)
            self.targets[peer] = index
        while len(self.targets) > MAX_TARGETS:
            self.targets.popitem(last=False)
            self.targets_lost = index
        full = len(hw.tried) >= MAX_TRIED
        ports = Counter(port for _, port in hw.tried)
        recent = 0
        for when in reversed(self.targets.values()):
            if when <= index - SHORT:
                break
            recent += 1
        lost = index - self.targets_lost < LONG
        for name, value, blocked in (
            ("targets_per_port_max", max(ports.values(), default=0), full),
            ("attempt_targets_1m", recent, full or lost),
            ("attempt_targets_10m", len(self.targets), full or lost),
        ):
            if blocked:
                missing[name] = "peer_memory_capacity"
            else:
                out[name] = float(value)
        if not tried:
            missing["new_target_share"] = "no_connection_attempt"
        elif full or lost:
            missing["new_target_share"] = "peer_memory_capacity"
        elif age < SHORT:
            missing["new_target_share"] = "history_too_short"
        else:
            out["new_target_share"] = fresh / len(tried)

        # Results of attempts over one minute: a single window often has none or one.
        self.outcomes.append((index, s.attempts[0], s.answered[0]))
        while self.outcomes[0][0] <= index - SHORT:
            self.outcomes.popleft()
        attempts = sum(a for _, a, _ in self.outcomes)
        if not attempts:
            missing["attempts_answered_share_1m"] = "no_connection_attempt"
        elif not seen[1]:
            missing["attempts_answered_share_1m"] = "reverse_direction_not_seen"
        else:
            out["attempts_answered_share_1m"] = sum(a for *_, a in self.outcomes) / attempts

        # Peers that only spoke or only listened, and flows older than one minute.
        ways: dict[bytes, int] = {}
        known = older = 0
        for part in hw.parts:
            side, remote = next((side, r) for h, side, r in part.remote_of if h is hw)
            ways[remote] = ways.get(remote, 0) | bool(part.n[side]) | bool(part.n[1 - side]) << 1
            if part.flow:
                known += 1
                older += part.last - part.first >= LONG_FLOW_SECONDS * US
        if ways:
            out["one_way_peer_share"] = sum(w != 3 for w in ways.values()) / len(ways)
        else:
            missing["one_way_peer_share"] = "no_packet"
        if not known:
            missing["long_flow_share"] = "no_tcp_or_udp_flow"
        elif age <= LONG_FLOW_SECONDS // WINDOW_SECONDS:
            missing["long_flow_share"] = "history_too_short"
        else:
            out["long_flow_share"] = older / known

        # The last minute against the last ten.
        self.totals.append((index, sum(s.packets)))
        while self.totals[0][0] <= index - LONG:
            self.totals.popleft()
        if age < 2 * SHORT:
            missing["log_packets_1m_vs_10m"] = "history_too_short"
        else:
            span = min(LONG, age + 1)
            short = sum(p for i, p in self.totals if i > index - SHORT) / SHORT
            long = sum(p for _, p in self.totals) / span
            out["log_packets_1m_vs_10m"] = math.log((short + 1) / (long + 1))
        return out, missing
