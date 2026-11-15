"""One provider refresh: fetch (or read the lab fixture) → parse → apply.

The refresh row is claimed/started and finished in short transactions; the
data change is a single transaction (:func:`store.apply_refresh`). Any
failure records a reason code and leaves all intelligence data unchanged.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.intel_models import IntelProvider
from agnobet_intel import store
from agnobet_intel.adapters import PARSERS, Parsed
from agnobet_intel.config import FIXTURE_DIR, IntelSettings, LoadedConfig, ProviderConfig
from agnobet_intel.fetch import FetchError, FetchResult, SafeFetcher
from agnobet_intel.normalize import Rejected

log = logging.getLogger("agnobet.intel.refresh")


@dataclass(frozen=True, slots=True)
class Outcome:
    refresh_id: UUID
    provider_id: str
    status: str
    error_code: str | None
    counts: dict[str, int]


def _fixture(name: str, settings: IntelSettings) -> FetchResult:
    path = (FIXTURE_DIR / name).resolve()
    if path.parent != FIXTURE_DIR.resolve() or not path.is_file():
        raise FetchError("fixture_missing")
    raw = path.read_bytes()
    if len(raw) > settings.max_response_bytes:
        raise FetchError("response_too_large")
    return FetchResult(200, raw, None, None, hashlib.sha256(raw).hexdigest(), 1)


async def _download(
    p: ProviderConfig, row: Any, settings: IntelSettings, fetcher: SafeFetcher
) -> tuple[FetchResult, Parsed | None]:
    """Returns the (last) fetch result and, for multi-page providers, the merged parse."""
    if p.kind == "lab_fixture":
        return _fixture(p.url.removeprefix("fixture:"), settings), None
    key = settings.key_for(p.kind)
    if p.kind == "threatfox":
        assert key is not None  # noqa: S101 - unconfigured providers are never refreshed
        res = await fetcher.fetch(
            p.kind,
            p.url,
            method="POST",
            headers={"Auth-Key": key.get_secret_value()},
            json_body={"query": "get_iocs", "days": p.days},
        )
        return res, None
    if p.kind == "otx":
        assert key is not None  # noqa: S101
        merged = Parsed("increment")
        url = p.url + "?limit=50&page=1"
        if row.last_success_at is not None:
            url += "&modified_since=" + row.last_success_at.strftime("%Y-%m-%dT%H:%M:%S")
        page_res: FetchResult | None = None
        for _ in range(p.max_pages):
            page_res = await fetcher.fetch(
                p.kind, url, headers={"X-OTX-API-KEY": key.get_secret_value()}
            )
            page = PARSERS["otx"](page_res.body, max_records=settings.max_records)
            merged.candidates += page.candidates
            merged.rejections.update(page.rejections)
            merged.records_seen += page.records_seen
            if not page.next_page:
                break
            url = page.next_page
        assert page_res is not None  # noqa: S101
        return page_res, merged
    return (
        await fetcher.fetch(p.kind, p.url, etag=row.etag, last_modified=row.last_modified),
        None,
    )


async def run_refresh(
    db: AsyncEngine,
    loaded: LoadedConfig,
    settings: IntelSettings,
    fetcher: SafeFetcher,
    refresh_id: UUID,
    provider_id: str,
) -> Outcome:
    p = loaded.config.provider(provider_id)
    async with db.begin() as conn:
        row = (
            await conn.execute(
                select(IntelProvider.__table__).where(IntelProvider.id == provider_id)
            )
        ).first()
        if p is None or row is None:
            await store.fail(conn, refresh_id, provider_id, "provider_unknown", None)
            return Outcome(refresh_id, provider_id, "failed", "provider_unknown", {})
        if not row.enabled or not row.configured:
            code = "provider_disabled" if not row.enabled else "provider_unconfigured"
            await store.fail(conn, refresh_id, provider_id, code, None)
            return Outcome(refresh_id, provider_id, "failed", code, {})
        await store.start(conn, refresh_id)
    try:
        res, parsed = await _download(p, row, settings, fetcher)
        if res.not_modified:
            async with db.begin() as conn:
                await store.not_modified(conn, refresh_id, provider_id)
            return Outcome(refresh_id, provider_id, "not_modified", None, {})
        if parsed is None:
            parsed = PARSERS[p.kind](res.body, max_records=settings.max_records)
    except (FetchError, Rejected) as exc:
        status = exc.http_status if isinstance(exc, FetchError) else None
        async with db.begin() as conn:
            await store.fail(conn, refresh_id, provider_id, exc.code, status)
        log.warning("intel refresh failed", extra={"provider": provider_id, "code": exc.code})
        return Outcome(refresh_id, provider_id, "failed", exc.code, {})
    if parsed.records_seen and not parsed.candidates and not parsed.vulnerabilities:
        # Every record rejected: treat as a corrupt feed, keep the previous data.
        async with db.begin() as conn:
            await store.fail(
                conn,
                refresh_id,
                provider_id,
                "all_records_rejected",
                res.status,
                dict(parsed.rejections),
            )
        return Outcome(refresh_id, provider_id, "failed", "all_records_rejected", {})
    async with db.begin() as conn:
        counts = await store.apply_refresh(
            conn,
            refresh_id,
            provider_id,
            parsed,
            http_status=res.status,
            response_bytes=len(res.body),
            content_sha256=res.sha256,
            etag=res.etag,
            last_modified=res.last_modified,
        )
    return Outcome(refresh_id, provider_id, "success", None, counts)


def due(row: Any, now: datetime) -> bool:
    if not row.enabled or not row.configured:
        return False
    if row.last_attempt_at is None:
        return True
    elapsed: float = (now - row.last_attempt_at).total_seconds()
    return elapsed >= float(row.refresh_interval_seconds)
