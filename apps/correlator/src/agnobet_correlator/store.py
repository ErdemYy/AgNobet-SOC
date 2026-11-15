"""PostgreSQL I/O for the correlator.

:func:`process_signal` is the single durable step for one signal. In **one**
transaction it reads the signal's context (scope, duplicates, candidates,
evidence facts, incident membership), applies the pure decision
(:func:`engine.decide`) and writes the ``correlation_processed`` marker. The
marker is the acknowledgement: a crash or database failure anywhere before
the commit rolls everything back and the signal is simply processed again.

Idempotency does not depend on the marker alone:

* incident creation uses a deterministic ``correlation_key`` (``ON CONFLICT DO
  NOTHING``), so a second evaluation finds the existing incident;
* ``incident_signals`` has the primary key (incident, signal), so re-attaching
  is a no-op and produces no history entry and no score change;
* the incident row is locked (``FOR UPDATE``) while it is recomputed, so an
  analyst write and a correlator write are serialized; both increment
  ``version``.
"""

from __future__ import annotations

import hashlib
import ipaddress
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from agnobet_api.detection_models import DetectionSignalRecord
from agnobet_api.incident_models import (
    CorrelationProcessed,
    IncidentEntity,
    IncidentHistory,
    IncidentRecord,
    IncidentSignal,
)
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_correlator import text
from agnobet_correlator.config import LoadedConfig
from agnobet_correlator.engine import Attach, Decision, decide
from agnobet_correlator.entities import EntityResolver
from agnobet_correlator.model import Facts, Membership, SignalView
from agnobet_correlator.rules import RuleHit
from agnobet_correlator.scoring import Member, Score, score
from agnobet_schema import INCIDENT_SCHEMA_VERSION, IncidentCase

S = DetectionSignalRecord
P = CorrelationProcessed
I = IncidentRecord  # noqa: E741 - table alias
IS = IncidentSignal
H = IncidentHistory
OPEN = ("new", "triaged", "investigating")
ACTOR = "agnobet-correlator"
MAX_HISTORY_HITS = 20


class Reconsider(Exception):
    """The target incident changed state under us; re-evaluate the signal."""


@dataclass(frozen=True, slots=True)
class Result:
    signal_id: UUID
    outcome: str
    incident_id: UUID | None
    new_signals: int
    score: float | None


# --------------------------------------------------------------------------- reads


async def fetch_unprocessed(conn: AsyncConnection, limit: int) -> list[Any]:
    stmt = (
        select(S.__table__)
        .outerjoin(P, P.signal_id == S.id)
        .where(P.signal_id.is_(None))
        .order_by(S.window_end, S.id)
        .limit(limit)
    )
    return list((await conn.execute(stmt)).all())


async def scope_domains(conn: AsyncConnection, rows: list[Any]) -> dict[UUID, str]:
    """Origin + capture: ``lab|real:pcap:<sha256>`` for recordings (a replay of the
    same PCAP stays in one domain), ``lab|real:live:<sensor set>`` for live sensors."""
    run_ids = {r for row in rows for r in row.run_ids}
    shas: dict[UUID, str] = {}
    if run_ids:
        res = await conn.execute(
            select(AnalysisRun.id, AnalysisRun.pcap_sha256).where(AnalysisRun.id.in_(run_ids))
        )
        shas = {r[0]: r[1] for r in res.all()}
    out: dict[UUID, str] = {}
    for row in rows:
        tag = "lab" if row.origin == "lab_simulation" else "real"
        runs = sorted(row.run_ids, key=str)
        if runs:
            sha = shas.get(runs[0])
            out[row.id] = f"{tag}:pcap:{sha}" if sha else f"{tag}:run:{runs[0]}"
        else:
            sensors = ",".join(sorted(str(s) for s in row.sensor_ids))
            out[row.id] = f"{tag}:live:{hashlib.sha256(sensors.encode()).hexdigest()[:32]}"
    return out


def _processed_signals(scope: str) -> Any:
    return (
        select(S.__table__, P.scope_domain)
        .join(P, P.signal_id == S.id)
        .where(P.scope_domain == scope)
    )


