"""Acceptance statistics and gate decisions for live IDS validation.

Pure functions over aggregate counts: no packets, addresses or payloads are read or stored here.
Nothing in this module changes a detector gate. `decide_gate` only reports whether the evidence
supports a gate and why; moving a detector to `live_verified` stays a separate, user-approved
change to the capability matrix in live_ids.py.
"""

import math

CONFIDENCE = 0.95

# Proposed acceptance criteria. Values are documented in
# docs/reports/AGNOBET_LIVE_IDS_VALIDATION_PLAN_TR.md and are not yet met by any detector.
CRITERIA = {
    "portscan_behavior": {
        "positiveRuns": 10,              # controlled live scans from a lab device the user owns
        "maxDetectionWindows": 2,        # alert within two 10 s windows of the first probe
        "negativeControls": 5,           # below-threshold or answered connection runs: must stay silent
        "benignHours": 8.0,              # independent benign observation time
        "benignSessions": 4,
        "benignConditions": ("web", "file_transfer", "media", "idle"),
        "maxFalseAlarmsPerHourUpper": 0.5,
    },
    "ddos_relative_window": {
        "warmupWindows": 12,             # excluded from the evaluated count
        "evaluatedWindows": 300,         # evaluated target windows after warm-up
        "effectiveWindows": 300,         # after the dependence correction
        "benignSessions": 4,
        "benignConditions": ("web", "file_transfer", "media", "idle"),
        "maxFprUpper": 0.01,
        "maxFalseAlarmsPerHourUpper": 0.5,
        "attackLabRequired": True,       # isolated lab with owned devices, never a public network
    },
}


def _log_binom_pmf(k, n, p):
    if p <= 0.0:
        return 0.0 if k == 0 else -math.inf
    if p >= 1.0:
        return 0.0 if k == n else -math.inf
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
            + k * math.log(p) + (n - k) * math.log1p(-p))


def binom_cdf(k, n, p):
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    return min(1.0, sum(math.exp(_log_binom_pmf(i, n, p)) for i in range(k + 1)))


def poisson_cdf(k, mu):
    if k < 0:
        return 0.0
    term = total = math.exp(-mu)
    for i in range(1, k + 1):
        term *= mu / i
        total += term
    return min(1.0, total)


def _bisect(f, lo, hi, target, increasing, steps=200):
    for _ in range(steps):
        mid = (lo + hi) / 2
        value = f(mid)
        if (value < target) == increasing:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k, n, confidence=CONFIDENCE):
    """Exact two-sided binomial interval for k events in n trials."""
    if not (isinstance(k, int) and isinstance(n, int)) or n <= 0 or not 0 <= k <= n:
        raise ValueError("invalid_counts")
    alpha = 1 - confidence
    lower = 0.0 if k == 0 else _bisect(lambda p: 1 - binom_cdf(k - 1, n, p), 0.0, 1.0, alpha / 2, True)
    upper = 1.0 if k == n else _bisect(lambda p: binom_cdf(k, n, p), 0.0, 1.0, alpha / 2, False)
    return lower, upper


def poisson_rate_interval(k, exposure_hours, confidence=CONFIDENCE):
    """Exact (Garwood) interval for an event rate per hour."""
    if not isinstance(k, int) or k < 0 or not exposure_hours > 0:
        raise ValueError("invalid_counts")
    alpha = 1 - confidence
    hi_mu = max(10.0, 10.0 * (k + 10))
    lower = 0.0 if k == 0 else _bisect(lambda mu: 1 - poisson_cdf(k - 1, mu), 0.0, hi_mu, alpha / 2, True)
    upper = _bisect(lambda mu: poisson_cdf(k, mu), 0.0, hi_mu, alpha / 2, False)
    return lower / exposure_hours, upper / exposure_hours


def lag1_autocorrelation(series):
    values = [float(v) for v in series]
    if len(values) < 3:
        return None
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values)
    if var == 0:
        return None
    return sum((a - mean) * (b - mean) for a, b in zip(values, values[1:])) / var


def effective_sample_size(n, rho):
    """AR(1) correction n * (1 - rho) / (1 + rho); negative correlation is not credited."""
    if n <= 0:
        return 0
    if rho is None:
        return n
    rho = min(max(rho, 0.0), 0.99)
    return max(1, int(n * (1 - rho) / (1 + rho)))


def window_dependence(sessions):
    """sessions: lists of per-window activity values (e.g. packet counts). Returns the worst lag-1 rho.

    Autocorrelation is estimated inside each session so gaps between sessions are not treated as
    adjacent windows. The largest positive value is used, which is conservative.
    """
    rhos = [r for r in (lag1_autocorrelation(s) for s in sessions) if r is not None]
    return max(rhos) if rhos else None


