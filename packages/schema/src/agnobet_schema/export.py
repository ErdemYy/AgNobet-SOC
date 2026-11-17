"""Export JSON Schema documents for every contract.

Usage: ``uv run python -m agnobet_schema.export [output_dir]``

The generated files under ``packages/schema/json/`` are committed so non-Python
consumers (the web app, future sensors) can validate payloads. A test fails if
they drift from the Pydantic source of truth.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from agnobet_schema import CONTRACTS, SCHEMA_VERSION
from agnobet_schema.ingestion import SensorBatch

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "json"


def render() -> dict[str, str]:
    out: dict[str, str] = {}
    for model in CONTRACTS:
        schema = model.model_json_schema(mode="serialization")
        schema["$id"] = f"https://schemas.agnobet.local/v{SCHEMA_VERSION}/{model.__name__}.json"
        out[f"{model.__name__}.schema.json"] = json.dumps(schema, indent=2, sort_keys=True) + "\n"
    batch = SensorBatch.model_json_schema(mode="serialization")
    batch["$id"] = "https://schemas.agnobet.local/ingestion/sensor-batch/1"
    out["SensorBatch.schema.json"] = json.dumps(batch, indent=2, sort_keys=True) + "\n"
    return out


def main(argv: list[str]) -> int:
    target = Path(argv[1]) if len(argv) > 1 else DEFAULT_DIR
    target.mkdir(parents=True, exist_ok=True)
    schemas = render()
    for name, text in schemas.items():
        (target / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {len(schemas)} schemas to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
