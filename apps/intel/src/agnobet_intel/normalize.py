"""Defensive parsing and canonical indicator values. Feed content is untrusted.

* JSON: strict UTF-8 by default (per-provider ``replace`` policy only where
  a provider's large catalog should not be lost to one bad byte, counted as
  ``encoding_repairs``); nesting depth bounded *before* parsing; record
  counts bounded.
* Values: control, bidi-override and other format characters rejected; sizes
  bounded; IPs canonical via :mod:`ipaddress`; domains lower-cased, IDNA
  (punycode) encoded, label-validated — never resolved; URLs parsed, only
  http(s), no userinfo, no fragment, default port dropped — never fetched.
* Network indicators must be globally routable unless the provider is the
  synthetic lab fixture (documentation ranges): a feed listing 10.0.0.1
  would otherwise flag internal hosts (feed poisoning).
"""

from __future__ import annotations

import ipaddress
import json
import re
import unicodedata
from datetime import UTC, date, datetime
from typing import Any, Literal
from urllib.parse import urlsplit, urlunsplit

IndicatorType = Literal[
    "ipv4", "ipv6", "cidr", "domain", "url", "ja3", "ja4", "md5", "sha1", "sha256"
]
MATCHABLE: frozenset[str] = frozenset({"ipv4", "ipv6", "cidr", "domain", "url"})
"""Types with a comparable field in today's telemetry. JA3/JA4 and file hashes
are stored but never matched: no sensor field carries them yet."""

MAX_DEPTH = 32
MAX_TEXT = 2048
MAX_TAGS = 16
MAX_ATTRS = 24
_HEX = {"md5": 32, "sha1": 40, "sha256": 64}
_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")
_CVE = re.compile(r"^CVE-\d{4}-\d{4,}$")
_TAG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._:+/#-]{0,63}$")


