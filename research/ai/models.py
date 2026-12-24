"""AI-01. One interface to compare model families on the same vectors.

``fit`` refuses without an explicit approval record: training is a separate user decision. No
artefact is written, nothing is registered with the product and no score becomes an alarm.
"""

import math
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Protocol

from research.ai.features import FEATURES, SCHEMA_SHA256
from research.ai.leakage import Sample, schema_problems, split_problems, vector_problems

SEED = 20261222
# Starting points fixed before the first fit, not tuned values.
SETTINGS: dict[str, dict[str, Any]] = {
    "robust_behaviour": {"min_present": 10, "top": 3},
    "isolation_forest": {"n_estimators": 200, "random_state": SEED, "n_jobs": 4},
    "random_forest": {
        "n_estimators": 200, "min_samples_leaf": 5, "class_weight": "balanced",
        "random_state": SEED, "n_jobs": 4,
    },
    "lightgbm": {
        "n_estimators": 200, "num_leaves": 15, "min_child_samples": 30, "learning_rate": 0.05,
        "class_weight": "balanced", "random_state": SEED, "n_jobs": 4, "deterministic": True,
        "force_col_wise": True, "verbosity": -1,
    },
}  # fmt: skip
MIN_UNITS, MIN_GROUPS = 30, 2  # per class; the rule side's metric gate uses the same counts
type Rows = list[list[float]]


class TrainingNotApproved(PermissionError):
    pass


@dataclass(frozen=True)
class TrainingApproval:
    """Filled in only after the user approves one training run."""

    approved_by_user: bool
    reference: str  # where the approval is recorded
    schema_sha256: str = SCHEMA_SHA256


class Model(Protocol):
    name: str
    supervised: bool

    def fit(self, rows: Rows, labels: list[int] | None) -> None: ...
    def score(self, rows: Rows) -> list[float | None]:
        """Higher is more suspicious. None: the model abstains on this row."""
        ...

    def explain(self, row: list[float]) -> list[tuple[str, float]]: ...


@dataclass
class Estimator:
    """LightGBM and scikit-learn families. All three accept NaN; no value is filled in."""

    name: str
    supervised: bool
    build: Callable[[], Any]
    model: Any = None
    reference: list[float] = field(default_factory=list)  # training medians, for explanations

    def fit(self, rows: Rows, labels: list[int] | None) -> None:
        from statistics import median

        model = self.build()
        model.fit(rows, labels) if self.supervised else model.fit(rows)
        # Threads add tree votes in changing order, which moves the last digit of a score.
        model.n_jobs = 1
        self.model = model
        columns = ([v for v in c if not math.isnan(v)] for c in zip(*rows, strict=True))
        self.reference = [median(c) if c else math.nan for c in columns]

    def score(self, rows: Rows) -> list[float | None]:
        if self.model is None:
            raise RuntimeError("model_not_fitted")
        if self.supervised:
            return [float(p[1]) for p in self.model.predict_proba(rows)]
        return [-float(v) for v in self.model.score_samples(rows)]

    def importance(self) -> list[tuple[str, float]]:
        """Global training importance as a share; not a statement about one window."""
        if self.model is None:
            raise RuntimeError("model_not_fitted")
        booster = getattr(self.model, "booster_", None)
        weights = (
            booster.feature_importance("gain")
            if booster is not None
            else getattr(self.model, "feature_importances_", None)
        )
        if weights is None:
            return []  # Isolation Forest has no such weight; none is invented
        total = float(sum(weights)) or 1.0
        ranked = zip(FEATURES, (float(w) / total for w in weights), strict=True)
        return sorted(ranked, key=lambda p: -p[1])

    def explain(self, row: list[float]) -> list[tuple[str, float]]:
        """Contribution of each feature to this window's score.

        LightGBM: its own additive contributions (log-odds). Others: how much the score drops when
        the feature alone is set to its training median. Correlated features share their effect.
        """
        if self.model is None:
            raise RuntimeError("model_not_fitted")
        booster = getattr(self.model, "booster_", None)
        if booster is not None:
            parts = [float(v) for v in booster.predict([row], pred_contrib=True)[0][:-1]]
        else:
            swapped = [[*row[:i], ref, *row[i + 1 :]] for i, ref in enumerate(self.reference)]
            now, *others = (v or 0.0 for v in self.score([row, *swapped]))
            parts = [now - other for other in others]
        return sorted(zip(FEATURES, parts, strict=True), key=lambda p: -p[1])


@dataclass
class RobustBehaviour:
    """Explainable statistical model: distance of each feature from its benign median.

    The score is the mean of the ``top`` largest robust z values, so the features named by
    ``explain`` are the score. A row with fewer than ``min_present`` usable features abstains.
    """

    name: str = "robust_behaviour"
    supervised: bool = False
    min_present: int = 10
    top: int = 3
    centre: dict[str, tuple[float, float]] = field(default_factory=dict)

    def fit(self, rows: Rows, labels: list[int] | None) -> None:
        from statistics import median

        self.centre = {}
        for i, name in enumerate(FEATURES):
            seen = [r[i] for r in rows if not math.isnan(r[i])]
            if len(seen) >= MIN_UNITS:
                mid = median(seen)
                spread = 1.4826 * median(abs(v - mid) for v in seen)
                if spread > 0:  # a constant feature gives no scale; it is left out, not guessed
                    self.centre[name] = mid, spread

    def explain(self, row: list[float]) -> list[tuple[str, float]]:
        out = []
        for name, value in zip(FEATURES, row, strict=True):
            if name in self.centre and not math.isnan(value):
                mid, spread = self.centre[name]
                out.append((name, abs(value - mid) / spread))
        return sorted(out, key=lambda p: -p[1])

    def score(self, rows: Rows) -> list[float | None]:
        if not self.centre:
            raise RuntimeError("model_not_fitted")
        out: list[float | None] = []
        for row in rows:
            parts = self.explain(row)
            enough = len(parts) >= self.min_present
            out.append(sum(v for _, v in parts[: self.top]) / self.top if enough else None)
        return out


