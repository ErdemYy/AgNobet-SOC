"""Packaged server with a constructed alarm, for the offline end-to-end check of the latency chain.

Run by ``session.py synthetic`` with the kit's own Python, so detector, alert store, API and web
are the packaged ones. Capture and the Attack Lab are disabled before the server exists. On the
line ``inject`` constructed packet records go to the packaged detector in memory; no packet is
sent and none is captured. The alert is marked ``synthetic_fixture`` in its evidence, its run
records carry no preregistration, and the profile must be new: nothing here can enter the study.
"""

import argparse
import importlib.util
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "app"))
import attack_lab
import capture
import lab_timing
import launch
from live_ids import LiveIdsPipeline, hmac_mask

TESTKIT = Path(__file__).resolve().parents[2] / "deploy/professional-live/ids_testkit.py"
SCOPE = {"captureSession": "synthetic", "captureScope": "synthetic_fixture"}


def refuse(*_args, **_kwargs):
    raise capture.CaptureError("disabled_in_synthetic_check")


capture.Capture.start = refuse
capture.discover = refuse
attack_lab.AttackLab.start = refuse


class FixtureServer(launch.LabServer):
    def __init__(self, profile):
        super().__init__(profile)
        threading.Thread(target=self.wait, daemon=True).start()

    def wait(self):
        for line in sys.stdin:
            if line.strip() == "inject":
                spec = importlib.util.spec_from_file_location("ids_testkit", TESTKIT)
                kit = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(kit)
                base = (int(time.time()) // 10 - 2) * 10  # two complete windows of the recent past
                for n in range(2):  # the second one repeats within 300 s and must merge
                    self.inject(kit, base + 10 * n)
                    time.sleep(1)

    def inject(self, kit, base):
        rows = sorted(
            (base + 9 * i / 120 + s * 1e-4,
             kit.frame(f"198.51.100.{s + 1}", "10.77.0.9", 40000 + i, 80, flags=0, proto=17,
                       payload=b"x" * 32))
            for s in range(40) for i in range(120)
        )  # fmt: skip
        started = time.time(), lab_timing.monotonic()
        pipe = LiveIdsPipeline(source="lab_live", mask=hmac_mask(b"synthetic"), evidence=SCOPE,
                               sink=self.ids.ingest, timing=True)  # fmt: skip
        for record in kit.records(rows):
            pipe.observe(record)
        signals = [s for s in pipe.finish() if s["detector"] == "distributed_flood"]
        ended = time.time(), lab_timing.monotonic()
        lab = self.attack_lab
        iso = [datetime.fromtimestamp(t[0], UTC).isoformat().replace("+00:00", "Z")
               for t in (started, ended)]  # fmt: skip
        reference = lab.reference_log.append(
            run_group="synthetic/fixture/00000000", scenario="ddos", started_utc=iso[0],
            ended_utc=iso[1], started_mono=started[1], ended_mono=ended[1], completion="completed",
            coverage="both_directions", snaplen=128, counters={"syntheticRecords": len(rows)},
            process_session=lab_timing.PROCESS_SESSION, clock_domain=lab_timing.CLOCK_DOMAIN,
            clock_source=lab_timing.CLOCK_SOURCE,
        )  # fmt: skip
        keys = ("seq", "hash", "runGroup", "processSession")
        lab.archive.write({
            "batchId": "synthetic/fixture/00000000", "scenario": "ddos", "scenarioVersion": 1,
            "processSession": lab_timing.PROCESS_SESSION, "status": "completed", "error": None,
            "captureStopReason": None, "preregistrationSha256": None, "isolation": False,
            "reference": {k: reference[k] for k in keys}, "startedAt": iso[0],
            "durationSeconds": round(ended[1] - started[1], 1),
            "observation": {"expected": ["distributed_flood"], "missed": [], "unexpected": [],
                            "verdict": "pass", "detected": [
                                {"detector": s["detector"], "rules": [s["rule"]], "signals": 1,
                                 "firstWindowEnd": s["window"]["end"]} for s in signals]},
            "evidence": {"signals": len(signals), "capturedPackets": 0, "generator": {},
                         "signalsSha256": "0" * 64},
        })  # fmt: skip


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--profile", type=Path, required=True)
    args = parser.parse_args()
    if args.profile.exists():
        raise SystemExit("the profile must be new")
    launch.LabServer = FixtureServer
    launch.main(args.profile.absolute(), False)
