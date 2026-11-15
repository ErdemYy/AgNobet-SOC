"""Indicator matching against already persisted, normalized telemetry.

Set-based SQL joins (never an in-memory scan of all indicators): exact IPs
use the btree indexes on ``src_ip``/``dst_ip``, domains the expression
indexes of migration 0006, CIDRs the GiST ``inet_ops`` index (``<<=``).

================  ====================================  ===================  ===========
field             observed value                        indicator types      method
================  ====================================  ===================  ===========
``src_ip``        observation source address            ipv4, ipv6 / cidr    exact / network
``dst_ip``        observation destination address       ipv4, ipv6 / cidr    exact / network
``dns_query``     Zeek ``dns.query`` / Suricata         domain               exact, or
                  ``dns.queries.0.rrname`` (normalized)                      subdomain*
``http_host``     plaintext HTTP Host header            domain               exact / subdomain*
``tls_sni``       Zeek ``ssl.server_name`` (cleartext   domain               exact / subdomain*
                  ClientHello field; nothing decrypted)
``http_url``      ``http://`` + Host + request target   url                  exact
                  (plaintext HTTP only)
================  ====================================  ===================  ===========

\\* subdomain only when a source declares that semantics
(``match_subdomains``); real providers used here do not.

An indicator counts only while at least ``min_active_sources`` of its
sources are active: not revoked, not expired, provider enabled, and the
provider's last success within its ``stale_after`` window (stale
intelligence is never treated as current). Synthetic (lab) sources only ever
match lab observations; real observations need a real source.

Idempotent: deterministic match ids and ``ON CONFLICT``. Withdrawal: a match
whose indicator no longer has an active source becomes ``withdrawn`` (kept
as history, never deleted).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from agnobet_api.telemetry_models import OBSERVABLE_SQL

ACTIVE_CTE = """
active AS (
  SELECT i.id, i.type, i.value, i.value_inet,
         array_agg(DISTINCT s.provider_id ORDER BY s.provider_id) AS providers,
         array_agg(DISTINCT s.provider_id ORDER BY s.provider_id)
           FILTER (WHERE NOT p.is_synthetic) AS real_providers,
         count(*) AS n, count(*) FILTER (WHERE NOT p.is_synthetic) AS n_real,
         bool_or(s.match_subdomains) AS subs
  FROM intel_indicators i
  JOIN intel_indicator_sources s ON s.indicator_id = i.id
  JOIN intel_providers p ON p.id = s.provider_id
  WHERE i.matchable AND s.status = 'active'
    AND (s.expires_at IS NULL OR s.expires_at > :now)
    AND p.enabled AND p.last_success_at IS NOT NULL
    AND p.last_success_at > :now - make_interval(secs => p.stale_after_seconds)
    {indicator_filter}
  GROUP BY i.id
  HAVING count(*) >= :min_sources
)"""

HOST_URL = (
    "'http://' || lower(coalesce(o.attributes->>'http.host', o.attributes->>'http.hostname'))"
    " || coalesce(o.attributes->>'http.uri', o.attributes->>'http.url', '/')"
)


@dataclass(frozen=True, slots=True)
class Rule:
    field: str
    observed: str
    join: str
    method: str


RULES: tuple[Rule, ...] = (
    Rule(
        "src_ip", "host(o.src_ip)", "a.type IN ('ipv4','ipv6') AND o.src_ip = a.value_inet", "exact"
    ),
    Rule(
        "dst_ip", "host(o.dst_ip)", "a.type IN ('ipv4','ipv6') AND o.dst_ip = a.value_inet", "exact"
    ),
    Rule("src_ip", "host(o.src_ip)", "a.type = 'cidr' AND o.src_ip <<= a.value_inet", "network"),
    Rule("dst_ip", "host(o.dst_ip)", "a.type = 'cidr' AND o.dst_ip <<= a.value_inet", "network"),
    *(
        r
        for f, expr in (
            ("dns_query", OBSERVABLE_SQL["dns_query"]),
            ("http_host", OBSERVABLE_SQL["http_host"]),
            ("tls_sni", OBSERVABLE_SQL["tls_sni"]),
        )
        for r in (
            Rule(
                f,
                expr.replace("attributes", "o.attributes"),
                f"a.type = 'domain' AND {expr.replace('attributes', 'o.attributes')} = a.value",
                "exact",
            ),
            Rule(
                f,
                expr.replace("attributes", "o.attributes"),
                f"a.type = 'domain' AND a.subs AND {expr.replace('attributes', 'o.attributes')} "
                "LIKE '%.' || a.value",
                "subdomain",
            ),
        )
    ),
    Rule(
        "http_url",
        HOST_URL,
        f"a.type = 'url' AND o.kind = 'http' AND {HOST_URL} = a.value",
        "exact",
    ),
)


# Suricata logs DNS answers as separate records whose source is the resolver;
# only query-side records (all Zeek dns.log rows, Suricata "request") name the
# client, so only they may match a queried name.
DNS_QUERY_SIDE = (
    " AND o.kind = 'dns' AND NOT (o.engine = 'suricata' AND "
    "coalesce(o.attributes->>'dns.type', '') = 'response')"
)


def _join(rule: Rule) -> str:
    return rule.join + (DNS_QUERY_SIDE if rule.field == "dns_query" else "")


def _sql(rule: Rule, obs_filter: str, indicator_filter: str) -> str:
    # Every interpolated fragment is a module constant (RULES / filters below);
    # all values are bound parameters.
    return f"""
