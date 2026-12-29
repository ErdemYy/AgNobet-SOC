"""AI-03. What the shadow path may ask for an opinion: one frozen research rule and digest-pinned
models: trees that vote on a class, or (MASTER-07, MASTER-13) a measure of deviation from the
usual level.

An evaluator reads one v2 feature window and returns an opinion or a reasoned abstention. It has no
access to packets, addresses, alerts or the network. A tree model is a table of numbers in JSON, so
reading one can never run code; it is accepted only when its SHA-256, feature schema, role and
activation entry match a pin in this file. Nothing is pinned today: no trained candidate has passed
the research gates."""

import hashlib
import json
import math
import struct
from datetime import UTC, datetime
from pathlib import Path

import ai_deviation as deviation

# File name -> {"sha256", "id", "version", "task", "role": "shadow", "approval"} and, where the
# approval ends by itself, "notAfter". Reviewed source, not configuration.
PINNED_MODELS = {}
MODEL_SCHEMA = "agnobet-tree-table-v1"
MAX_MODEL_BYTES, MAX_TREES, MAX_NODES = 32 * 1024 * 1024, 2_000, 400_000
# Windows with these marks are not judged: what is missing could be exactly what decides.
INVALID = ("sensor_loss", "timestamp_regression", "state_capacity", "partial_window")


class ShadowModelError(ValueError):
    pass


def quality_problem(vector):
    flags = vector.quality["flags"]
    return next((f for f in INVALID if f in flags), None)


def opinion(state, *, reason=None, score=None, threshold=None, values=None, contributions=None):
    out = {
        "state": state,
        "reason": reason,
        "score": score,
        "threshold": threshold,
        "values": values,
    }
    return out if contributions is None else out | {"contributions": contributions}


class SpreadRule:
    """AI-02A's frozen rule for slow horizontal scans. A rule, not a model: it has no score to
    show."""

    id, version, kind, task = "spread-rule", "ai-02a", "rule", "horizontal_scan"
    score_type = "none"
    # docs/evidence/ai-02a/comparison.json: spreadRuleLimit and protocol.spreadRule.answeredShare.
    TARGETS, ANSWERED = 86.0, 0.2

    def evaluate(self, vector):
        named = vector.named()
        targets, share = named["attempt_targets_10m"], named["attempts_answered_share_1m"]
        values = {"attempt_targets_10m": targets, "attempts_answered_share_1m": share}
        limits = {"attempt_targets_10m": self.TARGETS, "attempts_answered_share_1m": self.ANSWERED}
        gap = quality_problem(vector)
        if gap:
            return opinion("abstained", reason=gap, values=values, threshold=limits)
        if vector.missing.get("attempts_answered_share_1m") == "no_connection_attempt":
            return opinion("clear", reason="no_connection_attempt", values=values, threshold=limits)
        if targets is None:
            return opinion(
                "abstained",
                reason=vector.missing["attempt_targets_10m"],
                values=values,
                threshold=limits,
            )
        if targets <= self.TARGETS:
            return opinion("clear", reason="few_targets", values=values, threshold=limits)
        if share is None:
            return opinion(
                "abstained",
                reason=vector.missing["attempts_answered_share_1m"],
                values=values,
                threshold=limits,
            )
        hit = share <= self.ANSWERED
        return opinion(
            "candidate" if hit else "clear",
            reason="many_unanswered_targets" if hit else "mostly_answered",
            values=values,
            threshold=limits,
        )