def benign_summary(sessions, *, window_seconds, warmup_windows=0):
    """Aggregate benign validation over sessions of per-window records.

    Each session: {"condition": str, "windows": [{"evaluated": bool, "falseAlarm": bool, "activity": number}]}.
    The first `warmup_windows` evaluated-or-not windows of every session are excluded as warm-up.
    """
    evaluated = false_alarms = 0
    activity = []
    conditions = {}
    hours = 0.0
    for session in sessions:
        rows = session["windows"][warmup_windows:]
        hours += len(session["windows"]) * window_seconds / 3600
        series = []
        for row in rows:
            if not row["evaluated"]:
                continue
            evaluated += 1
            false_alarms += bool(row["falseAlarm"])
            series.append(row.get("activity", 0))
        activity.append(series)
        conditions[session["condition"]] = conditions.get(session["condition"], 0) + len(series)
    rho = window_dependence(activity)
    n_eff = effective_sample_size(evaluated, rho)
    # Dependence shrinks both the window count and the alarm count by the same factor.
    k_eff = min(n_eff, round(false_alarms * n_eff / evaluated)) if evaluated else 0
    fpr = clopper_pearson(k_eff, n_eff) if evaluated else (None, None)
    rate = poisson_rate_interval(false_alarms, hours) if hours else (None, None)
    return {
        "sessions": len(sessions), "hours": round(hours, 4), "evaluatedWindows": evaluated,
        "falseAlarms": false_alarms, "lag1Rho": None if rho is None else round(rho, 4),
        "effectiveWindows": n_eff, "fpr": round(false_alarms / evaluated, 6) if evaluated else None,
        "fprInterval95": [None if v is None else round(v, 6) for v in fpr],
        "falseAlarmsPerHour": round(false_alarms / hours, 4) if hours else None,
        "falseAlarmsPerHourInterval95": [None if v is None else round(v, 4) for v in rate],
        "windowsByCondition": conditions,
    }


def required_hours(windows, window_seconds, warmup_windows=0, rho=0.0):
    """Observation time needed for `windows` effective windows on one continuously active target."""
    rho = min(max(rho, 0.0), 0.99)
    raw = math.ceil(windows * (1 + rho) / (1 - rho)) + warmup_windows
    return raw * window_seconds / 3600


def decide_gate(detector, evidence):
    """Report which gate the evidence supports. Never returns more than the criteria allow.

    evidence keys (all optional): positiveRuns, detectedRuns, maxDetectionWindowsObserved,
    negativeControls, negativeControlAlerts, benign (output of benign_summary), userApproval (bool),
    chainVerified (bool), attackLab (bool).
    """
    criteria = CRITERIA.get(detector)
    if criteria is None:
        return {"detector": detector, "supportedGate": "shadow_ready", "reasons": ["no_live_acceptance_criteria"]}
    reasons = []
    benign = evidence.get("benign") or {}
    conditions = set(benign.get("windowsByCondition") or {})
    if benign.get("sessions", 0) < criteria["benignSessions"]:
        reasons.append("benign_sessions_insufficient")
    missing = [c for c in criteria["benignConditions"] if not (benign.get("windowsByCondition") or {}).get(c)]
    if missing or not conditions:
        reasons.append("benign_conditions_missing:" + ",".join(missing or criteria["benignConditions"]))
    upper_rate = (benign.get("falseAlarmsPerHourInterval95") or [None, None])[1]
    if upper_rate is None or upper_rate > criteria["maxFalseAlarmsPerHourUpper"]:
        reasons.append("false_alarm_rate_upper_bound_too_high_or_unknown")
    if detector == "portscan_behavior":
        if benign.get("hours", 0) < criteria["benignHours"]:
            reasons.append("benign_hours_insufficient")
        runs, hits = evidence.get("positiveRuns", 0), evidence.get("detectedRuns", 0)
        if runs < criteria["positiveRuns"] or hits < runs:
            reasons.append("controlled_positive_runs_insufficient_or_missed")
        observed = evidence.get("maxDetectionWindowsObserved")
        if observed is None or observed > criteria["maxDetectionWindows"]:
            reasons.append("detection_latency_unverified")
        if evidence.get("negativeControls", 0) < criteria["negativeControls"] or evidence.get("negativeControlAlerts", 1):
            reasons.append("negative_controls_insufficient_or_alerted")
    else:
        if benign.get("evaluatedWindows", 0) < criteria["evaluatedWindows"]:
            reasons.append("evaluated_windows_below_300")
        if benign.get("effectiveWindows", 0) < criteria["effectiveWindows"]:
            reasons.append("effective_windows_below_300_after_dependence")
        upper_fpr = (benign.get("fprInterval95") or [None, None])[1]
        if upper_fpr is None or upper_fpr > criteria["maxFprUpper"]:
            reasons.append("fpr_upper_bound_too_high_or_unknown")
        if criteria["attackLabRequired"] and not evidence.get("attackLab"):
            reasons.append("isolated_attack_lab_validation_missing")
    if not evidence.get("chainVerified"):
        reasons.append("alert_signal_evidence_incident_chain_unverified")
    if not evidence.get("userApproval"):
        reasons.append("user_approval_missing")
    current = "live_candidate" if detector == "portscan_behavior" else "shadow_ready"
    return {"detector": detector, "supportedGate": "live_verified" if not reasons else current,
            "reasons": reasons, "appliesAutomatically": False}
