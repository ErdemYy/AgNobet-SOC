"""AğNöbet SOC visual acceptance profile: the real Windows SOC API with isolated, synthetic lab data.

Usage (from deploy/professional-live, PYTHONPATH=.;../professor-demo):
    python ../../docs/evidence/soc-visual-acceptance/run_visual_profile.py <new-profile-dir> [hold-minutes]

What runs: server.LabServer (the same API the Windows package runs) on 127.0.0.1:47632 with a fresh profile.
What does NOT run: no physical or virtual capture, no dumpcap, no loopback scan, no packet is sent.

Seed data, all isolated and synthetic:
  * two virtual-lab capture sessions whose dumpcap process is replaced by a mock that returns an in-memory
    DLT_NULL pcap of lab addresses (127.77.0.10 -> 127.77.0.20): one medium PortScan window (40 ports) and one
    high window (150 ports). Every packet is generated in memory; the alerts, signals and incidents are labelled
    `lab_live` exactly as the pipeline labels them;
  * the built-in offline IDS replay case `portscan` (source `offline_replay`) when its showcase PCAP exists.
Screens built from this profile are a visual acceptance of the UI, not a live or lab detection acceptance.

UI test credentials go only to <profile>/ui-credentials.json (never printed). For a browser walkthrough the
operator may instead pass a throwaway password generated for this one session in AGNOBET_UI_TEST_PASSWORD;
it replaces the random one for both roles of this temporary profile only.
"""

import json
import os
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch

import ids_testkit as kit
from capture import LAB_ADAPTER_ID
from server import LabServer
from test_virtual_lab import LAB, SCANNER, TARGET, USER, _fake, body, null_pcap


def seed_lab_session(server, ports, start):
    rows = sorted(kit.vertical_scan(src=SCANNER, dst=TARGET, start=start, ports=range(20001, 20001 + ports),
                                    spacing=0.03), key=lambda r: r[0])
    token = server.consents.create(body(), USER, [LAB])[1]["token"]
    consent = server.consents.redeem(token, LAB_ADAPTER_ID)
    capture = server.capture
    capture.adapters = [LAB]
    with patch("capture.discover", return_value=[LAB]), patch("capture.subprocess.Popen") as spawn:
        _fake(spawn, null_pcap(rows))
        capture.start(LAB_ADAPTER_ID, consent=consent)
        capture.worker.join(10)


def main(profile, hold_minutes):
    profile.mkdir(parents=True, exist_ok=False)
    with LabServer(profile) as server:
        serve = threading.Thread(target=server.serve_forever, daemon=True)
        serve.start()
        override = os.environ.pop("AGNOBET_UI_TEST_PASSWORD", None)
        if override:
            if len(override) < 16:
                raise SystemExit("test password too short")
            server.credentials.update({role: override for role in server.credentials})
        (profile / "ui-credentials.json").write_text(json.dumps(server.credentials), encoding="utf-8")
        base = (int(time.time()) // 60) * 60 - 1800
        seed_lab_session(server, 40, base)          # medium window
        seed_lab_session(server, 150, base + 120)   # high window inside the cooldown: merged into the same alert
        try:                                        # needs the packaged showcase PCAPs; absent in the source tree
            server.ids_replay("portscan")
            replay = "ran"
        except Exception as error:                  # noqa: BLE001 - recorded, not hidden
            replay = f"unavailable:{error}"
        summary = {
            "offlineReplay": replay,
            "alerts": {k: v["total"] for k, v in server.ids.summary()["alerts"].items()},
            "captureState": server.capture.status()["state"],
            "captureSource": server.capture.status().get("captureSource"),
        }
        (profile / "seed-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps(summary), flush=True)
        print("READY", flush=True)
        server.stop_requested.wait(hold_minutes * 60)
        server.capture.stop("session_ended")
        server.model_runtime.close()
        server.shutdown()
        serve.join(2)


if __name__ == "__main__":
    main(Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 90)
