"""Deterministic fixtures. This suite never starts a live capture."""

from io import BytesIO
import ipaddress
import json
from pathlib import Path
import struct
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from capture import Capture, CaptureError, TCP_ACK, TCP_FIN, TCP_RST, TCP_SYN, packet_records, capture_args
from model_lab import FEATURES, FIXTURES, ModelError, PINS, SCHEMA, inputs, verified

DATA = Path(__file__).resolve().parents[2] / "data" / "ml"
SRC = ipaddress.ip_address("192.0.2.8")
DST = ipaddress.ip_address("198.51.100.5")
ADAPTER = {"id": "00000000-0000-4000-8000-00000000F1A7", "name": "Wi-Fi",
           "description": "Fixture Wi-Fi", "device": r"\Device\NPF_{00000000-0000-4000-8000-00000000F1A7}",
           "ready": True, "addresses": {SRC}}


def pcap_fixture():
    frame = (bytes(12) + b"\x08\x00" + b"\x45\x00\x00\x28" + bytes(4) + b"\x40\x06\x00\x00"
             + SRC.packed + DST.packed + struct.pack("!HH", 52001, 443) + bytes(16))
    return (struct.pack("<IHHIIII", 0xa1b2c3d4, 2, 4, 0, 0, 128, 1)
            + struct.pack("<IIII", 1760000000, 300, len(frame), len(frame)) + frame)


