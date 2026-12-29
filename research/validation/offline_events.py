"""MASTER-05. Offline check of V1 signals and alerts against events that somebody else recorded.

    python -m research.validation.offline_events <manifest.json> <new empty folder> [plan.json]

Reads JSON tables only: no network, no capture, no model, no executable object. A source is judged
before its results are looked at (``source_problems``). Counts are always given; rates stay ``null``
with their reasons unless every condition in ``rate_blockers`` is met. Invented tables show their
arithmetic under ``testArithmetic``, which is never a detection result.

Fixed matching rule: an alert and an event can match when the detector covers the event's class and
the alert's window, widened by the tolerance, touches the event (both ends included). One alert is
credited to at most one event and one event to at most one alert, with as many pairs as possible,
oldest first. A further alert on a credited event is a repeat notice, not a hit and not a false
alarm. Time that nobody labelled is never treated as normal.
"""

import hashlib
import json
import math
import statistics
import sys
import time
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from research.detection.flood_benchmark import METRIC_GATE

SCHEMA = "agnobet-offline-events-v1"
FIXTURES = Path(__file__).parent / "fixtures"
PLAN = FIXTURES / "offline_events_plan.json"
TEXTS: dict[str, Any] = json.loads(
    (FIXTURES / "offline_events_texts.json").read_text(encoding="utf-8")
)
MAX_BYTES = 256 * 2**20
# This tool judges, so it does not depend on the AI component. Its two exclusion rules are written
# out here; a test keeps them equal to the lists that the AI work follows.
RESERVED = (
    "CTU-IoT-Malware-Capture-21-1",
    "CTU-IoT-Malware-Capture-42-1",
    "CTU-Honeypot-Capture-7-1",
)
LAB_MARKERS = ("attack-lab-reference.jsonl", "attack-lab-runs", "attack-lab.json")
# The 13 classes are those of docs/v2/DETECTION_COVERAGE_MATRIX_RC4.md (names: TEXTS).
# One detector may cover several classes.
DETECTOR_CLASSES: dict[str, tuple[str, ...]] = {
    "single_source_flood": ("dos",),
    "udp_icmp_flood": ("dos",),
    "distributed_flood": ("ddos",),
    "portscan_behavior": ("port_scan",),
    "auth_abuse_rate": ("auth_abuse",),
    "dns_anomaly": ("dns_tunnel", "dga"),
    "beacon_periodicity": ("c2_beacon",),
    "outbound_volume": ("exfiltration",),
}
CLASSES = tuple(TEXTS["classes"])
LABEL_METHODS = {
    "independent_event_log": True,  # written by whoever caused or handled the event
    "schedule": False,  # says what was planned, not what happened
    "publisher_from_same_traffic": False,  # derived from the traffic that is evaluated
    "detector_output": False,
    "constructed": False,
    "none": False,
}
FIELDS: dict[str, type | tuple[type, ...]] = {
    "id": str, "version": str, "file": str, "sha256": str, "license": str, "origin": str,
    "environment": str, "unit": str, "timezone": str, "labelMethod": str, "labelledBy": list,
    "classMap": dict, "groupId": (str, type(None)), "captureId": (str, type(None)), "seenIn": list,
    "chosenByLooking": list, "use": str, "synthetic": bool, "permission": (str, type(None)),
}  # fmt: skip
TABLES = ("events", "normal", "signals", "alerts", "visibility")
VISIBILITY = ("ok", "one_way", "lost", "capacity")
Row = dict[str, Any]


# --------------------------------------------------------------------------------------- acceptance
def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_problems(manifest: Any) -> list[str]:
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        return ["schema"]
    if set(manifest) != {"schema", "sources"} or not isinstance(manifest["sources"], list):
        return ["manifest_fields"]
    out = []
    for at, source in enumerate(manifest["sources"]):
        if not isinstance(source, dict) or set(source) != set(FIELDS):
            out.append(f"source_{at}:fields")
            continue
        out += [f"source_{at}:{k}" for k, kind in FIELDS.items() if not isinstance(source[k], kind)]
        if source["labelMethod"] not in LABEL_METHODS:
            out.append(f"source_{at}:labelMethod")
        if source["use"] not in ("development", "evaluation"):
            out.append(f"source_{at}:use")
        if source["timezone"] != "UTC":
            out.append(f"source_{at}:timezone")
        mapped = source["classMap"]
        if isinstance(mapped, dict) and not set(mapped.values()) <= {*CLASSES, None}:
            out.append(f"source_{at}:classMap")
    names = [s["id"] for s in manifest["sources"] if isinstance(s, dict) and "id" in s]
    return out + (["duplicate_source_id"] if len(names) != len(set(map(str, names))) else [])