WITH {ACTIVE_CTE.format(indicator_filter=indicator_filter)}
INSERT INTO intel_matches (id, indicator_id, observation_id, field, observed_value, method,
  status, matched_at, observed_at, sensor_id, run_id, origin, is_synthetic, providers,
  active_sources, signal_id, withdrawn_at)
SELECT md5(a.id::text || o.id::text || '{rule.field}' || '{rule.method}')::uuid, a.id, o.id,
  '{rule.field}', left({rule.observed}, 2048), '{rule.method}', 'active', :now, o.observed_at,
  o.sensor_id, o.run_id, o.origin, o.is_synthetic,
  CASE WHEN o.origin = 'lab_simulation' THEN a.providers ELSE a.real_providers END,
  CASE WHEN o.origin = 'lab_simulation' THEN a.n ELSE a.n_real END, NULL, NULL
FROM active a JOIN network_observations o ON {_join(rule)}
WHERE (o.origin = 'lab_simulation' OR a.n_real >= :min_sources) {obs_filter}
ON CONFLICT (indicator_id, observation_id, field, method) DO UPDATE
  SET providers = EXCLUDED.providers, active_sources = EXCLUDED.active_sources,
      status = 'active', withdrawn_at = NULL
  WHERE intel_matches.status <> 'active'
     OR intel_matches.providers IS DISTINCT FROM EXCLUDED.providers
RETURNING (xmax = 0) AS inserted
"""


WITHDRAW = """WITH {cte}
UPDATE intel_matches m SET status = 'withdrawn', withdrawn_at = :now
WHERE m.status = 'active' AND NOT EXISTS (
  SELECT 1 FROM active a WHERE a.id = m.indicator_id
    AND (m.origin = 'lab_simulation' OR a.n_real >= :min_sources))"""


@dataclass(slots=True)
class MatchStats:
    inserted: int = 0
    refreshed: int = 0
    withdrawn: int = 0
    retro_indicators: int = 0

    def dump(self) -> dict[str, int]:
        return {k: getattr(self, k) for k in self.__slots__}


async def match(
    conn: AsyncConnection,
    *,
    now: datetime,
    min_sources: int,
    observations_since: datetime | None,
    indicators_since: datetime | None,
    overlap: timedelta,
) -> MatchStats:
    """Incremental pass: new observations vs. all active indicators, then
    changed indicators vs. all observations (retro-hunt), then withdrawals."""
    stats = MatchStats()

    async def run(obs_filter: str, ind_filter: str, params: dict[str, Any]) -> None:
        for rule in RULES:
            res = await conn.execute(
                text(_sql(rule, obs_filter, ind_filter)),
                {"now": now, "min_sources": min_sources, **params},
            )
            for (inserted,) in res.all():
                if inserted:
                    stats.inserted += 1
                else:
                    stats.refreshed += 1

    if observations_since is None:
        await run("", "", {})  # first run: everything
    else:
        await run(
            "AND o.persisted_at > :obs_since", "", {"obs_since": observations_since - overlap}
        )
        if indicators_since is not None:
            changed = await conn.scalar(
                text("SELECT count(*) FROM intel_indicators WHERE updated_at > :s"),
                {"s": indicators_since},
            )
            stats.retro_indicators = int(changed or 0)
            if stats.retro_indicators:
                await run("", "AND i.updated_at > :ind_since", {"ind_since": indicators_since})
    res = await conn.execute(
        text(WITHDRAW.format(cte=ACTIVE_CTE.format(indicator_filter=""))),
        {"now": now, "min_sources": min_sources},
    )
    stats.withdrawn = int(res.rowcount or 0)
    return stats
