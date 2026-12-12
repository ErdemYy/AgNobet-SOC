"""Read-only replay of fixed, packaged CICIDS2017 header excerpts."""

from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from ipaddress import ip_address
import json
import time
from uuid import uuid4

from capture import packet_records
from cicids2017_target_windows import windows
from ddos_relative_window import DdosShadowDetector
from model_lab import ROOT, ModelError
from pcap_features import FEATURES, SCHEMA, FlowExtractor, extract_stream
from soc_contract import build_soc_event

BASE_CASES = frozenset(("portscan", "dos", "ddos"))
EXTENDED_CASES = frozenset(("ddos_friday_extended",))
CASES = BASE_CASES | EXTENDED_CASES
TARGET = ip_address("192.168.10.50")
PIN = "94e6a3c87bcec00709cd0c3d4c5935100f2b214a024aaaa6956876e59d4bcca1"


# The target-window contract produced by cicids2017_target_windows.TargetWindowStream.
WINDOW_FIELDS = ("start_utc", "target", "packets", "packets_per_second", "monitored_destination_fraction",
                 "protocol_packets", "incomplete_transport_headers", "distinct_inbound_tuples",
                 "visibly_distinct_sources", "source_limit_hit", "flow_limit_hit")


def valid_window(w):
    """Reject partial windows instead of letting missing fields silently zero a score term."""
    if not isinstance(w, dict) or any(field not in w for field in WINDOW_FIELDS):
        return False
    counts = w["protocol_packets"]
    return (isinstance(w["start_utc"], int) and isinstance(w["packets"], int) and w["packets"] >= 0
            and isinstance(counts, dict) and all(isinstance(v, int) and v >= 0 for v in counts.values())
            and sum(counts.values()) == w["packets"]
            and isinstance(w["incomplete_transport_headers"], int)
            and isinstance(w["source_limit_hit"], bool) and isinstance(w["flow_limit_hit"], bool))


def bounded(path, limit):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ModelError("replay_budget")
    return raw


# The CIC-IDS2017 PCAP excerpts are not redistributed (Phase 4J-R): a package carries the catalogue and the derived
# evidence only. A case whose input file is absent stays listed (hashes, source, research results) but cannot run.
NOT_DISTRIBUTED = "replay_not_distributed"


def case_file(case):
    return "ddos_friday_extended.json" if case == "ddos_friday_extended" else f"{case}.pcap"


def case_available(case, root=ROOT):
    path = root / "showcase" / case_file(case)
    return path.is_file() and not path.is_symlink()


def catalog(root=ROOT):
    directory = root / "showcase"
    if not directory.is_dir():
        return None
    index = json.loads(bounded(directory / "index.json", 16384))
    report = json.loads(bounded(directory / "portscan.json", 65536))
    artifact = report["evaluation"]["research_artifact"]
    test = report["evaluation"]["test"]
    keys = set(index.keys())
    if (not BASE_CASES.issubset(keys) or not keys.issubset(CASES) or artifact["sha256"] != PIN
            or report["schema"] != SCHEMA or tuple(artifact["feature_order"]) != FEATURES
            or report["live_eligible"] is not False):
        raise ModelError("replay_manifest")
    cases = {name: info | {"available": case_available(name, root)} for name, info in index.items()}
    return {"cases": cases, "evaluation": test, "source": "research", "modelSha256": PIN,
            "notDistributed": sorted(name for name, info in cases.items() if not info["available"])}


