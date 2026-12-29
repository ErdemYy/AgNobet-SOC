"""Constructed evidence and a hand-written table for the package check of the research permission.

Used by ``state_server.py`` only, in the folder of a new test profile. The table is named TEST-ONLY
and was trained on nothing; the numbers of the eleven checks are invented so that the screen can be
looked at. Neither says anything about a real model, and the user's own ``research-live`` folder is
never touched: the folder used here must not have existed before.
"""

import hashlib
import json
import struct
import sys
import time
from datetime import UTC, datetime, timedelta
from io import BytesIO
from ipaddress import ip_address
from math import log1p

import ai_deviation as deviation
import ai_research
import ai_trial_models as contract
import capture

HOST = "10.9.0.20"
START = 1_800_000_000.0
USUAL = {"attempts_answered_share_1m": 1.0, "attempt_targets_1m": log1p(8)}
PIECES = ("TEST-ONLY", "1", deviation.TASK)


def table(schema):
    """High when attempts of the last minute go to more than thirty addresses and few answer."""
    names = list(contract.NAMES)
    targets, answered = (
        names.index("attempt_targets_1m"),
        names.index("attempts_answered_share_1m"),
    )
    return {
        "schema": deviation.ISOLATION_SCHEMA, "id": PIECES[0], "version": PIECES[1],
        "task": PIECES[2], "scoreType": deviation.SCORE_TYPE, "featureSchemaSha256": schema,
        "contractSha256": contract.CONTRACT_SHA256, "features": names, "threshold": 0.5,
        "subsample": 8,
        "trees": [{
            "f": [targets, answered, -1, -1, -1], "t": [log1p(30), 0.5, 0.0, 0.0, 0.0],
            "l": [4, 2, 0, 0, 0], "r": [1, 3, 0, 0, 0], "m": [0, 0, 0, 0, 0],
            "n": [0, 0, 1, 1, 6]}],
        "usual": {n: [USUAL.get(n, 0.0), 1.0] for n in names},
    }  # fmt: skip


def evidence(research, digest):
    about = {"release": research.release, "codeSha256": research.code}
    model = {"modelSha256": digest, "codeSha256": research.code}
    checks = {n: about | {"tests": 1, "failed": 0} for n in ai_research.TESTED} | {
        "third_day": {"modelSha256": digest, "fullHalfHours": 10, "flaggedShare": 0.0,
                      "episodesPerHour": 0.0, "cleanHalfHoursNoticed": [0, 10],
                      "silentRuleNoticed": [[1, 1]]},
        "same_score": model | {"recordings": 5, "scored": 1, "different": 0, "queueLost": 0},
        "explanation": model | {"markedWindows": 1, "named": 1.0, "random": 0.0},
    }  # fmt: skip
    hour = about | model | {
        "hours": 1.0, "latencyP95Ms": 1.0, "peakMemoryMiB": 1.0, "cpuCores": 0.1, "queueLost": 0,
        "captureLost": 0, "attempt": 1}  # fmt: skip
    return checks, hour


