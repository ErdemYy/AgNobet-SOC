"""MASTER-14D. A second model of your own computer that says the same with fewer, unlike inputs.

    python -m research.ai.own_second plan        writes the plan (commit it before the next steps)
    python -m research.ai.own_second candidate   trains on the first two days and freezes the model
    python -m research.ai.own_second seen        once: the third day and the five sample recordings
    python -m research.ai.own_second check       what a fourth day needs; starts no recording
    python -m research.ai.own_second evaluate    the frozen model on a fourth day, once

Why: 13 of the 22 inputs have a partner that rises and falls with them, and a forest spreads what
one behaviour did over all of its measurements. Three named inputs then cannot carry the score. Here
the forest gets one input out of each such family; recipe, threshold rule and every limit are those
of the model of MASTER-13, which stays as it is with its result.

The third day has been looked at with the earlier model. What this file says about it is therefore
development, whatever it says; only a day that nobody has seen can pass this model. Everything
personal stays in the folder of ``own_training`` and goes on the day its first source goes."""

import json
import shutil
import sys
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from research.ai import deviation as first
from research.ai import deviation2 as method
from research.ai import explain_audit as audit
from research.ai import explain_core as core
from research.ai import explain_methods as ways
from research.ai import external, own_three, three_models
from research.ai import own_training as own
from research.ai.independent import need

ID, ALIKE, PAIRS = "m14d-own-2", 0.5, 200
PLAN = audit.EVIDENCE / "own-second-plan.json"
CODE = ("own_second.py", "explain_core.py", "explain_audit.py", "explain_methods.py",
        "own_training.py", "own_three.py", "three_models.py", "deviation2.py")  # fmt: skip
LIMITS = {
    "riseRemoved": 0.40, "timesRandom": 2.0,  # the sixth check of MASTER-14C, unchanged
    "behavioursRiseRemoved": 0.50, "behavioursTimesRandom": 1.5, "behavioursUnmarked": 0.80,
}  # fmt: skip
type Json = dict[str, Any]


def folder() -> Path:
    return own.store() / "candidate-2"


def expire() -> None:
    own_three.expire()
    about = folder() / "about.json"
    if about.is_file() and time.time() >= json.loads(about.read_text("utf-8"))["deleteAfter"]:
        shutil.rmtree(folder())


# ------------------------------------------------------------------------------------- the plan
def plan() -> Json:
    return {
        "schema": "agnobet-own-second-plan-v1", "id": ID, "follows": own_three.ID,
        "trainsOn": "the user's first and second day, like the model it follows",
        "inputs": "in contract order; one is left out when its rank agreement with a kept one is "
                  f"at least {ALIKE} (either sign) on the training windows",
        "chosenOn": "first day trains, second tests; two seeds, two sample sizes, three rules",
        "forest": method.FOREST, "seed": three_models.SEEDS[0],
        "threshold": {"flagShare": method.FLAG_SHARE, "parts": "half hours, as own_three"},
        "limits": {"day": own.LIMITS, "explanation": LIMITS},
        "chance": "drawn only from inputs the model reads; with fewer inputs that is a harder "
                  "comparison than the sixth check's own, which draws from all 22",
        "seen": {
            "thirdDay": "once; development, because the day was looked at with the earlier model",
            "fiveRecordings": "the sixth check with its own unchanged tool: single windows, three "
                              "inputs, all medians; and the same for the minute the screen shows",
            "behaviours": "up to two of six behaviours, for both models; a separate question that "
                          "never stands in for the sixth check",
        },
        "decides": "a fourth day, recorded after this plan: ten or more full half hours, the day's "
                   "limits, and three named inputs with the sixth check's limits on that day's own "
                   "mixtures, for the minute the screen shows; once",
        "evenIfItPasses": "a research candidate; no accepted model; a permission still needs every "
                          "one of the eleven checks and the user",
        "code": {n: method.source(n) for n in CODE},
    }  # fmt: skip


def planned() -> None:
    need(PLAN.is_file() and external.committed(PLAN), "the_plan_is_not_committed")
    need(json.loads(PLAN.read_text("utf-8")) == json.loads(first.text(plan())),
         "the_plan_is_about_other_code")  # fmt: skip


