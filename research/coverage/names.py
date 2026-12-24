"""DNS tunnelling and DGA from one summary of visible DNS metadata.

The product raises one general ``dns_anomaly`` signal. Both classes read the same signal, so the
pair is at most one finding (``independentFindings``). A tunnel is never established here: that
needs the resolver's own log or the endpoint. No malware family is named.
"""

from typing import Any

from research.coverage import contract as c
from research.detection.release_parity import module

SERVICES = ("cdn", "cloud", "antivirus", "telemetry")
FIELDS = ("start", "seconds", "client", "queries", "truncatedNames", "responsesSeen",
          "encryptedResolver", "suffixes", "nxdomainNames", "nxdomainEntropy",
          "searchSuffixMistake")  # fmt: skip
SUFFIX = ("suffix", "encodedNames", "distinctNames", "declaredService")


def assess_dns(record: Any) -> tuple[c.Assessment, c.Assessment]:
    """(tunnelling, DGA) for one client and one minute."""
    row = c.exact(record, FIELDS)
    c.moment(row["start"])
    c.tag(row["client"])
    rule = module("live_ids", None).DnsAnomaly
    queries, cut = c.count(row["queries"]), c.count(row["truncatedNames"])
    hidden = c.optional(row, "encryptedResolver", c.flag)
    base: dict[str, Any] = {
        "queries": queries, "truncatedShare": round(cut / queries, 4) if queries else None,
        "encryptedDnsInUse": hidden,
    }  # fmt: skip
    if cut > queries:
        raise c.InputError("inconsistent_counts")
    groups = [c.exact(s, SUFFIX) for s in row["suffixes"]]
    for g in groups:
        c.tag(g["suffix"])
        if c.count(g["encodedNames"]) > c.count(g["distinctNames"]):
            raise c.InputError("inconsistent_counts")
        c.optional(g, "declaredService", lambda v: c.choice(v, SERVICES))
    missing = []
    if c.count(row["seconds"]) != rule.seconds:
        missing.append("complete_window")
    if hidden:
        # Queries inside TLS or HTTPS are invisible; what is left is not this client's DNS.
        missing.append("clear_text_dns")
    if queries == 0:
        missing.append("dns_queries")
    elif cut / queries > rule.MAX_TRUNCATED_SHARE:
        missing.append("whole_names")
    if missing:
        return c.insufficient("dns_tunnel", *missing, **base), c.insufficient(
            "dga", *missing, **base
        )
    return _tunnel(groups, rule, base), _dga(row, rule, base)


def _tunnel(groups: list[dict[str, Any]], rule: Any, base: dict[str, Any]) -> c.Assessment:
    heavy = [g for g in groups if g["encodedNames"] >= rule.MIN_ENCODED]
    values = base | {"suffixesOverLimit": len(heavy)}
    if not heavy:
        return c.Assessment("dns_tunnel", "nothing_seen", values=values)
    open_ones = [g for g in heavy if g["declaredService"] is None]
    if not open_ones:
        kinds = sorted({f"declared_{g['declaredService']}" for g in heavy})
        return c.Assessment("dns_tunnel", "expected", tuple(kinds), values=values)
    reasons = ("many_encoded_names", "general_dns_anomaly_not_a_proven_tunnel")
    return c.Assessment("dns_tunnel", "indicator", reasons, values=values)


def _dga(row: dict[str, Any], rule: Any, base: dict[str, Any]) -> c.Assessment:
    if not c.flag(row["responsesSeen"]) or row["nxdomainNames"] is None:
        return c.insufficient("dga", "response_codes", **base)
    names = c.count(row["nxdomainNames"])
    values = base | {"nxdomainNames": names, "family": None}
    if names < rule.MIN_NXDOMAIN:
        return c.Assessment("dga", "nothing_seen", values=values)
    if row["nxdomainEntropy"] is None:
        return c.insufficient("dga", "name_variety", **values)
    if c.number(row["nxdomainEntropy"]) < rule.MIN_NX_ENTROPY:
        return c.Assessment("dga", "nothing_seen", ("names_look_ordinary",), values=values)
    if c.flag(row["searchSuffixMistake"]):
        return c.Assessment("dga", "expected", ("search_suffix_mistake",), values=values)
    return c.Assessment("dga", "indicator", ("many_random_missing_names",), values=values)


def findings(pair: tuple[c.Assessment, c.Assessment]) -> int:
    """How many findings the pair is worth: one signal, one finding."""
    return int(any(a.verdict in ("indicator", "corroborated") for a in pair))
