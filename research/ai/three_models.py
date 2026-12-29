"""MASTER-13. How the three candidates and their plain references are fitted, and their tables.

Every maker takes the training rows of the shared contract (``ai_trial_models.INPUTS``, in time
order) and gives back a fitted model with ``score(rows)``. Scaling, the value put in the place of a
silent input, early stopping and class weights are learned from those rows alone. One fixed setting
each, written before any result; nothing is searched.
"""

import hashlib
import json
import math
from collections.abc import Sequence
from importlib import import_module
from statistics import median
from typing import Any

import numpy as np

from research.ai import deviation as first
from research.ai import deviation2 as second
from research.ai import treetable
from research.ai.features2 import SCHEMA, SCHEMA_SHA256

product: Any = import_module("ai_trial_models")  # importable since ``deviation`` was imported
NAMES: tuple[str, ...] = product.NAMES
WIDTH = len(NAMES)
SEEDS = second.SEEDS
HIDDEN = (12, 4, 12)
AUTOENCODER = {
    "hidden": HIDDEN, "activation": "tanh", "solver": "adam", "learningRate": 1e-3, "batch": 64,
    "l2": 1e-4, "maxEpochs": 400, "patience": 15, "validationShare": 0.15, "purgeWindows": 61,
}  # fmt: skip
COMPONENTS = HIDDEN[1]  # the linear reference has the same narrow middle
LIGHTGBM = {
    "n_estimators": 400, "learning_rate": 0.05, "num_leaves": 15, "min_child_samples": 40,
    "reg_lambda": 1.0, "colsample_bytree": 0.8, "deterministic": True, "force_col_wise": True,
}  # fmt: skip
EARLY_STOP = 30
LOGISTIC = {"C": 1.0, "max_iter": 2000}
TARGETS = NAMES.index("attempt_targets_1m")
type Rows = Sequence[list[float]]


class Forest:
    family = "isolation_forest"

    def __init__(self, rows: Rows, seed: int = SEEDS[0]) -> None:
        from sklearn.ensemble import IsolationForest

        self.model = IsolationForest(**second.FOREST, random_state=seed, n_jobs=1).fit(rows)

    def score(self, rows: Rows) -> list[float]:
        return [float(-v) for v in self.model.score_samples(rows)]

    def table(self) -> dict[str, Any]:
        whole = first.export_forest(self.model, "")
        return {k: whole[k] for k in ("subsample", "trees")}


class Robust:
    family = "robust"

    def __init__(self, rows: Rows, seed: int = 0) -> None:
        self.centre = usual(rows)
        self.inner = second.robust(rows)

    def score(self, rows: Rows) -> list[float]:
        return self.inner(rows)

    def table(self) -> dict[str, Any]:
        centre = {n: p for n, p in self.centre.items() if p[1] > 0}
        return {"centre": centre, "top": first.TOP, "minPresent": first.MIN_PRESENT}


class Reconstruction:
    """Standardised rows through a narrow middle and back; the score is the mean squared miss."""

    def __init__(self, rows: Rows, seed: int = SEEDS[0]) -> None:
        x = np.array(rows, dtype=float)
        self.epochs = 0
        fitted, held = self.parts(x)
        self.middle = np.nan_to_num(np.nanmean(fitted, axis=0))
        spread = np.nanstd(fitted, axis=0)
        self.spread = np.where(np.nan_to_num(spread) > 1e-9, spread, 1.0)
        self.layers = self.fit(self.scaled(fitted), self.scaled(held), seed)

    def parts(self, x: Any) -> tuple[Any, Any]:
        return x, x

    def fit(self, x: Any, held: Any, seed: int) -> list[tuple[Any, Any]]:
        raise NotImplementedError

    def scaled(self, x: Any) -> Any:
        return np.nan_to_num((x - self.middle) / self.spread)  # a silent input enters as the mean

    def forward(self, z: Any) -> Any:
        for i, (w, b) in enumerate(self.layers):
            z = z @ w + b
            if i < len(self.layers) - 1:
                z = self.bend(z)
        return z

    @staticmethod
    def bend(z: Any) -> Any:
        return z

    def score(self, rows: Rows) -> list[float]:
        x = np.array(rows, dtype=float)
        z, there = self.scaled(x), ~np.isnan(x)
        miss = np.where(there, (z - self.forward(z)) ** 2, 0.0)
        return [float(v) for v in miss.sum(axis=1) / there.sum(axis=1)]

    def table(self) -> dict[str, Any]:
        return {
            "family": self.family, "activation": self.activation,
            "mean": self.middle.tolist(), "scale": self.spread.tolist(),
            "layers": [{"w": w.T.tolist(), "b": b.tolist()} for w, b in self.layers],
        }  # fmt: skip

    family = activation = ""


class Linear(Reconstruction):
    """Principal components: the same narrow middle without any bend."""

    family, activation = "linear_reconstruction", "identity"

    def fit(self, x: Any, held: Any, seed: int) -> list[tuple[Any, Any]]:
        centre = x.mean(axis=0)
        _, _, axes = np.linalg.svd(x - centre, full_matrices=False)
        axes = axes[:COMPONENTS]
        return [(axes.T, -centre @ axes.T), (axes, centre)]


