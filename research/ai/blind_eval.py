"""AI-02C (MASTER-06). One evaluation of a frozen candidate, with labels and scores kept apart.

    python -m research.ai.blind_eval preflight <plan.json> <manifest.json>
    python -m research.ai.blind_eval run       <plan.json> <manifest.json> <folder>

``preflight`` decides from the two descriptions alone. It never opens, hashes or looks for a label
or score file, so it can be run while the test data are still closed. ``run`` repeats it, then
checks both digests, joins the files by window id, and hands the windows to ``acceptance.judge``
(the unchanged metric gate). The label rules are those of MASTER-05.

Two sources that come from the same recordings are one family, whatever their names or formats:
packets, flows and alerts of AIT-LDS are one family, and a new version of it is the same family.
"""

import hashlib
import json
import math
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from research.ai import acceptance, external
from research.ai.features import WINDOW_SECONDS
from research.ai.flow_contract import SCOPE as FLOW_ONLY
from research.ai.flow_source import ARCHIVES
from research.ai.sensor import refuse_evaluation_data

SCHEMA = "agnobet-blind-eval-v1"
GRACE_SECONDS = 3  # the product closes a window this long after its end; nothing later may be used
# The AI component does not import the validation tool, and the tool does not know the AI component.
# These two rules of MASTER-05 are therefore written out; a test keeps them equal.
RESERVED = (
    "CTU-IoT-Malware-Capture-21-1",
    "CTU-IoT-Malware-Capture-42-1",
    "CTU-Honeypot-Capture-7-1",
)
LABEL_METHODS = {  # may labels made this way support an independent rate?
    "independent_event_log": True,
    "schedule": False,
    "publisher_from_same_traffic": False,
    "detector_output": False,
    "constructed": False,
    "none": False,
}
FAMILIES = {  # publisher records that hold, or were made from, the same recordings
    "10.5281/zenodo.5789064": "ait-lds-v2",
    "10.5281/zenodo.19483937": "ait-lds-v2",
    "10.5281/zenodo.13168643": "ait-lds-v2",
}
PLAN_FIELDS = {"schema", "status", "approvalReference", "path", "question", "toleranceSeconds",
               "candidate", "code"}  # fmt: skip
CANDIDATE_FIELDS = {"id", "sha256", "verdict", "scope", "features", "schemaSha256", "threshold"}
SOURCE_FIELDS = {"id", "record", "family", "environment", "groups", "use", "seenIn", "labelMethod",
                 "license", "permission", "labels", "scores"}  # fmt: skip
USES = ("train", "development", "evaluation")
Json = dict[str, Any]


def code_sha256() -> str:
    parts = [Path(__file__), Path(acceptance.__file__)]
    raw = b"".join(p.read_bytes().replace(b"\r\n", b"\n") for p in parts)
    return hashlib.sha256(raw).hexdigest()


def family_of(source: Json) -> str:
    """The record decides, not the name that somebody typed."""
    return FAMILIES.get(str(source["record"]), str(source["family"]))


# --------------------------------------------------------------------------------- before the data
def shape_problems(plan: Any, manifest: Any) -> list[str]:
    if not isinstance(plan, dict) or set(plan) != PLAN_FIELDS or plan["schema"] != SCHEMA:
        return ["plan_shape"]
    if not isinstance(plan["candidate"], dict) or set(plan["candidate"]) != CANDIDATE_FIELDS:
        return ["candidate_shape"]
    if not isinstance(manifest, dict) or set(manifest) != {"schema", "sources"}:
        return ["manifest_shape"]
    out = []
    for i, s in enumerate(manifest["sources"]):
        files = [s.get(k) for k in ("labels", "scores")] if isinstance(s, dict) else []
        good = (
            isinstance(s, dict) and set(s) == SOURCE_FIELDS and s["use"] in USES
            and s["labelMethod"] in LABEL_METHODS and isinstance(s["groups"], list)
            and all(f is None or set(f) == {"file", "sha256"} for f in files)
        )  # fmt: skip
        if not good:
            out.append(f"source_{i}_shape")
    names = [s["id"] for s in manifest["sources"] if isinstance(s, dict) and "id" in s]
    return out + (["duplicate_source_id"] if len(set(names)) != len(names) else [])