# ------------------------------------------------------------------------------------- the model
def unlike(rows: Any, limit: float = ALIKE) -> list[int]:
    """Positions of the inputs that stay, in contract order."""
    kept: list[int] = []
    for i in range(core.WIDTH):
        for j in kept:
            there = ~np.isnan(rows[:, i]) & ~np.isnan(rows[:, j])
            a, b = rows[there, i], rows[there, j]
            if len(a) >= PAIRS and np.ptp(a) > 0 and np.ptp(b) > 0 and abs(
                first.spearman(a.tolist(), b.tolist())) >= limit:  # fmt: skip
                break
        else:
            kept.append(i)
    return kept


class Forest(three_models.Forest):
    """The same forest; an input that is left out is constant, so that no tree can split on it."""

    def __init__(self, rows: Any, kept: Sequence[int], seed: int = three_models.SEEDS[0]) -> None:
        self.gone = [i for i in range(core.WIDTH) if i not in kept]
        super().__init__(self.blank(rows).tolist(), seed)

    def blank(self, rows: Any) -> Any:
        x = np.array(rows, dtype=float)
        x[:, self.gone] = 0.0
        return x

    def score(self, rows: Any) -> list[float]:
        return super().score(self.blank(rows).tolist())


def fitted(entries: Sequence[Json]) -> tuple[bytes, list[int], int]:
    rows, parts = own_three.training(entries)
    x = [v for _, v in rows]
    kept = unlike(np.array(x))
    limit = method.threshold(rows, lambda r: Forest(r, kept).score, parts)
    model = Forest(x, kept)
    raw = three_models.export(model, x, name="own", version=ID, threshold=limit)
    table = core.read(raw)
    used = {k for tree in table.trees for k in tree[0] if k >= 0}
    need(used <= set(kept), "a_left_out_input_is_used")
    return raw, kept, len(rows)


def candidate() -> Json:
    planned()
    need(not folder().exists(), "a_frozen_candidate_exists")
    entries = [*audit.day(1), *audit.day(2)]
    raw, kept, count = fitted(entries)
    about = {
        "id": ID, "modelSha256": three_models.digest(raw), "trainWindows": count,
        "inputs": [core.NAMES[i] for i in kept],
        "lastTrainingDay": max(e["day"] for e in entries), "lastSeenDay": audit.day(3)[0]["day"],
        "needs": {"fullHalfHours": own_three.VALID_HALVES, "scoresInOne": own_three.FULL},
        "deleteAfter": min(e["deleteAfter"] for e in entries), "status": "WAITS_FOR_A_NEW_DAY",
    }  # fmt: skip
    folder().mkdir()
    (folder() / "model.json").write_bytes(raw)
    (folder() / "about.json").write_text(first.text(about), encoding="utf-8", newline="\n")
    return about


def frozen() -> tuple[Json, Any]:
    need((folder() / "about.json").is_file(), "there_is_no_frozen_candidate")
    about = json.loads((folder() / "about.json").read_text("utf-8"))
    raw = (folder() / "model.json").read_bytes()
    need(three_models.digest(raw) == about["modelSha256"], "the_candidates_file_has_changed")
    return about, core.read(raw)


# ----------------------------------------------------------------------------------- one new look
def day(table: Any, chosen: Sequence[Json]) -> Json:
    """False marks on the clean day and what is noticed of the mixtures, judged as in MASTER-13."""

    def score(lines: Sequence[list[float]]) -> list[float]:
        return [table.score(v) for v in lines]

    told = own.measure(score, table.threshold, chosen)
    noisy = full = 0
    for e in chosen:
        rows, _ = method.judge(own.load(e["id"], "windows"))
        kept = method.minute([t for t, _ in rows], score([v for _, v in rows]))
        halves = own_three.valid(kept)
        full += len(halves)
        noisy += sum(sum(s > table.threshold for s in h) >= method.NOTICED for h in halves)
    told["cleanHalfHoursNoticed"] = [noisy, full]
    return {"measured": told, "decision": own.decide(told)}


def mixture_cases(table: Any, chosen: Sequence[Json]) -> list[core.Case]:
    fast, out = core.scorer(table), []
    for about in chosen:
        for case in own.load(about["id"], "mixtures"):
            rows, _ = method.judge(case["windows"])
            where = f"{case['malware']}+{case['later'] // 3600}h/{case['start']}"
            out += [c for c in core.marked(core.stretch(where, rows, fast), table.threshold)
                    if c.at >= case["start"]]  # fmt: skip
    return out


