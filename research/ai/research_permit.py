"""MASTER-14C. Prepares what the application needs for its research display, and opens nothing.

    python -m research.ai.research_permit state                     looks only
    python -m research.ai.research_permit tests <package's app> [<browser result>]
    python -m research.ai.research_permit make                      once an unseen day was passed
    python -m research.ai.research_permit why                       the sixth check, taken apart
    python -m research.ai.research_permit remove

``make`` copies the one frozen candidate of this computer into ``%LOCALAPPDATA%\\AgNobet\\
research-live`` together with the numbers of ten of the eleven checks of
``docs/v2/MASTER_14C_AKADEMIK_GOLGE.md``. It refuses when the single test on the third day is
missing or was not passed, and while a recorder runs. MASTER-14D's second candidate stands in the
same place once its own unseen day was tested and passed; nothing else about the checks changes.
The application judges the numbers itself, measures the eleventh check in real monitoring and
leaves every opening to the user. The model stays unaccepted; its copy goes on the same day as the
original."""

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from importlib import import_module
from itertools import zip_longest
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from research.ai import own_second, own_three
from research.ai import own_training as own
from research.ai import shadow_offline as offline
from research.ai.features2 import SCHEMA_SHA256
from research.ai.independent import need
from research.ai.own_day import recorder_runs

live: Any = import_module("ai_research")
versions: Any = import_module("release_version")
ROOT = Path(__file__).resolve().parents[2]
WINDOWS, WEB = ROOT / "deploy" / "professional-live", ROOT / "apps" / "web"
PERMIT = "src/components/ml/research-permit.test.tsx"
type Json = dict[str, Any]

# Which test speaks for which check. A name that no longer exists counts as a failure.
PYTHON: dict[str, tuple[str, ...]] = {
    "alarms_unchanged": (
        "test_ai_shadow.py::test_v1_is_identical_with_the_shadow_off_on_and_broken",
        "test_ai_shadow_runtime.py::test_v1_is_identical_while_a_model_fails_or_is_given_up",
        "test_ai_research.py::test_the_eight_rules_say_the_same_with_a_permission_open",
    ),
    "no_way_to_an_alert": (
        "test_ai_shadow.py::test_a_session_reaches_the_api_and_writes_nothing_to_the_alarm_side",
        "test_ai_research.py::test_it_accepts_nothing_and_cannot_reach_an_alert",
    ),
    "failure_is_harmless": (
        "test_ai_shadow_runtime.py::"
        "test_a_failing_or_slow_model_is_given_up_and_everything_else_goes_on",
        "test_ai_research.py::"
        "test_a_fault_of_the_guard_closes_the_permission_and_not_the_monitoring",
    ),
    "no_address": ("test_ai_shadow.py::test_the_queue_holds_no_address_payload_or_mac",),
}
PAGE = {
    "labelled_as_research": "labelled as research",
    "nothing_stands_in": "nothing stands in",
    "no_address": "no address",
}
# These were promised in the finished package as well, not only beside the source.
IN_THE_PACKAGE = (
    "alarms_unchanged", "failure_is_harmless", "labelled_as_research", "nothing_stands_in",
)  # fmt: skip


def folder() -> Path:
    """Where the application looks: beside its profiles, not among the research files."""
    return own.store().parents[1] / "research-live"


def write(name: str, value: Json) -> None:
    folder().mkdir(parents=True, exist_ok=True)
    part = folder() / (name + ".part")
    part.write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(part, folder() / name)


def read(name: str) -> Json | None:
    path = folder() / name
    return json.loads(path.read_text("utf-8")) if path.is_file() else None


# ------------------------------------------------------------------------- what tests can show
def quietly(command: list[str], where: Path, environment: dict[str, str]) -> None:
    """A test program with fixed names. Its report says what happened, not its exit code."""
    subprocess.run(  # noqa: S603
        command, cwd=where, env=environment, check=False, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )  # fmt: skip