class TreeTable:
    """Random forest or boosted trees as plain numbers. Every child index points forward, so a walk
    always ends."""

    kind = "model"

    def __init__(self, data, *, schema_sha256, features):
        def need(ok, code="model_format_invalid"):
            if not ok:
                raise ShadowModelError(code)

        try:
            need(data["schema"] == MODEL_SCHEMA)
            need(data["featureSchemaSha256"] == schema_sha256, "feature_schema_mismatch")
            names = data["features"]
            need(isinstance(names, list) and names and len(set(names)) == len(names))
            need(all(n in features for n in names), "feature_schema_mismatch")
            need(
                data["link"] in ("mean", "sigmoid")
                and data["scoreType"] in ("uncalibrated_probability", "raw")
            )
            need(isinstance(data["float32"], bool))
            self.threshold, self.base = float(data["threshold"]), float(data["base"])
            need(math.isfinite(self.threshold) and math.isfinite(self.base))
            need(isinstance(data["trees"], list) and 0 < len(data["trees"]) <= MAX_TREES)
            self.trees, nodes = [], 0
            for tree in data["trees"]:
                columns = [tree[k] for k in ("f", "t", "l", "r", "m", "v")]
                n = len(columns[0])
                nodes += n
                need(n > 0 and nodes <= MAX_NODES and all(len(c) == n for c in columns))
                for i, (f, t, left, right, missing, value) in enumerate(zip(*columns, strict=True)):
                    need(type(f) is int and type(missing) is int and missing in (0, 1))
                    need(math.isfinite(float(t)) and math.isfinite(float(value)))
                    if f >= 0:
                        need(f < len(names) and type(left) is int and type(right) is int)
                        need(i < left < n and i < right < n)
                self.trees.append(tuple(map(tuple, columns)))
            self.id, self.version, self.task = (
                str(data["id"]),
                str(data["version"]),
                str(data["task"]),
            )
        except (KeyError, TypeError, OverflowError) as exc:
            raise ShadowModelError("model_format_invalid") from exc
        self.names, self.link, self.float32 = names, data["link"], data["float32"]
        self.score_type = data["scoreType"]

    def score(self, row):
        """``row`` in the order of ``names``; NaN is a missing value and follows the learned
        side."""
        if self.float32:  # the forest was grown on 32-bit inputs and compares them so
            row = struct.unpack(f"{len(row)}f", struct.pack(f"{len(row)}f", *row))
        total = self.base
        for f, t, left, right, missing, value in self.trees:
            i = 0
            while (k := f[i]) >= 0:
                x = row[k]
                i = left[i] if (missing[i] if x != x else x <= t[i]) else right[i]
            total += value[i]
        if self.link == "mean":
            return total / len(self.trees)
        return 1 / (1 + math.exp(-total)) if total >= 0 else math.exp(total) / (1 + math.exp(total))

    def evaluate(self, vector):
        gap = quality_problem(vector)
        if gap:
            return opinion("abstained", reason=gap, threshold=self.threshold)
        named = vector.named()
        row = [math.nan if named[n] is None else named[n] for n in self.names]
        if all(x != x for x in row):
            return opinion("abstained", reason="no_usable_feature", threshold=self.threshold)
        score = self.score(row)
        if not math.isfinite(score):
            raise ShadowModelError("score_not_finite")
        return opinion(
            "candidate" if score > self.threshold else "clear",
            score=score,
            threshold=self.threshold,
            reason="score_over_threshold" if score > self.threshold else "score_under_threshold",
        )


class DeviationModel:
    """An ``ai_deviation`` table in the place of an evaluator. Its candidate means "unusual for this
    computer", never "attack"; ``task`` keeps it apart from the scan rule."""

    kind = "model"

    def __init__(self, table):
        self.table = table
        self.id, self.version, self.task = table.id, table.version, table.task
        self.score_type = table.score_type

    def evaluate(self, vector):
        gap = quality_problem(vector)
        if gap:
            return opinion("abstained", reason=gap, threshold=self.table.threshold)
        try:
            state, reason, score = self.table.judge(
                vector.named(), vector.missing, vector.quality["flags"]
            )
        except deviation.DeviationError as exc:
            raise ShadowModelError(str(exc)) from exc
        return opinion(state, reason=reason, score=score, threshold=self.table.threshold)


class MinuteModel(DeviationModel):
    """A MASTER-13 table (``ai_trial_models``): its threshold was set for the mean score of the last
    minute, so one window alone is never compared with it. Each device has a minute of its own, and
    it starts again where something was not seen."""

    MINUTE = 60

    def __init__(self, table, minute, explain=None):
        super().__init__(table)
        self.minute, self.minutes = minute, {}
        self.explain, self.seen = explain, {}  # what the scores of each device's minute rest on

    def restart(self):
        self.minutes.clear()
        self.seen.clear()

    def told(self, vector, values):
        """What raised the minute's score. An explanation that cannot be made is left out; it
        never costs the score."""
        if self.explain is None:
            return None
        seen = self.seen.setdefault(vector.host, [])
        try:
            seen.append((vector.start, values, self.explain.parts(self.table, values)))
            while seen[0][0] <= vector.start - self.MINUTE:
                seen.pop(0)
            return self.explain.tell(self.table, [(v, p) for _, v, p in seen])
        except (ArithmeticError, LookupError, ValueError):
            seen.clear()
            return None

    def evaluate(self, vector):
        limit = self.table.threshold
        try:
            values, reason = self.table.row(vector.named(), vector.missing, vector.quality["flags"])
            if values is None:
                return opinion("abstained", reason=reason, threshold=limit)
            score = self.table.score(values)
        except (deviation.DeviationError, ArithmeticError) as exc:
            raise ShadowModelError("score_not_finite") from exc
        if score is None:
            return opinion("abstained", reason="too_few_usable_inputs", threshold=limit)
        if not math.isfinite(score):
            raise ShadowModelError("score_not_finite")
        mean = self.minutes.setdefault(vector.host, self.minute()).add(vector.start, score)
        told = self.told(vector, values)
        if mean is None:
            return opinion("abstained", reason="too_few_in_last_minute", threshold=limit)
        over = mean > limit
        return opinion(
            "candidate" if over else "clear",
            reason="deviation_over_threshold" if over else "deviation_under_threshold",
            score=mean,
            threshold=limit,
            contributions=told,
        )


