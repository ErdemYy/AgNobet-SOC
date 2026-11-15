"""Versioned provider adapters. Formats verified against official docs (ADR-007 §3).

Each adapter turns one fetched document into :class:`Parsed`: normalized
indicator candidates (or KEV vulnerabilities), per-reason rejection counts,
and whether the document is a full **snapshot** (records absent from a
successful snapshot are expired) or an **increment** (absence means nothing).

==============  =========  ======================================================
adapter         version    source document
==============  =========  ======================================================
feodo           1          ``/downloads/ipblocklist.json``: list of {ip_address,
                           port, status, hostname, as_number, as_name, country,
                           first_seen "YYYY-MM-DD HH:MM:SS", last_online
                           "YYYY-MM-DD", malware}; 30-day snapshot; no
                           confidence published.
threatfox       1          POST ``/api/v1/`` {"query": "get_iocs", "days": N},
                           header Auth-Key; {query_status, data: [{id, ioc,
                           ioc_type, threat_type, malware(_printable),
                           confidence_level 0-100, first_seen, last_seen, tags,
                           reference}]}; increment; IOCs expire after 6 months.
otx             1          GET ``/api/v1/pulses/subscribed`` (modified_since,
                           limit, page), header X-OTX-API-KEY; {results:
                           [{id, name, tags, indicators: [{id, indicator, type,
                           created, expiration, is_active}]}], next}; increment.
kev             1          CISA KEV JSON (schema draft-07): {title,
                           catalogVersion, dateReleased, count,
                           vulnerabilities: [{cveID, vendorProject, product,
                           vulnerabilityName, dateAdded, shortDescription,
                           requiredAction, dueDate, knownRansomwareCampaignUse,
                           cwes}]}; snapshot of a vulnerability catalog.
lab_fixture     1          committed synthetic file ``apps/intel/fixtures``
==============  =========  ======================================================
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Literal

from agnobet_intel import normalize as n
from agnobet_intel.normalize import Rejected

ADAPTER_VERSIONS = {"feodo": 1, "threatfox": 1, "otx": 1, "kev": 1, "lab_fixture": 1}
THREATFOX_RETENTION = timedelta(days=180)  # "we are expiring IOCs that are older than 6 months"


@dataclass(frozen=True, slots=True)
class Candidate:
    type: str
    value: str
    source_record_id: str
    source_reference: str | None
    first_seen: datetime | None
    last_seen: datetime | None
    expires_at: datetime | None
    revoked: bool
    revocation_reason: str | None
    confidence: float | None
    confidence_scale: str | None
    severity: str | None
    classification: str | None
    tags: list[str]
    match_subdomains: bool
    attributes: dict[str, str | int | float | bool]
    raw_sha256: str


@dataclass(frozen=True, slots=True)
class Vulnerability:
    cve_id: str
    vendor: str
    product: str
    name: str
    date_added: date
    due_date: date | None
    short_description: str
    required_action: str
    known_ransomware_use: str | None
    cwes: list[str]


@dataclass(slots=True)
class Parsed:
    mode: Literal["snapshot", "increment"]
    candidates: list[Candidate] = field(default_factory=list)
    vulnerabilities: list[Vulnerability] = field(default_factory=list)
    rejections: Counter[str] = field(default_factory=Counter)
    records_seen: int = 0
    encoding_repairs: int = 0
    catalog_version: str | None = None
    next_page: str | None = None

    def reject(self, code: str) -> None:
        self.rejections[code] += 1


def _digest(record: object) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True, default=str).encode()).hexdigest()


def _records(doc: Any, key: str | None, parsed: Parsed, limit: int) -> list[Any]:
    items = doc.get(key) if key and isinstance(doc, dict) else doc
    if not isinstance(items, list):
        raise Rejected("unexpected_document_shape")
    if len(items) > limit:
        raise Rejected("too_many_records")
    parsed.records_seen += len(items)
    return items


# --------------------------------------------------------------------------- feodo


def parse_feodo(raw: bytes, *, max_records: int) -> Parsed:
    doc, _ = n.load_json(raw)
    out = Parsed("snapshot")
    for rec in _records(doc, None, out, max_records):
        try:
            if not isinstance(rec, dict):
                raise Rejected("record_not_object")
            kind, value = n.ip(str(rec.get("ip_address") or ""))
            port = rec.get("port")
            if port is not None and (not isinstance(port, int) or not 0 < port < 65536):
                raise Rejected("invalid_port")
            malware = n.clean_text(rec.get("malware"), limit=64)
            status = n.clean_text(rec.get("status"), limit=16)
            out.candidates.append(
                Candidate(
                    type=kind,
                    value=value,
                    source_record_id=f"{value}:{port or 0}",
                    source_reference=f"https://feodotracker.abuse.ch/browse/host/{value}/",
                    first_seen=n.parse_time(rec.get("first_seen")),
                    last_seen=n.parse_time(rec.get("last_online")),
                    expires_at=None,  # snapshot: expires when absent from the feed
                    revoked=False,
                    revocation_reason=None,
                    confidence=None,
                    confidence_scale=None,
                    severity=None,
                    classification="botnet_cc",
                    tags=n.clean_tags([t for t in (malware, status) if t]),
                    match_subdomains=False,
                    attributes=n.clean_attrs(
                        {
                            "port": port,
                            "malware": malware,
                            "c2_status": status,
                            "as_number": rec.get("as_number"),
                            "country": rec.get("country"),
                        }
                    ),
                    raw_sha256=_digest(rec),
                )
            )
        except Rejected as exc:
            out.reject(exc.code)
    return out


# --------------------------------------------------------------------------- threatfox

_TF_TYPES = {"ip:port", "domain", "url", "md5_hash", "sha256_hash", "sha1_hash"}


def parse_threatfox(raw: bytes, *, max_records: int) -> Parsed:
    doc, _ = n.load_json(raw)
    out = Parsed("increment")
    if not isinstance(doc, dict):
        raise Rejected("unexpected_document_shape")
    status = doc.get("query_status")
    if status == "no_result":
        return out
    if status != "ok":
        raise Rejected("provider_error")
    for rec in _records(doc, "data", out, max_records):
        try:
            if not isinstance(rec, dict):
                raise Rejected("record_not_object")
            ioc_type = rec.get("ioc_type")
            raw_ioc = n.clean_text(rec.get("ioc"), required=True) or ""
            if ioc_type not in _TF_TYPES:
                raise Rejected("unsupported_type")
            port: int | None = None
            if ioc_type == "ip:port":
                host, _, p = raw_ioc.rpartition(":")
                if not p.isdigit():
                    raise Rejected("invalid_port")
                port = int(p)
                kind, value = n.ip(host.strip("[]"))
            elif ioc_type == "domain":
                kind, value = n.domain(raw_ioc)
            elif ioc_type == "url":
                kind, value = n.url(raw_ioc)
            else:
                kind, value = n.file_hash(raw_ioc, str(ioc_type).removesuffix("_hash"))
            rid = n.clean_text(str(rec.get("id") or ""), limit=64, required=True) or ""
            first = n.parse_time(rec.get("first_seen"))
            last = n.parse_time(rec.get("last_seen"))
            anchor = last or first
            out.candidates.append(
                Candidate(
                    type=kind,
                    value=value,
                    source_record_id=rid,
                    source_reference=f"https://threatfox.abuse.ch/ioc/{rid}/",
                    first_seen=first,
                    last_seen=last,
                    expires_at=anchor + THREATFOX_RETENTION if anchor else None,
                    revoked=False,
                    revocation_reason=None,
                    confidence=n.confidence(rec.get("confidence_level")),
                    confidence_scale="threatfox_0_100",
                    severity=None,
                    classification=n.clean_text(rec.get("threat_type"), limit=64),
                    tags=n.clean_tags(rec.get("tags")),
                    match_subdomains=False,
                    attributes=n.clean_attrs(
                        {
                            "port": port,
                            "malware": rec.get("malware_printable") or rec.get("malware"),
                        }
                    ),
                    raw_sha256=_digest(rec),
                )
            )
        except Rejected as exc:
            out.reject(exc.code)
    return out


# --------------------------------------------------------------------------- otx

_OTX: dict[str, str] = {
    "IPv4": "ip",
    "IPv6": "ip",
    "domain": "domain",
    "hostname": "domain",
    "URL": "url",
    "FileHash-MD5": "md5",
    "FileHash-SHA1": "sha1",
    "FileHash-SHA256": "sha256",
    "JA3": "ja3",
}


def parse_otx(raw: bytes, *, max_records: int) -> Parsed:
    doc, _ = n.load_json(raw)
    out = Parsed("increment")
    if not isinstance(doc, dict):
        raise Rejected("unexpected_document_shape")
    nxt = doc.get("next")
    out.next_page = (
        nxt
        if isinstance(nxt, str) and nxt.startswith("https://otx.alienvault.com/api/v1/")
        else None
    )
    pulses = doc.get("results")
    if not isinstance(pulses, list):
        raise Rejected("unexpected_document_shape")
    for pulse in pulses[:1000]:
        if not isinstance(pulse, dict) or not isinstance(pulse.get("indicators"), list):
            out.reject("pulse_not_object")
            continue
        pulse_id = n.clean_text(str(pulse.get("id") or ""), limit=64) or "unknown"
        pulse_tags = n.clean_tags(pulse.get("tags"))
        for ind in _records(pulse, "indicators", out, max_records):
            try:
                if not isinstance(ind, dict):
                    raise Rejected("record_not_object")
                mapping = _OTX.get(str(ind.get("type")))
                if mapping is None:
                    raise Rejected("unsupported_type")
                value_raw = n.clean_text(ind.get("indicator"), required=True) or ""
                if mapping == "ip":
                    kind, value = n.ip(value_raw)
                elif mapping == "domain":
                    kind, value = n.domain(value_raw)
                elif mapping == "url":
                    kind, value = n.url(value_raw)
                elif mapping == "ja3":
                    kind, value = n.ja3(value_raw)
                else:
                    kind, value = n.file_hash(value_raw, mapping)
                active = ind.get("is_active", 1) not in (0, False)
                rid = f"{pulse_id}:{n.clean_text(str(ind.get('id') or value), limit=60)}"
                out.candidates.append(
                    Candidate(
                        type=kind,
                        value=value,
                        source_record_id=rid[:128],
                        source_reference=f"https://otx.alienvault.com/pulse/{pulse_id}",
                        first_seen=n.parse_time(ind.get("created")),
                        last_seen=n.parse_time(ind.get("created")),
                        expires_at=n.parse_time(ind.get("expiration")),
                        revoked=not active,
                        revocation_reason=None if active else "provider_inactive",
                        confidence=None,
                        confidence_scale=None,
                        severity=None,
                        classification=n.clean_text(ind.get("role"), limit=64),
                        tags=pulse_tags,
                        match_subdomains=False,
                        attributes=n.clean_attrs({"pulse": pulse_id}),
                        raw_sha256=_digest(ind),
                    )
                )
            except Rejected as exc:
                out.reject(exc.code)
    return out


# --------------------------------------------------------------------------- kev


def _date(value: object, required: bool = True) -> date | None:
    ts = n.parse_time(value)
    if ts is None:
        if required:
            raise Rejected("missing_field")
        return None
    return ts.date()


def parse_kev(raw: bytes, *, max_records: int) -> Parsed:
    # Some free-text fields of the published catalog already contain literal
    # U+FFFD characters (text damaged upstream; measured 2026-11-15: valid UTF-8,
    # 0 repairs). Defensively, a future invalid byte is decoded as U+FFFD and
    # counted (``encoding_repairs``) instead of rejecting a 1 700-entry catalog.
    doc, repairs = n.load_json(raw, encoding_errors="replace")
    out = Parsed("snapshot", encoding_repairs=repairs)
    if not isinstance(doc, dict) or not {"catalogVersion", "vulnerabilities"} <= set(doc):
        raise Rejected("unexpected_document_shape")
    out.catalog_version = n.clean_text(doc.get("catalogVersion"), limit=32, required=True)
    for rec in _records(doc, "vulnerabilities", out, max_records):
        try:
            if not isinstance(rec, dict):
                raise Rejected("record_not_object")
            cwes = rec.get("cwes") or []
            out.vulnerabilities.append(
                Vulnerability(
                    cve_id=n.cve(rec.get("cveID")),
                    vendor=n.clean_text(rec.get("vendorProject"), limit=200, required=True) or "",
                    product=n.clean_text(rec.get("product"), limit=200, required=True) or "",
                    name=n.clean_text(rec.get("vulnerabilityName"), limit=500, required=True) or "",
                    date_added=_date(rec.get("dateAdded")) or date.min,
                    due_date=_date(rec.get("dueDate"), required=False),
                    short_description=n.clean_text(
                        rec.get("shortDescription"), limit=4000, required=True
                    )
                    or "",
                    required_action=n.clean_text(
                        rec.get("requiredAction"), limit=4000, required=True
                    )
                    or "",
                    known_ransomware_use=n.clean_text(
                        rec.get("knownRansomwareCampaignUse"), limit=32
                    ),
                    cwes=[c for c in cwes if isinstance(c, str) and len(c) <= 16][:16]
                    if isinstance(cwes, list)
                    else [],
                )
            )
        except Rejected as exc:
            out.reject(exc.code)
    return out


# --------------------------------------------------------------------------- lab


def parse_lab(raw: bytes, *, max_records: int) -> Parsed:
    """Synthetic fixture: {"schema": "agnobet-lab-intel/1", "indicators": [...]}.
    Values must be documentation addresses or reserved names."""
    doc, _ = n.load_json(raw)
    if not isinstance(doc, dict) or doc.get("schema") != "agnobet-lab-intel/1":
        raise Rejected("unexpected_document_shape")
    out = Parsed("snapshot")
    for rec in _records(doc, "indicators", out, max_records):
        try:
            if not isinstance(rec, dict):
                raise Rejected("record_not_object")
            t = rec.get("type")
            v = str(rec.get("value") or "")
            if t in ("ipv4", "ipv6"):
                kind, value = n.ip(v, lab=True)
            elif t == "cidr":
                kind, value = n.cidr(v, lab=True)
            elif t == "domain":
                kind, value = n.domain(v, lab=True)
            elif t == "url":
                kind, value = n.url(v, lab=True)
            elif t == "ja3":
                kind, value = n.ja3(v)
            else:
                raise Rejected("unsupported_type")
            rid = n.clean_text(rec.get("id"), limit=64, required=True) or ""
            out.candidates.append(
                Candidate(
                    type=kind,
                    value=value,
                    source_record_id=rid,
                    source_reference=None,
                    first_seen=n.parse_time(rec.get("first_seen")),
                    last_seen=n.parse_time(rec.get("last_seen")),
                    expires_at=n.parse_time(rec.get("expires_at")),
                    revoked=bool(rec.get("revoked", False)),
                    revocation_reason="fixture_revoked" if rec.get("revoked") else None,
                    confidence=n.confidence(rec.get("confidence")),
                    confidence_scale="lab_0_100" if rec.get("confidence") is not None else None,
                    severity=None,
                    classification=n.clean_text(rec.get("classification"), limit=64),
                    tags=n.clean_tags(rec.get("tags")),
                    match_subdomains=bool(rec.get("match_subdomains", False)),
                    attributes=n.clean_attrs({"lab": True}),
                    raw_sha256=_digest(rec),
                )
            )
        except Rejected as exc:
            out.reject(exc.code)
    return out


PARSERS = {
    "feodo": parse_feodo,
    "threatfox": parse_threatfox,
    "otx": parse_otx,
    "kev": parse_kev,
    "lab_fixture": parse_lab,
}