def preflight(plan: Any, manifest: Any, committed: bool) -> list[str]:
    """Every reason against looking at the results. Reads nothing but its arguments."""
    out = shape_problems(plan, manifest)
    if out:
        return out
    candidate, sources = plan["candidate"], manifest["sources"]
    limit = candidate["threshold"]
    checks = {
        "plan_not_committed": not committed,
        "plan_is_a_draft": plan["status"] != "APPROVED" or not plan["approvalReference"],
        "plan_belongs_to_other_code": plan["code"] != code_sha256(),
        "candidate_not_frozen": len(str(candidate["sha256"])) != 64,
        "candidate_was_rejected": candidate["verdict"] == "REJECTED",
        "threshold_not_fixed": type(limit) not in (int, float) or not math.isfinite(limit),
        "features_not_fixed": not candidate["features"]
        or len(set(candidate["features"])) != len(candidate["features"]),
        "research_model_on_the_product_path": plan["path"] != "research"
        and candidate["scope"] == FLOW_ONLY,
    }
    out = [name for name, bad in checks.items() if bad]
    judged = [s for s in sources if s["use"] == "evaluation"]
    before = [s for s in sources if s["use"] != "evaluation"]
    if not judged:
        out.append("no_evaluation_source")
    if not before:
        out.append("training_sources_not_listed")
    for s in judged:
        text = " ".join(str(s[k]) for k in ("id", "record", "environment"))
        known = family_of(s) == "ait-lds-v2"
        bad = {
            "no_permission": not s["permission"],
            "reserved_recording": any(n in text for n in RESERVED) and not s["permission"],
            "already_seen": bool(s["seenIn"]) or (known and s["environment"] in ARCHIVES),
            "licence_not_recorded": not s["license"],
            "label_not_independent": not LABEL_METHODS[s["labelMethod"]],
            "groups_not_listed": not s["groups"],
            "files_not_fixed": not (s["labels"] and s["scores"]),
            "same_family_as_training": family_of(s) in {family_of(b) for b in before},
            "group_on_both_sides": bool(
                set(s["groups"]) & {g for b in before for g in b["groups"]}
            ),
        }
        out += [f"{name}:{s['id']}" for name, wrong in bad.items() if wrong]
    seen: dict[tuple[str, str], str] = {}
    for s in judged:  # one recording under two names is not two independent sources
        key = family_of(s), str(s["environment"])
        if key in seen:
            out.append(f"same_recording_twice:{seen[key]}:{s['id']}")
        seen[key] = s["id"]
    return out