def expired(pin, now=None):
    """A pin may carry ``notAfter``, the last moment of its approval or of the right to keep the
    data behind it. A date that cannot be read counts as passed."""
    if "notAfter" not in pin:
        return False
    try:
        last = datetime.fromisoformat(pin["notAfter"])
        return last.tzinfo is None or (now or datetime.now(UTC)) > last
    except (TypeError, ValueError):
        return True


def sane(table):
    """The model's first question is one with a known answer: its own usual level is not unusual."""
    if set(table.usual) != set(table.names):
        return
    score = table.score([table.usual[name][0] for name in table.names])
    if score is None or not math.isfinite(score):
        raise deviation.DeviationError("score_not_finite")
    if score > table.threshold:
        raise deviation.DeviationError("model_selfcheck_failed")


def load_model(folder, name, pin, *, schema_sha256, features):
    """One pinned file. Every check fails closed with a code; the file name, not a path, comes from
    the pin."""
    if Path(name).name != name or not name.endswith(".json"):
        raise ShadowModelError("model_name_invalid")
    allowed(pin)
    try:
        with (Path(folder) / name).open("rb") as stream:
            raw = stream.read(MAX_MODEL_BYTES + 1)
    except OSError as exc:
        raise ShadowModelError("model_file_missing") from exc
    return admit(raw, pin, schema_sha256=schema_sha256, features=features)


def allowed(pin):
    if pin.get("role") != "shadow" or not pin.get("approval"):
        raise ShadowModelError("model_not_approved_for_shadow")
    if expired(pin):
        raise ShadowModelError("model_expired")


def admit(raw, pin, *, schema_sha256, features):
    """The bytes of a model against its pin."""
    allowed(pin)
    if len(raw) > MAX_MODEL_BYTES:
        raise ShadowModelError("model_too_large")
    if hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise ShadowModelError("model_digest_mismatch")
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise ShadowModelError("model_format_invalid") from exc
    if not isinstance(data, dict) or (data.get("id"), data.get("version")) != (
        pin["id"],
        pin["version"],
    ):
        raise ShadowModelError("model_identity_mismatch")
    if data.get("task") != pin.get("task"):
        raise ShadowModelError("model_task_mismatch")
    if "contractSha256" in data and data["contractSha256"] != deviation.CONTRACT_SHA256:
        import ai_explain  # both import this module; only a pinned model needs them
        import ai_trial_models as recent

        try:
            table = recent.read(raw, schema_sha256=schema_sha256)
            sane(table)
        except (deviation.DeviationError, ArithmeticError) as exc:
            code = str(exc) if isinstance(exc, deviation.DeviationError) else "score_not_finite"
            raise ShadowModelError(code) from exc
        return MinuteModel(table, recent.Minute, ai_explain)
    if data.get("schema") in deviation.TABLES:
        try:
            return DeviationModel(deviation.read_table(raw, schema_sha256=schema_sha256))
        except deviation.DeviationError as exc:
            raise ShadowModelError(str(exc)) from exc
    return TreeTable(data, schema_sha256=schema_sha256, features=features)


def describe(evaluator):
    return {
        "id": evaluator.id,
        "version": evaluator.version,
        "kind": evaluator.kind,
        "task": evaluator.task,
        "scoreType": evaluator.score_type,
        "family": getattr(getattr(evaluator, "table", None), "family", None),
        "state": "ready",
        "reason": None,
    }


def evaluators(folder, *, schema_sha256, features, pins=None, research=None):
    """(usable evaluators, one status row for each slot). A refused model is reported, never
    replaced. ``research``: (pin, bytes) of the one model of a permission with an end."""
    pins = PINNED_MODELS if pins is None else pins
    usable = [SpreadRule()]
    rows = [describe(usable[0])]
    known = {"schema_sha256": schema_sha256, "features": features}
    jobs = [(pin, lambda n=name, p=pin: load_model(folder, n, p, **known))
            for name, pin in pins.items()]  # fmt: skip
    if research is not None:
        jobs.append((research[0], lambda: admit(research[1], research[0], **known)))
    for pin, load in jobs:
        try:
            model = load()
        except ShadowModelError as exc:
            rows.append(
                {
                    "id": pin.get("id"),
                    "version": pin.get("version"),
                    "kind": "model",
                    "task": pin.get("task"),
                    "scoreType": None,
                    "state": "refused",
                    "reason": str(exc),
                }
            )
        else:
            usable.append(model)
            rows.append(describe(model))
    if not jobs:
        rows.append(
            {
                "id": None,
                "version": None,
                "kind": "model",
                "task": None,
                "scoreType": None,
                "state": "no_model",
                "reason": "no_approved_candidate",
            }
        )
    return usable, rows
