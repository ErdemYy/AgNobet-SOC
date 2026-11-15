"""Intelligence-derived DetectionSignals (``threat_intel.indicator_match``).

Design (ADR-007 §8): every match is an *enrichment record*
(``intel_matches``). A detection signal is created only when justified:

* method ``exact`` or ``network`` (or ``subdomain`` where the source itself
  declares subdomain semantics), indicator currently active from at least
  ``min_active_sources`` sources (stale/expired/revoked never count);
* one signal per (capture partition, acting host, indicator, hour window):
  deterministic id, so replay and re-matching never duplicate;
* severity **low** for a single reputation source; **medium** only with
  ``medium_min_providers`` independent providers, or one provider publishing
  confidence ≥ ``medium_min_provider_confidence`` on its own 0-100 scale.
  Intelligence alone never yields high/critical, and never an incident: the
  correlator needs independent behavioral evidence (``intel_corroboration``);
* no ATT&CK technique is asserted (a listed address says nothing about the
  technique used); ``mitre_note`` explains why;
* confidence is a documented heuristic, not a probability.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from agnobet_api.detection_models import DetectionSignalRecord
from agnobet_detector.engine import signal_id
from agnobet_intel.config import IntelConfig
from agnobet_schema import SIGNAL_SCHEMA_VERSION, DetectionSignal
from agnobet_schema.common import Severity
from agnobet_schema.models import (
    BehavioralContext,
    BilingualText,
    DetectionMethod,
    SignalEntity,
    SignalWindow,
    TriggeredCondition,
)

DETECTOR = "threat_intel"
DETECTOR_VERSION = "1.0.0"
RULES = {False: "listed_destination", True: "listed_source"}
"""Outbound contact with a listed value / a listed address acting (field ``src_ip``)."""
PRODUCER = "agnobet-intel"

FIELD_TEXT = {
    "dst_ip": ("contacted", "adresine bağlandı:"),
    "src_ip": ("was contacted by", "adresinden bağlantı aldı:"),
    "dns_query": ("looked up the name", "adını sorguladı:"),
    "http_host": ("sent plaintext HTTP to the host", "düz HTTP ile şu sunucuya istek gönderdi:"),
    "tls_sni": (
        "named in a TLS ClientHello (SNI) the host",
        "TLS ClientHello (SNI) içinde şu adı belirtti:",
    ),
    "http_url": ("requested the plaintext URL", "düz HTTP ile şu URL'yi istedi:"),
}

PENDING = """
SELECT m.id, m.observation_id AS ev, m.indicator_id, m.field, m.method, m.observed_at, m.run_id, m.sensor_id,
       m.origin, m.providers, m.active_sources, i.type, i.value,
       o.src_ip, o.dst_ip, o.dst_port,
       (SELECT max(s.provider_confidence) FROM intel_indicator_sources s
         JOIN intel_providers p ON p.id = s.provider_id
         WHERE s.indicator_id = i.id AND s.status = 'active'
           AND (m.origin = 'lab_simulation' OR NOT p.is_synthetic)) AS max_conf
