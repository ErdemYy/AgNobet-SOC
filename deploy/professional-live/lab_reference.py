"""DETECT-02A.2. Attack Lab side writer for the independent reference label log.

Format: agnobet-lab-reference-label-v1 (research/validation/reference_log.py reads and verifies it;
a research test checks that this writer's output passes that reader). Standard library only, so the
packaged server does not depend on the research tree.

The Attack Lab writes one record per scenario run from the generator wrapper: what was scheduled,
when the generator started and stopped (UTC and monotonic), the declared visibility and whether the
run completed. The record is sealed before any sensor output is read and never contains any. The
writer runs inside the server process, in its own file: separation is by data path and order, not by
operating-system process.

DETECT-02A.3 (Ü1, backward compatible: both are optional and older records stay valid):
- ``processSession``: the server process start that wrote the record; the operator session of decision K1.
- ``clock.domain`` names the clock the monotonic readings really come from (the server process's latency
  clock, ``lab_timing.CLOCK_DOMAIN``) and ``clock.source`` the clock function. Before, the domain was
  ``attack-lab/<batch>``, which looked like a per-batch clock while the readings came from the process.

PHASE1-FIX (optional, older records stay valid): ``preregistration`` holds the id, status and ``sealed`` flag of
the preregistration whose digest is in ``preregistrationSha256``.
"""

import hashlib
import json
import os
import threading
from pathlib import Path

SCHEMA = "agnobet-lab-reference-label-v1"
GENESIS = "0" * 64
UNREGISTERED = GENESIS        # no preregistration was supplied for this run
SENSOR_KEYS = frozenset({"detector", "detectors", "signals", "alerts", "verdict", "detected", "missed",
                         "unexpected", "observedClass", "capturedPackets", "windowSha256"})
# Preregistered class per Attack Lab scenario (same vocabulary as research/validation/attack_lab_adapter.py,
# pinned by a test). None = negative control.
SCENARIO_CLASS = {
    "normal": None, "portscan": "portscan", "ssh_bruteforce": "bruteforce", "dns_tunnel": "dns_tunnel",
    "beacon": "c2_beacon", "exfil_upload": "exfiltration", "syn_flood": "dos", "udp_flood": "dos",
    "ddos": "ddos",
}
COMPLETIONS = ("completed", "aborted", "failed_precheck", "cancelled")
MAX_RECORDS = 20000


class ReferenceLogError(RuntimeError):
    pass


def _sha(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def _leaks(value) -> bool:
    if isinstance(value, dict):
        return any(k in SENSOR_KEYS or _leaks(v) for k, v in value.items())
    if isinstance(value, list):
        return any(_leaks(v) for v in value)
    return False


class ReferenceLog:
    """Append-only, hash-chained JSONL. Reopening verifies the chain; a broken log refuses new records."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.head, self.count, self.error = GENESIS, 0, None
        try:
            self._scan()
        except (OSError, ValueError, ReferenceLogError) as exc:
            self.error = type(exc).__name__ if not isinstance(exc, ReferenceLogError) else str(exc)

    def _scan(self):
        if not self.path.exists():
            return
        prev = GENESIS
        for n, line in enumerate(self.path.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            item = json.loads(line)
            body = {k: v for k, v in item.items() if k != "hash"}
            if item.get("seq") != n or item.get("prev") != prev or item.get("hash") != _sha(body):
                raise ReferenceLogError("reference_log_integrity")
            prev = item["hash"]
            self.count = n + 1
        self.head = prev

    def append(self, *, run_group, scenario, started_utc, ended_utc, started_mono, ended_mono, completion,
               coverage, snaplen, counters, preregistration=UNREGISTERED, process_session=None,
               clock_domain=None, clock_source=None, preregistration_info=None):
        if completion not in COMPLETIONS or scenario not in SCENARIO_CLASS:
            raise ReferenceLogError("invalid_reference_record")
        counters = {str(k): v for k, v in (counters or {}).items()
                    if isinstance(v, (int, float)) and not isinstance(v, bool)}
        record = {"schema": SCHEMA, "runGroup": run_group, "scenarioId": "attack_lab/" + scenario,
                  "scenarioVersion": 1, "expectedClass": SCENARIO_CLASS[scenario],
                  "referenceSource": "attacker_generator_log", "preregistrationSha256": preregistration,
                  "startedUtc": started_utc, "endedUtc": ended_utc,
                  "clock": {"domain": clock_domain or "attack-lab/" + run_group.rsplit("/", 1)[-1],
                            "startedMonotonic": started_mono, "endedMonotonic": ended_mono,
                            **({"source": clock_source} if clock_source else {})},
                  "visibility": {"coverage": coverage, "snaplen": snaplen, "path": "loopback"},
                  "completion": completion, "counters": dict(sorted(counters.items())[:16]),
                  **({"processSession": process_session} if process_session else {}),
                  **({"preregistration": preregistration_info} if preregistration_info else {})}
        if _leaks(record):
            raise ReferenceLogError("sensor_field_in_reference")
        with self.lock:
            if self.error:
                raise ReferenceLogError(self.error)
            if self.count >= MAX_RECORDS:
                raise ReferenceLogError("reference_log_full")
            record |= {"seq": self.count, "prev": self.head}
            record["hash"] = _sha(record)
            with self.path.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            self.head, self.count = record["hash"], self.count + 1
        return record
