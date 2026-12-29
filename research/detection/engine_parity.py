"""UI-02B.2. The engine before and after the observation-only field, on the same inputs.

    python -m research.detection.engine_parity one <old|new> <input>
    python -m research.detection.engine_parity decisions   every input, both engines, 3 at a time
    python -m research.detection.engine_parity cost        heavy inputs one by one, two rounds
    python -m research.detection.engine_parity summary     write docs/evidence/ui-02b2

The DETECT-03A comparison with another base commit and its own folder; nothing of DETECT-03A is
rewritten. Offline only, no independent labels: this shows equal behaviour, not detection success.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from research.ai import iot23
from research.detection import capacity_compare as cc

BASE = "3ee89d5"
NAMES = (*cc.RECORDINGS, *cc.MADE_UP)


def store() -> Path:
    folder = iot23.store().parent / "ui-02b2"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


cc.BASE, cc.store = BASE, store
cc.__spec__ = __spec__  # its workers must start this module, not the DETECT-03A one


def summary() -> None:
    inputs = {}
    for n in NAMES:
        old, new = cc.load("decisions", "old", n), cc.load("decisions", "new", n)
        inputs[n] = {
            "packets": new["packets"], "signals": new["signals"], "decisions": new["decisions"],
            "capacityEvents": new["capacityEvents"], "difference": cc.difference(n),
            "rowsEqual": old["rows"] == new["rows"],
        }  # fmt: skip
    body = {
        "schema": "agnobet-ui02b2-engine-parity-v1", "oldEngine": BASE,
        "note": "No independent labels. Equal behaviour, not detection success.",
        "inputs": inputs, "constructedLabInputs": cc.fixtures(),
        "cost": {
            "note": "Offline, one process at a time, one computer. Not a live capture capacity.",
            "inputs": {
                n: {w: [cc.load(k, w, n)["cost"] for k in ("cost1", "cost2")]
                    for w in ("old", "new")}
                for n in cc.COST
            },
        },
    }  # fmt: skip
    folder = cc.ROOT / "docs/evidence/ui-02b2"
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(body, indent=1) + "\n"
    (folder / "engine-parity.json").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "one" and len(sys.argv) == 4:
        json.dump(cc.one(sys.argv[2], sys.argv[3]), sys.stdout)
    elif command == "decisions":
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(cc.spawn, [("decisions", w, n) for n in NAMES for w in ("old", "new")]))
    elif command == "cost":
        for n in cc.COST:
            for kind, w in (("cost1", "old"), ("cost1", "new"), ("cost2", "new"), ("cost2", "old")):
                cc.spawn((kind, w, n))
    elif command == "summary":
        summary()
    else:
        raise SystemExit(__doc__)
