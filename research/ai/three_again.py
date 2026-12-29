"""MASTER-13. Fits one candidate again with the kept recipe and compares it with the evidence.

    python -m research.ai.three_again isolation_forest [computer]     default computer: H
    python -m research.ai.three_again autoencoder [computer]
    python -m research.ai.three_again lightgbm [left-out family]      default family: hide_and_seek

This is reproduction, not a new experiment: nothing is chosen, no evidence and no kept model is
written. The first seed is fitted; every number of the evidence must come out again, down to the
digest of the model file. Left out are clocks and the count of marks beside the rules, which was
corrected after the experiment (``three_after``). When something it needs is not on this computer,
it names it.
"""

import json
import sys
import time
from collections.abc import Sequence
from importlib.util import find_spec
from typing import Any

from research.ai import deviation_mix as mix
from research.ai import three, three_data, three_models

SEED = three_models.SEEDS[0]
CLOCKS = ("fitSeconds", "allFitsCpuSeconds", "seconds", "cpuSeconds", "peakRssMiB", "sample")
NEEDS = {
    "scikit-learn": "sklearn", "lightgbm": "lightgbm", "threadpoolctl": "threadpoolctl",
}  # fmt: skip
STEPS = (
    "deviation_data prepare", "deviation_mix prepare", "deviation_mix windows ABCDEFGHIJK",
    "deviation_mix rules ABCDEFGHIJK", "three_data prepare",
)  # fmt: skip


def missing(what: str) -> str:
    return (
        f"NOT_AVAILABLE: {what}\n"
        "Needed on this computer: the raw CICIDS2017 captures of Wednesday and Friday, five\n"
        "IoT-23 recordings (python -m research.ai.iot23 fetch downloads them), then in order:\n"
        + "".join(f"  python -m research.ai.{step}\n" for step in STEPS)
    )


def described(model: Any, normal: Any, name: str, limit: float) -> dict[str, Any]:
    """What ``three.keep`` says about a model file, without writing one."""
    raw = three_models.export(model, normal, name=name, version=three.ID, threshold=limit)
    three_models.read(raw)
    return {"name": name, "sha256": three_models.digest(raw), "bytes": len(raw)}


def bare(row: dict[str, Any]) -> dict[str, Any]:
    kept: dict[str, Any] = json.loads(json.dumps({k: v for k, v in row.items() if k not in CLOCKS}))
    for part in (kept, *kept.get("devices", {}).values()):
        part.get("clean", {}).pop("beside", None)
    return kept


def again(method: str, which: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """(now, then) for one method: the first seed's numbers without clocks."""
    evidence = json.loads(three.RESULT.read_text(encoding="utf-8"))
    held, seeds = three.keep, three_models.SEEDS
    three.keep, three_models.SEEDS = described, seeds[:1]
    try:
        if method == "lightgbm":
            then = next(r for r in evidence["labelled"] if r["method"] == method
                        and r["leftOutFamily"] == which and r["seed"] == SEED)  # fmt: skip
            return bare(three.general((which, method, SEED))), bare(then)
        then = next(r for r in evidence["own"] if (r["method"], r["device"]) == (method, which))
        now = three.own((which, method))
        return bare(now["runs"][0]), bare(then["runs"][0])
    finally:
        three.keep, three_models.SEEDS = held, seeds


def compare(method: str, which: str) -> dict[str, Any]:
    begun = time.perf_counter()
    now, then = again(method, which)
    return {
        "method": method, "leftOutFamily" if method == "lightgbm" else "computer": which,
        "seed": SEED, "verdict": "SAME" if now == then else "DIFFERENT",
        "different": sorted(k for k in now.keys() | then.keys() if now.get(k) != then.get(k)),
        "model": now["model"], "threshold": now["threshold"],
        "seconds": round(time.perf_counter() - begun, 1),
    }  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    computers = (*three_data.DEVELOPMENT, *three_data.LATER)
    choices = {"isolation_forest": computers, "autoencoder": computers,
               "lightgbm": tuple(mix.FAMILIES)}  # fmt: skip
    if not 1 <= len(arguments) <= 2 or arguments[0] not in choices:
        raise SystemExit(__doc__)
    method = arguments[0]
    which = arguments[1] if len(arguments) == 2 else (
        "hide_and_seek" if method == "lightgbm" else "H")  # fmt: skip
    if which not in choices[method]:
        raise SystemExit(__doc__)
    absent = [name for name, module in NEEDS.items() if find_spec(module) is None]
    if absent:
        raise SystemExit(missing("Python packages " + ", ".join(absent)))
    if not three_data.store().is_dir():
        raise SystemExit(missing("the prepared windows"))
    try:
        found = compare(method, which)
    except FileNotFoundError as why:
        raise SystemExit(missing(str(why.filename and "a prepared file"))) from why
    print(json.dumps(found, indent=1))
    if found["verdict"] != "SAME":
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
