"""Create a NEW isolated Phase 5A lab from an explicit read-only lab source."""

import asyncio
from pathlib import Path

from phase4b_seed_lab import main

if __name__ == "__main__":
    asyncio.run(
        main(
            name_pattern=r"agnobet_phase5a_[a-z0-9]+_test",
            manifest_path=Path("docs/reports/phase-5a-lab-manifest.json"),
        )
    )
