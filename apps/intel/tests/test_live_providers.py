"""Genuine provider fetches (marker ``live``; opt-in with AGNOBET_LIVE_TESTS=1).

Uses the real network, the real SafeFetcher (allowlist, public-address
check, size caps) and the real adapters. Skipped by default so offline test
runs never depend on third parties. A failure here is reported as such —
never replaced by fixture data.
"""

from __future__ import annotations

import os

import pytest

from agnobet_intel.adapters import parse_feodo, parse_kev
from agnobet_intel.config import IntelSettings, load_config
from agnobet_intel.fetch import SafeFetcher

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.environ.get("AGNOBET_LIVE_TESTS") != "1", reason="set AGNOBET_LIVE_TESTS=1"
    ),
]


@pytest.mark.parametrize("provider_id", ["abusech-feodo", "cisa-kev"])
async def test_public_provider_fetch_and_parse(provider_id: str) -> None:
    p = load_config().config.provider(provider_id)
    assert p is not None
    settings = IntelSettings(_env_file=None)
    res = await SafeFetcher(settings).fetch(p.kind, p.url)
    assert res.status == 200
    assert res.body
    assert res.etag or res.last_modified  # conditional requests are possible
    parsed = (parse_feodo if p.kind == "feodo" else parse_kev)(
        res.body, max_records=settings.max_records
    )
    if p.kind == "feodo":
        assert parsed.records_seen == len(parsed.candidates) + sum(parsed.rejections.values())
        assert all(c.type in {"ipv4", "ipv6"} for c in parsed.candidates)
    else:
        assert parsed.catalog_version
        assert len(parsed.vulnerabilities) > 1000
        assert parsed.candidates == []
    # Conditional re-request: the provider's validators are honoured.
    again = await SafeFetcher(settings).fetch(
        p.kind, p.url, etag=res.etag, last_modified=res.last_modified
    )
    assert again.status in (200, 304)
