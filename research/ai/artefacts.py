"""AI-01A. Research model files: written once, checked by digest, never loaded by the product.

A forest file is a pickle, which runs code when loaded. ``load`` therefore reads only a file whose
SHA-256 equals the one in the registry kept in Git, and never a file found by itself.
"""

import hashlib
import json
import pickle
from pathlib import Path
from typing import Any

from research.ai.features import SCHEMA, SCHEMA_SHA256
from research.ai.models import Estimator, Model, RobustBehaviour, build

ACTIVATION = {
    "status": "BLOCKED",
    "reasons": [
        "research_only", "no_independent_validation", "schedule_labels_only",
        "live_parity_not_measured_on_a_capture", "no_user_approval",
    ],
}  # fmt: skip


class ArtefactError(ValueError):
    pass


def dump(model: Model, threshold: float) -> bytes:
    head = {
        "schema": SCHEMA, "schemaSha256": SCHEMA_SHA256, "family": model.name,
        "threshold": threshold, "use": "research_only",
    }  # fmt: skip
    if isinstance(model, RobustBehaviour):
        body = {"centre": model.centre, "min_present": model.min_present, "top": model.top}
        return json.dumps(head | {"model": body}, indent=1, sort_keys=True).encode()
    if not isinstance(model, Estimator) or model.model is None:
        raise ArtefactError("model_not_fitted")
    return pickle.dumps(head | {"model": model.model, "reference": model.reference}, protocol=5)


def save(folder: Path, model: Model, threshold: float) -> dict[str, Any]:
    data = dump(model, threshold)
    digest = hashlib.sha256(data).hexdigest()
    suffix = "json" if isinstance(model, RobustBehaviour) else "pickle"
    path = folder / f"{model.name}-{digest[:12]}.{suffix}"
    folder.mkdir(parents=True, exist_ok=True)
    if not path.exists():  # named by content: a stored model is never overwritten
        path.write_bytes(data)
    return {"file": path.name, "sha256": digest, "bytes": len(data)}


def load(folder: Path, entry: dict[str, Any]) -> tuple[Model, float]:
    """``entry`` is one model of the registry."""
    name = str(entry["file"])
    if Path(name).name != name:
        raise ArtefactError("invalid_file_name")
    data = (folder / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ArtefactError("digest_mismatch")
    if entry.get("activation", {}).get("status") != "BLOCKED":
        raise ArtefactError("research_model_must_be_blocked")
    is_json = name.endswith(".json")
    content = json.loads(data) if is_json else pickle.loads(data)  # noqa: S301 - digest checked
    if content["schemaSha256"] != SCHEMA_SHA256 or content["family"] != entry["family"]:
        raise ArtefactError("feature_contract_mismatch")
    model = build(content["family"])
    if isinstance(model, RobustBehaviour):
        body = content["model"]
        model.centre = {k: (float(a), float(b)) for k, (a, b) in body["centre"].items()}
        model.min_present, model.top = body["min_present"], body["top"]
    elif isinstance(model, Estimator):
        model.model, model.reference = content["model"], content["reference"]
    return model, float(content["threshold"])