FROM intel_matches m
JOIN intel_indicators i ON i.id = m.indicator_id
JOIN network_observations o ON o.id = m.observation_id
WHERE m.signal_id IS NULL AND m.status = 'active'
ORDER BY m.run_id, m.observed_at, m.id
LIMIT :limit
"""


@dataclass(frozen=True, slots=True)
class Built:
    row: dict[str, Any]
    match_ids: list[UUID]


def _window(first: datetime, last: datetime) -> tuple[datetime, datetime]:
    start = first.replace(minute=0, second=0, microsecond=0)
    end = last.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    return start, end


METHOD_TEXT = {
    "exact": ("exact match", "birebir eşleşme"),
    "network": ("inside a listed network range", "listelenen ağ aralığı içinde"),
    "subdomain": (
        "subdomain of a listed domain (provider-declared)",
        "listelenen alan adının alt alanı (sağlayıcı tanımlı)",
    ),
}


def counterpart(r: Any) -> tuple[str, str]:
    """What the acting host interacted with: the listed name for DNS lookups (the
    resolver is not the counterpart), otherwise the destination address."""
    if r.field == "src_ip":
        return ("listed_source", "")
    if r.field == "dns_query":
        return ("domain", str(r.value))
    return ("ip", str(r.dst_ip))


def build(group: list[Any], cfg: IntelConfig, config_version: str, now: datetime) -> Built:
    m0 = group[0]
    mc = cfg.matching
    inbound = m0.field == "src_ip"
    actor = str(m0.src_ip)
    kind, cp = counterpart(m0)
    other = None if kind == "domain" else str(m0.dst_ip)
    indicators = sorted({(m.type, m.value) for m in group})
    domains = sorted({v for t, v in indicators if t == "domain"})
    first = indicators[0][1]
    value = first if len(indicators) == 1 else f"{first} (+{len(indicators) - 1})"
    providers = sorted({p for m in group for p in m.providers})
    n_prov = len(providers)
    conf = max((m.max_conf for m in group if m.max_conf is not None), default=None)
    medium = n_prov >= mc.medium_min_providers or (
        conf is not None and conf >= mc.medium_min_provider_confidence
    )
    severity = "medium" if medium else "low"
    confidence = round(
        min(0.85, 0.3 + 0.15 * min(n_prov - 1, 2) + (0.25 * conf / 100 if conf is not None else 0)),
        3,
    )
    times = sorted(m.observed_at for m in group)
    w0, w1 = _window(times[0], times[-1])
    evidence = sorted({m.ev for m in group}, key=str)[: mc.max_evidence_ids]
    domain = cp if kind == "domain" else (domains[0] if domains else None)
    entity_kind = "host" if inbound else ("host_domain" if kind == "domain" else "host_pair")
    entity_key = (f"{actor}>listed" if inbound else f"{actor}>{cp}")[:400]
    partition = f"run:{m0.run_id}"
    rule = RULES[inbound]
    sid = signal_id(DETECTOR, config_version, rule, partition, entity_key, int(w0.timestamp()))
    fields = sorted({m.field for m in group})
    methods = sorted({m.method for m in group})
    verb_en = "; ".join(FIELD_TEXT[f][0] for f in fields)
    verb_tr = "; ".join(FIELD_TEXT[f][1] for f in fields)
    method_en = ", ".join(METHOD_TEXT[m][0] for m in methods)
    method_tr = ", ".join(METHOD_TEXT[m][1] for m in methods)
    listed = ", ".join(v for _, v in indicators[:5])
    prov_txt = ", ".join(providers)
    n_obs = len(evidence)
    title = {
        "en": f"Traffic involving listed indicators: {value}"[:200],
        "tr": f"Listelenmiş göstergelerle ilgili trafik: {value}"[:200],
    }
    explanation = {
        "en": (
            f"{actor} {verb_en}: {listed} ({method_en}) in {n_obs} observation(s). "
            f"Listed by {n_prov} active source(s): {prov_txt}. A reputation listing is "
            "context, not proof: listed addresses are often shared, reassigned or stale."
        )[:4000],
        "tr": (
            f"{actor} {verb_tr} {listed} ({method_tr}), {n_obs} gözlemde. "
            f"{n_prov} etkin kaynak listeliyor: {prov_txt}. İtibar listesi kanıt değil, "
            "bağlamdır: listelenen adresler çoğu zaman paylaşımlı, yeniden atanmış veya eskidir."
        )[:4000],
    }
    conditions = [
        TriggeredCondition(
            id="active_sources",
            metric="active_sources",
            operator=">=",
            threshold=float(mc.min_active_sources),
            observed=float(n_prov),
            met=n_prov >= mc.min_active_sources,
            required=True,
        ),
        TriggeredCondition(
            id="independent_providers",
            metric="independent_providers",
            operator=">=",
            threshold=float(mc.medium_min_providers),
            observed=float(n_prov),
            met=n_prov >= mc.medium_min_providers,
            required=False,
        ),
    ]
    if conf is not None:
        conditions.append(
            TriggeredCondition(
                id="provider_confidence",
                metric="max_provider_confidence",
                operator=">=",
                threshold=mc.medium_min_provider_confidence,
                observed=float(conf),
                met=conf >= mc.medium_min_provider_confidence,
                required=False,
            )
        )
    lab = m0.origin == "lab_simulation"
    context = BehavioralContext(
        rule=rule,
        config_version=config_version,
        entity=SignalEntity(
            kind=entity_kind,
            src_ip=actor,
            dst_ip=other,
            dst_port=None,
            domain=domain[:253] if domain else None,
        ),
        window=SignalWindow(
            start=w0, end=w1, first_observed_at=times[0], last_observed_at=times[-1]
        ),
        conditions=conditions,
        metrics={
            "indicator_type": m0.type,
            "field": m0.field,
            "method": m0.method,
            "providers": n_prov,
            "matches": len(group),
            "indicators": len(indicators),
            **({"max_provider_confidence": float(conf)} if conf is not None else {}),
        },
        title=BilingualText(**title),
        explanation=BilingualText(**explanation),
        mitre=[],
        mitre_note=BilingualText(
            en="A reputation match does not show which technique, if any, was used; no ATT&CK "
            "technique is asserted.",
            tr="İtibar eşleşmesi hangi tekniğin kullanıldığını göstermez; ATT&CK tekniği "
            "atanmamıştır.",
        ),
        evidence_count=len({m.ev for m in group}),
    )
    signal = DetectionSignal(
        schema_version=SIGNAL_SCHEMA_VERSION,
        id=sid,
        method=DetectionMethod.THREAT_INTEL,
        detector=DETECTOR,
        detector_version=DETECTOR_VERSION,
        rule_id=f"{DETECTOR}.{rule}",
        title=title["en"],
        description=explanation["en"],
        severity=Severity(severity),
        confidence=confidence,
        event_ids=evidence,
        mitre_techniques=[],
        detected_at=now,
        provenance={
            "origin": "lab_simulation" if lab else "derived",
            "producer": PRODUCER,
            "producer_version": DETECTOR_VERSION,
            "produced_at": now,
        },
        context=context,
    )
    row = {
        "id": sid,
        "schema_version": SIGNAL_SCHEMA_VERSION,
        "detector_id": DETECTOR,
        "detector_version": DETECTOR_VERSION,
        "config_version": config_version,
        "rule": rule,
        "severity": severity,
        "confidence": confidence,
        "entity_kind": entity_kind,
        "entity_key": entity_key,
        "src_ip": actor,
        "dst_ip": other,
        "dst_port": m0.dst_port if kind == "ip" else None,
        "domain": domain[:253] if domain else None,
        "partition": partition,
        "window_start": w0,
        "window_end": w1,
        "first_observed_at": times[0],
        "last_observed_at": times[-1],
        "detected_at": now,
        "event_ids": list(signal.event_ids),
        "evidence_count": len({m.ev for m in group}),
        "sensor_ids": sorted({m.sensor_id for m in group}, key=str),
        "run_ids": [m0.run_id],
        "origin": signal.provenance.origin.value,
        "is_synthetic": signal.provenance.is_synthetic,
        "mitre_techniques": [],
        "title_en": title["en"],
        "title_tr": title["tr"],
        "context": context.model_dump(mode="json"),
        "producer": PRODUCER,
        "producer_version": DETECTOR_VERSION,
    }
    return Built(row, [m.id for m in group])


async def emit(
    conn: AsyncConnection, cfg: IntelConfig, config_version: str, *, limit: int = 20_000
) -> tuple[int, int]:
    """Create signals for pending matches. Returns (signals inserted, matches linked)."""
    now = datetime.now(UTC)
    rows = (await conn.execute(text(PENDING), {"limit": limit})).all()
    groups: dict[tuple[Any, ...], list[Any]] = defaultdict(list)
    for r in rows:
        if r.method not in ("exact", "network", "subdomain"):
            continue
        actor = r.src_ip
        groups[
            (
                r.run_id,
                str(actor),
                counterpart(r),
                r.observed_at.replace(minute=0, second=0, microsecond=0),
            )
        ].append(r)
    inserted = linked = 0
    for group in groups.values():
        built = build(group, cfg, config_version, now)
        res = await conn.execute(
            insert(DetectionSignalRecord)
            .values(built.row)
            .on_conflict_do_nothing()
            .returning(DetectionSignalRecord.id)
        )
        inserted += len(res.all())
        upd = await conn.execute(
            text(
                "UPDATE intel_matches SET signal_id = :sid WHERE id = ANY(:ids) AND signal_id IS NULL"
            ),
            {"sid": built.row["id"], "ids": built.match_ids},
        )
        linked += int(upd.rowcount or 0)
    return inserted, linked
