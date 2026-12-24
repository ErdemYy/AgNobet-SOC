"""Authentication abuse and lateral movement, judged by the server's own login record.

A connection is not a login attempt and an encrypted header holds no result. The only source of
"failed" is the server log. ``read_openssh`` turns a log that its owner exported into anonymous
events: it opens the file for reading, keeps no user name, and replaces addresses by keyed tags.
"""

import hashlib
import hmac
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import ip_address
from pathlib import Path
from typing import Any

from research.coverage import contract as c
from research.detection.release_parity import module

SERVICES = ("ssh", "rdp", "ftp", "web")
OUTCOMES = ("accepted", "failed")
LOG = ("clockSynced", "covers", "events")
EVENT = ("time", "service", "outcome", "client", "server")
TOLERANCE = 5.0  # seconds between two synchronised clocks; an assumption, not a measurement
# As in apps/correlator (recon_to_ssh): a login may follow the scan by at most one hour.
FOLLOW_SECONDS = 3600.0
SSHD = re.compile(
    r"^(?P<at>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})) \S+ sshd"
    r"(?:-session)?\[\d+\]: (?P<result>Accepted|Failed) \S+ for (?:invalid user )?.* "
    r"from (?P<ip>[0-9a-fA-F:.]+) port \d+(?: ssh2)?(?:: .*)?$"
)


@dataclass(frozen=True)
class Login:
    at: float
    service: str
    outcome: str
    client: str
    server: str


@dataclass(frozen=True)
class LoginLog:
    clock_synced: bool
    start: float
    end: float
    events: tuple[Login, ...]

    def covers(self, start: float, end: float) -> bool:
        return self.start <= start and end <= self.end


def tagger(key: bytes, kind: str) -> Any:
    if len(key) < 16:
        raise ValueError("the key is too short")

    def make(address: str) -> str:
        packed = ip_address(address).packed
        return f"{kind}-{hmac.new(key, packed, hashlib.sha256).hexdigest()[:12]}"

    return make


def read_log(table: Any) -> LoginLog:
    row = c.exact(table, LOG)
    span = c.exact(row["covers"], ("start", "end"))
    start, end = c.moment(span["start"]), c.moment(span["end"])
    if end <= start or not isinstance(row["events"], list):
        raise c.InputError("invalid_log")
    events = []
    for raw in row["events"]:
        e = c.exact(raw, EVENT)
        login = Login(
            at=c.moment(e["time"]),
            service=c.choice(e["service"], SERVICES),
            outcome=c.choice(e["outcome"], OUTCOMES),
            client=c.tag(e["client"]),
            server=c.tag(e["server"]),
        )
        if not start <= login.at <= end:
            raise c.InputError("event_outside_the_log")
        events.append(login)
    return LoginLog(c.flag(row["clockSynced"]), start, end, tuple(sorted(events, key=_at)))


def _at(login: Login) -> float:
    return login.at


def read_openssh(path: Path, *, key: bytes, server: str) -> tuple[dict[str, Any], Counter[str]]:
    """An exported sshd log as a login table, and how many lines were not login results.

    Only lines with a full time zone are read: "Dec 23 10:15:01" has no year and no zone, and a
    guessed one would shift every match. Such lines are counted and left out.
    """
    make, skipped, events = tagger(key, "client"), Counter[str](), []
    with path.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            m = SSHD.match(line.rstrip("\r\n"))
            if m is None:
                skipped["no_zone" if re.match(r"[A-Z][a-z]{2} +\d", line) else "other"] += 1
                continue
            try:
                client = make(m["ip"])
            except ValueError:
                skipped["other"] += 1
                continue
            at = datetime.fromisoformat(m["at"]).astimezone(UTC)
            events.append({"time": at.isoformat().replace("+00:00", "Z"), "service": "ssh",
                           "outcome": m["result"].lower(), "client": client,
                           "server": c.tag(server)})  # fmt: skip
    if not events:
        raise c.InputError("no_login_result_in_the_log")
    events.sort(key=lambda e: e["time"])
    covers = {"start": events[0]["time"], "end": events[-1]["time"]}
    # Whether the server's clock was synchronised is not in the log. The owner has to say it.
    return {"clockSynced": False, "covers": covers, "events": events}, skipped


ALARM = ("start", "end", "service", "client", "server", "connections")


