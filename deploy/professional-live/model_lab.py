"""The Windows lab allowlist and model-evidence contract."""

from datetime import UTC, datetime
import hashlib
import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
SCHEMA = "agnobet-flow-v1"
FEATURES = ("duration_s", "orig_pkts", "resp_pkts", "orig_ip_bytes", "resp_ip_bytes",
            "mean_orig_pkt_bytes", "mean_resp_pkt_bytes", "orig_ip_bytes_per_s", "resp_ip_bytes_per_s",
            "resp_byte_share", "resp_pkt_share", "transport", "service", "dst_port_class")
CATEGORIES = {"transport": ("tcp", "udp", "icmp", "other"),
              "service": ("none", "dns", "http", "ssl", "ssh", "smtp", "ftp", "ftp-data", "pop3", "other"),
              "dst_port_class": ("none", "well_known", "registered", "dynamic")}
FILES = ("manifest.json", "model.txt", "calibration.json", "report.json")
PINS = {
    "flow-bro-2026.11.1": (
        "fbf8a32295222be5f1b83ff0c3a748f13cf8577430b5ac5c85f65dc96c2a8e94",
        "dd4e2234ce131ffd2e7e1504ef93e1b8b529d3321f62772b8f0afdd75c3fdee8",
        "6ca8fa2c39864c13045918e2b7ec937e84aec296c42aaa5f8a74d34bbbc15b61",
        "a656359627101c6e18d3132e9f78cdd872b1599e3ec678afa3e741954903f50d",
    ),
    "flow-csv-2026.11.1": (
        "d5aa7f5a6d1f1bf6403fb721b4770e728ceb0f5a12bc4ffe1c00d336be079668",
        "6baa257d46e166548b708a2365fbb64fd2fab7e505bf358edc068287e20f92b8",
        "dd31e41a14c9721d0f486a657b79e56f8f0274470c4e9a60ae26d9f2358b10b3",
        "6b8bb8e3196e38a1629fdb8dda5b951a425098da051ecf516c834d106ea52d1b",
    ),
}
FIXTURES = {
    "http_exchange": (0.2, 8, 7, 822, 4192, 102.75, 4192 / 7, 4110, 20960, 4192 / 5014, 7 / 15, 0, 2, 1),
    "unanswered_tcp": (0.001, 2, 0, 120, 0, 60, None, 120000, 0, 0, 0, 0, 0, 2),
}
# Frozen regression expectations cross-checked against the original registry runner.
EXPECTED = {
    "flow-bro-2026.11.1": {"http_exchange": ("attack", 0.9980353634577603),
                           "unanswered_tcp": ("attack", 0.684931506849315)},
    "flow-csv-2026.11.1": {"http_exchange": ("attack", 0.967391304347826),
                           "unanswered_tcp": ("benign", 0.0)},
}


def validate_fixture(result):
    fixture = result["sample"]
    expected, probability = EXPECTED[result["model"]][fixture]
    identity = {"schema": SCHEMA, "features": dict(zip(FEATURES, FIXTURES[fixture], strict=True))}
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True, allow_nan=False).encode()).hexdigest()
    matches = result["prediction"] == expected and math.isclose(result["probability"], probability, abs_tol=1e-9)
    return {"source": "synthetic_model_regression", "fixtureSha256": digest, "expected": expected,
            "observed": result["prediction"], "expectedProbability": probability, "passed": matches}


class ModelError(ValueError):
    pass


def verified(model_id, model_root=ROOT / "models"):
    if not isinstance(model_id, str) or model_id not in PINS:
        raise ModelError("model_not_allowed")
    directory = model_root / model_id
    if directory.resolve() != model_root.resolve() / model_id:
        raise ModelError("artifact_path")
    pins = dict(zip(FILES, PINS[model_id], strict=True))
    raw = {}
    try:
        for name, digest in pins.items():
            path = directory / name
            if path.resolve() != directory.resolve() / name:
                raise ModelError("artifact_path")
            with path.open("rb") as source:
                contents = source.read(4 * 1024 * 1024 + 1)
            if len(contents) > 4 * 1024 * 1024 or hashlib.sha256(contents).hexdigest() != digest:
                raise ModelError("artifact_integrity")
            raw[name] = contents
    except OSError as exc:
        raise ModelError("artifact_unavailable") from exc
    manifest = json.loads(raw["manifest.json"])
    expected = {name: pins[name] for name in FILES[1:]}
    if manifest != {"model_id": model_id, "schema": SCHEMA, "files": expected}:
        raise ModelError("manifest_mismatch")
    report = json.loads(raw["report.json"])
    if report["schema"] != SCHEMA or model_id != f"flow-{report['source']}-{report['config_version']}":
        raise ModelError("feature_schema_mismatch")
    artifact = hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
    return raw, report, pins, artifact


