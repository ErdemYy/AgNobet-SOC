"""AI-01B, exploratory: written AFTER the frozen results were read, so it proves nothing by itself.

    python -m research.ai.exploratory

Asks whether one feature alone, at the same 1% point of the 2018 calibration windows, already does
what a model did, and where the extractor spends its time. The frozen code and results stay as is.
"""

import json
import time
from importlib import import_module
from ipaddress import ip_address
from itertools import islice
from typing import Any

from research.ai import experiment, external, iot23, sensor
from research.ai.features import FEATURES, SNAPLEN, FeatureWindows

SINGLE = ("tcp_attempts_out", "remote_hosts_contacted", "flow_age_mean_s", "flow_age_max_s")
TARGET = external.FREEZE.with_name("exploratory.json")
PACKETS = 100_000


def single_features() -> dict[str, Any]:
    benign = experiment.matrix(experiment.split(experiment.load_units(), ())["validation"])
    rows = {s.key: external.usable(s.key) for s in iot23.SCENARIOS}
    out: dict[str, Any] = {}
    for name in SINGLE:
        i = FEATURES.index(name)
        seen = sorted((r[i] for r in benign if r[i] == r[i]), reverse=True)
        limit = seen[int(experiment.FALSE_ALARM_SHARE * len(seen))]
        out[name] = {
            "threshold": limit,
            "counts": {
                k: external.tally(part, [r["values"][i] for r in part], limit)
                for k, part in rows.items()
            },
        }
    return out


def cost_per_packet() -> dict[str, Any]:
    """Microseconds per packet on this computer, one thread, first 100,000 packets."""
    decode = sensor.capture_module().endpoints
    live: Any = import_module("live_ids")
    manifest, out = iot23.load_manifest()["scenarios"], {}
    for key in ("echo_dot", "muhstik", "hide_and_seek"):
        entry = manifest[key]
        path = iot23.store() / "raw" / key / entry["files"]["recording"]["name"]
        with iot23.recording(path) as stream:
            records = list(islice(sensor.records(stream), PACKETS))
        begun = time.perf_counter()
        for _, wire, frame in records:
            decode(frame[:SNAPLEN], wire)
        decoded = time.perf_counter()
        windows = FeatureWindows([ip_address(entry["device"])], decode)
        for record in records:
            windows.feed(record)
        windows.finish()
        extracted = time.perf_counter()
        pipe = live.LiveIdsPipeline(
            source="offline_replay", mask=live.hmac_mask(b"ai-01b-offline-research-only-key"),
            evidence={}, local=[entry["device"]],
        )  # fmt: skip
        for record in records:
            pipe.observe(record)
        pipe.finish()
        ruled = time.perf_counter()
        spent = {"decodeOnly": decoded - begun, "featuresWithDecode": extracted - decoded,
                 "v1WithDecode": ruled - extracted}  # fmt: skip
        out[key] = {k: round(v / len(records) * 1e6, 1) for k, v in spent.items()}
    return out


if __name__ == "__main__":
    result = {
        "schema": "agnobet-ai-01b-exploratory-v1", "status": "post_hoc_not_a_result",
        "singleFeatureRules": single_features(), "microsecondsPerPacket": cost_per_packet(),
    }  # fmt: skip
    TARGET.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