def python_tests() -> dict[str, tuple[int, int]]:
    """(run, failed) for each check."""
    wanted = [t for names in PYTHON.values() for t in names]
    with tempfile.TemporaryDirectory() as made:
        report = Path(made) / "tests.xml"
        command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                   "--import-mode=prepend", f"--junitxml={report}", *wanted]  # fmt: skip
        quietly(command, WINDOWS, os.environ | {"PYTHONPATH": "."})
        need(report.is_file(), "the_tests_did_not_run")
        # Written a moment ago by the test program that this function started.
        cases = list(ElementTree.parse(report).iter("testcase"))  # noqa: S314
    out = {}
    for check, names in PYTHON.items():
        run = bad = 0
        for name in (n.split("::")[1] for n in names):
            mine = [c for c in cases if str(c.get("name")).split("[")[0] == name]
            run += len(mine)
            bad += sum(any(c.find(k) is not None for k in ("failure", "error", "skipped"))
                       for c in mine) + (not mine)  # fmt: skip
        out[check] = run, bad
    return out


def page_tests() -> dict[str, tuple[int, int]]:
    node = shutil.which("node")
    need(node is not None, "node_is_missing")
    with tempfile.TemporaryDirectory() as made:
        report = Path(made) / "tests.json"
        command = [str(node), "node_modules/vitest/vitest.mjs", "run", PERMIT, "--reporter=json",
                   f"--outputFile={report}"]  # fmt: skip
        quietly(command, WEB, dict(os.environ))
        need(report.is_file(), "the_page_tests_did_not_run")
        told = json.loads(report.read_text("utf-8"))
    cases = [a for r in told["testResults"] for a in r["assertionResults"]]
    out = {}
    for check, title in PAGE.items():
        mine = [a for a in cases if a["ancestorTitles"][:1] == [title]]
        out[check] = len(mine), sum(a["status"] != "passed" for a in mine) + (not mine)
    return out


def browser_tests(path: Path | None, about: Json) -> dict[str, tuple[int, int]]:
    """The package check's own list, ``{"release", "codeSha256", "results": [{"check", "ok"}]}``.
    What is not in it counts as failed: the package has not shown it."""
    told: Json = {} if path is None else json.loads(path.read_text("utf-8"))
    same = all(told.get(k) == v for k, v in about.items())
    results = told.get("results", []) if same else []
    out = {}
    for check in IN_THE_PACKAGE:
        mine = [r for r in results if r["check"] == check]
        out[check] = len(mine), sum(r["ok"] is not True for r in mine) + (not mine)
    return out


def tested(app: Path, browser: Path | None) -> Json:
    """For one built package: its files must be the very files these tests look at."""
    release = versions.runtime_version(app)
    need((app / "web").is_dir() and release is not None, "not_a_package")
    digest = live.code_digest(app)
    need(digest == live.code_digest(), "the_package_holds_other_code")
    about = {"release": release, "codeSha256": digest}
    parts = (python_tests(), page_tests(), browser_tests(browser, about))
    rows = {}
    for check in live.TESTED:
        found = [p[check] for p in parts if check in p]
        run, bad = sum(n for n, _ in found), sum(b for _, b in found)
        rows[check] = about | {"tests": run, "failed": bad}
    write("tests.json", rows)
    return rows


# ------------------------------------------------------------------ what this model has to show
def candidate() -> Any:
    """The candidate whose test on an unseen day was passed, the later one first; without one the
    first, so that its own reason is told."""
    kept = own_second.folder() / "result.json"
    if kept.is_file() and json.loads(kept.read_text("utf-8")).get("decision", {}).get(
            "result") == "RESEARCH_CANDIDATE":  # fmt: skip
        return own_second
    return own_three


