"""Hardened outbound HTTP for provider feeds. All feed content is untrusted.

Controls (each tested in ``test_fetch.py``):

* **Allowlist** — scheme, host and path prefix per provider kind
  (:data:`config.ALLOWLIST`), checked before every request.
* **SSRF / private destinations** — the host is resolved first and the
  request is refused if *any* resolved address is not globally routable
  (loopback, RFC 1918, link-local, CGNAT, multicast, reserved, ...).
  Residual risk: DNS can change between this check and httpx's own
  resolution (rebinding). The allowlist pins fixed public provider hosts that
  administrators cannot change through the API, which limits it (ADR-007).
* **No redirects** — any 3xx is an error (``redirect_refused``); providers'
  documented URLs do not redirect.
* **Size / decompression bombs** — the *decoded* body is counted while
  streaming and aborted beyond ``max_response_bytes``; a declared
  ``Content-Length`` above the limit is refused before reading.
* **Timeouts and retries** — connect/read timeouts; bounded exponential
  backoff for timeouts, 429 and 5xx; ``Retry-After`` honoured up to the cap.
* **Conditional requests** — ``If-None-Match`` / ``If-Modified-Since``;
  ``304`` is ``not_modified`` (nothing re-ingested).
* **Secrets** — keys travel only in the provider's header, are never
  logged, never part of an error code, never stored.
"""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from agnobet_intel.config import IntelSettings, check_allowed

USER_AGENT = "AgNobet-ThreatIntel/0.1 (+https://github.com/; local NDR lab)"
Resolver = Callable[[str], Awaitable[list[str]]]


class FetchError(Exception):
    """A refresh-level failure with a fixed, non-sensitive reason code."""

    def __init__(
        self, code: str, http_status: int | None = None, retry_after: float | None = None
    ) -> None:
        super().__init__(code)
        self.code = code
        self.http_status = http_status
        self.retry_after = retry_after


@dataclass(frozen=True, slots=True)
class FetchResult:
    status: int
    body: bytes
    etag: str | None
    last_modified: str | None
    sha256: str
    attempts: int

    @property
    def not_modified(self) -> bool:
        return self.status == 304


async def system_resolver(host: str) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    return sorted({str(i[4][0]) for i in infos})


def public_only(addresses: list[str]) -> None:
    if not addresses:
        raise FetchError("dns_no_address")
    for a in addresses:
        ip = ipaddress.ip_address(a.split("%", 1)[0])
        if not ip.is_global or ip.is_multicast:
            raise FetchError("destination_not_public")


def _retry_after(value: str | None, cap: float) -> float | None:
    if value is None:
        return None
    try:
        seconds = float(value.strip())
    except ValueError:
        return None
    return min(max(seconds, 0.0), cap) if seconds == seconds else None  # NaN guard


class SafeFetcher:
    def __init__(
        self,
        settings: IntelSettings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        resolver: Resolver = system_resolver,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.settings = settings
        self.transport = transport
        self.resolver = resolver
        self.sleep = sleep

    async def fetch(
        self,
        kind: str,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        json_body: object | None = None,
        etag: str | None = None,
        last_modified: str | None = None,
    ) -> FetchResult:
        try:
            check_allowed(kind, url)
        except ValueError as exc:
            raise FetchError("url_not_allowed") from exc
        host = urlsplit(url).hostname or ""
        try:
            public_only(await self.resolver(host))
        except FetchError:
            raise
        except (OSError, ValueError) as exc:
            raise FetchError("dns_failure") from exc
        hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
        if etag:
            hdrs["If-None-Match"] = etag
        if last_modified:
            hdrs["If-Modified-Since"] = last_modified
        s = self.settings
        timeout = httpx.Timeout(s.read_timeout_seconds, connect=s.connect_timeout_seconds)
        last: FetchError | None = None
        for attempt in range(1, s.max_attempts + 1):
            try:
                return await self._once(method, url, hdrs, json_body, timeout, attempt)
            except FetchError as exc:
                last = exc
                retry = exc.code in {"timeout", "connect_error", "rate_limited", "server_error"}
                if not retry or attempt == s.max_attempts:
                    raise
                delay = min(s.retry_max_seconds, s.retry_base_seconds * 2 ** (attempt - 1))
                await self.sleep(exc.retry_after if exc.retry_after is not None else delay)
        raise last or FetchError("unknown")  # pragma: no cover

    async def _once(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        json_body: object | None,
        limits: httpx.Timeout,
        attempt: int,
    ) -> FetchResult:
        limit = self.settings.max_response_bytes
        try:
            async with (
                httpx.AsyncClient(
                    transport=self.transport,
                    timeout=limits,
                    follow_redirects=False,
                    trust_env=False,  # no proxy/netrc surprises from the environment
                ) as client,
                client.stream(method, url, headers=headers, json=json_body) as r,
            ):
                if 300 <= r.status_code < 400 and r.status_code != 304:
                    raise FetchError("redirect_refused", r.status_code)
                if r.status_code == 304:
                    return FetchResult(
                        304, b"", r.headers.get("etag"), r.headers.get("last-modified"), "", attempt
                    )
                if r.status_code == 429:
                    raise FetchError(
                        "rate_limited",
                        429,
                        _retry_after(r.headers.get("retry-after"), self.settings.retry_max_seconds),
                    )
                if r.status_code in (401, 403):
                    raise FetchError("unauthorized", r.status_code)
                if r.status_code >= 500:
                    raise FetchError("server_error", r.status_code)
                if r.status_code != 200:
                    raise FetchError("unexpected_status", r.status_code)
                declared = r.headers.get("content-length")
                if declared is not None and declared.isdigit() and int(declared) > limit:
                    raise FetchError("response_too_large", 200)
                digest = hashlib.sha256()
                chunks: list[bytes] = []
                size = 0
                async for chunk in r.aiter_bytes():  # decoded (gzip/deflate/br) bytes
                    size += len(chunk)
                    if size > limit:
                        raise FetchError("response_too_large", 200)
                    digest.update(chunk)
                    chunks.append(chunk)
                return FetchResult(
                    200,
                    b"".join(chunks),
                    r.headers.get("etag"),
                    r.headers.get("last-modified"),
                    digest.hexdigest(),
                    attempt,
                )
        except FetchError:
            raise
        except httpx.TimeoutException as exc:
            raise FetchError("timeout") from exc
        except httpx.DecodingError as exc:
            raise FetchError("decoding_error") from exc
        except (httpx.ConnectError, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
            raise FetchError("connect_error") from exc
        except httpx.HTTPError as exc:
            raise FetchError("http_error") from exc
