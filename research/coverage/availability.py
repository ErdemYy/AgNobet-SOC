"""DoS and DDoS: volume, reply visibility and service health are three separate facts.

The volume condition is the product's own (``SingleSourceFlood``, ``DistributedFlood``); it is read
from the code and not repeated here. Volume alone is an indicator. Only a service that recorded its
own trouble at the same time makes it ``corroborated``.
"""

from typing import Any

from research.coverage import contract as c
from research.detection.release_parity import module

HEALTH = ("healthy", "degraded", "unavailable", "unknown")
DECLARED = ("backup", "download", "video", "load_test", "broadcast_event")
VANTAGE = ("target", "participant", "transit", "unknown")
DOS_FIELDS = ("start", "seconds", "complete", "packets", "attempts", "repeatedSyn", "evaluable",
              "replied", "reverseSeen", "service", "declared")  # fmt: skip
DDOS_FIELDS = ("start", "seconds", "complete", "vantage", "visibleSources", "priorContactSources",
               "unsolicitedPackets", "allPackets", "topSourcePackets", "sharedAddressPossible",
               "service", "declared")  # fmt: skip


def _service(value: Any) -> tuple[str, bool]:
    """(health, usable). An unsynchronised clock cannot be joined to a traffic window."""
    if value is None:
        return "unknown", False
    row = c.exact(value, ("health", "clockSynced"))
    health = c.choice(row["health"], HEALTH)
    return health, c.flag(row["clockSynced"]) and health != "unknown"


def _judge(threat: str, heavy: bool, health: str, usable: bool, declared: str | None,
           reasons: list[str], values: dict[str, Any]) -> c.Assessment:  # fmt: skip
    hurt = usable and health in ("degraded", "unavailable")
    values["serviceEffect"] = health if usable else None
    if not heavy:
        return c.Assessment(threat, "nothing_seen", tuple(reasons), values=values)
    if hurt:
        return c.Assessment(threat, "corroborated", (*reasons, "service_trouble_at_the_same_time"),
                            values=values)  # fmt: skip
    if declared is not None:
        return c.Assessment(threat, "expected", (*reasons, f"declared_{declared}"), values=values)
    why = "service_stayed_healthy" if usable else "service_effect_not_measured"
    return c.Assessment(threat, "indicator", (*reasons, why), values=values)


def reply_share(row: dict[str, Any]) -> tuple[float | None, str | None]:
    """replied / evaluable, or null with the reason. Never 0 for a direction nobody saw."""
    attempts, evaluable, replied = (c.optional(row, k, c.count)
                                    for k in ("attempts", "evaluable", "replied"))  # fmt: skip
    if attempts is not None and evaluable is not None and evaluable > attempts:
        raise c.InputError("inconsistent_counts")
    if evaluable is not None and replied is not None and replied > evaluable:
        raise c.InputError("inconsistent_counts")
    if attempts is None:
        return None, "attempts_not_measured"
    if attempts == 0:
        return None, "no_attempt"
    if not c.flag(row["reverseSeen"]):
        return None, "reverse_direction_not_seen"
    if evaluable is None or replied is None:
        return None, "replies_not_measured"
    if evaluable == 0:
        return None, "no_evaluable_attempt"
    return round(replied / evaluable, 4), None


def assess_dos(record: Any) -> c.Assessment:
    row = c.exact(record, DOS_FIELDS)
    c.moment(row["start"])
    rule = module("live_ids", None).SingleSourceFlood
    seconds, packets = c.count(row["seconds"]), c.count(row["packets"])
    declared = c.optional(row, "declared", lambda v: c.choice(v, DECLARED))
    share, why = reply_share(row)
    health, usable = _service(row["service"])
    values: dict[str, Any] = {
        "packets": packets, "attempts": row["attempts"], "repeatedSyn": row["repeatedSyn"],
        "evaluable": row["evaluable"], "replied": row["replied"], "replyShare": share,
        "replyShareUnavailable": why,
    }  # fmt: skip
    if not c.flag(row["complete"]) or seconds != rule.seconds:
        return c.insufficient("dos", "complete_window", **values)
    if row["attempts"] is None or row["repeatedSyn"] is None:
        return c.insufficient("dos", "attempts", **values)
    # The product counts every SYN; repeats belong to the condition but not to the attempts.
    syn = c.count(row["attempts"]) + c.count(row["repeatedSyn"])
    heavy = packets >= rule.MIN_PACKETS and syn >= rule.MIN_NEW_CONNECTIONS
    reasons = ["volume_condition_met"] if heavy else []
    if heavy and share is not None:
        # A busy service can answer everything and an idle one nothing: context, not a decision.
        reasons.append("most_attempts_answered" if share >= 0.5 else "most_attempts_unanswered")
    return _judge("dos", heavy, health, usable, declared, reasons, values)


def assess_ddos(record: Any) -> c.Assessment:
    row = c.exact(record, DDOS_FIELDS)
    c.moment(row["start"])
    rule = module("live_ids", None).DistributedFlood
    vantage = c.choice(row["vantage"], VANTAGE)
    seen, prior = c.count(row["visibleSources"]), c.count(row["priorContactSources"])
    packets, every = c.count(row["unsolicitedPackets"]), c.count(row["allPackets"])
    top = c.count(row["topSourcePackets"])
    if prior > seen or top > packets or packets > every:
        raise c.InputError("inconsistent_counts")
    declared = c.optional(row, "declared", lambda v: c.choice(v, DECLARED))
    shared = c.optional(row, "sharedAddressPossible", c.flag)
    health, usable = _service(row["service"])
    values: dict[str, Any] = {
        "vantage": vantage, "visibleSources": seen, "newSources": seen - prior,
        # An address is not a sender: NAT merges senders and forged addresses invent them.
        "independentSources": None, "sourceCountReliable": False if shared is not False else None,
    }  # fmt: skip
    if vantage == "participant":
        return c.insufficient("ddos", "view_from_the_target", **values)
    if vantage != "target":
        return c.insufficient("ddos", "known_observation_point", **values)
    if not c.flag(row["complete"]) or c.count(row["seconds"]) != rule.seconds:
        return c.insufficient("ddos", "complete_window", **values)
    heavy = (
        seen >= rule.MIN_SOURCES
        and packets >= rule.MIN_PACKETS
        and top / packets <= rule.MAX_TOP_SHARE
        and packets / every >= rule.MIN_UNSOLICITED_SHARE
    )
    reasons = ["many_visible_sources"] if heavy else []
    if heavy and prior > seen / 2:
        reasons.append("most_sources_known_before")
    return _judge("ddos", heavy, health, usable, declared, reasons, values)