def third_day(about: Json, one: Any = own_three) -> Json:
    """The one test on a day the model had not seen: the third for the first candidate, the fourth
    for the second one."""
    kept = one.folder() / "result.json"
    need(kept.is_file(), "the_third_day_was_not_tested_yet")
    told = json.loads(kept.read_text("utf-8"))
    need(told["status"] == "TESTED_ONCE", "the_third_day_was_not_tested_yet")
    need(told["decision"]["result"] == "RESEARCH_CANDIDATE", "the_third_day_was_not_passed")
    m = told["measured"]
    return {
        "modelSha256": about["modelSha256"], "fullHalfHours": told["fullHalfHours"],
        **{k: m[k] for k in ("flaggedShare", "episodesPerHour", "cleanHalfHoursNoticed")},
        "silentRuleNoticed": [m["noticed"].get(f"{f}+0h", [0, 0]) for f in own.RULES_MISS],
    }  # fmt: skip


def permission(raw: bytes, pin: Json) -> Any:
    """The very object that the application hands to a session, for ten minutes."""
    now, clock = (lambda: datetime.now(UTC)), time.monotonic
    until = datetime.fromtimestamp(time.time() + 600, UTC)
    return live.Grant(measuring=False, raw=raw, pin=pin, until=until, deadline=clock() + 600,
                      now=now, clock=clock)  # fmt: skip


def same_score(raw: bytes, pin: Json, names: Sequence[str] = ()) -> Json:
    """The public sample recordings through the application's own path with a permission, against
    the score calculated from the file afterwards."""
    table = offline.models.read(raw, schema_sha256=SCHEMA_SHA256)
    names = names or list(offline.catalog.RECORDINGS)
    out = {"recordings": len(names), "scored": 0, "different": 0, "queueLost": 0}
    worker = [sys.executable, "-B", str(WINDOWS / "ai_shadow_worker.py")]
    for name in names:
        item = offline.catalog.RECORDINGS[name]
        rows = offline.worker.records(offline.catalog.opened("recordings", item))
        later = offline.trial.analyse(rows, item["host"], table)
        tap, view = offline.replay(name, command=worker, research=permission(raw, pin))
        shown = [p for x in view["series"] if x["id"] == table.id for p in x["points"]]
        one, two = ([(p["at"], p["score"], p["over"]) for p in side]
                    for side in (later["series"], shown))  # fmt: skip
        out["different"] += sum(a != b for a, b in zip_longest(one, two))
        out["scored"] += later["scored"]
        out["queueLost"] += sum(tap.skipped.values())
    return out


def explanation(raw: bytes) -> Json:
    table = offline.models.read(raw, schema_sha256=SCHEMA_SHA256)
    falls = offline.removed(table, random.Random(offline.SEED))  # noqa: S311 - repeatable
    n = len(falls["random"])
    mean = {k: round(sum(v) / n, 4) if n else 0.0 for k, v in falls.items()}
    return {"markedWindows": n, "named": max(0.0, mean["contribution"]),
            "random": max(0.0, mean["random"])}  # fmt: skip


