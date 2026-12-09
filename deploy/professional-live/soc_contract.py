"""Canonical SOC detection/observation event contract and conflict checks."""

# `live` is an authorized physical capture; `lab_live` is the isolated virtual lab (never physical).
SOURCES = frozenset(("live", "lab_live", "offline_replay", "research", "demo"))
CALIBRATION_STATES = frozenset((
    "platt_calibrated", "isotonic_calibrated", "benign_q99_calibrated", "uncalibrated", "observation_only",
))
CAPABILITY_STATES = frozenset((
    "verified_live",
    "live_research_shadow",
    "lab_research_shadow",
    "offline_verified",
    "offline_research",
    "ids_signature",
    "demo",
    "unknown",
))


def infer_capability_status(
    *,
    detection_source,
    model_reliability="research_only",
    shadow_mode=False,
    abstention_reason=None,
    is_ids_signature=False,
):
    if is_ids_signature:
        return "ids_signature"
    if detection_source == "demo":
        return "demo"
    if abstention_reason:
        return "unknown"
    if detection_source == "live":
        if shadow_mode or model_reliability in ("research_only", "research_shadow_only"):
            return "live_research_shadow"
        if model_reliability == "verified_live":
            return "verified_live"
        return "unknown"
    if detection_source == "lab_live":
        return "lab_research_shadow"
    if detection_source == "offline_replay":
        if model_reliability == "offline_verified":
            return "offline_verified"
        return "offline_research"
    if detection_source == "research":
        return "offline_research"
    return "unknown"


def build_soc_event(
    *,
    event_id,
    timestamp,
    detection_source,
    detector_name,
    model_version,
    attack_type,
    score,
    threshold,
    calibration_status,
    traffic_summary,
    evidence_ref,
    data_quality,
    masked_endpoints=(),
    conflict_status="none",
    model_reliability="research_only",
    abstention_reason=None,
    shadow_mode=False,
    baseline_readiness=None,
    capability_status=None,
):
    if detection_source not in SOURCES:
        raise ValueError(f"Unsupported detection source: {detection_source}")
    if calibration_status not in CALIBRATION_STATES:
        raise ValueError(f"Unsupported calibration status: {calibration_status}")
    cap = capability_status or infer_capability_status(
        detection_source=detection_source,
        model_reliability=model_reliability,
        shadow_mode=shadow_mode,
        abstention_reason=abstention_reason,
    )
    if cap not in CAPABILITY_STATES:
        raise ValueError(f"Unsupported capability status: {cap}")
    event = {
        "eventId": str(event_id),
        "timestamp": str(timestamp),
        "detectionSource": detection_source,
        "capabilityStatus": cap,
        "detectorName": str(detector_name),
        "modelVersion": str(model_version),
        "attackType": str(attack_type) if attack_type else "unknown",
        "score": None if score is None else float(score),
        "threshold": None if threshold is None else float(threshold),
        "calibrationStatus": calibration_status,
        "modelReliability": str(model_reliability),
        "shadowMode": bool(shadow_mode),
        "abstentionReason": abstention_reason,
        "trafficSummary": dict(traffic_summary),
        "evidenceRef": dict(evidence_ref),
        "dataQuality": dict(data_quality),
        "maskedEndpoints": list(masked_endpoints),
        "conflictStatus": conflict_status,
    }
    if baseline_readiness is not None:
        event["baselineReadiness"] = dict(baseline_readiness)
    return event


def resolve_detection_conflicts(events):
    """Flag duplicate verdicts and conflicting definite classes on the same evidence."""
    grouped = {}
    for index, event in enumerate(events):
        ref = event.get("evidenceRef") or {}
        key = ref.get("inputSha256") or ref.get("fixtureSha256") or event.get("eventId")
        grouped.setdefault(key, []).append(index)

    resolved = [dict(event) for event in events]
    for indices in grouped.values():
        definite_classes = {
            resolved[i].get("attackType")
            for i in indices
            if resolved[i].get("attackType") not in (None, "", "unknown")
        }
        seen_signatures = set()
        for i in indices:
            event = resolved[i]
            sig = (event.get("detectorName"), event.get("attackType"), event.get("detectionSource"))
            if len(definite_classes) > 1:
                event["conflictStatus"] = "conflicting_classes"
            elif sig in seen_signatures:
                event["conflictStatus"] = "duplicate"
            else:
                event["conflictStatus"] = "none"
            seen_signatures.add(sig)
    return resolved
