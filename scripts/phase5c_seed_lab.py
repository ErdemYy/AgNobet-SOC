"""Copy explicitly synthetic read-only evidence to a NEW Phase 5C SOC database."""

import asyncio
import json
import os
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from phase4b_seed_lab import main

if __name__ == "__main__":
    profile = json.loads(Path("data/phase5c/latest.json").read_text())
    os.environ["AGNOBET_LAB_SOURCE_DATABASE_URL"] = urlunsplit(
        urlsplit(profile["operator_url"])._replace(path="/agnobet_phase5a_lab_test")
    )
    asyncio.run(
        main(
            name_pattern=r"agnobet_phase5c_soc_[a-f0-9]{12}_test",
            manifest_path=Path("docs/reports/phase-5c-lab-manifest.json"),
        )
    )