def refuse_evaluation_data(path: Path) -> None:
    """Preregistered lab material is never an input."""
    path = Path(path).resolve()
    for folder in (path, *path.parents):
        if folder.name in LAB_MARKERS or any((folder / m).exists() for m in LAB_MARKERS):
            raise PermissionError("preregistered evaluation data is not an input")


def reserved(source: Row) -> bool:
    """By name only: nothing of a reserved recording is opened to find out."""
    text = " ".join(str(source[k]) for k in ("id", "origin", "file", "captureId"))
    return any(name in text for name in RESERVED)


def cross_problems(sources: Sequence[Row], spans: Mapping[str, tuple[float, float]]) -> list[Row]:
    """The same material, or one capture, on two sides or in two groups."""
    out: list[Row] = []

    def add(kind: str, a: Row, b: Row) -> None:
        out.append({"problem": kind, "sources": sorted([a["id"], b["id"]])})

    for i, a in enumerate(sources):
        for b in sources[i + 1 :]:
            if a["sha256"] == b["sha256"]:
                add("same_file_twice", a, b)
            capture = a["captureId"] is not None and a["captureId"] == b["captureId"]
            group = a["groupId"] is not None and a["groupId"] == b["groupId"]
            if capture and not group:
                add("one_capture_in_two_groups", a, b)
            if (capture or group) and a["use"] != b["use"]:
                add("development_and_evaluation_share_a_group", a, b)
            x, y = spans.get(a["id"]), spans.get(b["id"])
            place = a["environment"] == b["environment"] and not group
            if x and y and place and x[0] < y[1] and y[0] < x[1]:
                add("overlapping_time_in_one_environment", a, b)
    return out


def table_problems(table: Any, source: Row) -> list[str]:
    """Structure first; then labels that contradict each other."""
    if not isinstance(table, dict) or set(table) != {"observed", *TABLES}:
        return ["table_fields"]
    out = set[str]()

    def span(row: Any, *names: str) -> bool:
        values: list[Any] = [row.get(n) for n in names] if isinstance(row, dict) else [None]
        good = all(type(v) in (int, float) and math.isfinite(v) for v in values)
        return good and values == sorted(values)

    if not span(table["observed"], "start", "end"):
        out.add("observed_time")
    for name in TABLES:
        if not isinstance(table[name], list):
            return sorted({*out, f"{name}_not_a_list"})
        if not all(span(row, "start", "end") for row in table[name]):
            out.add(f"{name}_time")
    for name in ("events", "signals", "alerts"):
        ids = [row.get("id") if isinstance(row, dict) else None for row in table[name]]
        if None in ids or len(ids) != len(set(map(str, ids))):
            out.add(f"{name}_id")
    if out:
        return sorted(out)
    if any(r.get("state") not in VISIBILITY for r in table["visibility"]):
        out.add("visibility_state")
    for name in ("signals", "alerts"):
        if any(r.get("detector") not in DETECTOR_CLASSES for r in table[name]):
            out.add(f"{name}_detector")
    if any(r.get("direction") not in ("both", "one_way", "unknown") for r in table["alerts"]):
        out.add("alerts_direction")
    known = source["classMap"]
    for event in table["events"]:
        if event.get("status") not in ("confirmed", "uncertain"):
            out.add("events_status")
        elif event.get("label") not in known:
            out.add("events_label")
    if out:
        return sorted(out)
    sure = [e for e in table["events"] if e["status"] == "confirmed"]
    if any(_touch(e, n) for e in sure for n in table["normal"]):
        out.add("label_contradiction_event_in_normal_time")
    return sorted(out)