async def find_duplicate(conn: AsyncConnection, s: SignalView) -> SignalView | None:
    row = (
        await conn.execute(
            _processed_signals(s.scope_domain)
            .where(P.fingerprint == s.fingerprint, P.outcome != "duplicate", S.id != s.id)
            .order_by(P.processed_at, S.id)
            .limit(1)
        )
    ).first()
    return SignalView.from_row(row, row.scope_domain) if row else None


async def newest_in_domain(conn: AsyncConnection, scope: str) -> datetime | None:
    value = await conn.scalar(
        select(func.max(P.last_observed_at)).where(P.scope_domain == scope, P.outcome != "stale")
    )
    return value if isinstance(value, datetime) else None


async def candidates(
    conn: AsyncConnection, s: SignalView, loaded: LoadedConfig
) -> list[SignalView]:
    cfg = loaded.config
    gap = timedelta(seconds=cfg.max_gap_seconds)
    ips = [s.src_ip] + ([s.dst_ip] if s.dst_ip else [])
    stmt = (
        _processed_signals(s.scope_domain)
        .where(
            P.outcome.not_in(("duplicate", "stale")),
            S.id != s.id,
            S.origin == s.origin,
            S.last_observed_at >= s.first_observed_at - gap,
            S.first_observed_at <= s.last_observed_at + gap,
            or_(S.src_ip.in_(ips), S.dst_ip == s.src_ip),
        )
        .order_by(S.first_observed_at, S.id)
        .limit(cfg.processing.max_candidates)
    )
    return [SignalView.from_row(r, r.scope_domain) for r in (await conn.execute(stmt)).all()]


def _answer_ips(attrs: dict[str, Any]) -> set[str]:
    out: set[str] = set()
    for key, value in attrs.items():
        if not (key.startswith("dns.answers") or key.startswith("dns.grouped.")):
            continue
        for token in str(value).split(","):
            try:
                out.add(str(ipaddress.ip_address(token.strip())))
            except ValueError:
                continue
    return out


async def facts(conn: AsyncConnection, signals: list[SignalView]) -> Facts:
    """Destination and DNS-answer facts of the evidence observations of scans and
    DNS signals (bounded by the signals' listed event ids)."""
    scans = [s for s in signals if s.detector == "port_scan"]
    dns = [s for s in signals if s.detector in {"dga", "dns_tunneling"}]
    ids = {e for s in scans + dns for e in s.event_ids}
    if not ids:
        return Facts()
    O = NetworkObservation  # noqa: E741, N806
    rows = (
        await conn.execute(select(O.id, O.dst_ip, O.attributes).where(O.id.in_(list(ids))))
    ).all()
    dst = {r[0]: str(r[1]) for r in rows}
    answers = {r[0]: _answer_ips(r[2] or {}) for r in rows}
    return Facts(
        contacted={s.id: frozenset(dst[e] for e in s.event_ids if e in dst) for s in scans},
        resolved={
            s.id: frozenset(ip for e in s.event_ids for ip in answers.get(e, ())) for s in dns
        },
    )


async def memberships(conn: AsyncConnection, ids: list[UUID]) -> dict[UUID, list[Membership]]:
    if not ids:
        return {}
    rows = (
        await conn.execute(
            select(IS.signal_id, I.id, I.status, I.created_at)
            .join(I, I.id == IS.incident_id)
            .where(IS.signal_id.in_(ids), IS.role != "duplicate")
        )
    ).all()
    out: dict[UUID, list[Membership]] = {}
    for sid, iid, status, created in rows:
        out.setdefault(sid, []).append(Membership(iid, status, created))
    return out


async def incident_size(conn: AsyncConnection, incident_id: UUID) -> int:
    return int(
        await conn.scalar(select(func.count()).select_from(IS).where(IS.incident_id == incident_id))
        or 0
    )


async def _members(conn: AsyncConnection, incident_id: UUID) -> list[tuple[SignalView, Any]]:
    rows = (
        await conn.execute(
            select(
                S.__table__,
                IS.role,
                IS.rule_id,
                IS.partner_signal_id,
                IS.independence.label("stored_independence"),
                I.scope_domain,
            )
            .join(IS, IS.signal_id == S.id)
            .join(I, I.id == IS.incident_id)
            .where(IS.incident_id == incident_id)
        )
    ).all()
    return [(SignalView.from_row(r, r.scope_domain), r) for r in rows]


# --------------------------------------------------------------------------- scoring


