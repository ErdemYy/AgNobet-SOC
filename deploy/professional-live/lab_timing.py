"""DETECT-02A.2. Clock stamps for the detection latency contract (agnobet-detection-latency-v1).

Every stamp carries two readings that must never be subtracted from each other:
- ``utc``: wall-clock time of this host (ISO-8601, Z), for alignment with packet and generator time;
- ``monotonic``: seconds on this process's monotonic clock, comparable only inside ``clockDomain``.

The domain is random per process start, so a monotonic reading from another process or another boot
can never be mistaken for a comparable one. Stamps measure; they never change a decision.

DETECT-02A.3:
- Ü2: the monotonic reading comes from ``time.perf_counter`` (QueryPerformanceCounter on Windows, about
  0.1 µs steps) instead of ``time.monotonic`` (GetTickCount64, about 15.6 ms steps). That is a finer
  *resolution* only. It says nothing about *accuracy*: scheduling, the 3 s poll and the UTC alignment
  between server and browser still bound what a measured interval means. ``clockSource`` names the clock
  so a reader never has to guess.
- Ü1: ``PROCESS_SESSION`` identifies this server process start. An application restart gives a new one;
  the lab writes it into its reference and archive records as the operator session (decision K1). A new
  process is a boundary that can be checked; it is not by itself proof of statistical independence.
"""

import os
import secrets
import time
from datetime import UTC, datetime

SCHEMA = "agnobet-detection-latency-v1"
PROCESS_SESSION = "proc/" + secrets.token_hex(8)
CLOCK_DOMAIN = "sensor-proc/" + PROCESS_SESSION.rsplit("/", 1)[-1][:12]
CLOCK_SOURCE = "perf_counter"
UTC_DOMAIN = "sensor-host-utc"
PROCESS_STARTED_UTC = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def monotonic() -> float:
    """The one monotonic clock of the latency stamps and the lab's generator records."""
    return time.perf_counter()


def process_session() -> dict:
    return {"id": PROCESS_SESSION, "startedUtc": PROCESS_STARTED_UTC, "pid": os.getpid(),
            "clockDomain": CLOCK_DOMAIN, "clockSource": CLOCK_SOURCE}


def iso_utc(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def reading() -> tuple[float, float]:
    """Both clocks now, cheap enough to take per packet; ``stamp`` formats it later."""
    return time.time(), monotonic()


def stamp(stage: str, at: tuple[float, float] | None = None) -> dict:
    utc, mono = at or reading()
    return {"stage": stage, "utc": iso_utc(utc), "utcDomain": UTC_DOMAIN,
            "monotonic": round(mono, 7), "clockDomain": CLOCK_DOMAIN, "clockSource": CLOCK_SOURCE}