def rate_blockers(source: Row, plan: Row, code: str) -> list[str]:
    """Every reason why this source may not give a rate. An empty list is the only yes."""
    checks = {
        "invented_input": source["synthetic"],
        "development_input": source["use"] != "evaluation",
        "already_seen": bool(source["seenIn"]),
        "rule_chosen_on_this_input": bool(source["chosenByLooking"]),
        "label_not_independent": not LABEL_METHODS[source["labelMethod"]],
        "label_from_an_evaluated_detector": bool(set(source["labelledBy"]) & set(DETECTOR_CLASSES)),
        "independence_unknown": source["groupId"] is None,
        "licence_not_recorded": not source["license"] or source["license"] == "unknown",
        "no_permission_for_this_evaluation": not source["permission"],
        "plan_is_a_draft": plan["status"] != "APPROVED" or not plan["approvalReference"],
        "plan_belongs_to_other_code": plan["codeSha256"] != code,
    }
    return [name for name, bad in checks.items() if bad]


# ----------------------------------------------------------------------------------------- matching
def _touch(a: Row, b: Row, slack: float = 0.0) -> bool:
    return bool(a["start"] - slack <= b["end"] and b["start"] <= a["end"] + slack)


def _inside(row: Row, spans: Iterable[Row]) -> bool:
    return any(s["start"] <= row["start"] and row["end"] <= s["end"] for s in spans)


