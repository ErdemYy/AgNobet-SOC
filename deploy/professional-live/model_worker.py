"""Short-lived model worker. Input is a single allowlisted example."""

from datetime import UTC, datetime
import json
import math
import sys
import time
from uuid import uuid4

from model_lab import FEATURES, FIXTURES, ModelError, SCHEMA, calibrate, checked_matrix, inputs, model_text, verified


def infer(body, cache=None, stage=lambda _: None):
    model_id, sample = inputs(body)
    stage("integrity")
    raw, report, files, artifact = verified(model_id)
    stage("dependencies")
    import lightgbm
    import numpy as np

    if lightgbm.__version__ != "4.7.0":
        raise ModelError("runtime_version")
    stage("load")
    warm = cache is not None and cache.get("artifact") == artifact
    if warm:
        model = cache["model"]
    else:
        if cache is not None:
            cache.clear()
        model = lightgbm.Booster(model_str=model_text(raw))
    if tuple(model.feature_name()) != FEATURES:
        raise ModelError("feature_schema_mismatch")
    if cache is not None and not warm:
        cache.update(artifact=artifact, model=model)
    matrix = checked_matrix(FIXTURES[sample], np)
    stage("prediction")
    start = time.perf_counter()
    margin = model.predict(matrix, raw_score=True, num_threads=1)
    probability = float(calibrate(raw, margin, np)[0])
    if not math.isfinite(float(margin[0])) or not 0 <= probability <= 1:
        raise ModelError("model_nonfinite")
    score_ms = (time.perf_counter() - start) * 1000
    stage("explanation")
    contribution = model.predict(matrix, pred_contrib=True, num_threads=1)[0]
    elapsed = (time.perf_counter() - start) * 1000
    threshold = report["thresholds"]["operating"]
    ordered = sorted(zip(FEATURES, contribution[:-1], strict=True), key=lambda pair: abs(pair[1]), reverse=True)
    return {
        "id": str(uuid4()), "time": datetime.now(UTC).isoformat(), "model": model_id,
        "version": report["config_version"], "schema": SCHEMA, "modelSha256": files["model.txt"],
        "artifactSha256": artifact, "sample": sample, "source": "synthetic_feature_fixture",
        "elapsedMs": round(elapsed, 4), "scoreMs": round(score_ms, 4), "cacheHit": warm,
        "probability": probability, "rawMargin": float(margin[0]),
        "threshold": threshold, "prediction": "attack" if probability >= threshold else "benign",
        "explanation": {"method": "TreeSHAP", "space": "raw_margin", "base": float(contribution[-1]),
                        "top": [{"feature": key, "value": float(value)} for key, value in ordered[:5]]},
    }


def emit(value):
    print(json.dumps(value, separators=(",", ":"), allow_nan=False), flush=True)


if __name__ == "__main__":
    cache = {}
    while line := sys.stdin.buffer.readline(2049):
        if len(line) > 2048 or not line.endswith(b"\n"):
            sys.exit(2)
        current = ["input"]

        def stage(name):
            current[0] = name
            emit({"stage": name})

        try:
            body = json.loads(line)
            if isinstance(body, dict) and set(body) == {"replay"}:
                from showcase import replay
                result = replay(body["replay"], stage)
            else:
                result = infer(body, cache, stage)
            stage("serialization")
            emit({"result": result})
        except Exception as exc:
            cache.clear()
            code = str(exc) if isinstance(exc, ModelError) else "model_worker_failure"
            emit({"error": code, "failedStage": current[0]})