class CaptureFixtures(unittest.TestCase):
    def test_net_06_allowlist_no_other_devices_and_no_disk(self):
        capture = Capture()
        capture.adapters = [ADAPTER]
        with patch("capture.subprocess.Popen") as spawn:
            with self.assertRaisesRegex(CaptureError, "interface_not_allowed"):
                capture.start("4")
            spawn.assert_not_called()
        command = capture_args(ADAPTER)
        self.assertIn("-p", command)
        self.assertNotIn("-I", command)
        self.assertEqual(command[-2:], ["-w", "-"])
        self.assertIn("host " + str(SRC), command[command.index("-f") + 1])
        _, record = packet_records(BytesIO(pcap_fixture()))
        capture.observe(record, {ipaddress.ip_address("203.0.113.1")}, time.monotonic())
        self.assertEqual(capture.status()["packets"], 0)

    def test_net_07_empty(self):
        capture = Capture()
        status = capture.status()
        self.assertEqual(status["state"], "idle")
        self.assertEqual(status["packets"], 0)
        self.assertFalse(status["packetsRecent"])

    def test_net_08_failure_cleans_process(self):
        capture = Capture()
        capture.adapters = [ADAPTER]
        with patch("capture.discover", return_value=[ADAPTER]), patch("capture.subprocess.Popen") as spawn:
            process = spawn.return_value
            process.stdout = BytesIO(b"bad header")
            process.wait.return_value = 1
            process.poll.return_value = None
            capture.start(ADAPTER["id"])
            capture.worker.join(2)
            self.assertEqual(capture.status()["state"], "failed")
            self.assertIsNone(capture.proc)
            process.kill.assert_called_once()

    def test_bounded_and_masked_metadata(self):
        capture = Capture()
        _, record = packet_records(BytesIO(pcap_fixture()))
        for _ in range(70):
            capture.observe(record, {SRC}, time.monotonic())
        status = capture.status()
        self.assertEqual(status["packets"], 70)
        self.assertEqual(status["protocols"], {"TCP": 70})
        self.assertEqual(len(status["packetsRecent"]), 48)
        self.assertNotIn(str(SRC), json.dumps(status))
        self.assertNotIn(str(DST), json.dumps(status))
        self.assertEqual(status["packetsRecent"][0]["destinationPort"], 443)
        with self.assertRaises(CaptureError):
            list(packet_records(BytesIO(pcap_fixture()[:-1])))

    def test_bidirectional_header_counts_and_expiry(self):
        capture = Capture()
        _, original = packet_records(BytesIO(pcap_fixture()))
        stamp, wire, frame = original
        reverse = frame[:26] + DST.packed + SRC.packed + struct.pack("!HH", 443, 52001) + frame[38:]
        capture.observe(original, {SRC}, 3.0)
        capture.observe((stamp + 0.1, wire, reverse), {SRC}, 3.1)
        flow = next(iter(capture.flows.values()))[1]["flow"]
        self.assertEqual((flow["originPackets"], flow["responsePackets"]), (1, 1))
        self.assertEqual((flow["originIpBytes"], flow["responseIpBytes"]), (40, 40))
        self.assertAlmostEqual(flow["durationSeconds"], 0.1, places=5)
        capture.observe(original, {SRC}, 34.0)
        self.assertEqual(next(iter(capture.flows.values()))[1]["flow"]["responsePackets"], 0)

    def test_tcp_close_duration_keeps_counters_and_rejects_missing_or_reset(self):
        capture = Capture()
        _, (_, wire, frame) = packet_records(BytesIO(pcap_fixture()))
        forward = bytearray(frame)
        forward[46] = 0x50  # Twenty-byte TCP header.
        reverse = forward[:26] + DST.packed + SRC.packed + struct.pack("!HH", 443, 52001) + forward[38:]
        sequence = [(forward, TCP_SYN), (reverse, TCP_SYN | TCP_ACK), (forward, TCP_ACK),
                    (forward, TCP_FIN | TCP_ACK), (reverse, TCP_FIN | TCP_ACK), (forward, TCP_ACK)]
        for i, (packet, flags) in enumerate(sequence):
            packet[47] = flags
            capture.observe((1760000000 + i, wire, bytes(packet)), {SRC}, i)
        flow = next(iter(capture.flows.values()))[1]["flow"]
        self.assertEqual(flow["durationSeconds"], 5)
        self.assertEqual(flow["tcp"]["durationThroughCloseSeconds"], 4)
        self.assertEqual((flow["originPackets"], flow["responsePackets"]), (4, 2))
        self.assertEqual((flow["originIpBytes"], flow["responseIpBytes"]), (160, 80))
        forward[47] = TCP_RST
        capture.observe((1760000006, wire, bytes(forward)), {SRC}, 6)
        self.assertIsNone(next(iter(capture.flows.values()))[1]["flow"]["tcp"]["durationThroughCloseSeconds"])
        capture.observe((1760000007, wire, bytes(forward[:46])), {SRC}, 7)
        self.assertFalse(next(iter(capture.flows.values()))[1]["flow"]["tcp"]["completeHeaders"])

    def test_stale_watchdog_does_not_stop_new_capture(self):
        capture = Capture()
        old, new = object(), object()
        capture.proc = new
        capture.state = "running"
        capture.stop("watchdog_timeout", old)
        self.assertIs(capture.proc, new)
        self.assertEqual(capture.state, "running")

    def test_archived_reference_comparison_keeps_schema_gate_closed(self):
        from verify_flow_parity import verify

        result = verify()
        self.assertEqual(result["matches"]["observed_duration_s"], 2)
        self.assertEqual(result["matches"]["close_adjusted_duration_s"], 5)
        self.assertEqual(result["matches"]["tcp_syn_fin_rst"], 3)
        self.assertEqual(result["unavailable"]["service"], 5)
        self.assertEqual(result["unavailable"]["conn_state"], 5)
        self.assertEqual(result["unpaired_reference_protocols"], ["icmp"])
        self.assertEqual(result["integration"], "BLOCKED_FEATURE_SCHEMA_MISMATCH")


