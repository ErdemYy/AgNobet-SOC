"""Read-model responses for the existing SOC routes in the local Windows profile."""

PAGE = {"items": [], "total": 0, "offset": 0, "limit": 50, "next_cursor": None}
SEVERITY = dict.fromkeys(("info", "low", "medium", "high", "critical"), 0)
ORIGIN = dict.fromkeys(("derived", "lab_simulation"), 0)
RESPONSES = {
    "/telemetry/health": {"state": "offline", "database": "down", "total_events": 0,
                          "mode": "local_windows", "stream": {"reachable": False}},
    "/telemetry/summary": {"total_events": 0, "synthetic_events": 0, "runs_total": 0,
                          "by_engine": {}, "by_kind": {}, "by_app_protocol": {}},
    "/telemetry/events": PAGE,
    "/detections/signals": PAGE,
    "/detections/summary": {"total": 0, "synthetic": 0, "by_severity": SEVERITY, "by_origin": ORIGIN,
                            "by_detector": {}, "recent_detectors": [], "range": {}},
    "/detections/detectors": {"detectors": [], "worker": {"state": "never_run"}},
    "/incidents": PAGE,
    "/incidents/summary": {"total": 0, "open": 0, "assigned_to_me": 0, "unassigned_open": 0, "recent_changes": [],
                           "by_status": dict.fromkeys(("new", "triaged", "investigating", "resolved", "closed"), 0),
                           "by_severity": SEVERITY, "open_by_severity": SEVERITY, "by_origin": ORIGIN,
                           "correlator": {"state": "never_run"}},
    "/incidents/assignees": {"items": []},
    "/visualization/observations": {"observations": [], "signals": [], "incidents": [], "matches": [],
                                    "next_cursor": None, "limit": 50, "context_limited": False,
                                    "geography": "unavailable"},
    "/sensors": {"items": [], "active_window_minutes": 5},
    "/intelligence/providers": [],
    "/intelligence/indicators": PAGE,
    "/intelligence/matches": PAGE,
    "/intelligence/vulnerabilities": PAGE,
    "/intelligence/summary": dict.fromkeys(("indicators_total", "indicators_active", "providers_enabled", "matches_total",
                                          "matches_active", "intel_signals", "vulnerabilities"), 0)
    | {"active_by_type": {}, "providers_by_status": {}, "stale_providers": [], "recent_matches": []},
    "/ml/health": {"models": {}, "active_model": None, "operational_inference": "disabled", "host_windows": {},
                   "drift": {}, "limitations": {"en": ["Local research models are available in AI Model Lab."],
                                                "tr": ["Yerel araştırma modelleri Yapay Zekâ Laboratuvarı'nda."]},
                   "research_inference_rows": 0, "abstained_rows": 0, "last_inference_at": None,
                   "signals_from_ml": "not_implemented"},
    "/ml/models": [],
    # No operational model runs here, so there is no drift to measure: an honest empty report
    # (the /ml page shows its empty state instead of a misleading load error from a 404).
    "/ml/drift": {"items": [], "overall": "insufficient_data"},
    "/ml/inferences": PAGE,
    "/ml/anomalies": PAGE,
}
