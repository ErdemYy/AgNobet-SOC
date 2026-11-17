"""Reuse accepted read-only synthetic SOC snapshot policy in a NEW Phase 5B DB."""

import asyncio
import json
from pathlib import Path

from phase4b_seed_lab import main

if __name__ == "__main__":
    manifest = Path("docs/reports/phase-5b-lab-manifest.json")
    if manifest.exists():
        raise SystemExit("existing_soc_manifest_preserved")
    asyncio.run(
        main(
            name_pattern=r"agnobet_phase5b_soc_[a-f0-9]{8}_test",
            manifest_path=manifest,
        )
    )
    snapshot = json.loads(manifest.read_text(encoding="utf-8"))
    snapshot["account"] = "No source accounts copied; Playwright manages ephemeral test accounts."
    manifest.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