class ModelFixtures(unittest.TestCase):
    def test_ml_01_protected_model_hashes(self):
        for model in PINS:
            _, report, pins, _ = verified(model, DATA / "models")
            self.assertEqual(report["schema"], SCHEMA)
            self.assertEqual(len(pins), 4)

    def test_ml_04_05_compare_production_text_loader_and_calibrator(self):
        import numpy as np
        from agnobet_ml import features, registry
        from agnobet_ml.train import predict
        from model_worker import infer

        self.assertEqual(tuple(features.FEATURES), FEATURES)
        for model_id in PINS:
            _, _, files, artifact = verified(model_id, DATA / "models")
            model = registry.load(model_id, {k: v for k, v in files.items() if k != "manifest.json"},
                                  artifact, DATA / "models")
            for fixture, row in FIXTURES.items():
                matrix = np.asarray([row], dtype="float32")
                margin = predict(model.booster, matrix, raw_score=True, num_threads=1)
                expected = float(model.calibrator.apply(margin)[0])
                with patch("model_worker.verified", side_effect=lambda name: verified(name, DATA / "models")):
                    result = infer({"model": model_id, "schema": SCHEMA, "sample": fixture})
                self.assertAlmostEqual(result["probability"], expected, places=13)
                self.assertAlmostEqual(result["rawMargin"], margin[0], places=13)
                self.assertEqual(result["prediction"], "attack" if expected >= result["threshold"] else "benign")
                print(f"{model_id} {fixture} probability={expected:.12f} margin={margin[0]:.12f} {result['prediction']}")

    def test_ml_06_07_schema_and_input(self):
        good = {"model": next(iter(PINS)), "schema": SCHEMA, "sample": next(iter(FIXTURES))}
        with self.assertRaisesRegex(ModelError, "feature_schema_mismatch"):
            inputs(good | {"schema": "local_wifi_metadata"})
        for body in (good | {"sample": [], "extra": 1}, good | {"sample": []}, good | {"model": "../model.txt"}):
            with self.assertRaises(ModelError):
                inputs(body)

    def test_ml_10_windows_job_memory_ceiling(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "professor-demo"))
        from windows_job import API, assign, create

        process = subprocess.Popen(
            [sys.executable, "-I", "-c", "import sys\nsys.stdin.read(1)\n"
             "try:\n x = bytearray(300 * 1024**2)\nexcept MemoryError:\n sys.exit(23)\nsys.exit(1)"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        job = create(256)
        try:
            assign(job, int(process._handle))
            process.communicate(b"1", timeout=7)
            self.assertEqual(process.returncode, 23)
        finally:
            API.CloseHandle(job)
            if process.poll() is None:
                process.kill()
                process.wait(3)

    def test_model_runtime_classifies_pressure_timeout_and_contention(self):
        from queue import Queue
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "professor-demo"))
        from model_runtime import ModelRuntime, RuntimeFailure

        def pressure(_):
            raise ValueError("temporary pressure")

        runtime = ModelRuntime()
        body = {"model": next(iter(PINS)), "schema": SCHEMA, "sample": next(iter(FIXTURES))}
        with self.assertRaisesRegex(RuntimeFailure, "model_resource_pressure") as refused:
            runtime.run(body, pressure)
        self.assertEqual(refused.exception.stage, "admission")
        with runtime.lock, self.assertRaisesRegex(ModelError, "model_busy"):
            runtime.run(body, lambda _: None)
        with patch("model_runtime.DEADLINE", 0.01), patch.object(runtime, "_discard"), patch.object(runtime, "_start"):
            from unittest.mock import MagicMock
            runtime.messages = Queue()
            runtime.messages.put(b'{"stage":"explanation"}')
            runtime.process = MagicMock()
            with self.assertRaisesRegex(RuntimeFailure, "model_timeout") as timed_out:
                runtime.run(body, lambda _: None)
            self.assertEqual(timed_out.exception.stage, "explanation")
            self.assertEqual(runtime.status()["state"], "failed")
            runtime._discard.assert_called()


if __name__ == "__main__":
    sys.exit(not unittest.main(exit=False).result.wasSuccessful())