class Autoencoder(Reconstruction):
    """scikit-learn's own small network, one epoch at a time; the last part of the training rows,
    ten minutes apart from the rest, says when to stop."""

    family, activation = "autoencoder", "tanh"
    bend = staticmethod(np.tanh)

    def parts(self, x: Any) -> tuple[Any, Any]:
        count = max(1, int(len(x) * float(str(AUTOENCODER["validationShare"]))))
        return x[: len(x) - count - int(str(AUTOENCODER["purgeWindows"]))], x[len(x) - count :]

    def fit(self, x: Any, held: Any, seed: int) -> list[tuple[Any, Any]]:
        from sklearn.neural_network import MLPRegressor

        net = MLPRegressor(
            hidden_layer_sizes=HIDDEN, activation="tanh", solver="adam", alpha=1e-4,
            batch_size=min(64, len(x)), learning_rate_init=1e-3, random_state=seed,
        )  # fmt: skip
        best, waited, kept = math.inf, 0, []
        for epoch in range(int(str(AUTOENCODER["maxEpochs"]))):
            net.partial_fit(x, x)
            layers = list(zip(net.coefs_, net.intercepts_, strict=True))
            self.layers = layers
            loss = float(((held - self.forward(held)) ** 2).mean())
            if loss < best - 1e-5:
                best, waited, self.epochs = loss, 0, epoch + 1
                kept = [(w.copy(), b.copy()) for w, b in layers]
            else:
                waited += 1
                if waited >= int(str(AUTOENCODER["patience"])):
                    break
        return kept


OWN: dict[str, Any] = {m.family: m for m in (Robust, Linear, Forest, Autoencoder)}


class Boosted:
    """LightGBM on labelled windows. ``stop`` (rows, labels) comes from a computer the trees do not
    train on; without it ``rounds`` is given."""

    family = "lightgbm"

    def __init__(
        self,
        x: Rows,
        y: Sequence[int],
        weights: Sequence[float],
        seed: int,
        stop: tuple[Rows, Sequence[int], Sequence[float]] | None = None,
        rounds: int | None = None,
    ) -> None:
        import lightgbm

        settings = LIGHTGBM | ({"n_estimators": rounds} if rounds else {})
        self.model = lightgbm.LGBMClassifier(**settings, random_state=seed, n_jobs=1, verbose=-1)
        more: dict[str, Any] = {}
        if stop is not None:
            more = {"eval_set": [(np.array(stop[0]), np.array(stop[1]))],
                    "eval_sample_weight": [np.array(stop[2])], "eval_metric": "binary_logloss",
                    "callbacks": [lightgbm.early_stopping(EARLY_STOP, verbose=False)]}  # fmt: skip
        self.model.fit(np.array(x), np.array(y), sample_weight=np.array(weights), **more)
        self.rounds = int(self.model.best_iteration_ or settings["n_estimators"])

    def score(self, rows: Rows) -> list[float]:
        return [float(v) for v in self.model.predict_proba(np.array(rows))[:, 1]]

    def table(self) -> dict[str, Any]:
        about = {"features": NAMES, "schema_sha256": SCHEMA_SHA256}
        whole = treetable.export("lightgbm", self.model, threshold=1.0, version="", **about)
        return {k: whole[k] for k in ("link", "scoreType", "float32", "base", "trees")}


class Logistic:
    """The small linear reference: scaled values, and which of them were silent."""

    family = "logistic"

    def __init__(
        self,
        x: Rows,
        y: Sequence[int],
        weights: Sequence[float],
        seed: int = 0,
        stop: Any = None,
        rounds: int | None = None,
    ) -> None:
        from sklearn.linear_model import LogisticRegression

        table = np.array(x, dtype=float)
        self.middle = np.nan_to_num(np.nanmean(table, axis=0))
        spread = np.nanstd(table, axis=0)
        self.spread = np.where(np.nan_to_num(spread) > 1e-9, spread, 1.0)
        self.model = LogisticRegression(**LOGISTIC)
        self.model.fit(self.wide(table), np.array(y), sample_weight=np.array(weights))
        self.rounds = 0

    def wide(self, x: Any) -> Any:
        return np.hstack([np.nan_to_num((x - self.middle) / self.spread), np.isnan(x)])

    def score(self, rows: Rows) -> list[float]:
        x = self.wide(np.array(rows, dtype=float))
        return [float(v) for v in self.model.predict_proba(x)[:, 1]]


class TargetCount:
    """No training at all: how many addresses were tried in the last minute."""

    family = "target_count"

    def __init__(self, *_: Any, **__: Any) -> None:
        self.rounds = 0

    def score(self, rows: Rows) -> list[float]:
        return [r[TARGETS] for r in rows]


GENERAL: dict[str, Any] = {m.family: m for m in (TargetCount, Logistic, Boosted)}


# ------------------------------------------------------------------------------------------ files
def usual(rows: Rows) -> dict[str, list[float]]:
    """Median and robust spread of each input in the training traffic; for explanations only."""
    out = {}
    for name, column in zip(NAMES, zip(*rows, strict=True), strict=True):
        seen = [v for v in column if v == v]
        if seen:
            middle = median(seen)
            out[name] = [middle, 1.4826 * median(abs(v - middle) for v in seen)]
    return out


def export(model: Any, normal: Rows, *, name: str, version: str, threshold: float) -> bytes:
    """One fitted model as the bytes the product's strict reader takes."""
    supervised = model.family == "lightgbm"
    head = {
        "schema": product.SCHEMAS[model.family], "id": name, "version": version,
        "task": product.SUSPICION if supervised else product.base.TASK,
        "scoreType": product.base.SCORE_TYPE, "featureSchema": SCHEMA,
        "featureSchemaSha256": SCHEMA_SHA256, "contract": product.CONTRACT,
        "contractSha256": product.CONTRACT_SHA256, "features": list(NAMES),
        "usual": usual(normal),
    }  # fmt: skip
    whole = head | model.table() | {"threshold": threshold}
    return json.dumps(whole, separators=(",", ":"), allow_nan=False).encode()


def read(raw: bytes) -> Any:
    return product.read(raw, schema_sha256=SCHEMA_SHA256)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()