def _closeness(a: SignalView, b: SignalView, max_gap: int) -> float:
    start = max(a.first_observed_at, b.first_observed_at)
    end = min(a.last_observed_at, b.last_observed_at)
    gap = max(0.0, (start - end).total_seconds())
    return max(0.0, 1.0 - gap / max_gap) if max_gap else 0.0


async def flow_keys(conn: AsyncConnection, views: list[SignalView]) -> dict[UUID, frozenset[str]]:
    """Flow identifiers of the members' evidence observations (one query)."""
    ids = list({e for v in views for e in v.event_ids})
    if not ids:
        return {}
    O = NetworkObservation  # noqa: E741, N806
    rows = (
        await conn.execute(
            select(O.id, O.community_id, O.engine, O.engine_record_id).where(O.id.in_(ids))
        )
    ).all()
    out: dict[UUID, frozenset[str]] = {}
    for oid, community, engine, record in rows:
        k = {f"obs:{oid}"}
        if community:
            k.add(f"cid:{community}")
        if record:
            k.add(f"{engine}:{record}")
        out[oid] = frozenset(k)
    return out


def _score(
    members: list[tuple[SignalView, str, str | None, UUID | None]],
    anchor: str,
    loaded: LoadedConfig,
    resolver: EntityResolver,
    keys: dict[UUID, frozenset[str]] | None = None,
) -> Score:
    views = {v.id: v for v, *_ in members}
    built: list[Member] = []
    for view, role, rule_id, partner in members:
        rule = loaded.config.rule(rule_id) if rule_id else None
        close = None
        if rule is not None and partner in views:
            close = _closeness(views[partner], view, rule.max_gap_seconds)
        built.append(Member(view, role, rule_id, close))
    return score(built, resolver.internal(anchor), loaded.config, keys)


def _entities(views: list[SignalView], resolver: EntityResolver) -> set[tuple[str, str, str]]:
    out: set[tuple[str, str, str]] = set()
    for v in views:
        out.add(("ip", v.src_ip, "actor"))
        if v.dst_ip:
            out.add(("ip", v.dst_ip, "target" if resolver.internal(v.dst_ip) else "destination"))
        if v.domain:
            out.add(("domain", v.domain[:253], "domain"))
    return out


def _aggregate(views: list[SignalView]) -> dict[str, Any]:
    return {
        "first_observed_at": min(v.first_observed_at for v in views),
        "last_observed_at": max(v.last_observed_at for v in views),
        "detectors": sorted({v.detector for v in views}),
        "mitre_techniques": sorted({t for v in views for t in v.mitre})[:50],
        "sensor_ids": sorted({x for v in views for x in v.sensor_ids}, key=str),
        "run_ids": sorted({x for v in views for x in v.run_ids}, key=str),
        "signal_count": len(views),
    }


def _hit_details(hit: RuleHit) -> dict[str, Any]:
    en, tr = text.explanation(hit)
    return {
        "rule": hit.rule.id,
        "rule_version": hit.rule.version,
        "relation": hit.relation,
        "antecedent": str(hit.antecedent.id),
        "consequent": str(hit.consequent.id),
        "antecedent_rule": hit.antecedent.rule_id,
        "consequent_rule": hit.consequent.rule_id,
        "gap_seconds": round(hit.gap_seconds, 3),
        "explanation_en": en,
        "explanation_tr": tr,
    }


async def _history(
    conn: AsyncConnection,
    incident_id: UUID,
    now: datetime,
    action: str,
    version: int,
    details: dict[str, Any],
    *,
    from_status: str | None = None,
    to_status: str | None = None,
) -> None:
    await conn.execute(
        insert(H).values(
            incident_id=incident_id,
            occurred_at=now,
            actor_type="system",
            actor_id=ACTOR,
            action=action,
            from_status=from_status,
            to_status=to_status,
            version=version,
            request_id=None,
            details=details,
        )
    )


