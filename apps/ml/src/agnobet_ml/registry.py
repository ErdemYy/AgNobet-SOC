"""Model registry, artifact integrity and safe loading (ADR-008 §6).

Trusted artifact boundary: models are produced only by ``agnobet-ml train``
into ``data/ml/models/<model_id>/`` on this host. There is no upload path.
Loading:

1. the directory must resolve *inside* ``MODELS_DIR`` (no path tricks);
2. every file's SHA-256 must equal the manifest **and** the checksums stored
   in PostgreSQL at registration; the combined artifact hash must match;
3. the model is parsed with LightGBM's **text** model loader
   (``Booster(model_str=…)``) — no pickle, no ``joblib``, no code execution;
   calibrators are plain JSON parameters;
4. the model's feature names must equal the feature contract in force.

Statuses: ``experimental`` (trained, registered) → ``validated`` (dataset
gates and parity passed) → ``active`` (explicit admin activation, which
additionally requires a *runtime* evaluation on in-domain labelled traffic)
→ ``retired``; ``failed`` for unusable artifacts. Training finishing never
activates anything.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import lightgbm as lgb
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from agnobet_api.ml_models import MLEvaluation, MLModel, MLModelEvent
from agnobet_ml import features
from agnobet_ml.datasets import sha256_file
from agnobet_ml.train import MODELS_DIR, Calibrator

ACTOR = "agnobet-ml"


class IntegrityError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class LoadedModel:
    model_id: str
    booster: lgb.Booster
    calibrator: Calibrator
    thresholds: dict[str, Any]
    reference: dict[str, Any]
    artifact_sha256: str
    feature_schema: str


def artifact_dir(model_id: str, root: Path = MODELS_DIR) -> Path:
    d = (root / model_id).resolve()
    if d.parent != root.resolve() or not d.is_dir():
        raise IntegrityError("artifact_outside_registry")
    return d


def verify(
    model_id: str, expected: dict[str, str] | None, root: Path = MODELS_DIR
) -> dict[str, str]:
    d = artifact_dir(model_id, root)
    manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("model_id") != model_id or manifest.get("schema") != features.SCHEMA:
        raise IntegrityError("manifest_mismatch")
    files: dict[str, str] = manifest["files"]
    for name, sha in files.items():
        if sha256_file(d / name) != sha:
            raise IntegrityError(f"checksum_mismatch:{name}")
        if expected is not None and expected.get(name) != sha:
            raise IntegrityError(f"registry_mismatch:{name}")
    return files


def artifact_hash(files: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def check_structure(text: str) -> None:
    """Refuse a model text whose trees point outside themselves.

    LightGBM up to 4.7.0 does not check this and can write outside its memory (CVE-2026-92786; no
    fixed release on 2026-12-23). Every node and leaf must be reached exactly once from its tree's
    root, and features and category sets must exist."""
    head, *trees = text.replace("\r\n", "\n").split("end of trees")[0].split("\nTree=")
    try:
        features_n = int(_fields(head)["max_feature_idx"]) + 1
        if not trees:
            raise ValueError
        for tree in trees:
            _check_tree(_fields(tree), features_n)
    except (KeyError, ValueError, IndexError) as exc:
        raise IntegrityError("model_structure_invalid") from exc


def _fields(block: str) -> dict[str, str]:
    return dict(line.split("=", 1) for line in block.splitlines() if "=" in line)


def _check_tree(tree: dict[str, str], features_n: int) -> None:
    def numbers(name: str) -> list[int]:
        return [int(v) for v in tree.get(name, "").split()]

    leaves, sets = int(tree["num_leaves"]), int(tree["num_cat"])
    if leaves < 1 or sets < 0:
        raise ValueError
    if leaves == 1:
        return
    children = numbers("left_child") + numbers("right_child")
    split, kinds = numbers("split_feature"), numbers("decision_type")
    if len(tree["leaf_value"].split()) != leaves or {len(split), len(kinds)} != {leaves - 1}:
        raise ValueError
    if sorted(children) != [*range(-leaves, 0), *range(1, leaves - 1)]:
        raise ValueError
    if not all(0 <= f < features_n for f in split):
        raise ValueError
    # One parent each is not enough: two nodes could still point at each other.
    half, reached, open_nodes = leaves - 1, 0, [0]
    if len(numbers("left_child")) != half:
        raise ValueError
    while open_nodes:
        node = open_nodes.pop()
        reached += 1
        open_nodes += [c for c in (children[node], children[node + half]) if c >= 0]
    if reached != half:
        raise ValueError
    if sets:
        bounds, words = numbers("cat_boundaries"), numbers("cat_threshold")
        chosen = [float(t) for t, k in zip(tree["threshold"].split(), kinds, strict=True) if k & 1]
        if (
            len(bounds) != sets + 1 or bounds[0] != 0 or bounds != sorted(bounds)
            or bounds[-1] != len(words) or not all(0 <= c < sets for c in chosen)
        ):  # fmt: skip
            raise ValueError
    elif any(k & 1 for k in kinds):
        raise ValueError


def load(
    model_id: str, expected_files: dict[str, str], expected_artifact: str, root: Path = MODELS_DIR
) -> LoadedModel:
    files = verify(model_id, expected_files, root)
    if artifact_hash(files) != expected_artifact:
        raise IntegrityError("artifact_hash_mismatch")
    d = artifact_dir(model_id, root)
    text = (d / "model.txt").read_text(encoding="utf-8")
    check_structure(text)
    booster = lgb.Booster(model_str=text)
    if list(booster.feature_name()) != list(features.FEATURES):
        raise IntegrityError("feature_contract_mismatch")
    cal = Calibrator.from_json(json.loads((d / "calibration.json").read_text(encoding="utf-8")))
    report = json.loads((d / "report.json").read_text(encoding="utf-8"))
    if report.get("schema") != features.SCHEMA:
        raise IntegrityError("feature_schema_mismatch")
    return LoadedModel(
        model_id,
        booster,
        cal,
        report["thresholds"],
        report["reference"],
        expected_artifact,
        report["schema"],
    )


# --------------------------------------------------------------------------- gates


def evaluate_gates(
    report: dict[str, Any], parity: dict[str, Any], gates: dict[str, Any]
) -> dict[str, Any]:
    test = report["test"]
    op = test["at"]["operating"]
    checks = {
        "test_pr_auc": {
            "value": test["pr_auc"],
            "min": gates["min_test_pr_auc"],
            "pass": (test["pr_auc"] or 0) >= gates["min_test_pr_auc"],
        },
        "test_recall_at_operating": {
            "value": op["per_class"]["attack"]["recall"],
            "min": gates["min_test_recall_at_operating"],
            "pass": op["per_class"]["attack"]["recall"] >= gates["min_test_recall_at_operating"],
        },
        "test_fpr_at_operating": {
            "value": op["fpr"],
            "max": gates["max_test_fpr_at_operating"],
            "pass": op["fpr"] <= gates["max_test_fpr_at_operating"],
        },
        "feature_parity": {
            "value": parity.get("status"),
            "pass": parity.get("status") in ("verified", "by_construction"),
        },
    }
    return {"checks": checks, "dataset_gates_passed": all(c["pass"] for c in checks.values())}


def summary(report: dict[str, Any]) -> dict[str, Any]:
    t = report["test"]
    op = t["at"]["operating"]
    return {
        "test_rows": t["rows"],
        "test_attack_share": t["attack_share"],
        "pr_auc": t["pr_auc"],
        "roc_auc": t["roc_auc"],
        "brier": t["brier"],
        "ece": t["ece"],
        "operating_threshold": op["threshold"],
        "precision": op["per_class"]["attack"]["precision"],
        "recall": op["per_class"]["attack"]["recall"],
        "f1": op["per_class"]["attack"]["f1"],
        "fpr": op["fpr"],
        "fnr": op["fnr"],
        "macro_f1": op["macro_f1"],
        "bootstrap_95": t["bootstrap_95"],
        "seed_pr_auc": report["seed_variation_test_pr_auc"],
        "latency": report["latency"],
        "train_seconds": report["training"]["train_seconds"],
        "best_iteration": report["training"]["best_iteration"],
    }


async def register(
    conn: AsyncConnection,
    model_id: str,
    *,
    name: str,
    parity: dict[str, Any],
    gates_cfg: dict[str, Any],
    root: Path = MODELS_DIR,
) -> dict[str, Any]:
    """Insert/refresh a model as ``experimental`` or ``validated`` (never active)."""
    files = verify(model_id, None, root)
    d = artifact_dir(model_id, root)
    report = json.loads((d / "report.json").read_text(encoding="utf-8"))
    gates = evaluate_gates(report, parity, gates_cfg)
    status = "validated" if gates["dataset_gates_passed"] else "experimental"
    failed = [k for k, v in gates["checks"].items() if not v["pass"]]
    reason = None if status == "validated" else "dataset gates not met: " + ", ".join(failed)
    now = datetime.now(UTC)
    current = await conn.scalar(select(MLModel.status).where(MLModel.id == model_id))
    if current == "active":
        raise IntegrityError("model_active")  # an active model is never silently replaced
    values = {
        "id": model_id,
        "kind": "classifier",
        "name": name,
        "version": report["config_version"],
        "status": status,
        "status_reason": reason,
        "research_only": True,
        "feature_schema": report["schema"],
        "dataset": {"source": report["source"], **report["dataset"]},
        "dataset_sha256": report["dataset"]["manifest_sha256"],
        "config_version": report["config_version"],
        "config_sha256": report["config_sha256"],
        "artifact_sha256": artifact_hash(files),
        "artifact_files": files,
        "trained_at": datetime.fromisoformat(report["trained_at"]),
        "registered_at": now,
        "summary": summary(report),
        "calibration": report["calibration"],
        "thresholds": report["thresholds"],
        "parity": parity,
        "gates": gates,
        "explanations": report["explanations"],
        "runtime_evaluation": None,
        "updated_at": now,
        "version_lock": 1,
    }
    await conn.execute(
        insert(MLModel)
        .values(values)
        .on_conflict_do_update(
            index_elements=["id"],
            set_={k: v for k, v in values.items() if k not in ("id", "registered_at")}
            | {"version_lock": MLModel.version_lock + 1},
        )
    )
    for split in ("valid", "calib", "test"):
        ev = {k: v for k, v in report[split].items() if k != "reliability"} | {
            "reliability": report[split]["reliability"]
        }
        await conn.execute(
            insert(MLEvaluation)
            .values(
                id=uuid4(),
                model_id=model_id,
                split=split,
                rows=report[split]["rows"],
                metrics=ev,
                created_at=now,
            )
            .on_conflict_do_update(
                index_elements=["model_id", "split"],
                set_={"rows": report[split]["rows"], "metrics": ev, "created_at": now},
            )
        )
    for split, data in (
        ("test_novel", report["test"].get("novel_feature_vectors_only")),
        ("baselines", {"baselines": report["baselines_on_test"]}),
    ):
        if data:
            await conn.execute(
                insert(MLEvaluation)
                .values(
                    id=uuid4(),
                    model_id=model_id,
                    split=split,
                    rows=int(data.get("rows", report["test"]["rows"])),
                    metrics=data,
                    created_at=now,
                )
                .on_conflict_do_update(
                    index_elements=["model_id", "split"], set_={"metrics": data, "created_at": now}
                )
            )
    await conn.execute(
        insert(MLModelEvent).values(
            model_id=model_id,
            occurred_at=now,
            actor_type="system",
            actor_id=ACTOR,
            action="registered",
            from_status=current,
            to_status=status,
            details={"gates": gates["checks"], "artifact_sha256": values["artifact_sha256"]},
        )
    )
    return {"model_id": model_id, "status": status, "reason": reason, "gates": gates}
