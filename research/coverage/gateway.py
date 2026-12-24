"""ARP spoofing and suspected man-in-the-middle, from records that somebody already keeps.

The product's capture filter is ``ip or ip6``: it never sees an ARP frame, and it does not read
certificates. Nothing here changes that, asks another device, decrypts TLS or touches the trust
store. ``assess_neighbours`` reads an exported, anonymous list of neighbour changes;
``assess_mitm`` joins certificate events with gateway changes. One change alone decides nothing.
"""

from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from research.coverage import contract as c

WHY = ("learned", "dhcp_renewal", "failover", "device_replaced", "unknown")
CHANGE = ("time", "address", "hardware", "role", "why")
ROLES = ("gateway", "host")
HISTORY_SECONDS = 24 * 3600.0  # history before the judged period; an assumption
FLAP_SECONDS = 300.0  # two owners inside this span compete for one address; an assumption
TOGETHER_SECONDS = 600.0  # certificate and gateway change belong together; an assumption


def _changes(rows: Sequence[Any]) -> list[tuple[float, str, str, str, str]]:
    out = []
    for raw in rows:
        r = c.exact(raw, CHANGE)
        out.append((c.moment(r["time"]), c.tag(r["address"]), c.tag(r["hardware"]),
                    c.choice(r["role"], ROLES), c.choice(r["why"], WHY)))  # fmt: skip
    if out != sorted(out, key=lambda r: r[0]):
        raise c.InputError("changes_not_in_order")
    return out


def assess_neighbours(rows: Sequence[Any], *, start: str, end: str) -> c.Assessment:
    """Did one address get a competing hardware owner between ``start`` and ``end``?"""
    begin, stop = c.moment(start), c.moment(end)
    changes = _changes(rows)
    values: dict[str, Any] = {"changes": len(changes), "competing": 0, "claimedByOne": 0}
    before = [r for r in changes if r[0] < begin]
    if not before or begin - before[0][0] < HISTORY_SECONDS:
        # Without a history the first owner that is seen may already be the wrong one.
        return c.insufficient("arp_spoofing", "neighbour_history", **values)
    owner: dict[str, tuple[float, str]] = {}
    held: dict[str, set[str]] = defaultdict(set)
    competing, explained = [], 0
    pairs: dict[str, set[str]] = defaultdict(set)  # known standby pairs of one address
    for at, address, hardware, role, why in changes:
        if at > stop:
            break
        last = owner.get(address)
        changed = last is not None and last[1] != hardware
        if last is not None and changed and why == "failover":
            pairs[address] |= {last[1], hardware}
        if last is not None and changed and at >= begin:
            quick = at - last[0] <= FLAP_SECONDS
            known = {last[1], hardware} <= pairs[address]
            if why in ("dhcp_renewal", "failover", "device_replaced") or known:
                explained += 1
            else:
                competing.append((role, quick))
        if last is not None:
            held[last[1]].discard(address)
        held[hardware].add(address)
        owner[address] = at, hardware
    roles = {(a, r) for _, a, _, r, _ in changes}
    gateways = {a for a, r in roles if r == "gateway"}
    both = [h for h, addresses in held.items() if addresses & gateways and addresses - gateways]
    values |= {"competing": len(competing), "claimedByOne": len(both), "explained": explained}
    if competing and (both or any(quick for _, quick in competing)):
        why_now = "one_device_claims_gateway_and_host" if both else "owners_alternate_quickly"
        return c.Assessment("arp_spoofing", "corroborated", ("unexplained_owner_change", why_now),
                            values=values)  # fmt: skip
    if competing:
        return c.Assessment("arp_spoofing", "indicator", ("unexplained_owner_change",),
                            values=values)  # fmt: skip
    if explained:
        return c.Assessment("arp_spoofing", "expected", ("explained_owner_change",), values=values)
    return c.Assessment("arp_spoofing", "nothing_seen", values=values)


CERT = ("time", "service", "issuer", "previousIssuer", "key", "previousKey", "trust", "network")
TRUST = ("trusted", "untrusted", "unknown")
CONTEXT = ("knownProxyIssuers", "networkChanges")


def assess_mitm(
    certificates: Sequence[Any], neighbours: c.Assessment | None, gateway_changes: Sequence[str],
    context: Any,
) -> c.Assessment:  # fmt: skip
    """Certificate events of services this computer already knew, and the gateway's history."""
    ctx = c.exact(context, CONTEXT)
    proxies = {c.tag(i) for i in ctx["knownProxyIssuers"]}
    moves = [c.moment(t) for t in ctx["networkChanges"]]
    gateways = [c.moment(t) for t in gateway_changes]
    counts = dict.fromkeys(("renewed", "proxy", "networkChange", "unexplained"), 0)
    odd: list[tuple[float, str, bool]] = []
    first_seen = 0
    for raw in certificates:
        r = c.exact(raw, CERT)
        at, service = c.moment(r["time"]), c.tag(r["service"])
        c.tag(r["network"])
        issuer, key = c.tag(r["issuer"]), c.tag(r["key"])
        old_issuer = c.optional(r, "previousIssuer", c.tag)
        old_key = c.optional(r, "previousKey", c.tag)
        trust = c.choice(r["trust"], TRUST)
        if old_issuer is None or old_key is None:
            first_seen += 1  # nothing to compare with: neither good nor bad
            continue
        if issuer in proxies:
            counts["proxy"] += 1
        elif trust == "trusted" and issuer == old_issuer:
            counts["renewed"] += key != old_key
        elif trust == "trusted" and any(abs(at - m) <= TOGETHER_SECONDS for m in moves):
            counts["networkChange"] += 1
        elif trust == "untrusted" or issuer != old_issuer:
            counts["unexplained"] += 1
            odd.append((at, service, trust == "untrusted"))
    values: dict[str, Any] = counts | {"firstSeen": first_seen, "gatewayChanges": len(gateways)}
    if not certificates or first_seen == len(certificates):
        return c.insufficient("mitm", "certificate_history", **values)
    if neighbours is None or neighbours.verdict == "insufficient":
        return c.insufficient("mitm", "gateway_history", **values)
    near = [o for o in odd if any(abs(o[0] - g) <= TOGETHER_SECONDS for g in gateways)]
    arp = neighbours.verdict in ("indicator", "corroborated")
    if arp and any(untrusted for *_, untrusted in near) and len({s for _, s, _ in near}) >= 2:
        reasons = ("untrusted_certificates_on_several_services", "gateway_changed_at_the_same_time")
        return c.Assessment("mitm", "corroborated", reasons, values=values)
    if odd:
        return c.Assessment("mitm", "indicator", ("one_side_changed_only",), values=values)
    if arp:
        return c.Assessment("mitm", "indicator", ("gateway_changed_only",), values=values)
    if counts["renewed"] or counts["proxy"] or counts["networkChange"]:
        return c.Assessment("mitm", "expected", ("explained_certificate_change",), values=values)
    return c.Assessment("mitm", "nothing_seen", values=values)
