"""Threat-intel units: normalization, adapters (verified formats), safe fetching,
configuration. No network, no database."""

from __future__ import annotations

import gzip
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from agnobet_intel import normalize as n
from agnobet_intel.adapters import parse_feodo, parse_kev, parse_lab, parse_otx, parse_threatfox
from agnobet_intel.config import (
    ALLOWLIST,
    FIXTURE_DIR,
    IntelSettings,
    check_allowed,
    load_config,
    parse_config,
)
from agnobet_intel.fetch import FetchError, SafeFetcher
from agnobet_intel.normalize import Rejected

FEODO_URL = "https://feodotracker.abuse.ch/downloads/ipblocklist.json"


# --------------------------------------------------------------------------- normalize


class TestNormalize:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("8.8.8.8", ("ipv4", "8.8.8.8")),
            (" 2606:4700:4700::1111 ", ("ipv6", "2606:4700:4700::1111")),
            ("2606:4700:4700:0000:0000:0000:0000:1111", ("ipv6", "2606:4700:4700::1111")),
        ],
    )
    def test_ip_canonical(self, raw: str, expected: tuple[str, str]) -> None:
        assert n.ip(raw) == expected

    @pytest.mark.parametrize(
        "raw",
        [
            "10.40.0.66",
            "192.168.1.1",
            "127.0.0.1",
            "169.254.1.1",
            "100.64.0.1",
            "224.0.0.1",
            "203.0.113.20",
            "::1",
            "fe80::1",
            "not-an-ip",
        ],
    )
    def test_non_global_or_invalid_ips_are_rejected_from_real_feeds(self, raw: str) -> None:
        with pytest.raises(Rejected):
            n.ip(raw)

    def test_lab_values_must_be_documentation_ranges(self) -> None:
        assert n.ip("203.0.113.20", lab=True) == ("ipv4", "203.0.113.20")
        with pytest.raises(Rejected, match="documentation"):
            n.ip("10.40.0.66", lab=True)
        with pytest.raises(Rejected):
            n.ip("8.8.8.8", lab=True)

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("Example.COM.", "example.com"),
            ("bücher.example.org", "xn--bcher-kva.example.org"),
            ("a-b.c-d.net", "a-b.c-d.net"),
        ],
    )
    def test_domain_canonical_with_idna(self, raw: str, expected: str) -> None:
        assert n.domain(raw) == ("domain", expected)

    @pytest.mark.parametrize(
        "raw",
        [
            "*.evil.com",
            "localhost",
            "1.2.3.4",
            "-bad.com",
            "a..b.com",
            "x" * 64 + ".com",
            "evil\u202etset.com",
            "evil\x00.com",
            "<script>.com",
            "name.test",
            "a.b.123",
        ],
    )
    def test_bad_domains(self, raw: str) -> None:
        with pytest.raises(Rejected):
            n.domain(raw)

    def test_url_canonical_never_fetched(self) -> None:
        assert n.url("HTTP://Example.COM:80/a?b=1#frag") == ("url", "http://example.com/a?b=1")
        assert n.url("https://example.com:8443") == ("url", "https://example.com:8443/")
        for bad in (
            "javascript:alert(1)",
            "ftp://example.com/x",
            "http://u:p@example.com/",
            "http://10.0.0.1/admin",
            "http://[::1]/",
            "file:///etc/passwd",
        ):
            with pytest.raises(Rejected):
                n.url(bad)

    def test_cidr_bounds(self) -> None:
        assert n.cidr("192.0.2.0/24", lab=True) == ("cidr", "192.0.2.0/24")
        with pytest.raises(Rejected, match="too_broad"):
            n.cidr("203.0.0.0/8", lab=True)
        with pytest.raises(Rejected):
            n.cidr("192.0.2.1/24", lab=True)  # host bits set

    def test_text_tags_attrs_and_times(self) -> None:
        with pytest.raises(Rejected):
            n.clean_text("a\u200bb")  # zero-width (format) character
        assert n.clean_tags(["ok", "<script>", "ok", "x" * 80, "Emotet"]) == ["ok", "Emotet"]
        assert n.clean_attrs({"port": 8080, "Bad Key": 1, "nested": {"a": 1}, "s": "x\x07"}) == {
            "port": 8080
        }
        assert n.parse_time("2022-06-04 21:24:53").isoformat() == "2022-06-04T21:24:53+00:00"  # type: ignore[union-attr]
        assert n.parse_time("2026-03-12").isoformat() == "2026-03-12T00:00:00+00:00"  # type: ignore[union-attr]
        assert n.parse_time("2026-03-12 10:00:00 UTC") is not None
        for bad in ("yesterday", "1970-01-01", "3000-01-01", "2026-13-01"):
            with pytest.raises(Rejected):
                n.parse_time(bad)
        assert n.confidence(75) == 75.0
        bad_values: list[object] = [101, -1, True, "x", [1]]
        for value in bad_values:
            with pytest.raises(Rejected):
                n.confidence(value)

    def test_json_depth_encoding_and_repairs(self) -> None:
        with pytest.raises(Rejected, match="too_deep"):
            n.load_json(b"[" * 40 + b"]" * 40)
        assert n.load_json(b'{"a": "[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[["}')[0]["a"].startswith("[")
        with pytest.raises(Rejected, match="invalid_encoding"):
            n.load_json(b'{"a": "\x92"}')
        doc, repairs = n.load_json(b'{"a": "CISA\x92s"}', encoding_errors="replace")
        assert repairs == 1
        assert doc["a"] == "CISA\ufffds"
        with pytest.raises(Rejected, match="invalid_json"):
            n.load_json(b"{not json")
        assert n.cve("cve-2026-114713") == "CVE-2026-114713"