async def _insert_members(
    conn: AsyncConnection, incident_id: UUID, attach: list[Attach], now: datetime
) -> set[UUID]:
    if not attach:
        return set()
    rows = [
        {
            "incident_id": incident_id,
            "signal_id": a.signal.id,
            "role": a.role,
            "rule_id": a.hit.rule.id if a.hit else None,
            "relation": a.hit.relation if a.hit else None,
            "partner_signal_id": a.hit.partner_of(a.signal).id if a.hit else None,
            "duplicate_of": a.duplicate_of,
            "independence": 0.0 if a.role == "duplicate" else 1.0,
            "attached_at": now,
        }
        for a in attach
    ]
    res = await conn.execute(
        insert(IS).values(rows).on_conflict_do_nothing().returning(IS.signal_id)
    )
    return {r[0] for r in res.all()}


async def _refresh(
    conn: AsyncConnection,
    incident_id: UUID,
    anchor: str,
    loaded: LoadedConfig,
    resolver: EntityResolver,
) -> tuple[Score, dict[str, Any], list[SignalView]]:
    rows = await _members(conn, incident_id)
    members = [(v, r.role, r.rule_id, r.partner_signal_id) for v, r in rows]
    result = _score(members, anchor, loaded, resolver, await flow_keys(conn, [v for v, _ in rows]))
    stored = {v.id: r.stored_independence for v, r in rows}
    for sid, ind in result.independence.items():
        if stored.get(sid) != ind:  # only rows whose weight actually changed
            await conn.execute(
                update(IS)
                .where(IS.incident_id == incident_id, IS.signal_id == sid)
                .values(independence=ind)
            )
    counted = [v for v, role, *_ in members if role != "duplicate"]
    ents = _entities(counted, resolver)
    await conn.execute(
        insert(IncidentEntity)
        .values(
            [{"incident_id": incident_id, "kind": k, "value": v, "role": r} for k, v, r in ents]
        )
        .on_conflict_do_nothing()
    )
    return result, _aggregate(counted), counted


# --------------------------------------------------------------------------- writes


async def _create(
    conn: AsyncConnection,
    d: Decision,
    signal: SignalView,
    loaded: LoadedConfig,
    resolver: EntityResolver,
    now: datetime,
) -> Result:
    assert d.primary is not None  # noqa: S101
    assert d.incident_id is not None  # noqa: S101
    assert d.incident_key is not None  # noqa: S101
    primary = d.primary
    anchor = primary.antecedent.src_ip
    views = [a.signal for a in d.attach]
    members = [
        (
            a.signal,
            a.role,
            a.hit.rule.id if a.hit else None,
            a.hit.partner_of(a.signal).id if a.hit else None,
        )
        for a in d.attach
    ]
    sc = _score(members, anchor, loaded, resolver, await flow_keys(conn, views))
    agg = _aggregate(views)
    title_en, title_tr = text.title(primary)
    summary_en, summary_tr = text.summary(d.hits)
    expl_en, expl_tr = text.explanation(primary)
    lab = signal.origin == "lab_simulation"
    case = IncidentCase.model_validate(
        {
            "id": d.incident_id,
            "title": {"en": title_en, "tr": title_tr},
            "summary": {"en": summary_en, "tr": summary_tr},
            "basis": {
                "rule": primary.rule.id,
                "rule_version": primary.rule.version,
                "config_version": loaded.config.config_version,
                "relation": primary.relation,
                "explanation": {"en": expl_en, "tr": expl_tr},
                "signal_ids": [primary.antecedent.id, primary.consequent.id],
            },
            "severity": sc.severity,
            "risk_score": sc.value,
            "evidence_strength": sc.evidence_strength,
            "signal_ids": [v.id for v in views],
            "mitre_techniques": agg["mitre_techniques"],
            "first_observed_at": agg["first_observed_at"],
            "last_observed_at": agg["last_observed_at"],
            "created_at": now,
            "updated_at": now,
            "provenance": {
                "origin": "lab_simulation" if lab else "derived",
                "producer": ACTOR,
                "producer_version": loaded.config.config_version,
                "produced_at": now,
            },
        }
    )
    inserted = (
        await conn.execute(
            insert(I)
            .values(
                id=case.id,
                schema_version=INCIDENT_SCHEMA_VERSION,
                correlation_key=d.incident_key,
                rule_id=primary.rule.id,
                rule_version=primary.rule.version,
                config_version=loaded.config.config_version,
                rules=sorted({h.rule.id for h in d.hits}),
                detectors=agg["detectors"],
                title_en=title_en,
                title_tr=title_tr,
                summary_en=summary_en,
                summary_tr=summary_tr,
                status="new",
                severity=sc.severity,
                computed_severity=sc.severity,
                severity_override=None,
                risk_score=sc.value,
                evidence_strength=sc.evidence_strength,
                score_breakdown=sc.breakdown,
                anchor_ip=anchor,
                scope_domain=signal.scope_domain,
                origin=case.provenance.origin.value,
                is_synthetic=case.provenance.is_synthetic,
                sensor_ids=agg["sensor_ids"],
                run_ids=agg["run_ids"],
                mitre_techniques=agg["mitre_techniques"],
                signal_count=agg["signal_count"],
                first_observed_at=agg["first_observed_at"],
                last_observed_at=agg["last_observed_at"],
                created_at=now,
                updated_at=now,
                related_incident_id=d.related_incident_id,
                version=1,
            )
            .on_conflict_do_nothing(index_elements=["correlation_key"])
            .returning(I.id)
        )
    ).first()
    if inserted is None:
        # Already created by an earlier evaluation (replay / redelivery): attach instead.
        status = await conn.scalar(select(I.status).where(I.correlation_key == d.incident_key))
        if status not in OPEN:
            return Result(signal.id, "no_correlation", d.incident_id, 0, None)
        d.outcome = "attached"
        return await _attach(conn, d, signal, loaded, resolver, now)
    await _insert_members(conn, case.id, d.attach, now)
    final, _, _ = await _refresh(conn, case.id, anchor, loaded, resolver)
    await _history(
        conn,
        case.id,
        now,
        "incident_created",
        1,
        {
            "rule": primary.rule.id,
            "rule_version": primary.rule.version,
            "config_version": loaded.config.config_version,
            "relation": primary.relation,
            "signal_ids": [str(v.id) for v in views],
            "triggering_signal": str(signal.id),
            "related_incident_id": str(d.related_incident_id) if d.related_incident_id else None,
        },
        to_status="new",
    )
    for hit in d.hits[:MAX_HISTORY_HITS]:
        await _history(conn, case.id, now, "correlation_matched", 1, _hit_details(hit))
    await _history(
        conn,
        case.id,
        now,
        "score_set",
        1,
        {"score": final.value, "severity": final.severity, "reason": "incident_created"},
    )
    if d.related_incident_id is not None:
        rel_version = await conn.scalar(select(I.version).where(I.id == d.related_incident_id))
        await _history(
            conn,
            d.related_incident_id,
            now,
            "related_activity_after_closure",
            int(rel_version or 1),
            {"new_incident_id": str(case.id), "signal_id": str(signal.id)},
        )
    return Result(signal.id, d.outcome, case.id, len(views), final.value)