def why() -> Json:
    """Is it the explanation or the model? The share of the rise that goes with the first inputs
    the explanation names, and with about the best three of all. It changes and decides nothing."""
    raw = (own_three.folder() / "model.json").read_bytes()
    table, names = offline.models.read(raw, schema_sha256=SCHEMA_SHA256), offline.models.NAMES
    named: dict[int, list[float]] = {k: [] for k in (1, 2, 3, 4, 5, 6, 8)}
    best: list[float] = []
    raised: list[int] = []
    marked = {}
    for name, item in offline.catalog.RECORDINGS.items():
        minute, over, scored = offline.models.Minute(), 0, 0
        rows = offline.worker.records(offline.catalog.opened("recordings", item))
        for vector in offline.trial.windows(rows, item["host"]):
            values, _ = table.row(vector.named(), vector.missing, vector.quality["flags"])
            score = None if values is None else table.score(values)
            mean = None if score is None else minute.add(vector.start, score)
            scored += mean is not None
            if mean is None or mean <= table.threshold:
                continue
            over += 1
            whole = offline.lower(table, values, names)
            if whole <= 0:
                continue
            seen = [(values, offline.explain.parts(table, values))]
            order = [c["name"] for c in offline.explain.tell(table, seen, most=len(names))]
            raised.append(len(order))
            for k, shares in named.items():
                shares.append(offline.lower(table, values, order[:k]) / whole)
            got: list[str] = []
            for _ in range(offline.explain.MOST):  # one after another, each time the best of all
                falls = {n: offline.lower(table, values, [*got, n]) for n in names if n not in got}
                got.append(max(falls, key=lambda n: falls[n]))
            best.append(offline.lower(table, values, got) / whole)
        marked[name] = [over, scored]
    n = max(1, len(best))
    return {
        "windows": len(best), "markedOfScored": marked,
        "inputsThatRaisedTheScore": round(sum(raised) / n, 1),
        "shareWithTheFirstNamed": {str(k): round(sum(v) / n, 4) for k, v in named.items()},
        "shareWithTheBestThree": round(sum(best) / n, 4),
        "limit": live.LIMITS["riseRemoved"],
    }  # fmt: skip


def make() -> Json:
    need(not recorder_runs(), "a_recorder_is_running")
    own_second.expire()  # and the first candidate with it
    one = candidate()
    about, _ = one.frozen()
    day = third_day(about, one)  # first: without it nothing else about this model is looked at
    raw = (one.folder() / "model.json").read_bytes()
    data = json.loads(raw)
    model = {k: data[k] for k in ("id", "version", "task")} | {"sha256": about["modelSha256"]}
    model["family"] = offline.models.read(raw, schema_sha256=SCHEMA_SHA256).family
    last = datetime.fromtimestamp(about["deleteAfter"], UTC).isoformat()
    pin = {k: model[k] for k in ("id", "version", "task", "sha256")} | {
        "role": "shadow", "approval": "offline check on public recordings", "notAfter": last,
    }  # fmt: skip
    mine = {"modelSha256": model["sha256"], "codeSha256": live.code_digest()}
    checks = {
        "third_day": day, "same_score": mine | same_score(raw, pin),
        "explanation": mine | explanation(raw), **(read("tests.json") or {}),
    }  # fmt: skip
    folder().mkdir(parents=True, exist_ok=True)
    (folder() / "model.json").write_bytes(raw)
    write("checks.json", {
        "schema": live.CHECKS_SCHEMA, "computer": live.this_computer(), "notAfter": last,
        "model": model, "checks": checks,
    })  # fmt: skip
    return state()


def state() -> Json:
    """The application's own judgement, for the release that the tests were about."""
    rows = list((read("tests.json") or {}).values())
    release = rows[0]["release"] if rows else None
    told = live.Research(folder(), Closed(), release=release).state()
    return {k: told[k] for k in ("state", "accepted", "may", "reason")} | {
        "release": release, "checks": {r["id"]: r["state"] for r in told["checks"]}}  # fmt: skip


class Closed:
    """There is no monitoring here, so there is nothing that a permission could be opened for."""

    grant = closed_by = None


def remove() -> Json:
    """Only the files that this tool and the application write there."""
    for name in (live.MODEL, live.RECORD, live.MEASURED, "tests.json"):
        (folder() / name).unlink(missing_ok=True)
    return {"removed": True}


def main(arguments: Sequence[str]) -> None:
    jobs = {"state": state, "make": make, "remove": remove, "why": why}
    if len(arguments) == 1 and arguments[0] in jobs:
        found = jobs[arguments[0]]()
    elif len(arguments) in (2, 3) and arguments[0] == "tests":
        app, *browser = (Path(a).resolve() for a in arguments[1:])
        found = tested(app, browser[0] if browser else None)
    else:
        raise SystemExit(__doc__)
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
