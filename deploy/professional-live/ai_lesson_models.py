"""MASTER-15. Which of the three general models the lesson demonstration may run on live traffic.

This purpose has its own reviewed list. It is not ``ai_shadow_models.PINNED_MODELS`` (alerts, still
empty) and not the permission of ``ai_research`` (eleven checks, one personal model): nothing here
opens either of them, and no personal model can be named here.

MASTER-15B: the owner of the project decided on 2026-12-28 that all three may show scores in this
demonstration until the end of 7 January 2027 (``RULE``). They are still not accepted, and they
raise no alert. A line changes only after the owner has changed that decision; there is no setting,
file or request that does the same."""

import json
from datetime import datetime

import ai_deviation as deviation
import ai_shadow_models as shadow
import ai_trial_catalog as catalog
import ai_trial_models as trials

RULE = {
    "file": "docs/v2/MASTER_15B_KARAR.md",
    "decided": "2026-12-28",
    "by": "project_owner",
}
# Model id -> {"approval": who decided and where it is written, "notAfter": ISO moment with offset}.
# Reviewed source, not configuration. Both fields are needed: no permission is without an end.
DECISION = {"approval": f"{RULE['by']} {RULE['decided']}: {RULE['file']}",
            "notAfter": "2027-01-07T23:59:59+03:00"}  # fmt: skip
PERMITTED = {n: dict(DECISION) for n in ("isolation-forest", "lightgbm", "autoencoder")}
# The eight rules that raise alerts, in the order of ``live_ids.DETECTORS``; a test compares them.
RULES = (
    "portscan_behavior", "auth_abuse_rate", "beacon_periodicity", "dns_anomaly",
    "outbound_volume", "single_source_flood", "udp_icmp_flood", "distributed_flood",
)  # fmt: skip

# What a person has to know to read a score. ``home``: whose ordinary behaviour is the reference.
FACTS = {
    "isolation-forest": {"home": "one_office_computer", "asks": "distance",
                         "threshold": "training_day_top_1_percent"},
    "lightgbm": {"home": "five_office_computers", "asks": "likeness",
                 "threshold": "training_day_top_1_percent"},
    "autoencoder": {"home": "one_office_computer", "asks": "distance",
                    "threshold": "training_day_top_1_percent"},
}  # fmt: skip
WINDOW, MINUTE, LEAST = 10, trials.KEEP_SECONDS, trials.KEEP_LEAST


def permission(name, permitted=None):
    """The reviewed line of one model, or the code of what is missing."""
    line = (PERMITTED if permitted is None else permitted).get(name)
    if name not in FACTS or not isinstance(line, dict) or not line.get("approval"):
        return None, "not_permitted"
    try:
        last = datetime.fromisoformat(line["notAfter"])
    except (KeyError, TypeError, ValueError):
        return None, "not_permitted"
    if last.tzinfo is None:
        return None, "not_permitted"
    return line, "model_expired" if shadow.expired(line) else None


def last_moment(names, permitted=None):
    """The earliest end among the permissions that are used."""
    ends = [datetime.fromisoformat(permission(n, permitted)[0]["notAfter"]) for n in names]
    return min(ends, default=None)


def standing(permitted=None):
    """One row for each model, before anything runs. Quick: the digest is checked when it opens."""
    rows = []
    for name, facts in FACTS.items():
        item = catalog.MODELS[name]
        line, reason = permission(name, permitted)
        there = catalog.present("models", item)
        if reason is None and not there:
            reason = "not_prepared"
        rows.append({"id": name, "family": item["family"], "installed": there, "reason": reason,
                     "learned": item["learned"], **facts,
                     "notAfter": None if line is None else line["notAfter"]})  # fmt: skip
    return rows


def opened(name, *, schema_sha256, permitted=None):
    """The model behind every check of the shadow path, or an error with one code. The file comes
    from the trusted local folder of ``ai_trial_catalog``; its digest is in reviewed source."""
    line, reason = permission(name, permitted)
    if reason is not None:
        raise shadow.ShadowModelError(reason)
    item = catalog.MODELS[name]
    try:
        raw = catalog.opened("models", item)
    except catalog.Unavailable as exc:
        raise shadow.ShadowModelError(str(exc)) from exc
    told = json.loads(raw)  # its digest is the reviewed one
    pin = {k: told[k] for k in ("id", "version", "task")} | line
    pin |= {"sha256": item["sha256"], "role": "shadow"}
    model = shadow.admit(raw, pin, schema_sha256=schema_sha256, features=())
    if not isinstance(model, shadow.MinuteModel) or model.table.family != item["family"]:
        raise shadow.ShadowModelError("model_task_mismatch")
    if model.table.task not in (deviation.TASK, trials.SUSPICION):
        raise shadow.ShadowModelError("model_task_mismatch")
    return model