def _merged(spans: Iterable[Row]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for lo, hi in sorted((s["start"], s["end"]) for s in spans):
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def seconds(spans: Iterable[Row], within: Iterable[Row] | None = None) -> float:
    """Length of the union, optionally only where ``within`` also holds."""
    a = _merged(spans)
    if within is None:
        return round(sum(hi - lo for lo, hi in a), 6)
    b, total, i, j = _merged(within), 0.0, 0, 0
    while i < len(a) and j < len(b):
        total += max(0.0, min(a[i][1], b[j][1]) - max(a[i][0], b[j][0]))
        if a[i][1] <= b[j][1]:
            i += 1
        else:
            j += 1
    return round(total, 6)


def _order(row: Row) -> tuple[float, float, str]:
    return row["start"], row["end"], str(row["id"])


def match(alerts: Sequence[Row], events: Sequence[Row], slack: float) -> dict[str, str]:
    """Alert id to event id: as many pairs as possible, the same for any input order."""
    alerts, events = sorted(alerts, key=_order), sorted(events, key=_order)
    fits: dict[str, list[str]] = {}
    for event in events:
        fits[event["id"]] = [
            a["id"]
            for a in alerts
            if event["class"] in DETECTOR_CLASSES[a["detector"]] and _touch(a, event, slack)
        ]
    given: dict[str, str] = {}

    def place(first: str) -> None:
        # Breadth first over alternating pairs, so a long run of events needs no recursion.
        came, queue = {first: ("", "")}, [first]
        for event in queue:
            for alert in fits[event]:
                other = given.get(alert)
                if other is None:
                    while event:
                        before, freed = came[event]
                        given[alert] = event
                        event, alert = before, freed
                    return
                if other not in came:
                    came[other] = (event, alert)
                    queue.append(other)

    for event in events:
        place(event["id"])
    return given


def missed_because(event: Row, table: Row, slack: float) -> str:
    """What is known about an event without its own alert. Never removes it from a count."""

    def mine(rows: Iterable[Row], wide: float) -> list[Row]:
        fits = [r for r in rows if event["class"] in DETECTOR_CLASSES[r["detector"]]]
        return sorted((r for r in fits if _touch(r, event, wide)), key=_order)

    if mine(table["alerts"], slack):
        return "covered_by_an_alert_credited_to_another_event"
    if held := mine(table["signals"], 0):
        return f"signal_without_alert:{held[0].get('decision')}"
    length = event["end"] - event["start"]
    names = {"lost": "visibility_lost", "capacity": "capacity_loss", "one_way": "one_way"}
    for state, name in names.items():
        rows = [v for v in table["visibility"] if v["state"] == state and _touch(v, event)]
        if rows:
            return name if seconds([event], rows) >= length else f"no_signal_partly_{name}"
    fine = [v for v in table["visibility"] if v["state"] == "ok" and _touch(v, event)]
    if not fine or seconds([event], fine) < length:
        return "visibility_not_measured"
    return "no_signal"


def _rate(top: float, bottom: float, digits: int = 4) -> tuple[float | None, str | None]:
    return (round(top / bottom, digits), None) if bottom else (None, "zero_denominator")


def arithmetic(cells: Sequence[Row], normal: float) -> Row:
    if not all(c["supported"] for c in cells):
        empty = dict.fromkeys(("precision", "recall", "f1", "falseAlarmsPerNormalHour"))
        return empty | {"reasons": dict.fromkeys(empty, "class_not_supported")}
    tp, fp, fn = (sum(c[k] for c in cells) for k in ("tp", "fp", "fn"))
    precision, p_why = _rate(tp, tp + fp)
    recall, r_why = _rate(tp, tp + fn)
    f1, f_why = _rate(2 * tp, 2 * tp + fp + fn)
    hourly, h_why = _rate(sum(c["fpInNormalTime"] for c in cells), normal / 3600)
    why = {"precision": p_why, "recall": r_why, "f1": f_why, "falseAlarmsPerNormalHour": h_why}
    return {
        "precision": precision, "recall": recall, "f1": f1, "falseAlarmsPerNormalHour": hourly,
        "trueNegatives": None, "prAuc": None, "rocAuc": None,
        "reasons": {k: v for k, v in why.items() if v}
        | {"trueNegatives": "events_have_no_negative_unit"}
        | dict.fromkeys(("prAuc", "rocAuc"), "no_score"),
    }  # fmt: skip


def evaluate(table: Row, source: Row, slack: float) -> Row:
    """Counts of one accepted source; no rate is decided here."""
    events = [e | {"class": source["classMap"][e["label"]]} for e in table["events"]]
    sure = [e for e in events if e["status"] == "confirmed" and e["class"] is not None]
    unsure = [e for e in events if e["status"] == "uncertain"]
    given = match(table["alerts"], sure, slack)
    by_id = {e["id"]: e for e in sure}
    found = {event: alert for alert, event in given.items()}
    ok = [v for v in table["visibility"] if v["state"] == "ok"]
    normal_seen = seconds(table["normal"], ok)
    periods = sum(seconds([n], ok) > 0 for n in table["normal"])

    verdicts: dict[str, str] = {}
    for alert in table["alerts"]:
        touched = [e for e in sure if _touch(alert, e, slack)]
        if alert["id"] in given:
            verdicts[alert["id"]] = "hit"
        elif any(e["class"] in DETECTOR_CLASSES[alert["detector"]] for e in touched):
            verdicts[alert["id"]] = "repeat_notice"
        elif any(_touch(alert, e, slack) for e in unsure):
            verdicts[alert["id"]] = "uncertain_label"
        elif touched:
            verdicts[alert["id"]] = "other_class"
        elif _inside(alert, table["normal"]):
            verdicts[alert["id"]] = "in_normal_time"
        else:
            verdicts[alert["id"]] = "unlabelled_time"

    per_class: Row = {}
    for name in CLASSES:
        detectors = [d for d, covers in DETECTOR_CLASSES.items() if name in covers]
        mine = [e for e in sure if e["class"] == name]
        raised = [a for a in table["alerts"] if a["detector"] in detectors]
        if not mine and not raised:
            continue
        kinds = Counter(verdicts[a["id"]] for a in raised)
        hits = [e for e in mine if e["id"] in found]
        gone = [e for e in mine if e["id"] not in found]
        # A detector of two classes: its alert is a hit only for the class of the event it matched.
        elsewhere = sum(by_id[given[a["id"]]]["class"] != name for a in raised if a["id"] in given)
        decided = {a["id"]: a.get("decidedAt") for a in raised}
        delays = sorted(
            round(when - e["start"], 6)
            for e in hits
            if (when := decided[found[e["id"]]]) is not None
        )
        why = Counter(missed_because(e, table, slack) for e in gone)
        per_class[name] = {
            "detectors": detectors, "events": len(mine), "alerts": len(raised),
            "signals": sum(s["detector"] in detectors for s in table["signals"]),
            "tp": len(hits), "fn": len(gone), "fp": kinds["in_normal_time"] + kinds["other_class"],
            "fpInNormalTime": kinds["in_normal_time"], "fpOtherClass": kinds["other_class"],
            "repeatNotices": kinds["repeat_notice"], "hitsForAnotherClass": elsewhere,
            "alertsOnUncertainLabels": kinds["uncertain_label"],
            "alertsInUnlabelledTime": kinds["unlabelled_time"],
            "missedBecause": dict(sorted(why.items())),
            "alertsWithoutBothDirections": sum(a["direction"] != "both" for a in raised),
            "delaySeconds": {
                "measured": len(delays), "notMeasured": len(hits) - len(delays),
                "median": statistics.median(delays) if delays else None,
                "max": delays[-1] if delays else None,
            },
            "supported": bool(detectors),
        }  # fmt: skip
    observed = [table["observed"]]
    whole = seconds(observed)
    measured = seconds(observed, table["visibility"])
    decisions = Counter(str(s.get("decision")) for s in table["signals"])
    return {
        "signals": len(table["signals"]), "alerts": len(table["alerts"]),
        "normalPeriodsSeen": periods,
        "decisions": dict(sorted(decisions.items())),
        "events": {
            "confirmed": len(sure), "uncertain": len(unsure),
            "outOfScope": sum(e["class"] is None for e in events if e["status"] == "confirmed"),
        },
        "alertVerdicts": dict(sorted(Counter(verdicts.values()).items())),
        "time": {
            "observedSeconds": whole,
            "labelledNormalSeconds": seconds(table["normal"]), "normalSecondsSeen": normal_seen,
            "eventSeconds": seconds(sure),
            "unlabelledSeconds": round(whole - seconds(observed, [*table["normal"], *events]), 6),
            "visibility": {
                s: seconds([v for v in table["visibility"] if v["state"] == s]) for s in VISIBILITY
            },
            "visibilityNotMeasuredSeconds": round(whole - measured, 6),
            "coverage": _rate(seconds(observed, ok), whole)[0],
        },
        "perClass": per_class,
    }  # fmt: skip


# --------------------------------------------------------------------------------------- the report
def code_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def pooled(rows: Sequence[Row]) -> tuple[Row, Row]:
    """Rates over the sources that may give one, and what the sample still lacks.

    The unit is an event or a labelled normal period, never a window. Spread is shown per group;
    windows or repeats of one group are not independent trials.
    """
    out: Row = {}
    lacking: Row = {}
    groups = sorted({r["group"] for r in rows})
    periods = sum(r["counts"]["normalPeriodsSeen"] for r in rows)

    def cells(name: str, some: Iterable[Row]) -> tuple[list[Row], float]:
        some = list(some)
        held = [r["counts"]["perClass"].get(name) for r in some]
        normal = sum(r["counts"]["time"]["normalSecondsSeen"] for r in some)
        return [c for c in held if c], normal

    for name in CLASSES:
        mine, normal = cells(name, rows)
        events = sum(c["events"] for c in mine)
        have = {
            "min_positive_units": events,
            "min_negative_units": periods,
            "min_independent_captures": len(groups),
        }
        short = [f"{k}_{n}_of_{METRIC_GATE[k]}" for k, n in have.items() if n < METRIC_GATE[k]]
        lacking[name] = short
        out[name] = None
        if not short:
            per = {g: cells(name, (r for r in rows if r["group"] == g)) for g in groups}
            out[name] = arithmetic(mine, normal) | {
                "perGroup": {g: arithmetic(c, n) if c else None for g, (c, n) in per.items()}
            }
    return out, lacking


def run(manifest_path: Path, plan: Row) -> Row:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    wrong = manifest_problems(manifest)
    code = code_sha256()
    result: Row = {
        "schema": SCHEMA + "-result", "codeSha256": code, "planStatus": plan["status"],
        "toleranceSeconds": plan["toleranceSeconds"], "manifestProblems": wrong,
        "sources": [], "crossProblems": [], "rates": None, "rateReasons": [],
    }  # fmt: skip
    if wrong:
        result["rateReasons"] = ["manifest_rejected"]
        return result
    tables: dict[str, Row] = {}
    rows: dict[str, Row] = {}
    for source in manifest["sources"]:
        problems = []
        path = manifest_path.parent / source["file"]
        if reserved(source):
            problems = ["reserved_recording_not_opened"]
        elif path.suffix != ".json":
            problems = ["not_a_json_table"]
        elif not path.is_file():
            problems = ["file_missing"]
        elif path.stat().st_size > MAX_BYTES:
            problems = ["file_too_large"]
        else:
            refuse_evaluation_data(path)
            if digest(path) != source["sha256"]:
                problems = ["sha256_mismatch"]
            else:
                try:
                    table = json.loads(path.read_text(encoding="utf-8"))
                except ValueError:
                    problems = ["corrupt_json"]
                else:
                    problems = table_problems(table, source)
                    if not problems:
                        tables[source["id"]] = table
        rows[source["id"]] = {
            "id": source["id"], "version": source["version"], "sha256": source["sha256"],
            "label": "TEST / OFFLINE" if source["synthetic"] else "OFFLINE",
            "use": source["use"], "labelMethod": source["labelMethod"], "group": source["groupId"],
            "independence": "unknown" if source["groupId"] is None else "group_declared",
            "accepted": not problems, "problems": problems,
            "rateBlockers": rate_blockers(source, plan, code), "counts": None,
        }  # fmt: skip
    spans = {k: (t["observed"]["start"], t["observed"]["end"]) for k, t in tables.items()}
    result["crossProblems"] = cross_problems(manifest["sources"], spans)
    mixed = {name for p in result["crossProblems"] for name in p["sources"]}
    for source in manifest["sources"]:
        row = rows[source["id"]]
        if source["id"] in mixed:
            row["rateBlockers"].append("shares_material_with_another_source")
        if row["accepted"]:
            counts = evaluate(tables[source["id"]], source, plan["toleranceSeconds"])
            row["counts"] = counts
            if source["synthetic"]:
                normal = counts["time"]["normalSecondsSeen"]
                row["testArithmetic"] = {
                    name: arithmetic([c], normal) for name, c in counts["perClass"].items()
                }
    result["sources"] = list(rows.values())
    fit = [r for r in rows.values() if r["accepted"] and not r["rateBlockers"]]
    if fit:
        result["rates"], result["sampleShortfall"] = pooled(fit)
    else:
        result["rateReasons"] = sorted({b for r in rows.values() for b in r["rateBlockers"]}) or [
            "no_source"
        ]
    return result


def summary(result: Row) -> str:
    """A short text for people. It repeats counts; it never turns them into a success rate."""
    say = TEXTS
    lines = [say["title"], ""]
    if result["manifestProblems"]:
        lines += [say["rejected"].format(", ".join(result["manifestProblems"])), ""]
    lines += [
        "- " + say["rates"].format(say["ratesYes" if result["rates"] else "ratesNo"]),
        "- " + say["reasons"].format(", ".join(result["rateReasons"]) or "-"),
        "- " + say["plan"].format(result["planStatus"], result["toleranceSeconds"]),
        "- " + say["test"],
        "",
        say["head"],
        "|" + "---|" * 10,
    ]
    for row in result["sources"]:
        c, cells = row["counts"], ["-"] * 7
        if c:
            cover = c["time"]["coverage"]
            total = [sum(x[k] for x in c["perClass"].values()) for k in ("tp", "fn", "fp")]
            cells = [*map(str, (c["signals"], c["alerts"], c["events"]["confirmed"], *total))]
            cells.append(say["notMeasured"] if cover is None else f"{cover:.1%}")
        accepted = say["yes"] if row["accepted"] else say["no"].format(", ".join(row["problems"]))
        lines.append("| " + " | ".join([row["id"], row["label"], accepted, *cells]) + " |")
    for p in result["crossProblems"]:
        lines += ["", say["overlap"].format(p["problem"], ", ".join(p["sources"]))]
    return "\n".join(lines) + "\n"


def main(manifest: Path, folder: Path, plan_path: Path = PLAN) -> Row:
    began = time.perf_counter()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    result = run(manifest, plan)
    stable = json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True)
    # Cost is kept outside the digest: two runs on one input must give the same digest.
    whole = {
        "stableSha256": hashlib.sha256(stable.encode()).hexdigest(),
        "cost": {"seconds": round(time.perf_counter() - began, 3)},
        "result": result,
    }
    folder.mkdir(parents=True)
    text = json.dumps(whole, ensure_ascii=False, indent=1) + "\n"
    (folder / "result.json").write_text(text, encoding="utf-8", newline="\n")
    (folder / "summary.md").write_text(summary(result), encoding="utf-8", newline="\n")
    return whole


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit(__doc__)
    done = main(*map(Path, sys.argv[1:]))
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print(summary(done["result"]))
    print("stable", done["stableSha256"])
    raise SystemExit(2 if done["result"]["manifestProblems"] else 0)
