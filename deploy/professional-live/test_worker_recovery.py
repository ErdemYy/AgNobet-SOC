"""Exercise the packaged Windows worker's timeout and cold recovery."""

from datetime import UTC, datetime
import json
from pathlib import Path
import sys

import model_runtime
from model_lab import SCHEMA, validate_fixture
from windows_budget import COMMIT_RESERVE, HOST_RESERVE, MIB, keep_running, snapshot


def run():
    profile = Path(sys.argv[1]).resolve().parent

    def reserve(mib):
        current = snapshot(profile)
        keep_running(current)
        if current.ram < HOST_RESERVE + mib * MIB or current.commit < COMMIT_RESERVE + mib * MIB:
            raise ValueError("resource_pressure")

    runtime = model_runtime.ModelRuntime()
    body = {"model": "flow-bro-2026.11.1", "schema": SCHEMA, "sample": "http_exchange"}
    try:
        original_deadline = model_runtime.DEADLINE
        model_runtime.DEADLINE = 0
        try:
            runtime.run(body, reserve)
        except model_runtime.RuntimeFailure as exc:
            assert str(exc) == "model_timeout" and runtime.process is None, (str(exc), exc.stage)
            timeout_stage = exc.stage
        else:
            raise AssertionError("Injected deadline was missed")
        finally:
            model_runtime.DEADLINE = original_deadline
        first = runtime.run(body, reserve)
        second = runtime.run(body, reserve)
        validation = validate_fixture(second)
        assert not first["cacheHit"] and second["cacheHit"] and validation["passed"]
        return {"time": datetime.now(UTC).isoformat(), "expected": "timeout, kill, cold success, warm success",
                "observed": {"timeout": "model_timeout", "stage": timeout_stage, "cacheHits": [False, True],
                             "workerMs": [first["workerMs"], second["workerMs"]]},
                "model": first["model"], "modelHash": first["modelSha256"], "fixture": validation, "status": "PASS"}
    finally:
        runtime.close()


if __name__ == "__main__":
    result = run()
    with Path(sys.argv[1]).open("x", encoding="utf-8") as evidence:
        json.dump(result, evidence, indent=2)