async def _attach(
    conn: AsyncConnection,
    d: Decision,
    signal: SignalView,
    loaded: LoadedConfig,
    resolver: EntityResolver,
    now: datetime,
) -> Result:
    assert d.incident_id is not None  # noqa: S101
    row = (
        await conn.execute(select(I.__table__).where(I.id == d.incident_id).with_for_update())
    ).first()
    if row is None:
        raise Reconsider("incident vanished")
    if row.status not in OPEN:
        raise Reconsider("incident closed concurrently")
    new = await _insert_members(conn, row.id, d.attach, now)
    if not new:
        return Result(signal.id, d.outcome, row.id, 0, row.risk_score)
    sc, agg, _ = await _refresh(conn, row.id, str(row.anchor_ip), loaded, resolver)
    version = row.version + 1
    rules = sorted(set(row.rules) | {h.rule.id for h in d.hits})
    summary_en, summary_tr = text.extend_summary(row.summary_en, row.summary_tr, d.hits)
    severity = row.severity_override or sc.severity
    await conn.execute(
        update(I)
        .where(I.id == row.id)
        .values(
            rules=rules,
            summary_en=summary_en,
            summary_tr=summary_tr,
            computed_severity=sc.severity,
            severity=severity,
            risk_score=sc.value,
            evidence_strength=sc.evidence_strength,
            score_breakdown=sc.breakdown,
            updated_at=now,
            version=version,
            **agg,
        )
    )
    by_id = {a.signal.id: a for a in d.attach}
    for sid in sorted(new, key=str):
        a = by_id[sid]
        await _history(
            conn,
            row.id,
            now,
            "signal_attached",
            version,
            {
                "signal_id": str(sid),
                "role": a.role,
                "rule": a.hit.rule.id if a.hit else None,
                "relation": a.hit.relation if a.hit else None,
                "partner_signal_id": str(a.hit.partner_of(a.signal).id) if a.hit else None,
                "late": a.signal.last_observed_at < row.last_observed_at,
            },
        )
    for hit in d.hits[:MAX_HISTORY_HITS]:
        await _history(conn, row.id, now, "correlation_matched", version, _hit_details(hit))
    if sc.value != row.risk_score or sc.severity != row.computed_severity:
        await _history(
            conn,
            row.id,
            now,
            "score_changed",
            version,
            {
                "from_score": row.risk_score,
                "to_score": sc.value,
                "from_severity": row.computed_severity,
                "to_severity": sc.severity,
                "reason": "signals_attached",
                "signal_ids": [str(s) for s in sorted(new, key=str)],
            },
        )
    return Result(signal.id, "attached", row.id, len(new), sc.value)