def _lightgbm(**changes: Any) -> Any:
    from lightgbm import LGBMClassifier

    return LGBMClassifier(**SETTINGS["lightgbm"] | changes)


def _random_forest(**changes: Any) -> Any:
    from sklearn.ensemble import RandomForestClassifier

    return RandomForestClassifier(**SETTINGS["random_forest"] | changes)


def _isolation_forest(**changes: Any) -> Any:
    from sklearn.ensemble import IsolationForest

    return IsolationForest(**SETTINGS["isolation_forest"] | changes)


def build(name: str, **changes: Any) -> Model:
    """A fresh, unfitted model; ``changes`` override the fixed starting settings."""
    if name == "robust_behaviour":
        return RobustBehaviour(**SETTINGS[name] | changes)
    make = {
        "isolation_forest": _isolation_forest,
        "random_forest": _random_forest,
        "lightgbm": _lightgbm,
    }[name]
    return Estimator(name, name != "isolation_forest", partial(make, **changes))


def candidates() -> list[Model]:
    return [build(name) for name in SETTINGS]


def readiness_problems(parts: dict[str, Sequence[Sample]]) -> list[str]:
    """Everything that blocks a fit or makes a comparison meaningless."""
    out = schema_problems()
    if set(parts) != {"train", "validation", "test"}:
        return [*out, "parts_must_be_train_validation_test"]
    for part, samples in parts.items():
        if any(vector_problems(s.vector) for s in samples):
            out.append(f"invalid_vector:{part}")
        if any(s.positive is None for s in samples):
            out.append(f"unlabelled_sample:{part}")
        if any("partial_window" in s.vector.quality["flags"] for s in samples):
            out.append(f"partial_window:{part}")
        for label in (True, False):
            if sum(s.positive is label for s in samples) < MIN_UNITS:
                out.append(f"too_few_units:{part}:{'positive' if label else 'negative'}")
    if len({s.group for s in parts["test"]}) < MIN_GROUPS:
        out.append("too_few_independent_test_groups")
    return out + split_problems(parts)


def fit(model: Model, train: Sequence[Sample], approval: TrainingApproval | None) -> None:
    """The only way to train. Unsupervised models see benign windows only."""
    if (
        approval is None
        or approval.approved_by_user is not True
        or not approval.reference
        or approval.schema_sha256 != SCHEMA_SHA256
    ):
        raise TrainingNotApproved("training needs the user's separate approval")
    used = [s for s in train if model.supervised or s.positive is False]
    labels = [int(bool(s.positive)) for s in used] if model.supervised else None
    model.fit([s.vector.row() for s in used], labels)


def operating_point(model: Model, benign: Rows, share: float) -> float | None:
    """Score that at most ``share`` of the benign calibration windows exceed; None if too few."""
    if not 0 <= share < 1:
        raise ValueError("invalid false alarm share")
    usable = sorted((v for v in model.score(benign) if v is not None), reverse=True)
    return usable[int(share * len(usable))] if len(usable) >= MIN_UNITS else None


def outcome(positive: bool, score: float | None, threshold: float) -> str:
    if score is None:
        return "abstainedPositive" if positive else "abstainedNegative"
    if score > threshold:
        return "tp" if positive else "fp"
    return "fn" if positive else "tn"


def compare(
    models: Sequence[Model],
    parts: dict[str, Sequence[Sample]],
    *,
    max_false_alarm_share: float,
) -> dict[str, Any]:
    """Score fitted models on the same test windows. Refuses instead of printing weak numbers.

    The operating point comes from benign validation windows only; the test part is read once.
    """
    problems = readiness_problems(parts)
    if not 0 <= max_false_alarm_share < 1:
        raise ValueError("invalid false alarm share")
    if problems:
        return {"status": "NOT_COMPARABLE", "problems": problems, "models": None}
    out: dict[str, Any] = {}
    for model in models:
        benign = [s.vector.row() for s in parts["validation"] if not s.positive]
        threshold = operating_point(model, benign, max_false_alarm_share)
        if threshold is None:
            out[model.name] = {"status": "too_few_scored_validation_windows"}
            continue
        scores = model.score([s.vector.row() for s in parts["test"]])
        found = Counter(
            outcome(bool(s.positive), v, threshold)
            for s, v in zip(parts["test"], scores, strict=True)
        )
        tally = {k: found[k] for k in ("tp", "fp", "fn", "tn")}
        abstained = {
            "positive": found["abstainedPositive"], "negative": found["abstainedNegative"],
        }  # fmt: skip
        positives = tally["tp"] + tally["fn"] + abstained["positive"]
        negatives = tally["fp"] + tally["tn"] + abstained["negative"]
        alarms = tally["tp"] + tally["fp"]
        out[model.name] = {
            "status": "scored",
            "threshold": threshold,
            "counts": tally,
            "abstained": abstained,
            # An abstention on an attack window is a miss, not a removed row.
            "recall": tally["tp"] / positives,
            "precision": tally["tp"] / alarms if alarms else None,
            "falseAlarmShare": tally["fp"] / negatives,
        }
    return {"status": "COMPARED", "problems": [], "models": out}
