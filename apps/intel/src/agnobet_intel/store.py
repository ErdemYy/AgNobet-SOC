"""PostgreSQL persistence for providers, refreshes and indicators.

Refresh semantics (ADR-007 §6):

* :func:`apply_refresh` runs in **one** transaction: upsert indicators (by
  canonical type/value) and this provider's source records, expire this
  provider's records absent from a successful *snapshot*, upsert KEV
  entries, update counters, mark the refresh ``success``. A crash or
  database failure rolls it all back — no half-applied feed.
* A failed fetch or a corrupt document changes **no** intelligence data:
  only the refresh row (``failed`` + reason code) and the provider status
  (``degraded`` while the last success is within ``stale_after``, else
  ``failed``). Previously valid indicators are never deleted because a
  provider is temporarily down.
* Each provider owns only its own source rows (``uq_intel_source_record``);
  one provider can never overwrite or expire another provider's provenance.
* Re-ingesting the same document is idempotent (``ON CONFLICT``); unchanged
  rows keep their ``updated_at`` so they do not trigger retro-matching.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4, uuid5

from sqlalchemy import and_, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from agnobet_api.intel_models import (
    IntelIndicator,
    IntelIndicatorSource,
    IntelProvider,
    IntelRefresh,
    IntelVulnerability,
)
from agnobet_api.sensor_ids import NAMESPACE
from agnobet_intel.adapters import Candidate, Parsed
from agnobet_intel.config import LICENSES, REQUIRES_KEY, IntelSettings, LoadedConfig
from agnobet_intel.normalize import MATCHABLE

INTEL_NS = uuid5(NAMESPACE, "threat-intel")
CONFIG_CODES = frozenset({"provider_unconfigured", "provider_disabled", "provider_unknown"})
P = IntelProvider
R = IntelRefresh
I = IntelIndicator  # noqa: E741
S = IntelIndicatorSource


def indicator_id(kind: str, value: str) -> UUID:
    return uuid5(INTEL_NS, f"indicator|{kind}|{value}")


def source_id(provider: str, record: str, indicator: UUID) -> UUID:
    return uuid5(INTEL_NS, f"source|{provider}|{record}|{indicator}")


def _enabled(kind: str, configured_enabled: bool, settings: IntelSettings) -> bool:
    if kind == "lab_fixture":
        return settings.lab_fixture
    return configured_enabled


async def sync_providers(
    conn: AsyncConnection, loaded: LoadedConfig, settings: IntelSettings
) -> None:
    """Register configured providers; ``configured`` reflects whether required
    keys are present (never the key itself). Status is only changed here for
    configuration states; health comes from real refresh outcomes."""
    now = datetime.now(UTC)
    for p in loaded.config.providers:
        lic, terms, redist = LICENSES[p.kind]
        needs = REQUIRES_KEY.get(p.kind, False)
        configured = not needs or settings.key_for(p.kind) is not None
        enabled = _enabled(p.kind, p.enabled, settings)
        values = {
            "id": p.id,
            "kind": p.kind,
            "name": p.name,
            "enabled": enabled,
            "configured": configured,
            "requires_key": needs,
            "url": p.url,
            "license": lic,
            "terms_url": terms,
            "redistribution": redist,
            "is_synthetic": p.kind == "lab_fixture",
            "refresh_interval_seconds": p.refresh_interval_seconds,
            "stale_after_seconds": p.stale_after_seconds,
            "config_version": loaded.config.config_version,
            "updated_at": now,
        }
        initial = "disabled" if not enabled else ("configured" if configured else "unconfigured")
        await conn.execute(
            insert(P)
            .values(**values, status=initial)
            .on_conflict_do_update(
                index_elements=["id"], set_={k: v for k, v in values.items() if k != "id"}
            )
        )
        # Configuration-driven states override health; observed health is kept otherwise.
        await conn.execute(
            text(
                "UPDATE intel_providers SET status = CASE "
                "WHEN NOT enabled THEN 'disabled' "
                "WHEN NOT configured THEN 'unconfigured' "
                "WHEN status IN ('disabled', 'unconfigured') THEN 'configured' "
                "ELSE status END WHERE id = :id"
            ),
            {"id": p.id},
        )
    await retire_unconfigured(conn, loaded)


async def retire_unconfigured(conn: AsyncConnection, loaded: LoadedConfig) -> int:
    """Providers no longer in the configuration are disabled (their data and
    history are kept, but they never count as current intelligence)."""
    ids = [p.id for p in loaded.config.providers]
    res = await conn.execute(
        update(P)
        .where(P.id.not_in(ids), P.enabled.is_(True))
        .values(
            enabled=False,
            status="disabled",
            status_detail="not_in_configuration",
            updated_at=datetime.now(UTC),
        )
    )
    return int(res.rowcount or 0)


async def queue_refresh(
    conn: AsyncConnection, provider_id: str, trigger: str, user: UUID | None
) -> UUID:
    rid = uuid4()
    await conn.execute(
        insert(R).values(
            id=rid,
            provider_id=provider_id,
            trigger=trigger,
            requested_by=user,
            requested_at=datetime.now(UTC),
            status="queued",
            rejections={},
        )
    )
    return rid


async def claim_queued(conn: AsyncConnection) -> list[tuple[UUID, str]]:
    rows = (
        await conn.execute(
            select(R.id, R.provider_id)
            .where(R.status == "queued")
            .order_by(R.requested_at)
            .limit(20)
            .with_for_update(skip_locked=True)
        )
    ).all()
    return [(r[0], r[1]) for r in rows]


async def start(conn: AsyncConnection, refresh_id: UUID) -> None:
    now = datetime.now(UTC)
    await conn.execute(update(R).where(R.id == refresh_id).values(status="running", started_at=now))
    await conn.execute(
        update(P)
        .where(P.id == select(R.provider_id).where(R.id == refresh_id).scalar_subquery())
        .values(last_attempt_at=now)
    )


async def fail(
    conn: AsyncConnection,
    refresh_id: UUID,
    provider_id: str,
    code: str,
    http_status: int | None,
    rejections: dict[str, int] | None = None,
) -> None:
    now = datetime.now(UTC)
    await conn.execute(
        update(R)
        .where(R.id == refresh_id)
        .values(
            status="failed",
            finished_at=now,
            error_code=code[:64],
            http_status=http_status,
            rejections=rejections or {},
        )
    )
    if code in CONFIG_CODES:
        return  # a configuration state, not a health observation: status unchanged
    row = (
        await conn.execute(
            select(P.last_success_at, P.stale_after_seconds).where(P.id == provider_id)
        )
    ).one()
    fresh = row[0] is not None and now - row[0] <= timedelta(seconds=row[1])
    await conn.execute(
        update(P)
        .where(P.id == provider_id)
        .values(
            status="degraded" if fresh else "failed",
            status_detail=code[:64],
            last_attempt_at=now,
            updated_at=now,
        )
    )


async def not_modified(conn: AsyncConnection, refresh_id: UUID, provider_id: str) -> None:
    now = datetime.now(UTC)
    await conn.execute(
        update(R)
        .where(R.id == refresh_id)
        .values(status="not_modified", finished_at=now, http_status=304)
    )
    await conn.execute(
        update(P)
        .where(P.id == provider_id)
        .values(status="healthy", status_detail="not_modified", last_success_at=now, updated_at=now)
    )


def _source_row(c: Candidate, provider_id: str, refresh_id: UUID, now: datetime) -> dict[str, Any]:
    iid = indicator_id(c.type, c.value)
    status = (
        "revoked"
        if c.revoked
        else ("expired" if c.expires_at is not None and c.expires_at <= now else "active")
    )
    return {
        "id": source_id(provider_id, c.source_record_id, iid),
        "indicator_id": iid,
        "provider_id": provider_id,
        "source_record_id": c.source_record_id,
        "source_reference": c.source_reference,
        "first_seen": c.first_seen,
        "last_seen": c.last_seen,
        "last_fetched_at": now,
        "expires_at": c.expires_at,
        "revoked_at": now if c.revoked else None,
        "revocation_reason": c.revocation_reason,
        "status": status,
        "provider_confidence": c.confidence,
        "confidence_scale": c.confidence_scale,
        "provider_severity": c.severity,
        "classification": c.classification,
        "tags": c.tags,
        "match_subdomains": c.match_subdomains,
        "attributes": c.attributes,
        "raw_sha256": c.raw_sha256,
        "refresh_id": refresh_id,
        "updated_at": now,
    }


def _chunks(rows: Sequence[dict[str, Any]], size: int = 1000) -> list[Sequence[dict[str, Any]]]:
    return [rows[i : i + size] for i in range(0, len(rows), size)]


async def apply_refresh(
    conn: AsyncConnection,
    refresh_id: UUID,
    provider_id: str,
    parsed: Parsed,
    *,
    http_status: int,
    response_bytes: int,
    content_sha256: str,
    etag: str | None,
    last_modified: str | None,
) -> dict[str, int]:
    """Apply one parsed document atomically (call inside a transaction)."""
    now = datetime.now(UTC)
    # Deduplicate within the document: one row per (record, indicator).
    by_key: dict[tuple[str, str, str], Candidate] = {}
    for c in parsed.candidates:
        by_key[(c.source_record_id, c.type, c.value)] = c
    cands = list(by_key.values())
    duplicates = len(parsed.candidates) - len(cands)
    created = updated = 0
    ind_rows = {
        indicator_id(c.type, c.value): {
            "id": indicator_id(c.type, c.value),
            "type": c.type,
            "value": c.value,
            "value_inet": c.value if c.type in ("ipv4", "ipv6", "cidr") else None,
            "matchable": c.type in MATCHABLE,
            "first_seen": c.first_seen,
            "last_seen": c.last_seen,
            "created_at": now,
            "updated_at": now,
        }
        for c in cands
    }
    # executemany with one cached statement (SQLAlchemy "insertmanyvalues"): a
    # multi-VALUES statement per chunk would be re-compiled with ~30k bind
    # parameters each time, which dominated refresh time (benchmark, ADR-007 §11).
    ins = insert(I)
    ind_upsert = ins.on_conflict_do_update(
        index_elements=["type", "value"],
        set_={
            "first_seen": func.least(I.first_seen, ins.excluded.first_seen),
            "last_seen": func.greatest(I.last_seen, ins.excluded.last_seen),
        },
    )
    for chunk in _chunks(list(ind_rows.values()), 5000):
        await conn.execute(ind_upsert, list(chunk))
    src_rows = [_source_row(c, provider_id, refresh_id, now) for c in cands]
    changed_ind: set[UUID] = set()
    stmt = insert(S)
    src_upsert = stmt.on_conflict_do_update(
        index_elements=["provider_id", "source_record_id", "indicator_id"],
        set_={
            "last_seen": stmt.excluded.last_seen,
            "last_fetched_at": stmt.excluded.last_fetched_at,
            "expires_at": stmt.excluded.expires_at,
            "revoked_at": func.coalesce(S.revoked_at, stmt.excluded.revoked_at),
            "revocation_reason": func.coalesce(
                S.revocation_reason, stmt.excluded.revocation_reason
            ),
            "status": stmt.excluded.status,
            "provider_confidence": stmt.excluded.provider_confidence,
            "classification": stmt.excluded.classification,
            "tags": stmt.excluded.tags,
            "attributes": stmt.excluded.attributes,
            "raw_sha256": stmt.excluded.raw_sha256,
            "refresh_id": stmt.excluded.refresh_id,
            # Only a real change moves updated_at (drives retro-matching).
            "updated_at": text(
                "CASE WHEN intel_indicator_sources.status IS DISTINCT FROM excluded.status "
                "OR intel_indicator_sources.raw_sha256 IS DISTINCT FROM "
                "excluded.raw_sha256 "
                "THEN excluded.updated_at ELSE intel_indicator_sources.updated_at END"
            ),
        },
    ).returning(S.indicator_id, text("(xmax = 0) AS inserted"), S.updated_at)
    for chunk in _chunks(src_rows, 5000):
        res = await conn.execute(src_upsert, list(chunk))
        for iid, inserted, upd in res.all():
            if inserted:
                created += 1
            else:
                updated += 1
            if upd == now:
                changed_ind.add(iid)
    expired = 0
    if parsed.mode == "snapshot" and not parsed.vulnerabilities:
        res = await conn.execute(
            update(S)
            .where(S.provider_id == provider_id, S.status == "active", S.last_fetched_at < now)
            .values(status="expired", expires_at=func.coalesce(S.expires_at, now), updated_at=now)
            .returning(S.indicator_id)
        )
        gone = [r[0] for r in res.all()]
        expired = len(gone)
        changed_ind.update(gone)
    for chunk in _chunks([{"id": i} for i in changed_ind]):
        await conn.execute(
            update(I).where(I.id.in_([r["id"] for r in chunk])).values(updated_at=now)
        )
    vulns = 0
    if parsed.vulnerabilities:
        rows = [
            {
                "cve_id": v.cve_id,
                "provider_id": provider_id,
                "vendor": v.vendor,
                "product": v.product,
                "name": v.name,
                "date_added": v.date_added,
                "due_date": v.due_date,
                "short_description": v.short_description,
                "required_action": v.required_action,
                "known_ransomware_use": v.known_ransomware_use,
                "cwes": v.cwes,
                "catalog_version": parsed.catalog_version or "unknown",
                "last_fetched_at": now,
                "withdrawn_at": None,
            }
            for v in {v.cve_id: v for v in parsed.vulnerabilities}.values()
        ]
        vins = insert(IntelVulnerability)
        vuln_upsert = vins.on_conflict_do_update(
            index_elements=["cve_id"],
            set_={k: vins.excluded[k] for k in rows[0] if k != "cve_id"},
        )
        for chunk in _chunks(rows, 5000):
            await conn.execute(vuln_upsert, list(chunk))
        vulns = len(rows)
        if parsed.mode == "snapshot":
            res = await conn.execute(
                update(IntelVulnerability)
                .where(
                    IntelVulnerability.provider_id == provider_id,
                    IntelVulnerability.last_fetched_at < now,
                    IntelVulnerability.withdrawn_at.is_(None),
                )
                .values(withdrawn_at=now)
            )
            expired = int(res.rowcount or 0)
    active = int(
        await conn.scalar(
            select(func.count())
            .select_from(S)
            .where(S.provider_id == provider_id, S.status == "active")
        )
        or 0
    ) + (vulns if parsed.vulnerabilities else 0)
    rejections = dict(parsed.rejections)
    if duplicates:
        rejections["duplicate_in_document"] = duplicates
    counts = {
        "records_seen": parsed.records_seen,
        "accepted": len(cands) + len(parsed.vulnerabilities),
        "rejected": sum(parsed.rejections.values()),
        "created": created,
        "updated": updated + (vulns if parsed.vulnerabilities else 0),
        "expired": expired,
        "revoked": sum(1 for c in cands if c.revoked),
        "encoding_repairs": parsed.encoding_repairs,
    }
    await conn.execute(
        update(R)
        .where(R.id == refresh_id)
        .values(
            status="success",
            finished_at=now,
            http_status=http_status,
            response_bytes=response_bytes,
            content_sha256=content_sha256,
            rejections=rejections,
            **counts,
        )
    )
    await conn.execute(
        update(P)
        .where(P.id == provider_id)
        .values(
            status="healthy",
            status_detail=None,
            last_success_at=now,
            last_attempt_at=now,
            etag=(etag or None) and etag[:256],
            last_modified=(last_modified or None) and last_modified[:64],
            indicator_count=active,
            updated_at=now,
        )
    )
    return counts


async def sweep_expired(conn: AsyncConnection, now: datetime) -> int:
    """Time-based expiry of provider-dated records (independent of refreshes)."""
    res = await conn.execute(
        update(S)
        .where(and_(S.status == "active", S.expires_at.is_not(None), S.expires_at <= now))
        .values(status="expired", updated_at=now)
        .returning(S.indicator_id)
    )
    ids = {r[0] for r in res.all()}
    if ids:
        await conn.execute(update(I).where(I.id.in_(list(ids))).values(updated_at=now))
    return len(ids)


async def prune(conn: AsyncConnection, days: int, now: datetime) -> dict[str, int]:
    """Retention: drop inactive source records older than ``days`` unless their
    indicator is referenced by a match; then drop indicators without sources
    and matches. Refresh history and matches are kept."""
    cutoff = now - timedelta(days=days)
    res = await conn.execute(
        text(
            "DELETE FROM intel_indicator_sources s "
            "WHERE s.status <> 'active' AND s.updated_at < :c "
            "AND NOT EXISTS (SELECT 1 FROM intel_matches m WHERE m.indicator_id = s.indicator_id)"
        ),
        {"c": cutoff},
    )
    res2 = await conn.execute(
        text(
            "DELETE FROM intel_indicators i WHERE NOT EXISTS "
            "(SELECT 1 FROM intel_indicator_sources s WHERE s.indicator_id = i.id) "
            "AND NOT EXISTS (SELECT 1 FROM intel_matches m WHERE m.indicator_id = i.id)"
        )
    )
    return {"sources": int(res.rowcount or 0), "indicators": int(res2.rowcount or 0)}