def registry():
    rows = []
    for model_id in PINS:
        try:
            raw, report, pins, artifact = verified(model_id)
        except ModelError as exc:
            rows.append({"id": model_id, "integrity": "UNVERIFIED", "error": str(exc)})
            continue
        version = next(line for line in raw["model.txt"].splitlines()[:10] if line.startswith(b"version="))
        rows.append({
            "id": model_id, "type": "LightGBM binary GBDT", "format": version.decode().split("=")[1],
            "version": report["config_version"], "source": report["source"], "integrity": "verified",
            "artifact": artifact, "files": pins, "verifiedAt": datetime.now(UTC).isoformat(),
            "trainedAt": report["trained_at"], "training": report["training"],
            "dataset": report["dataset"], "threshold": report["thresholds"]["operating"],
            "evaluation": {key: report["test"][key] for key in ("rows", "roc_auc", "pr_auc", "attack_share")}
            | report["test"]["at"]["operating"],
            "explanations": report["explanations"],
        })
    return {"models": rows, "schema": SCHEMA, "features": FEATURES, "categories": CATEGORIES,
            "classes": ["benign", "attack"], "integration": "BLOCKED_FEATURE_SCHEMA_MISMATCH",
            "runtime": "Python 3.12 · LightGBM 4.7.0 · NumPy 2.5.4 · SciPy 1.18.1",
            "examples": {key: dict(zip(FEATURES, row, strict=True)) for key, row in FIXTURES.items()}}


def inputs(body):
    if not isinstance(body, dict) or set(body) != {"model", "schema", "sample"}:
        raise ModelError("invalid_input")
    if body["schema"] != SCHEMA:
        raise ModelError("feature_schema_mismatch")
    if not isinstance(body["model"], str) or body["model"] not in PINS:
        raise ModelError("model_not_allowed")
    if not isinstance(body["sample"], str) or body["sample"] not in FIXTURES:
        raise ModelError("invalid_input")
    return body["model"], body["sample"]


def calibrate(raw, margin, np):
    cal = json.loads(raw["calibration.json"])
    params = cal["params"]
    if cal["method"] == "isotonic":
        return np.interp(margin, params["x"], params["y"])
    if cal["method"] == "sigmoid":
        return 1 / (1 + np.exp(-(params["a"] * margin + params["b"])))
    raise ModelError("calibration_method")


def checked_matrix(row, np):
    if len(row) != len(FEATURES):
        raise ModelError("feature_schema_mismatch")
    for key, value in zip(FEATURES, row, strict=True):
        if key in CATEGORIES:
            if type(value) is not int or not 0 <= value < len(CATEGORIES[key]):
                raise ModelError("invalid_input")
        elif value is None and key in FEATURES[5:11]:
            continue
        elif type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1e12:
            raise ModelError("invalid_input")
    return np.array([row], dtype="float32")


def model_text(raw):
    # The text format stores byte offsets for LF-delimited trees. The protected
    # Windows artifacts were written with CRLF and are hashed before decoding.
    return raw["model.txt"].decode("utf-8").replace("\r\n", "\n")


# ---------------------------------------------------------------- /ml page (2026-12-14)
# The Machine Learning page reads the same verified LightGBM reports the AI Model Lab shows, in the registry shape
# it expects. Research only: no model is active, nothing here raises a signal or an incident.
ML_LIMITATIONS = {
    "en": ["Research only: the local LightGBM models never raise a live signal, incident or block.",
           "Live connection is blocked: the live capture keeps no Zeek conn counters or service semantics the "
           "agnobet-flow-v1 schema needs.",
           "Measured on the UNSW-NB15 January 2015 held-out test; another network may behave differently."],
    "tr": ["Yalnız araştırma: yerel LightGBM modelleri hiçbir zaman canlı sinyal, olay veya engelleme üretmez.",
           "Canlı bağlantı engelli: canlı yakalama agnobet-flow-v1 şemasının istediği Zeek conn sayaçlarını ve "
           "servis anlamlarını tutmaz.",
           "UNSW-NB15 Ocak 2015 ayrılmış testinde ölçüldü; başka bir ağda davranış farklı olabilir."],
}
ML_BLOCKERS = ["research_only", "live_feature_schema_mismatch"]


# Standalone distribution has no agnobet_ml dependency. Compare with registry.evaluate_gates
# and flow-classifier.toml in the cross-profile regression test when a pin changes.
LIVE_PARITY = "live_feature_schema_mismatch"