# ---------------------------------------------------------------------------------- after the data
def _finite(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def join(labels: Any, scores: Any, candidate: Json, source: Json) -> tuple[list[Any], list[str]]:
    """Windows with truth and decision, or the reasons why the two files do not belong together.

    A label row: unit, group, start, label, complete, event. A score row: unit, start, score or
    null, knownAt. An unknown label or an unfinished window becomes ``uncertain``; a null score is
    an abstention. A score equal to the threshold is not flagged.
    """
    problems: list[str] = []
    if scores.get("features") != candidate["features"]:
        same = sorted(scores.get("features") or []) == sorted(candidate["features"])
        problems.append("feature_order" if same else "feature_missing_or_unknown")
    if scores.get("schemaSha256") != candidate["schemaSha256"]:
        problems.append("feature_schema")
    if scores.get("candidateSha256") != candidate["sha256"]:
        problems.append("scores_of_another_candidate")
    truth, given = labels["windows"], scores["windows"]
    for name, rows in (("label", truth), ("score", given)):
        if len({r["unit"] for r in rows}) != len(rows):
            problems.append(f"duplicate_{name}_unit")
        if any(not _finite(r["start"]) or r["start"] % WINDOW_SECONDS for r in rows):
            problems.append(f"{name}_window_not_on_the_grid")
    if any(r["score"] is not None and not _finite(r["score"]) for r in given):
        problems.append("score_not_finite")
    if any(not _finite(r["knownAt"]) or r["knownAt"] > r["start"] + WINDOW_SECONDS + GRACE_SECONDS
           for r in given):  # fmt: skip
        problems.append("score_used_later_information")
    by = {r["unit"]: r for r in given}
    if set(by) != {r["unit"] for r in truth}:
        problems.append("units_differ")
    elif any(by[r["unit"]]["start"] != r["start"] for r in truth):
        problems.append("clock_shift_between_labels_and_scores")
    if {r["group"] for r in truth} - set(source["groups"]):
        problems.append("group_not_in_manifest")
    if problems:
        return [], sorted(problems)
    origin = "independent" if LABEL_METHODS[source["labelMethod"]] else "publisher"
    rows = []
    for r in truth:
        score = by[r["unit"]]["score"]
        sure = r["complete"] is True and r["label"] in acceptance.DECIDED
        rows.append(acceptance.Scored(
            source["id"], r["group"], int(r["start"]), r["label"] if sure else "uncertain", origin,
            None if score is None else score > candidate["threshold"], False, score,
        ))  # fmt: skip
    return rows, []


def events(labels: Any, rows: Sequence[Any], source: str) -> Json:
    """An event is found once, however many of its windows are flagged."""
    flagged: Counter[str] = Counter()
    names = set()
    for r, scored in zip(labels["windows"], rows, strict=True):
        if r["event"] is not None and scored.truth == "positive":
            names.add(r["event"])
            flagged[r["event"]] += scored.candidate is True
    found = {n for n in names if flagged[n]}
    return {
        "source": source, "events": len(names), "found": len(found),
        "repeatedSignals": sum(flagged[n] - 1 for n in found),
        "foundShare": None if not names else len(found) / len(names),
    }  # fmt: skip


def judge(rows: Sequence[Any]) -> Json:
    """``acceptance.judge`` without its V1 columns: no V1 decision is an input of this contract."""
    out = acceptance.judge(rows)
    for cell in out["recordings"].values():
        for name in ("candidateOnly", "v1Only", "both"):
            cell.pop(name)
        cell["events"].pop("v1")
    return out | {"v1": "NOT_COMPARABLE: no V1 decision on the same windows was given"}


# ---------------------------------------------------------------------------------------- the run
def _write_new(path: Path, content: Json) -> None:
    """Complete or absent: an interrupted write never leaves a half file under the final name."""
    raw = json.dumps(content, indent=1, allow_nan=False) + "\n"
    part = path.with_suffix(".tmp")
    part.write_text(raw, encoding="utf-8", newline="\n")
    if path.exists():
        part.unlink()
        raise FileExistsError(path.name)
    part.rename(path)


def _load(base: Path, given: Json) -> tuple[Any, str | None]:
    path = base / given["file"]
    refuse_evaluation_data(path)
    if path.suffix != ".json" or not path.is_file():
        return None, "file_missing_or_not_json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != given["sha256"]:
        return None, "sha256_mismatch"
    try:
        found = json.loads(raw)
    except ValueError:
        return None, "corrupt_json"
    good = isinstance(found, dict) and isinstance(found.get("windows"), list)
    return (found, None) if good else (None, "table_shape")


def one_source(source: Json, candidate: Json, base: Path) -> Json:
    """Joined windows of one source; kept so that an interrupted run can go on."""
    tables, wrong = {}, []
    for name in ("labels", "scores"):
        tables[name], problem = _load(base, source[name])
        wrong += [f"{name}:{problem}"] if problem else []
    if not wrong:
        try:
            rows, wrong = join(tables["labels"], tables["scores"], candidate, source)
            if not wrong:
                return {"problems": [], "rows": [vars(r) for r in rows],
                        "events": events(tables["labels"], rows, source["id"])}  # fmt: skip
        except (KeyError, TypeError, AttributeError):
            wrong = ["row_shape"]
    return {"problems": wrong, "rows": [], "events": None}


def run(
    plan_path: Path, manifest_path: Path, folder: Path,
    committed: Callable[[Path], bool] = external.committed,
) -> Json:  # fmt: skip
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    against = preflight(plan, manifest, committed(plan_path) and committed(manifest_path))
    if against:
        raise PermissionError(", ".join(against))
    identity = hashlib.sha256(
        json.dumps([plan, manifest, code_sha256()], sort_keys=True).encode()
    ).hexdigest()
    result, mark = folder / "results.json", folder / "run.json"
    if folder.exists():
        if result.exists():
            raise FileExistsError("already evaluated once")
        if any(folder.iterdir()) and not mark.exists():
            raise FileExistsError("the folder holds something else")
        if mark.exists() and json.loads(mark.read_text(encoding="utf-8"))["identity"] != identity:
            raise PermissionError("the folder belongs to another plan, manifest or code")
    folder.mkdir(parents=True, exist_ok=True)
    if not mark.exists():
        _write_new(mark, {"identity": identity})
    judged = [s for s in manifest["sources"] if s["use"] == "evaluation"]
    parts: dict[str, Json] = {}
    for i, source in enumerate(judged):
        kept = folder / f"part-{i}.json"
        if not kept.exists():
            _write_new(kept, one_source(source, plan["candidate"], manifest_path.parent))
        parts[source["id"]] = json.loads(kept.read_text(encoding="utf-8"))
    bad = {k: p["problems"] for k, p in parts.items() if p["problems"]}
    rows = [acceptance.Scored(**r) for p in parts.values() for r in p["rows"]]
    out = {
        "schema": SCHEMA + "-result", "identity": identity, "scope": plan["candidate"]["scope"],
        "sourceProblems": bad,
        "events": [p["events"] for p in parts.values() if p["events"]],
        # One unusable source stops the whole answer; the others are not quietly enough.
        "answer": None if bad or not rows else judge(rows),
    }  # fmt: skip
    _write_new(result, out)
    return out


def main(argv: Sequence[str]) -> int:
    if argv[:1] == ["preflight"] and len(argv) == 3:
        plan, manifest = (json.loads(Path(p).read_text(encoding="utf-8")) for p in argv[1:])
        found = preflight(plan, manifest, all(external.committed(Path(p).resolve())
                                              for p in argv[1:]))  # fmt: skip
        ready = "READY" if not found else "NOT_READY"
        print(json.dumps({"status": ready, "testDataOpened": False, "against": found}, indent=1))
        return 0 if not found else 1
    if argv[:1] == ["run"] and len(argv) == 4:
        plan_path, manifest_path, folder = (Path(p).resolve() for p in argv[1:])
        run(plan_path, manifest_path, folder)
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