async def _duplicate(
    conn: AsyncConnection, d: Decision, signal: SignalView, now: datetime
) -> Result:
    first: UUID | None = None
    for iid in d.duplicate_targets:
        version = await conn.scalar(
            select(I.version).where(I.id == iid, I.status.in_(OPEN)).with_for_update()
        )
        if version is None:
            continue
        new = await _insert_members(conn, iid, d.attach, now)
        if new:
            await _history(
                conn,
                iid,
                now,
                "duplicate_recorded",
                int(version),
                {
                    "signal_id": str(signal.id),
                    "duplicate_of": str(d.duplicate_of),
                    "score_effect": "none",
                },
            )
        first = first or iid
    return Result(signal.id, "duplicate", first, 0, None)


async def _mark(
    conn: AsyncConnection,
    signal: SignalView,
    result: Result,
    duplicate_of: UUID | None,
    loaded: LoadedConfig,
    now: datetime,
    replay: bool,
) -> None:
    values = {
        "signal_id": signal.id,
        "scope_domain": signal.scope_domain,
        "fingerprint": signal.fingerprint,
        "outcome": result.outcome,
        "duplicate_of": duplicate_of,
        "incident_id": result.incident_id,
        "config_version": loaded.config.config_version,
        "last_observed_at": signal.last_observed_at,
        "processed_at": now,
    }
    stmt = insert(P).values(values)
    if replay:
        stmt = stmt.on_conflict_do_update(
            index_elements=["signal_id"],
            set_={k: v for k, v in values.items() if k not in {"signal_id", "processed_at"}},
        )
    else:
        stmt = stmt.on_conflict_do_nothing()
    await conn.execute(stmt)


async def process_signal(
    conn: AsyncConnection,
    row: Any,
    scope: str,
    loaded: LoadedConfig,
    resolver: EntityResolver,
    now: datetime,
    *,
    replay: bool = False,
) -> Result:
    """Correlate one signal (call inside a transaction)."""
    signal = SignalView.from_row(row, scope)
    dup = await find_duplicate(conn, signal)
    if dup is not None:
        ms = await memberships(conn, [dup.id])
        d = decide(signal, [], Facts(), ms, loaded.config, resolver, duplicate_of=dup)
        result = await _duplicate(conn, d, signal, now)
        await _mark(conn, signal, result, dup.id, loaded, now, replay)
        return result
    newest = await newest_in_domain(conn, scope)
    cands = await candidates(conn, signal, loaded)
    fx = await facts(conn, [signal, *cands]) if cands else Facts()
    ms = await memberships(conn, [c.id for c in cands])
    open_ids = {m.incident_id for lst in ms.values() for m in lst if m.open}
    sizes = {iid: await incident_size(conn, iid) for iid in open_ids}
    d = decide(
        signal,
        cands,
        fx,
        ms,
        loaded.config,
        resolver,
        newest_in_domain=newest,
        incident_sizes=sizes,
    )
    if d.outcome in {"created", "closed_related"}:
        result = await _create(conn, d, signal, loaded, resolver, now)
    elif d.outcome == "attached":
        result = await _attach(conn, d, signal, loaded, resolver, now)
    else:
        result = Result(signal.id, d.outcome, d.incident_id, 0, None)
    await _mark(conn, signal, result, None, loaded, now, replay)
    return result
