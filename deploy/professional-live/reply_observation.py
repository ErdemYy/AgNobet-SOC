"""DETECT-03B: how many TCP connection attempts of one flood window got a visible reply. Observation
only.

No rule, threshold, severity, merge key, quota or fingerprint reads this. The values describe the
window next to an alert and never say that its traffic is harmless: an overloaded service can still
answer.

Contract ``agnobet-reply-observation-v1``, for one source -> target pair and one 10 s tumbling
window:

* attempt     distinct (source port, target port) with a SYN that has no ACK. Port reuse inside the
              window counts once, so this is a lower bound. ``repeatedSyn`` holds the further SYN
              packets of the same attempts.
* evaluable   attempts whose first SYN came at least ``REPLY_WAIT`` before the window end. Later
              ones had no fair chance of a reply inside the window and are left out whether or not a
              reply was seen. The denominator.
* replied     evaluable attempts with a later SYN+ACK or RST from the target in the same window. A
              network reply.
* accepted    of those: a SYN+ACK was seen. ``refused``: only a RST.
* completed   accepted, and the source then sent an ACK without SYN. The handshake; not a finished
              connection.
* peerData    completed, and the target sent payload bytes. That bytes came back; not what they
              were.

``replyShare`` = replied / evaluable. It is null with a reason, never 0, when it cannot be known.
Ports live only inside the open window and are never written out. No address is added to the record.
"""

SCHEMA = "agnobet-reply-observation-v1"
REPLY_WAIT = 1.0  # seconds a reply needs a chance to arrive before the window ends
MAX_ATTEMPTS = (
    20_000  # attempts kept per open window, over all pairs; beyond it a pair is "capacity"
)
UNAVAILABLE = (
    "window_incomplete",
    "capacity",
    "no_attempt",
    "reverse_direction_not_seen",
    "no_evaluable_attempt",
)

SYN, RST, ACK = 0x02, 0x04, 0x10
ACCEPTED, REFUSED, COMPLETED, PEER_DATA = 1, 2, 4, 8


class ReplyObservation:
    """State of one open window. Bounded by its own constant: it never uses the engine's shared
    budget."""

    __slots__ = ("kept", "pairs")

    def __init__(self):
        # (source, target) -> {(sport, dport): [first SYN time, seen bits, SYN packets]}
        self.pairs = {}
        self.kept = 0

    def packet(self, stamp, row):
        flags = row.tcp_flags
        if flags & (SYN | ACK) == SYN:
            pair, ports = (row.src, row.dst), (row.sport, row.dport)
            tries = self.pairs.get(pair)
            known = None if tries is None else tries.get(ports)
            if known is not None:
                known[2] += 1
            elif self.kept < MAX_ATTEMPTS:
                if tries is None:
                    tries = self.pairs[pair] = {}
                tries[ports] = [stamp, 0, 1]
                self.kept += 1
            return  # a SYN that was not kept shows up as a count mismatch in view()
        tries = self.pairs.get((row.dst, row.src))
        if tries is not None:  # from the target
            seen = tries.get((row.dport, row.sport))
            if seen is not None:
                if flags & SYN:
                    seen[1] |= ACCEPTED
                elif flags & RST:
                    seen[1] |= REFUSED
                if row.tcp_payload and seen[1] & COMPLETED:
                    seen[1] |= PEER_DATA
        if flags & (SYN | RST | ACK) == ACK:  # from the source, after a SYN+ACK
            tries = self.pairs.get((row.src, row.dst))
            seen = None if tries is None else tries.get((row.sport, row.dport))
            if seen is not None and seen[1] & ACCEPTED:
                seen[1] |= COMPLETED

    def view(self, src, dst, *, syn, end, reverse_seen, local, window_ok, seconds):
        """``syn``: the rule's own SYN packet count; attempts are complete only when both agree."""
        tries = self.pairs.get((src, dst), {})
        complete = window_ok and sum(t[2] for t in tries.values()) == syn
        ready = [t[1] for t in tries.values() if t[0] <= end - REPLY_WAIT]
        why = (
            "window_incomplete"
            if not window_ok
            else "capacity"
            if not complete
            else "no_attempt"
            if not tries
            else "reverse_direction_not_seen"
            if not reverse_seen
            else "no_evaluable_attempt"
            if not ready
            else None
        )
        accepted = sum(1 for b in ready if b & ACCEPTED)
        refused = sum(1 for b in ready if b & REFUSED and not b & ACCEPTED)
        out = {
            "schema": SCHEMA,
            "protocol": "TCP",
            "direction": direction(src, dst, local),
            "windowSeconds": seconds,
            "replyWaitSeconds": REPLY_WAIT,
            "synPackets": syn,
            "attempts": len(tries) if complete else None,
            "repeatedSyn": syn - len(tries) if complete else None,
            "evaluable": len(ready) if complete else None,
        }
        counts = {
            "replied": accepted + refused,
            "accepted": accepted,
            "refused": refused,
            "completed": sum(1 for b in ready if b & COMPLETED),
            "peerData": sum(1 for b in ready if b & PEER_DATA),
        }
        out |= counts if why is None else dict.fromkeys(counts)
        out["replyShare"] = round(counts["replied"] / len(ready), 4) if why is None else None
        return out | {"unavailable": why, "usedInDecision": False}


def direction(src, dst, local):
    """Seen from this computer. ``unknown`` when the engine was not told the local addresses."""
    if local is None:
        return "unknown"
    return {(True, True): "internal", (True, False): "outbound", (False, True): "inbound"}.get(
        (src in local, dst in local), "unknown"
    )