class Constructed:
    """The commands of the check. ``server`` is the packaged server on a new profile."""

    def __init__(self, server, kit, fresh):
        self.server, self.kit, self.shift = server, kit, 0.0
        self.research = server.research
        if not fresh:
            raise SystemExit("the research folder must not exist before the check")
        self.research.clock = lambda: time.monotonic() + self.shift
        self.research.now = lambda: datetime.now(UTC) + timedelta(seconds=self.shift)

    def ready(self, hour):
        """The folder as the preparing tool would leave it, with or without the measured hour."""
        folder = self.research.folder
        folder.mkdir(exist_ok=True)
        from research.ai.features2 import SCHEMA_SHA256

        raw = json.dumps(table(SCHEMA_SHA256)).encode()
        digest = hashlib.sha256(raw).hexdigest()
        checks, measured = evidence(self.research, digest)
        told = {
            "schema": ai_research.CHECKS_SCHEMA, "computer": ai_research.this_computer(),
            "notAfter": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
            "model": {**dict(zip(("id", "version", "task"), PIECES, strict=True)),
                      "sha256": digest, "family": "isolation_forest"},
            "checks": checks,
        }  # fmt: skip
        (folder / ai_research.MODEL).write_bytes(raw)
        if hour:
            (folder / ai_research.MEASURED).write_text(json.dumps(measured), "utf-8")
        (folder / ai_research.RECORD).write_text(json.dumps(told), "utf-8")

    # --------------------------------------------------------- the eight rules, with and without
    def material(self):
        kit, rows = self.kit, []
        for i in range(260):  # unanswered attempts to ever new addresses, and one answered peer
            at = START + i / 2
            rows += [
                (at, kit.frame(HOST, f"10.{20 + i // 200}.3.{i % 200 + 1}", 40000 + i, 23)),
                (at + 0.1, kit.frame("10.9.1.1", HOST, 443, 50000, flags=kit.ACK, payload=b"x")),
            ]
        rows += kit.vertical_scan("10.9.0.66", HOST, START + 20.0)
        return kit.records(sorted(rows, key=lambda r: r[0]))

    def one(self, records, shadow):
        """The packaged capture reader on a prepared stream, with a fixed key."""
        cap, signals = capture.Capture(flow_features=False), []
        base, stamps, real = time.monotonic(), iter([r[0] for r in records]), cap.observe
        cap.key, cap.state, cap.started = b"k" * 32, "starting", base
        cap.ids_sink, cap.shadow = signals.append, shadow
        cap.observe = lambda record, addresses, now, *rest: real(
            record, addresses, base + next(stamps) - START, *rest
        )
        cap.consume(Prepared(records), frozenset({ip_address(HOST)}))
        for signal in signals:
            signal.pop("timing", None)
        status = cap.status()
        return signals, {k: status[k] for k in ("packets", "bytes", "state", "reason", "liveIds")}

    def compare(self, path):
        """The same packets without the permission, with it, with a refused model and with a side
        process that dies. The page has opened the permission before this is asked."""
        shadow, records = self.server.shadow, self.material()
        command, raw = shadow.command, shadow.grant.raw
        before, out = self.one(records, None), {}
        for name in ("open", "refused", "crash"):
            shadow.grant.raw = raw + b" " if name == "refused" else raw
            shadow.command = [sys.executable, "-c", "raise SystemExit(3)"] if name == "crash" \
                else command  # fmt: skip
            after = self.one(records, shadow)
            shadow.current.driver.join(30)
            view = shadow.status()
            models = [e for e in view["evaluators"] if e["kind"] == "model"]
            scores = [r["score"] for w in view["latest"] for r in w["results"]
                      if r["kind"] == "model" and r["score"] is not None]  # fmt: skip
            out[name] = {
                "same": after == before, "state": view["state"], "scores": len(scores),
                "reasons": [e.get("reason") for e in models]}  # fmt: skip
        shadow.command, shadow.grant.raw = command, raw
        out["codeSha256"] = self.research.code  # as the running package computed it
        out["signals"] = len(before[0])
        out["detectors"] = sorted({s["detector"] for s in before[0]})
        path.write_text(json.dumps(out, indent=1), "utf-8")


class Prepared:
    """Stands in for the dumpcap process: a finished stream."""

    def __init__(self, records):
        out = [struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, capture.SNAPLEN, 1)]
        for stamp, length, frame in records:
            kept, second = frame[: capture.SNAPLEN], int(stamp)
            head = (second, round((stamp - second) * 1e6), len(kept), length)
            out.append(struct.pack("<IIII", *head) + kept)
        self.stdout = BytesIO(b"".join(out))

    def poll(self):
        return 0

    def wait(self, timeout=None):
        return 0

    def kill(self):
        return None
