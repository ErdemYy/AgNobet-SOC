"""Packaged server that shows engine states on constructed records, for screenshots only.

Run by ``states.py`` with the kit's own Python. Capture and the Attack Lab are disabled before the
server exists. ``normal`` and ``pressure`` give the packaged capture reader a pipe with constructed
packet records in place of dumpcap: nothing is sent, nothing is captured and no adapter is opened.
Detector states are therefore the engine's own output. ``pressure`` lowers two table limits so that
a capacity loss can be shown; it says nothing about the real capacity. ``signal`` hands constructed
records to a packaged detector in memory, so that the review panels have one alert to show.
``spread`` adds unanswered attempts to ever new addresses, for the shadow path (AI-03). The two
``shadow-`` commands replace the worker of the next session from outside the product: with one that
holds a model named TEST-ONLY, or with one that stops at its first window. The tablet bridge can
only listen on loopback here, never on a network; ``emulator`` lets it answer to 10.0.2.2, the
address under which an Android emulator reaches this computer's loopback. The profile must be new.
"""

import argparse
import importlib.util
import ipaddress
import os
import random
import struct
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "app"))
import attack_lab
import capture
import launch
import live_ids
import tablet_bridge

TESTKIT = Path(__file__).resolve().parents[2] / "deploy/professional-live/ids_testkit.py"
LOCAL, DNS = "10.9.0.20", "10.9.0.53"
# Masked on every screen. The second half lies outside the private ranges, so both classes appear.
PEERS = [f"10.9.2.{n}" for n in range(1, 7)] + [f"9.9.9.{n}" for n in range(1, 7)]
WEIGHTS = [12, 6, 3, 2, 1, 1, 9, 5, 3, 1, 1, 1]
ADAPTER = {
    "id": "OFFLINE",
    "name": "TEST / OFFLINE",
    "description": "constructed records",
    "ready": True,
    "lab": True,
    "addresses": frozenset({ipaddress.ip_address(LOCAL)}),
}


def refuse(*_args, **_kwargs):
    raise capture.CaptureError("disabled_in_offline_states")


capture.Capture.start = refuse
capture.discover = refuse
attack_lab.AttackLab.start = refuse
private_lan = tablet_bridge.is_private_lan
tablet_bridge.is_private_lan = lambda address: address == "127.0.0.1" or private_lan(address)
tablet_bridge.TabletBridge.__init__.__kwdefaults__.update(
    lan=lambda: "127.0.0.1", category=lambda _address: "Private"
)


SHADOW_TEST = """
import os, sys
sys.path[:0] = [os.getcwd() + "/app", os.getcwd()]
import ai_shadow_worker as w, ai_shadow_models as m
class TestOnly:
    id, version, kind, task = "TEST-ONLY", "0", "model", "horizontal_scan"
    score_type = "uncalibrated_probability"
    def evaluate(self, vector):
        {broken}
        gap = m.quality_problem(vector)
        if gap:
            return m.opinion("abstained", reason=gap, threshold=0.5)
        score = min(1.0, vector.named()["attempt_targets_1m"] / 200)
        return m.opinion("candidate" if score >= 0.5 else "clear", score=score, threshold=0.5,
                         reason="score_over_threshold" if score >= 0.5 else "score_under_threshold")
raise SystemExit(w.serve(sys.stdin.buffer, sys.stdout.buffer, evaluators=[TestOnly()]))
"""