def replay(case, stage, root=ROOT):
    if not isinstance(case, str) or case not in CASES:
        raise ModelError("invalid_input")
    stage("integrity")
    directory = root / "showcase"
    cat = catalog(root)
    if cat is None or case not in cat["cases"]:
        raise ModelError("invalid_input")
    info = cat["cases"][case]
    if not info["available"]:
        raise ModelError(NOT_DISTRIBUTED)
    if case == "ddos_friday_extended":
        raw = bounded(directory / "ddos_friday_extended.json", 512 * 1024)
        if sha256(raw).hexdigest() != info["sha256"]:
            raise ModelError("replay_capture_integrity")
        stage("prediction")
        started = time.perf_counter()
        payload = json.loads(raw)
        warmup = payload.get("warmupWindows") or []
        evaluation = payload.get("evaluationWindows") or []
        if (not warmup or not evaluation or len(warmup) != info.get("warmupWindows")
                or len(evaluation) != info.get("evaluationWindows")
                or not all(valid_window(w) for w in warmup + evaluation)):
            raise ModelError("replay_manifest")
        shadow = DdosShadowDetector(source="offline_replay", freeze_after_warmup=True)
        for w in warmup:
            shadow.observe(w, evidence_input_sha256=info["sha256"], force_benign_warmup=True)
        for w in evaluation:
            shadow.observe(w, evidence_input_sha256=info["sha256"])
        summary = shadow.summary()
        norm_windows = [{field: w[field] for field in WINDOW_FIELDS} for w in evaluation[-12:]]
        result = {
            "source": "offline_replay",
            "case": case,
            "id": str(uuid4()),
            "time": datetime.now(UTC).isoformat(),
            "input": info,
            "alerts": 0,
            "method": "target_window_relative_shadow",
            "windows": norm_windows,
            "ddosShadow": summary,
            "transitions": summary["transitions"],
        }
        result["socEvent"] = build_soc_event(
            event_id=result["id"],
            timestamp=result["time"],
            detection_source="offline_replay",
            detector_name=summary["detectorName"],
            model_version=summary["modelVersion"],
            attack_type="DoS_DDoS_shadow_candidate" if summary["aboveThresholdCandidates"] > 0 else "none",
            score=summary["maxScore"],
            threshold=summary["threshold"],
            calibration_status=summary["calibrationStatus"],
            traffic_summary={
                "warmupWindows": summary["warmupWindows"],
                "evaluatedWindows": summary["evaluatedWindows"],
                "aboveThresholdCandidates": summary["aboveThresholdCandidates"],
                "maxScore": summary["maxScore"],
            },
            evidence_ref={
                "id": result["id"],
                "inputSha256": info["sha256"],
                "sourceArtifactSha256": info.get("sourceArtifactSha256"),
            },
            data_quality={
                "liveEligible": False,
                "natSourceCountUncertain": True,
                "baselineReady": True,
                "note": "cicids2017_friday_reference_warmup_and_ddos_shadow_replay",
            },
            masked_endpoints=["target-1"],
            model_reliability="research_shadow_only",
            shadow_mode=True,
            baseline_readiness=summary["baselines"].get("target-1"),
        )
        result["elapsedMs"] = round((time.perf_counter() - started) * 1000, 2)
        return result
    raw = bounded(directory / f"{case}.pcap", 4 * 1024 * 1024)
    if sha256(raw).hexdigest() != info["sha256"]:
        raise ModelError("replay_capture_integrity")
    stage("prediction")
    started = time.perf_counter()
    result = {"source": "offline_replay", "case": case, "id": str(uuid4()),
              "time": datetime.now(UTC).isoformat(), "input": info, "alerts": 0}
    if case == "portscan":
        report = json.loads(bounded(directory / "portscan.json", 65536))["evaluation"]
        model_text = bounded(directory / "portscan.txt", 2 * 1024 * 1024)
        if sha256(model_text).hexdigest() != PIN:
            raise ModelError("replay_model_integrity")
        import lightgbm
        import numpy as np

        model = lightgbm.Booster(model_str=model_text.decode("utf-8"))
        if tuple(model.feature_name()) != FEATURES:
            raise ModelError("feature_schema_mismatch")
        extractor = FlowExtractor(info["sha256"], {TARGET})
        flows = [flow for flow in extract_stream(BytesIO(raw), extractor) if flow.values is not None]
        if not flows:
            raise ModelError("replay_no_complete_flows")
        matrix = np.asarray([flow.values for flow in flows], dtype=np.float32)
        margin = model.predict(matrix, raw_score=True, num_threads=1)
        calibration = report["research_artifact"]
        cutoff = calibration["uncalibrated_margin_threshold"]
        argument = np.clip(calibration["platt_coefficient"] * margin + calibration["platt_intercept"], -700, 700)
        probability = 1 / (1 + np.exp(-argument))
        result.update(method="LightGBM", model="cicids2017-portscan-research", schema=SCHEMA, modelSha256=PIN,
                      threshold=report["calibrated_operating_threshold"], completed=len(flows),
                      portscanLike=int((margin >= cutoff).sum()),
                      predictions=[{"startUs": flow.start_us, "score": float(p), "portscanLike": bool(m >= cutoff),
                                    "durationUs": flow.end_us - flow.start_us, "ending": flow.end_reason}
                                   for flow, p, m in zip(flows[:12], probability[:12], margin[:12], strict=True)])
        result["socEvent"] = build_soc_event(
            event_id=result["id"],
            timestamp=result["time"],
            detection_source="offline_replay",
            detector_name="cicids2017-portscan-research",
            model_version="research-v1",
            attack_type="PortScan" if result["portscanLike"] > 0 else "benign",
            score=float(np.median(probability)),
            threshold=result["threshold"],
            calibration_status="platt_calibrated",
            traffic_summary={"packets": info["packets"], "completedFlows": len(flows),
                             "portscanLikeFlows": result["portscanLike"], "schema": SCHEMA},
            evidence_ref={"id": result["id"], "inputSha256": info["sha256"], "modelSha256": PIN,
                          "captureMd5": info["captureMd5"]},
            data_quality={"snaplenBytes": 128, "liveEligible": False,
                          "note": "calibration_window_excerpt_not_independent_test"},
            masked_endpoints=["target-1"],
        )
    else:
        obs = list(windows(packet_records(BytesIO(raw)), {TARGET}))
        shadow = DdosShadowDetector(source="offline_replay")
        for w in obs:
            shadow.observe(w, evidence_input_sha256=info["sha256"])
        result.update(method="target_window_observation", windows=obs, ddosShadow=shadow.summary())
        result["socEvent"] = build_soc_event(
            event_id=result["id"],
            timestamp=result["time"],
            detection_source="offline_replay",
            detector_name="target-window-observer-v1",
            model_version="1.0",
            attack_type="unknown",
            score=None,
            threshold=None,
            calibration_status="observation_only",
            traffic_summary={"packets": info["packets"], "windowCount": len(obs),
                             "maxPps": max((w["packets_per_second"] for w in obs), default=0.0)},
            evidence_ref={"id": result["id"], "inputSha256": info["sha256"], "captureMd5": info["captureMd5"]},
            data_quality={"snaplenBytes": 128, "natSourceCountUncertain": True,
                          "incompleteTransportHeaders": sum(w["incomplete_transport_headers"] for w in obs)},
            masked_endpoints=["target-1"],
        )
    result["elapsedMs"] = round((time.perf_counter() - started) * 1000, 2)
    return result
