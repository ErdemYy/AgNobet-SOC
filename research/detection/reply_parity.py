"""DETECT-03B. The engine before and after the reply observation, on the same inputs.

    python -m research.detection.reply_parity one <old|new> <input>
    python -m research.detection.reply_parity decisions   every input, both engines, 6 at a time
    python -m research.detection.reply_parity cost        two heavy inputs one by one, two rounds
    python -m research.detection.reply_parity summary     write docs/evidence/detect-03b

The UI-02B.2 comparison with another base commit and its own folder. Offline only, no independent
labels: this shows equal behaviour, not detection success.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from research.ai import iot23
from research.detection import capacity_compare as cc

BASE = "5f379a5"
NAMES = (*cc.RECORDINGS, *cc.MADE_UP)
COST = ("muhstik", "connection_spray")  # a real recording, and the most SYN packets per window


def store() -> Path:
    folder = iot23.store().parent / "detect-03b"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


cc.BASE, cc.store = BASE, store
cc.__spec__ = __spec__  # its workers must start this module, not the DETECT-03A one


def constructed() -> dict[str, Any]:
    """The constructed lab scenarios and controls: whole signals, without the new field only."""
    from research.detection import flood_benchmark as fb
    from research.validation import negative_controls as nc

    kit = fb.load_live()["ids_testkit"]
    inputs = [(f"scenario/{s.name}", list(s.rows)) for s in fb.scenarios(kit)]
    inputs += [(f"negative/{f.name}", list(f.rows)) for f in nc.fixtures()]
    different, signals, observed = [], 0, 0
    for name, rows in inputs:
        seen = []
        for which in ("old", "new"):
            pipe = cc.engine(which).LiveIdsPipeline(source="offline_replay", mask=str, evidence={})
            for stamp, data in rows:
                pipe.observe((stamp, len(data), data))
            pipe.finish()
            observed += sum("replyObservation" in s for s in pipe.signals)
            seen.append(
                [{k: v for k, v in s.items() if k != "replyObservation"} for s in pipe.signals]
            )
        signals += len(seen[1])
        if seen[0] != seen[1]:
            different.append(name)
    return {"inputs": len(inputs), "signals": signals, "signalsWithObservation": observed,
            "different": different}  # fmt: skip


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
        "schema": "agnobet-detect03b-engine-parity-v1", "oldEngine": BASE,
        "note": "No independent labels. Equal behaviour, not detection success.",
        "inputs": inputs, "constructedLabInputs": constructed(),
        "cost": {
            "note": "Offline, one process at a time, one computer. Not a live capture capacity.",
            "inputs": {
                n: {w: [cc.load(k, w, n)["cost"] for k in ("cost1", "cost2")]
                    for w in ("old", "new")}
                for n in COST
            },
        },
    }  # fmt: skip
    folder = cc.ROOT / "docs/evidence/detect-03b"
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(body, indent=1) + "\n"
    (folder / "engine-parity.json").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "one" and len(sys.argv) == 4:
        json.dump(cc.one(sys.argv[2], sys.argv[3]), sys.stdout)
    elif command == "decisions":
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(cc.spawn, [("decisions", w, n) for n in NAMES for w in ("old", "new")]))
    elif command == "cost":
        for n in COST:
            for kind, w in (("cost1", "old"), ("cost1", "new"), ("cost2", "new"), ("cost2", "old")):
                cc.spawn((kind, w, n))
    elif command == "summary":
        summary()
    else:
        raise SystemExit(__doc__)
