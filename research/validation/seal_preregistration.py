"""Write the seal record of the current preregistration version. Run once per version.

    python -m research.validation.seal_preregistration <source commit, 40 hex>

An existing record is never overwritten: a changed rule or evaluation source needs a new VERSION in
preregistration.py. The time is the local system clock; it is not an independent timestamp.
"""

import json
import re
import sys
from datetime import UTC, datetime
from typing import Any

from research.validation import lab
from research.validation import preregistration as pr

DECLARATIONS: dict[str, Any] = {
    "evaluableLabResultsBeforeSeal": 0,
    "phase1RunsCountTowardTheSample": False,
    "dependenceIcc": "planning assumption, not a measurement",
    "detectorAndGeneratorCode": "not covered by this seal; identified by the package SHA-256",
    "changedAgainstVersion1": "study protocol added (A3, A4); targets, gate and rules unchanged",
    "retryAndIncompleteStudyRules": "drafted by the agent under the A3 decision",
}


def record(source_commit: str, sealed_at: datetime) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("source commit must be 40 hex characters")
    if lab.sha256(pr.draft_payload()) != pr.DRAFT_SHA256:
        raise ValueError("the rules are not the accepted draft")
    return {
        "schema": pr.SEAL_SCHEMA,
        "id": pr.identity(),
        "version": pr.VERSION,
        "status": pr.STATUS,
        "sha256": pr.digest(),
        "decision": "A3, A4",
        "sealedAtUtc": sealed_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sourceCommit": source_commit,
        "basedOnDraft": {
            "id": pr.draft_identity(),
            "sha256": pr.DRAFT_SHA256,
            "status": pr.DRAFT_STATUS,
        },
        "supersedes": pr.SUPERSEDES,
        "payload": pr.payload(),
        "evaluationSources": pr.source_hashes(),
        "plannedDesign": pr.planned_design(),
        "iccSensitivity": list(pr.ICC_SENSITIVITY),
        "limitations": pr.adequacy()["limitations"],
        "declarations": DECLARATIONS,
    }


def main(source_commit: str) -> None:
    data = json.dumps(record(source_commit, datetime.now(UTC)), indent=2, ensure_ascii=False)
    pr.SEAL_PATH.parent.mkdir(exist_ok=True)
    with pr.SEAL_PATH.open("x", encoding="utf-8", newline="\n") as f:
        f.write(data + "\n")
    print(pr.SEAL_PATH, pr.seal_problems() or "intact")


if __name__ == "__main__":
    main(sys.argv[1])
