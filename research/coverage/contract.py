"""MASTER-FINAL 07. Shared contract of the per-class coverage research.

Offline and off by default: nothing here is imported by the product, packaged, captured or sent.
Input is a JSON table of anonymous records. Names, addresses and hardware ids are refused, not
masked: whoever writes the table replaces them with tags such as ``client-1a2b3c`` first.

Every class answers with the same five verdicts. None of them says that an attack took place, and
``verifiedClass`` is always null: that needs a record from outside this computer.

* ``insufficient``  the question cannot be answered; ``missing`` says what is absent
* ``nothing_seen``  enough data, and no sign. Not a proof that nothing happened
* ``expected``      a sign that the owner declared as normal activity
* ``indicator``     one sign, with at least one ordinary explanation left
* ``corroborated``  two signs from different sources agree. Still a candidate
"""

import ipaddress
import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

SCHEMA = "agnobet-coverage-research-v1"
VERDICTS = ("insufficient", "nothing_seen", "expected", "indicator", "corroborated")
TAG = re.compile(r"[a-z][a-z0-9]{0,15}-[0-9a-f]{6,32}")
IPV4 = re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])")
MAC = re.compile(r"(?i)\b[0-9a-f]{2}(?:[:-][0-9a-f]{2}){5}\b")
NAME = re.compile(r"(?i)\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b")


class InputError(ValueError):
    """The table is refused as a whole. The message is a code and never repeats the content."""


@dataclass(frozen=True)
class Assessment:
    threat: str
    verdict: str
    reasons: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    values: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.verdict not in VERDICTS:
            raise ValueError("unknown verdict")
        if (self.verdict == "insufficient") != bool(self.missing):
            raise ValueError("an insufficient answer names what is missing, and only that one does")

    def public(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA, "threat": self.threat, "verdict": self.verdict,
            "reasons": list(self.reasons), "missing": list(self.missing),
            "values": dict(self.values), "verifiedClass": None, "operational": False,
        }  # fmt: skip


def insufficient(threat: str, *missing: str, **values: Any) -> Assessment:
    return Assessment(threat, "insufficient", missing=missing, values=values)


def refuse_identity(value: Any) -> None:
    """No address, hardware id or host name at any depth, in a key or in a value."""
    if isinstance(value, dict):
        for k, v in value.items():
            refuse_identity(k)
            refuse_identity(v)
    elif isinstance(value, list | tuple):
        for v in value:
            refuse_identity(v)
    elif isinstance(value, str) and not _is_time(value) and _names_somebody(value):
        raise InputError("identity_in_table")


def _names_somebody(text: str) -> bool:
    return any(p.search(text) for p in (IPV4, MAC, NAME)) or _is_ipv6(text)


def _is_ipv6(text: str) -> bool:
    try:
        return ipaddress.ip_address(text).version == 6
    except ValueError:
        return False


def _is_time(text: str) -> bool:
    try:
        moment(text)
    except InputError:
        return False
    return True


def moment(text: Any) -> float:
    """UTC only: a local time without its zone cannot be compared with another source."""
    if not isinstance(text, str) or not text.endswith("Z"):
        raise InputError("time_not_utc")
    try:
        return datetime.fromisoformat(text[:-1]).replace(tzinfo=UTC).timestamp()
    except ValueError as exc:
        raise InputError("time_not_utc") from exc


def tag(value: Any) -> str:
    if not isinstance(value, str) or not TAG.fullmatch(value):
        raise InputError("not_an_anonymous_tag")
    return value


def count(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InputError("not_a_count")
    return value


def number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise InputError("not_a_number")
    return float(value)


def choice(value: Any, allowed: Iterable[str]) -> str:
    if not isinstance(value, str) or value not in tuple(allowed):
        raise InputError("unknown_word")
    return value


def flag(value: Any) -> bool:
    if not isinstance(value, bool):
        raise InputError("not_a_flag")
    return value


def exact(record: Any, fields: Iterable[str]) -> dict[str, Any]:
    """Exactly these fields. An extra one could carry something nobody checked."""
    if not isinstance(record, dict) or set(record) != set(fields):
        raise InputError("unexpected_fields")
    refuse_identity(record)
    return dict(record)


def optional(record: Mapping[str, Any], name: str, parse: Any) -> Any:
    """null is "not measured". It is kept as None and is never read as zero."""
    return None if record[name] is None else parse(record[name])