# --------------------------------------------------------------------------- adapters


FEODO = [
    {
        "ip_address": "162.243.103.246",
        "port": 8080,
        "status": "offline",
        "hostname": None,
        "as_number": 14061,
        "as_name": "DIGITALOCEAN-ASN",
        "country": "US",
        "first_seen": "2022-06-04 21:24:53",
        "last_online": "2026-03-07",
        "malware": "Emotet",
    },
    {
        "ip_address": "50.16.16.211",
        "port": 443,
        "status": "online",
        "hostname": "ec2-50-16-16-211.compute-1.amazonaws.com",
        "as_number": 14618,
        "as_name": "AMAZON-AES",
        "country": "US",
        "first_seen": "2025-12-30 13:56:31",
        "last_online": "2026-03-12",
        "malware": "QakBot",
    },
]
"""Verbatim shape of two real ipblocklist.json entries (fetched 2026-11-15)."""


class TestAdapters:
    def test_feodo_real_format(self) -> None:
        bad = [{"ip_address": "10.0.0.1"}, {"ip_address": "8.8.8.8", "port": 70000}, "x"]
        p = parse_feodo(json.dumps(FEODO + bad).encode(), max_records=100)
        assert p.mode == "snapshot"
        assert [c.value for c in p.candidates] == ["162.243.103.246", "50.16.16.211"]
        c = p.candidates[0]
        assert (c.type, c.classification, c.confidence) == ("ipv4", "botnet_cc", None)
        assert c.source_record_id == "162.243.103.246:8080"
        assert c.attributes["malware"] == "Emotet"
        assert "Emotet" in c.tags
        assert c.first_seen is not None
        assert dict(p.rejections) == {
            "non_global_address": 1,
            "invalid_port": 1,
            "record_not_object": 1,
        }

    def test_threatfox_types_confidence_and_expiry(self) -> None:
        doc = {
            "query_status": "ok",
            "data": [
                {
                    "id": "1",
                    "ioc": "8.8.4.4:443",
                    "ioc_type": "ip:port",
                    "threat_type": "botnet_cc",
                    "malware_printable": "X",
                    "confidence_level": 75,
                    "first_seen": "2026-11-01 10:00:00 UTC",
                    "last_seen": None,
                    "tags": ["x"],
                },
                {
                    "id": "2",
                    "ioc": "evil-example.com",
                    "ioc_type": "domain",
                    "confidence_level": 50,
                    "first_seen": "2026-11-01 10:00:00 UTC",
                },
                {
                    "id": "3",
                    "ioc": "d41d8cd98f00b204e9800998ecf8427e",
                    "ioc_type": "md5_hash",
                    "first_seen": "2026-11-01 10:00:00 UTC",
                },
                {"id": "4", "ioc": "x", "ioc_type": "email"},
            ],
        }
        p = parse_threatfox(json.dumps(doc).encode(), max_records=100)
        assert p.mode == "increment"
        types = {(c.type, c.value) for c in p.candidates}
        assert ("ipv4", "8.8.4.4") in types
        assert ("domain", "evil-example.com") in types
        assert ("md5", "d41d8cd98f00b204e9800998ecf8427e") in types
        ip = next(c for c in p.candidates if c.type == "ipv4")
        assert (ip.confidence, ip.confidence_scale, ip.attributes["port"]) == (
            75.0,
            "threatfox_0_100",
            443,
        )
        assert ip.expires_at is not None
        assert (ip.expires_at - ip.first_seen).days == 180  # type: ignore[operator]
        assert p.rejections["unsupported_type"] == 1
        assert parse_threatfox(b'{"query_status": "no_result"}', max_records=1).candidates == []
        with pytest.raises(Rejected, match="provider_error"):
            parse_threatfox(b'{"query_status": "illegal_auth_key"}', max_records=1)

    def test_otx_pulses_and_inactive_indicators(self) -> None:
        doc = {
            "count": 1,
            "next": "https://evil.example/steal",
            "results": [
                {
                    "id": "p1",
                    "tags": ["apt"],
                    "indicators": [
                        {
                            "id": 1,
                            "indicator": "8.8.8.8",
                            "type": "IPv4",
                            "created": "2026-11-01T00:00:00",
                            "expiration": "2026-12-01T00:00:00",
                            "is_active": 1,
                        },
                        {
                            "id": 2,
                            "indicator": "Bad.Example.NET",
                            "type": "hostname",
                            "is_active": 0,
                        },
                        {"id": 3, "indicator": "CVE-2026-0001", "type": "CVE"},
                        {"id": 4, "indicator": "e7d705a3286e19ea42f587b344ee6865", "type": "JA3"},
                    ],
                }
            ],
        }
        p = parse_otx(json.dumps(doc).encode(), max_records=100)
        assert p.next_page is None  # a "next" link outside the provider is ignored
        by = {c.type: c for c in p.candidates}
        assert by["ipv4"].expires_at is not None
        assert by["domain"].value == "bad.example.net"
        assert by["domain"].revoked
        assert "ja3" in by  # stored, not matchable
        assert p.rejections["unsupported_type"] == 1

    def test_kev_is_a_vulnerability_catalog(self) -> None:
        doc = {
            "title": "CISA Catalog",
            "catalogVersion": "2026.11.13",
            "dateReleased": "2026-11-13T20:24:18.3008Z",
            "count": 2,
            "vulnerabilities": [
                {
                    "cveID": "CVE-2026-114713",
                    "vendorProject": "UnrealIRCd",
                    "product": "UnrealIRCd",
                    "vulnerabilityName": "x",
                    "dateAdded": "2026-11-13",
                    "shortDescription": "d",
                    "requiredAction": "Apply per CISA\ufffds BOD",
                    "dueDate": "2026-11-16",
                    "knownRansomwareCampaignUse": "Unknown",
                    "cwes": ["CWE-140"],
                },
                {"cveID": "not-a-cve", "vendorProject": "v"},
            ],
        }
        raw = json.dumps(doc).encode().replace(b"\\ufffd", b"\x92")  # invalid byte as published
        p = parse_kev(raw, max_records=10)
        assert p.candidates == []  # never network indicators
        assert [v.cve_id for v in p.vulnerabilities] == ["CVE-2026-114713"]
        assert p.encoding_repairs == 1
        assert p.catalog_version == "2026.11.13"
        assert p.rejections["invalid_cve"] == 1

    def test_lab_fixture_rejections(self) -> None:
        p = parse_lab((FIXTURE_DIR / "lab-indicators-v1.json").read_bytes(), max_records=100)
        assert p.records_seen == 19
        assert len({(c.source_record_id, c.value) for c in p.candidates}) == 12
        assert sum(p.rejections.values()) == 6
        hostile = next(c for c in p.candidates if c.source_record_id == "lab-a-p07")
        assert hostile.tags == ["lab"]  # "<script>" tag dropped; classification kept as text only
        assert hostile.classification == "<img src=x onerror=alert(1)>"

    @pytest.mark.parametrize(
        "raw",
        [b"[]x", b'{"a": 1}', b'"string"', b"[" * 50 + b"]" * 50],
    )
    def test_corrupt_documents(self, raw: bytes) -> None:
        with pytest.raises(Rejected):
            parse_feodo(raw, max_records=10)

    def test_record_limit(self) -> None:
        with pytest.raises(Rejected, match="too_many_records"):
            parse_feodo(json.dumps(FEODO).encode(), max_records=1)


