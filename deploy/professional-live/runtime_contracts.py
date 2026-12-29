"""Read-only projections for the authenticated Windows API. No activation authority."""

import math
from collections.abc import Mapping
from typing import Any

COUNTS = (
    "rawCandidates",
    "flaggedWindows",
    "candidateEpisodes",
    "alertsCreated",
    "mergedSignals",
    "unassessedWindows",
)
SECONDS = ("observedSeconds", "evaluableWindowSeconds", "qualityExcludedWindowSeconds")


def _number(value: Any, *, integer: bool = False) -> int | float | None:
    if value is None:
        return None
    if type(value) is int and value >= 0:
        return value
    if integer:
        raise ValueError("invalid_count")
    if type(value) is float and math.isfinite(value) and value >= 0:
        return value
    raise ValueError("invalid_measurement")


def measurement_v3(report: Mapping[str, Any], detector: str) -> dict[str, Any]:
    """A privacy allowlist for one detector. No session ID, network identity or raw rows."""
    if report.get("schema") != "agnobet-benign-ledger-v3":
        raise ValueError("requires_v3")
    metrics = report["measurement"][detector]
    if metrics.get("label") != "assumed_benign":
        raise ValueError("unexpected_label")
    values = {key: _number(metrics.get(key), integer=True) for key in COUNTS}
    values.update({key: _number(metrics.get(key)) for key in SECONDS})
    duration = values["observedSeconds"]
    uncertain = (
        report.get("truncated") is not False
        or metrics.get("coverageInterrupted") is not False
        or metrics.get("missingExposure") is not False
        or not duration
    )
    if uncertain:
        values["observedSeconds"] = values["candidateEpisodes"] = None
    if metrics.get("missingDecisions") is not False:
        values["alertsCreated"] = values["mergedSignals"] = None
    return {
        "schema": "agnobet-measurement-preview-v3",
        "detector": detector,
        "label": "assumed_benign",
        "coverageUncertain": uncertain,
        "independentReview": "unavailable",
        "confirmedFalseAlerts": None,
        "confirmedFalseAlertsPerHour": None,
        **values,
    }


def research_model_v1(detail: Mapping[str, Any] | None) -> dict[str, Any]:
    """Only for the Windows research profile. Reject incompatible lifecycle states."""
    if detail is not None and (
        detail.get("research_only") is not True
        or detail.get("activated_at") is not None
        or detail.get("status") != "experimental"
        or detail.get("dataset_gates_passed") is not False
    ):
        raise ValueError("unexpected_model_state")
    return {
        "schema": "agnobet-research-model-preview-v1",
        "artifactVerified": detail.get("artifact_verified") is True if detail else None,
        "researchStatus": "experimental" if detail else "unavailable",
        "datasetGatesPassed": False if detail else None,
        "featureParity": detail.get("parity_status") if detail else None,
        "operationalActivation": "blocked",
    }