def assess_auth(alarm: Any, log: LoginLog | None) -> c.Assessment:
    """One connection-rate alarm against the login record of the same client and server."""
    row = c.exact(alarm, ALARM)
    start, end = c.moment(row["start"]), c.moment(row["end"])
    service = c.choice(row["service"], SERVICES)
    client, server = c.tag(row["client"]), c.tag(row["server"])
    values: dict[str, Any] = {"connections": c.count(row["connections"]), "failed": None,
                              "accepted": None}  # fmt: skip
    if end < start:
        raise c.InputError("time_not_utc")
    if log is None:
        # No label is not a false alarm. The 101 IoT-23 alarms stay in this group.
        return c.insufficient("auth_abuse", "server_login_record", **values)
    if not log.clock_synced:
        return c.insufficient("auth_abuse", "synchronised_clock", **values)
    if not log.covers(start, end):
        return c.insufficient("auth_abuse", "login_record_for_this_time", **values)
    seen = Counter(
        e.outcome
        for e in log.events
        if (e.service, e.client, e.server) == (service, client, server)
        and start - TOLERANCE <= e.at <= end + TOLERANCE
    )
    values |= {"failed": seen["failed"], "accepted": seen["accepted"]}
    limit = module("live_ids", None).AuthAbuse.MIN_FTP_FAILURES
    if seen["failed"] >= limit:
        reasons = ["server_recorded_failed_logins"]
        if seen["accepted"]:
            reasons.append("a_login_was_accepted_too")
        return c.Assessment("auth_abuse", "corroborated", tuple(reasons), values=values)
    if seen["accepted"] and not seen["failed"]:
        return c.Assessment("auth_abuse", "expected", ("all_logins_accepted",), values=values)
    why = "few_failed_logins" if seen["failed"] else "connections_without_a_login_result"
    return c.Assessment("auth_abuse", "indicator", (why,), values=values)


SCAN = ("start", "end", "client", "targets")
WORK = ("start", "end", "client")


def assess_lateral(
    scan: Any, log: LoginLog | None, *, internal: Sequence[str], maintenance: Iterable[Any] = ()
) -> c.Assessment:
    """Reconnaissance by one internal device, then an accepted login on a device it had reached.

    The main system's ``recon_to_ssh`` joins two network signals. This check adds what it cannot
    know: whether the login succeeded, and whether the owner had announced the work.
    """
    row = c.exact(scan, SCAN)
    start, end, client = c.moment(row["start"]), c.moment(row["end"]), c.tag(row["client"])
    targets = {c.tag(t) for t in row["targets"]}
    known = {c.tag(d) for d in internal}
    values: dict[str, Any] = {"targets": len(targets), "followedBy": None}
    if end < start:
        raise c.InputError("time_not_utc")
    if client not in known or not targets & known:
        # One computer sees its own traffic. Other devices' connections do not pass through it.
        return c.insufficient("lateral_movement", "view_of_both_devices", **values)
    if log is None:
        return c.insufficient("lateral_movement", "server_login_record", **values)
    if not log.clock_synced:
        return c.insufficient("lateral_movement", "synchronised_clock", **values)
    if not log.covers(start, min(end + FOLLOW_SECONDS, log.end)) or log.end <= end:
        return c.insufficient("lateral_movement", "login_record_for_this_time", **values)
    after = [
        e
        for e in log.events
        if e.client == client
        and e.server in targets & known
        and end - TOLERANCE <= e.at <= end + FOLLOW_SECONDS
    ]
    good = [e for e in after if e.outcome == "accepted"]
    values |= {"followedBy": len(after), "accepted": len(good)}
    if not after:
        return c.Assessment("lateral_movement", "nothing_seen", values=values)
    if not good:
        return c.Assessment("lateral_movement", "indicator", ("no_login_accepted",), values=values)
    for raw in maintenance:
        w = c.exact(raw, WORK)
        inside = c.moment(w["start"]) <= start and good[-1].at <= c.moment(w["end"])
        if c.tag(w["client"]) == client and inside:
            return c.Assessment("lateral_movement", "expected", ("announced_maintenance",),
                                values=values)  # fmt: skip
    reasons = ("login_accepted_after_reconnaissance",)
    return c.Assessment("lateral_movement", "corroborated", reasons, values=values)
