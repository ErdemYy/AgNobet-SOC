"""Reuse the accepted lab-only snapshot policy, with separate Phase 4C resources."""

import asyncio
from pathlib import Path

from phase4b_seed_lab import main

if __name__ == "__main__":
    asyncio.run(
        main(
            name_pattern=r"agnobet_orbital_[a-z0-9]+_test",
            manifest_path=Path("docs/reports/phase-4c-lab-manifest.json"),
        )
    )