class Rejected(ValueError):
    """A single record or value is invalid; ``code`` is a fixed reason."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


# --------------------------------------------------------------------------- JSON


def _depth_ok(raw: bytes, limit: int) -> bool:
    depth, in_str, esc = 0, False, False
    for b in raw:
        if in_str:
            if esc:
                esc = False
            elif b == 0x5C:
                esc = True
            elif b == 0x22:
                in_str = False
        elif b == 0x22:
            in_str = True
        elif b in (0x5B, 0x7B):
            depth += 1
            if depth > limit:
                return False
        elif b in (0x5D, 0x7D):
            depth -= 1
    return True


def load_json(
    raw: bytes, *, encoding_errors: Literal["strict", "replace"] = "strict"
) -> tuple[Any, int]:
    """Parse untrusted JSON. Returns (document, number of repaired characters)."""
    if not _depth_ok(raw, MAX_DEPTH):
        raise Rejected("json_too_deep")
    try:
        text = raw.decode("utf-8", errors=encoding_errors)
    except UnicodeDecodeError as exc:
        raise Rejected("invalid_encoding") from exc
    repairs = text.count("�") - raw.decode("utf-8", errors="ignore").count("�")
    try:
        return json.loads(text), max(0, repairs)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise Rejected("invalid_json") from exc


# --------------------------------------------------------------------------- text


def clean_text(value: object, *, limit: int = MAX_TEXT, required: bool = False) -> str | None:
    if value is None or value == "":
        if required:
            raise Rejected("missing_field")
        return None
    if not isinstance(value, str):
        raise Rejected("wrong_type")
    text = value.strip()
    # Printable ASCII cannot contain control/format characters: skip the per-char scan.
    if not (text.isascii() and text.isprintable()) and any(
        unicodedata.category(c) in {"Cc", "Cf", "Cs", "Co"} and c not in "\t" for c in text
    ):
        raise Rejected("control_characters")
    if len(text) > limit:
        raise Rejected("too_long")
    if required and not text:
        raise Rejected("missing_field")
    return text or None


def clean_tags(values: object) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, list):
        raise Rejected("wrong_type")
    out: list[str] = []
    for v in values[:MAX_TAGS]:
        try:
            t = clean_text(v, limit=64)
        except Rejected:
            continue  # a hostile or oversized tag is dropped, the record is kept
        if t and _TAG.fullmatch(t) and t not in out:
            out.append(t)
    return out


def clean_attrs(attrs: dict[str, object]) -> dict[str, str | int | float | bool]:
    """Flat, bounded scalar metadata; anything else is dropped."""
    out: dict[str, str | int | float | bool] = {}
    for k, v in list(attrs.items())[:MAX_ATTRS]:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", k) or v is None:
            continue
        if isinstance(v, bool | int | float):
            out[k] = v
        elif isinstance(v, str):
            try:
                t = clean_text(v, limit=256)
            except Rejected:
                continue
            if t:
                out[k] = t
    return out


# --------------------------------------------------------------------------- time


def parse_time(value: object) -> datetime | None:
    """Accepts ISO 8601, 'YYYY-MM-DD HH:MM:SS[ UTC]' and 'YYYY-MM-DD' (UTC)."""
    if value in (None, ""):
        return None
    if not isinstance(value, str) or len(value) > 40:
        raise Rejected("invalid_timestamp")
    text = value.strip().removesuffix(" UTC").replace("Z", "+00:00")
    try:
        if len(text) == 10:
            d = date.fromisoformat(text)
            ts = datetime(d.year, d.month, d.day, tzinfo=UTC)
        else:
            ts = datetime.fromisoformat(text.replace(" ", "T", 1))
    except ValueError as exc:
        raise Rejected("invalid_timestamp") from exc
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)
    ts = ts.astimezone(UTC)
    if not datetime(1990, 1, 1, tzinfo=UTC) <= ts <= datetime(2100, 1, 1, tzinfo=UTC):
        raise Rejected("timestamp_out_of_range")
    return ts


# --------------------------------------------------------------------------- values


def _routable(ip: ipaddress.IPv4Address | ipaddress.IPv6Address, lab: bool) -> None:
    if lab:
        doc = (
            ipaddress.ip_network("192.0.2.0/24"),
            ipaddress.ip_network("198.51.100.0/24"),
            ipaddress.ip_network("203.0.113.0/24"),
            ipaddress.ip_network("2001:db8::/32"),
        )
        if any(ip.version == n.version and ip in n for n in doc):
            return
        raise Rejected("lab_value_outside_documentation_ranges")
    if not ip.is_global or ip.is_multicast:
        raise Rejected("non_global_address")


def ip(value: str, *, lab: bool = False) -> tuple[IndicatorType, str]:
    try:
        addr = ipaddress.ip_address(value.strip())
    except ValueError as exc:
        raise Rejected("invalid_ip") from exc
    _routable(addr, lab)
    return ("ipv4" if addr.version == 4 else "ipv6"), str(addr)


def cidr(value: str, *, lab: bool = False) -> tuple[IndicatorType, str]:
    try:
        net = ipaddress.ip_network(value.strip(), strict=True)
    except ValueError as exc:
        raise Rejected("invalid_cidr") from exc
    if net.prefixlen < (16 if net.version == 4 else 32):
        raise Rejected("cidr_too_broad")  # a /8 "indicator" would flag a continent
    _routable(net.network_address, lab)
    return "cidr", str(net)


def domain(value: str, *, lab: bool = False) -> tuple[IndicatorType, str]:
    text = clean_text(value, limit=253, required=True) or ""
    text = text.lower().rstrip(".")
    if text.startswith("*."):
        raise Rejected("wildcard_domain")
    try:
        ipaddress.ip_address(text)
    except ValueError:
        pass
    else:
        raise Rejected("ip_as_domain")
    try:
        ascii_name = text.encode("idna").decode("ascii")
    except (UnicodeError, ValueError) as exc:
        raise Rejected("invalid_idna") from exc
    labels = ascii_name.split(".")
    if len(ascii_name) > 253 or len(labels) < 2 or not all(_LABEL.fullmatch(lb) for lb in labels):
        raise Rejected("invalid_domain")
    if labels[-1].isdigit():
        raise Rejected("invalid_domain")
    if lab != (labels[-1] in {"test", "example", "invalid"}):
        raise Rejected("lab_value_outside_reserved_names" if lab else "reserved_tld")
    return "domain", ascii_name


def url(value: str, *, lab: bool = False) -> tuple[IndicatorType, str]:
    text = clean_text(value, limit=MAX_TEXT, required=True) or ""
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError as exc:
        raise Rejected("invalid_url") from exc
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"} or not parts.hostname:
        raise Rejected("unsupported_url_scheme")
    if parts.username or parts.password:
        raise Rejected("url_with_credentials")
    host = parts.hostname
    try:
        _, host = ip(host, lab=lab)
    except Rejected as exc:
        if exc.code == "non_global_address" or exc.code.startswith("lab_"):
            raise
        _, host = domain(host, lab=lab)
    default = {"http": 80, "https": 443}[scheme]
    netloc = host if port in (None, default) else f"{host}:{port}"
    path = parts.path or "/"
    return "url", urlunsplit((scheme, netloc, path, parts.query, ""))


def file_hash(value: str, kind: str) -> tuple[IndicatorType, str]:
    text = (clean_text(value, limit=64, required=True) or "").lower()
    if kind not in _HEX or not re.fullmatch(rf"[0-9a-f]{{{_HEX[kind]}}}", text):
        raise Rejected("invalid_hash")
    return kind, text  # type: ignore[return-value]


def ja3(value: str) -> tuple[IndicatorType, str]:
    text = (clean_text(value, limit=32, required=True) or "").lower()
    if not re.fullmatch(r"[0-9a-f]{32}", text):
        raise Rejected("invalid_ja3")
    return "ja3", text


def cve(value: object) -> str:
    text = (clean_text(value, limit=32, required=True) or "").upper()
    if not _CVE.fullmatch(text):
        raise Rejected("invalid_cve")
    return text


def confidence(value: object) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise Rejected("invalid_confidence")
    try:
        c = float(value)
    except ValueError as exc:
        raise Rejected("invalid_confidence") from exc
    if not 0 <= c <= 100:
        raise Rejected("invalid_confidence")
    return c