# --------------------------------------------------------------------------- fetch


def settings(**over: Any) -> IntelSettings:
    return IntelSettings(_env_file=None, max_attempts=3, retry_base_seconds=0.01, **over)


async def public(_: str) -> list[str]:
    return ["151.101.1.1"]


def fetcher(
    handler: Callable[[httpx.Request], httpx.Response], **over: Any
) -> tuple[SafeFetcher, list[float]]:
    slept: list[float] = []

    async def sleep(s: float) -> None:
        slept.append(s)

    return (
        SafeFetcher(
            settings(**over), transport=httpx.MockTransport(handler), resolver=public, sleep=sleep
        ),
        slept,
    )


class TestFetch:
    async def test_success_with_conditional_headers(self) -> None:
        seen: dict[str, str] = {}

        def h(r: httpx.Request) -> httpx.Response:
            seen.update(r.headers)
            return httpx.Response(200, content=b"[]", headers={"ETag": '"v2"'})

        f, _ = fetcher(h)
        res = await f.fetch(
            "feodo", FEODO_URL, etag='"v1"', last_modified="Tue, 30 Jun 2026 04:53:05 GMT"
        )
        assert (res.status, res.body, res.etag) == (200, b"[]", '"v2"')
        assert seen["if-none-match"] == '"v1"'
        assert "if-modified-since" in seen
        assert seen["user-agent"].startswith("AgNobet")

    async def test_not_modified(self) -> None:
        f, _ = fetcher(lambda r: httpx.Response(304))
        assert (await f.fetch("feodo", FEODO_URL, etag='"v1"')).not_modified

    @pytest.mark.parametrize(
        "url",
        [
            "http://feodotracker.abuse.ch/downloads/ipblocklist.json",
            "https://feodotracker.abuse.ch.evil.example/downloads/x",
            "https://feodotracker.abuse.ch/../admin",
            "https://user@feodotracker.abuse.ch/downloads/x",
            "https://feodotracker.abuse.ch:8443/downloads/x",
            "https://169.254.169.254/latest/meta-data/",
        ],
    )
    async def test_allowlist(self, url: str) -> None:
        f, _ = fetcher(lambda r: httpx.Response(200))
        with pytest.raises(FetchError, match="url_not_allowed"):
            await f.fetch("feodo", url)

    @pytest.mark.parametrize(
        "addr", ["127.0.0.1", "10.0.0.5", "169.254.169.254", "::1", "100.64.1.1"]
    )
    async def test_private_resolution_is_refused(self, addr: str) -> None:
        async def resolver(_: str) -> list[str]:
            return ["151.101.1.1", addr]  # any private address poisons the answer

        f = SafeFetcher(
            settings(),
            transport=httpx.MockTransport(lambda r: httpx.Response(200)),
            resolver=resolver,
        )
        with pytest.raises(FetchError, match="destination_not_public"):
            await f.fetch("feodo", FEODO_URL)

    async def test_redirects_are_refused(self) -> None:
        f, _ = fetcher(lambda r: httpx.Response(302, headers={"Location": "http://127.0.0.1/"}))
        with pytest.raises(FetchError, match="redirect_refused"):
            await f.fetch("feodo", FEODO_URL)

    async def test_size_limits_and_decompression_bomb(self) -> None:
        f, _ = fetcher(
            lambda r: httpx.Response(200, headers={"Content-Length": "999999999"}, content=b"x"),
            max_response_bytes=1024,
        )
        with pytest.raises(FetchError, match="too_large"):
            await f.fetch("feodo", FEODO_URL)
        bomb = gzip.compress(b"0" * 5_000_000)  # 5 MB that compresses to a few KB
        assert len(bomb) < 10_000
        f, _ = fetcher(
            lambda r: httpx.Response(200, headers={"Content-Encoding": "gzip"}, content=bomb),
            max_response_bytes=1024 * 1024,
        )
        with pytest.raises(FetchError, match="too_large"):
            await f.fetch("feodo", FEODO_URL)

    async def test_retries_rate_limit_and_server_errors_then_gives_up(self) -> None:
        calls = {"n": 0}

        def h(r: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            return (
                httpx.Response(429, headers={"Retry-After": "7"})
                if calls["n"] == 1
                else httpx.Response(503)
            )

        f, slept = fetcher(h, retry_max_seconds=5)
        with pytest.raises(FetchError, match="server_error"):
            await f.fetch("feodo", FEODO_URL)
        assert calls["n"] == 3  # bounded
        assert slept[0] == 5.0  # Retry-After honoured, capped

    async def test_timeouts_and_auth_errors(self) -> None:
        def timeout(r: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("slow", request=r)

        f, slept = fetcher(timeout)
        with pytest.raises(FetchError, match="timeout"):
            await f.fetch("feodo", FEODO_URL)
        assert len(slept) == 2
        f, slept = fetcher(lambda r: httpx.Response(401))
        with pytest.raises(FetchError, match="unauthorized"):
            await f.fetch("threatfox", "https://threatfox-api.abuse.ch/api/v1/", method="POST")
        assert slept == []  # never retried

    async def test_secret_never_in_error(self) -> None:
        key = "super-secret-key-123"
        f, _ = fetcher(lambda r: httpx.Response(403, content=key.encode()))
        with pytest.raises(FetchError) as info:
            await f.fetch(
                "otx",
                "https://otx.alienvault.com/api/v1/pulses/subscribed",
                headers={"X-OTX-API-KEY": key},
            )
        assert key not in str(info.value)
        assert key not in repr(info.value)


# --------------------------------------------------------------------------- config


class TestConfig:
    def test_shipped_config(self) -> None:
        cfg = load_config().config
        assert {p.kind for p in cfg.providers} == {
            "feodo",
            "threatfox",
            "otx",
            "kev",
            "lab_fixture",
        }
        lab = [p for p in cfg.providers if p.kind == "lab_fixture"]
        assert lab
        assert all(not p.enabled for p in lab)  # never on by default
        for p in cfg.providers:
            if p.kind != "lab_fixture":
                check_allowed(p.kind, p.url)
        assert set(ALLOWLIST) == {"feodo", "threatfox", "otx", "kev"}

    @pytest.mark.parametrize(
        ("old", "new"),
        [
            (FEODO_URL, "https://evil.example/ipblocklist.json"),
            (FEODO_URL, "http://feodotracker.abuse.ch/downloads/ipblocklist.json"),
            ('url = "fixture:lab-indicators-v1.json"', 'url = "fixture:../../.env"'),
            ("refresh_interval_seconds = 900", "refresh_interval_seconds = 10"),
            ('kind = "feodo"', 'kind = "pastebin"'),
            ("[matching]", "[matching]\nsecret = 1"),
        ],
    )
    def test_invalid_configs(self, old: str, new: str) -> None:
        raw = load_config().path
        from pathlib import Path

        text = Path(raw).read_text(encoding="utf-8")
        assert old in text
        with pytest.raises(ValueError):  # noqa: PT011
            parse_config(text.replace(old, new, 1).encode())

    def test_keys_are_secret(self) -> None:
        s = IntelSettings(_env_file=None, otx_api_key=SecretStr("abc123secret"))
        assert "abc123secret" not in repr(s)
        assert s.key_for("otx") is not None
        assert s.key_for("feodo") is None