class Feed:
    """Stands in for the dumpcap process: a pipe that this process fills."""

    def __init__(self, kit, spread=False):
        self.spread = spread
        read, write = os.pipe()
        self.stdout, self.sink = os.fdopen(read, "rb"), os.fdopen(write, "wb", buffering=0)
        self.kit, self.ended = kit, threading.Event()
        threading.Thread(target=self.run, daemon=True).start()

    def poll(self):
        return 0 if self.ended.is_set() else None

    def kill(self):
        self.ended.set()

    def wait(self, timeout=None):
        self.ended.wait(timeout)
        return 0

    def run(self):
        pick, n = random.Random(7), 0  # noqa: S311 - repeatable, not a secret
        try:
            self.sink.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, capture.SNAPLEN, 1))
            # Every 90th exchange follows a quiet spell: seconds without a record for the chart.
            while not self.ended.wait(4.2 if n % 90 == 89 else pick.uniform(0.05, 0.35)):
                for stamp, frame in self.exchange(pick, n):  # cut like a real capture: headers only
                    kept, sec = frame[: capture.SNAPLEN], int(stamp)
                    usec = int((stamp - sec) * 1e6)
                    self.sink.write(struct.pack("<IIII", sec, usec, len(kept), len(frame)) + kept)
                n += 1
        except OSError:
            pass
        self.sink.close()

    def exchange(self, pick, n):
        """One ordinary DNS lookup and one answered web request."""
        kit, now, port = self.kit, time.time(), 42000 + n % 20000
        peer, name = pick.choices(PEERS, WEIGHTS)[0], f"www{pick.randint(1, 9)}.lab.test"
        web, ask = 443, kit.dns_query(n % 65536, name)
        rows = [
            (LOCAL, DNS, port, 53, 0, ask, 17),
            (DNS, LOCAL, 53, port, 0, kit.dns_query(n % 65536, name, response=True), 17),
            (LOCAL, peer, port, web, kit.SYN, b"", 6),
            (peer, LOCAL, web, port, kit.SYN | kit.ACK, b"", 6),
            (LOCAL, peer, port, web, kit.ACK | kit.PSH, bytes(200), 6),
        ]
        rows += [(peer, LOCAL, web, port, kit.ACK | kit.PSH, bytes(pick.randint(300, 1300)), 6)
                 for _ in range(pick.randint(1, 8))]  # fmt: skip
        if self.spread:
            net = f"10.{20 + n // 100 % 50}.{n % 100}"
            rows += [(LOCAL, f"{net}.{i + 1}", port, 23, kit.SYN, b"", 6) for i in range(5)]
        return [(now + i * 1e-4, kit.frame(s, d, sp, dp, flags=f, payload=body, proto=proto))
                for i, (s, d, sp, dp, f, body, proto) in enumerate(rows)]  # fmt: skip


class StateServer(launch.LabServer):
    def __init__(self, profile):
        super().__init__(profile)
        spec = importlib.util.spec_from_file_location("ids_testkit", TESTKIT)
        self.testkit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.testkit)
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        for line in sys.stdin:
            if line.strip() == "stop":
                self.capture.stop()
            elif line.strip() in ("normal", "pressure"):
                if line.strip() == "pressure":
                    live_ids.MAX_BEACON_KEYS = 4
                    capture.MAX_DEVICES = 8
                self.begin()
            elif line.strip() == "spread":
                self.begin(spread=True)
            elif line.strip() in ("shadow-model", "shadow-broken"):
                broken = "os._exit(3)" if line.strip() == "shadow-broken" else "pass"
                code = SHADOW_TEST.replace("{broken}", broken)
                self.shadow.command = [sys.executable, "-B", "-c", code]
            elif line.strip() == "signal":
                self.signal()
            elif line.strip() == "emulator":
                self.tablet.lan = lambda: "10.0.2.2"
                self.tablet.address = "10.0.2.2"

    def signal(self):
        base = (int(time.time()) // 10 - 2) * 10  # a complete window of the recent past
        rows = sorted(
            (base + 9 * i / 120 + s * 1e-4,
             self.testkit.frame(f"198.51.100.{s + 1}", "10.77.0.9", 40000 + i, 80, flags=0,
                                proto=17, payload=b"x" * 32))
            for s in range(40) for i in range(120)
        )  # fmt: skip
        pipe = live_ids.LiveIdsPipeline(
            source="lab_live", mask=live_ids.hmac_mask(b"offline-states"), sink=self.ids.ingest,
            evidence={"captureSession": "offline", "captureScope": "synthetic_fixture"},
        )  # fmt: skip
        for record in self.testkit.records(rows):
            pipe.observe(record)
        pipe.finish()

    def begin(self, spread=False):
        cap = self.capture
        with cap.lock:
            cap.reset()
            cap.adapters, cap.lab, cap.spool = [ADAPTER], True, None
            cap.selected, cap.started, cap.state = ADAPTER["id"], time.monotonic(), "starting"
            cap.limit_seconds = 600
            cap.quality.start(cap.capture_source())
            cap.proc = Feed(self.testkit, spread)
            cap.worker = threading.Thread(
                target=cap.consume, args=(cap.proc, ADAPTER["addresses"]), daemon=True
            )
            cap.worker.start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--profile", type=Path, required=True)
    args = parser.parse_args()
    if args.profile.exists():
        raise SystemExit("the profile must be new")
    launch.LabServer = StateServer
    launch.main(args.profile.absolute(), False)