def explained(table: Any, cases: Sequence[core.Case], pool: Any) -> Json:
    found = ways.side(table, cases, audit.training_rows(), pool)
    three, chance = (found["ways"][k]["gone"] for k in ("shapley", "random_three"))
    two = found["ways"]["behaviours"]
    besides = [found["ways"][k]["gone"] for k in ("random_inputs_as_many", "random_behaviours")]
    return found | {"decision": {
        "threeInputs": three >= LIMITS["riseRemoved"] and three >= LIMITS["timesRandom"] * chance,
        "behaviours": two["gone"] >= LIMITS["behavioursRiseRemoved"]
        and two["unmarked"] >= LIMITS["behavioursUnmarked"]
        and all(two["gone"] >= LIMITS["behavioursTimesRandom"] * b for b in besides),
    }}  # fmt: skip


def seen() -> Json:
    """Both models on the third day and on the five recordings. Kept, never made again."""
    from research.ai import research_permit

    planned()
    path = audit.EVIDENCE / "own-second-seen.json"
    if path.is_file():
        return json.loads(path.read_text("utf-8"))  # type: ignore[no-any-return]
    about, table = frozen()
    out: Json = {
        "schema": "agnobet-own-second-seen-v1", "id": ID, "limits": plan()["limits"],
        "note": "Development. The third day had been looked at with the earlier model.",
        "inputs": about["inputs"], "models": {},
    }  # fmt: skip
    chosen = audit.day(3)
    with ProcessPoolExecutor(audit.WORKERS) as pool:
        for name, one, raw in (
            (own_three.ID, audit.personal(), own_three.folder() / "model.json"),
            (ID, table, folder() / "model.json"),
        ):
            sixth = research_permit.explanation(raw.read_bytes())
            sixth["met"] = sixth["markedWindows"] > 0 and sixth["named"] >= max(
                LIMITS["riseRemoved"], LIMITS["timesRandom"] * sixth["random"])  # fmt: skip
            out["models"][name] = {
                "thirdDay": day(one, chosen),
                "thirdDayExplained": explained(one, mixture_cases(one, chosen), pool),
                "sixthCheckByItsOwnTool": sixth,
                "fiveRecordingsExplained": explained(one, audit.office_cases(one), pool),
            }  # fmt: skip
    audit.keep(path.name, out)
    return out


# ------------------------------------------------------------------------------------ a fourth day
def fourth(about: Json, table: Any) -> tuple[list[Json], int]:
    return own_three.new_day(table, about["lastSeenDay"])


def evaluate() -> Json:
    planned()
    about, table = frozen()
    kept = folder() / "result.json"
    if kept.is_file():
        return json.loads(kept.read_text("utf-8"))  # type: ignore[no-any-return]
    chosen, have = fourth(about, table)
    out: Json = {"id": ID, "fullHalfHours": have, "needed": own_three.VALID_HALVES}
    if have < own_three.VALID_HALVES:
        return out | {"status": "MORE_VALID_TIME_NEEDED"}  # nothing else is told, as before
    out |= {"status": "TESTED_ONCE", **day(table, chosen)}
    with ProcessPoolExecutor(audit.WORKERS) as pool:
        out["explained"] = explained(table, mixture_cases(table, chosen), pool)
    if not out["explained"]["decision"]["threeInputs"]:
        out["decision"]["result"] = "REJECTED"
    kept.write_text(first.text(out), encoding="utf-8", newline="\n")
    return out


def check() -> Json:
    """Looks only; no recording is started and no score is told."""
    about, table = frozen()
    left = int((about["deleteAfter"] - time.time()) // 86_400)
    return {
        "candidate": about["status"], "daysUntilItIsDeleted": left,
        "tested": (folder() / "result.json").is_file(),
        "needed": {"fullHalfHours": own_three.VALID_HALVES, "adviceHours": own_three.LONGEST},
        "fullHalfHoursSoFar": fourth(about, table)[1], "startsARecording": False,
    }  # fmt: skip


def write_plan() -> Json:
    audit.keep(PLAN.name, plan())
    return {"written": PLAN.name, "next": "commit it"}


COMMANDS = {"plan": write_plan, "candidate": candidate, "seen": seen, "check": check,
            "evaluate": evaluate}  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    if len(arguments) != 1 or arguments[0] not in COMMANDS:
        raise SystemExit(__doc__)
    expire()
    print(json.dumps(COMMANDS[arguments[0]](), indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