def research_checks(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    test = report["test"]
    op = test["at"]["operating"]

    def check(value: Any, bound: str, threshold: float) -> dict[str, Any]:
        valid = type(value) in (int, float) and 0 <= value <= 1
        passed = valid and (value >= threshold if bound == "min" else value <= threshold)
        return {"value": value if valid else None, bound: threshold, "pass": passed}

    return {
        "test_pr_auc": check(test.get("pr_auc"), "min", 0.80),
        "test_recall_at_operating": check(op["per_class"]["attack"].get("recall"), "min", 0.50),
        "test_fpr_at_operating": check(op.get("fpr"), "max", 0.01),
        "feature_parity": {"value": LIVE_PARITY, "pass": False},
    }


def _ml_item(model_id, report, artifact):
    test, op = report["test"], report["test"]["at"]["operating"]
    attack = op["per_class"]["attack"]
    return {
        "id": model_id, "kind": "lightgbm_flow_classifier", "name": f"LightGBM flow · {report['source']}",
        "version": report["config_version"], "status": "experimental",
        "status_reason": "research_only",
        "research_only": True, "feature_schema": SCHEMA,
        "dataset_source": f"UNSW-NB15 · {report['source']}", "trained_at": report["trained_at"],
        "registered_at": report["trained_at"], "activated_at": None, "artifact_sha256": artifact,
        "summary": {"test_rows": test["rows"], "test_attack_share": test["attack_share"], "pr_auc": test["pr_auc"],
                    "roc_auc": test["roc_auc"], "brier": test["brier"], "ece": test["ece"],
                    "operating_threshold": op["threshold"], "precision": attack["precision"],
                    "recall": attack["recall"], "f1": attack["f1"], "fpr": op["fpr"], "fnr": op["fnr"],
                    "macro_f1": op["macro_f1"], "bootstrap_95": test.get("bootstrap_95", {}),
                    "seed_pr_auc": report.get("seed_variation_test_pr_auc"), "latency": report.get("latency", {})},
        "parity_status": LIVE_PARITY,
        "dataset_gates_passed": all(c["pass"] for c in research_checks(report).values()),
        "version_lock": 1,
    }


def ml_models(model_root: Path = ROOT / "models") -> dict[str, Any]:
    items = []
    for model_id in PINS:
        try:
            _, report, _, artifact = verified(model_id, model_root)
        except ModelError:
            continue
        items.append(_ml_item(model_id, report, artifact))
    return {"items": items}


def ml_model_detail(model_id, model_root=ROOT / "models"):
    if model_id not in PINS:
        return None
    try:
        _, report, pins, artifact = verified(model_id, model_root)
    except ModelError:
        return None
    thresholds = {k: v for k, v in report["thresholds"].items() if isinstance(v, (int, float))}
    return _ml_item(model_id, report, artifact) | {
        "dataset_sha256": report["dataset"]["manifest_sha256"], "config_version": report["config_version"],
        "calibration": {"chosen": report["calibration"].get("chosen")}, "thresholds": thresholds,
        "gates": {"checks": research_checks(report)},
        "explanations": {"method": report["explanations"].get("method"),
                                                  "mean_abs_shap": report["explanations"].get("mean_abs_shap", {})},
        "activation_blockers": ML_BLOCKERS, "artifact_verified": True, "has_visible_inferences": False,
        "artifact_files": pins, "events": [], "limitations": ML_LIMITATIONS,
    }


def _ml_metrics(split, baselines=None):
    return {"attack_share": split.get("attack_share"), "pr_auc": split.get("pr_auc"), "roc_auc": split.get("roc_auc"),
            "brier": split.get("brier"), "ece": split.get("ece"), "at": split.get("at", {}),
            "reliability": split.get("reliability", []), "recall_by_category": split.get("recall_by_category", {}),
            "baselines": baselines}


def ml_evaluations(model_id=None, model_root=ROOT / "models"):
    items = []
    for mid in PINS:
        if model_id is not None and mid != model_id:
            continue
        try:
            _, report, _, _ = verified(mid, model_root)
        except ModelError:
            continue
        created = report["trained_at"]
        for split, data, baselines in (("valid", report["valid"], None), ("calib", report["calib"], None),
                                       ("test", report["test"], report.get("baselines_on_test")),
                                       ("test_novel", report["test"].get("novel_feature_vectors_only"), None)):
            if data:
                items.append({"model_id": mid, "split": split, "rows": data["rows"], "created_at": created,
                              "metrics": _ml_metrics(data, baselines)})
    return {"items": items}
