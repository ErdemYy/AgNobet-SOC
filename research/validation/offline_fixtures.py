"""DETECT-02A. Feed the validation lab from records that already exist. Nothing is captured or sent.

Two inputs, kept apart by their label source:
- the DETECT-01A constructed scenarios (``constructed``: the generator is the label);
- the DETECT-01B CSE-CIC-IDS2018 evidence (``schedule_context``: development data).
Neither is an independent reference, so every rate stays null. The point is that the pipeline from
scenario to gated report runs end to end and is reproducible.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

from research.detection import flood_benchmark as fb
from research.validation.lab import (
    Ledger,
    Observation,
    ReferenceLabel,
    Scenario,
    ScenarioRegistry,
    Session,
    Visibility,
    report,
    sha256,
)

REPO = Path(__file__).resolve().parents[2]
CIC2018_EVIDENCE = REPO / "docs/evidence/detect-01b/cic2018-eval.json"
CIC2018_GROUP = "cse-cic-ids2018/2018-02-21"
SYNTHETIC_GROUP = "synthetic/detect-01a-constructor"
DETECTORS = {"dos": ("single_source_flood",), "ddos": ("distributed_flood",)}


def _kind(label: str | None) -> tuple[str, str | None]:
    if label in ("dos", "ddos"):
        return "attack", label
    if label == "ambiguous":
        return "ambiguous", None
    return "negative_control", None


def _observation(
    out: dict[str, Any], decision_time: float, seconds: float | None = None
) -> Observation:
    disposition = out["disposition"]
    cls = out.get("flood_class")
    return Observation(
        disposition=disposition,
        observed_class=None if cls in (None, "none") else cls,
        detectors=tuple(out.get("detectors", ())),
        first_decision_time=decision_time if disposition == "candidate" else None,
        processing_seconds=seconds,
    )


def synthetic(registry: ScenarioRegistry, ledger: Ledger, *, timed: bool = False) -> None:
    mods = fb.load_live()
    snaplen = int(mods["live_ids"].SNAPLEN)
    for sc in fb.scenarios(mods["ids_testkit"]):
        kind, cls = _kind(sc.label)
        registry.register(
            Scenario(
                id=f"synthetic.{sc.name}",
                version=1,
                kind=kind,  # type: ignore[arg-type]
                expected_class=cls,
                expected_detectors=DETECTORS.get(cls or "", ()),
                required_coverage="unknown",
                description=sc.note,
            )
        )
        began = time.perf_counter()
        row = fb.run_scenario(mods, sc)
        seconds = time.perf_counter() - began if timed else None
        reference = ReferenceLabel(
            source="constructed",
            label_class=cls,
            onset=fb.T0 if cls else None,
            reference_sha256=sha256(
                {"scenario": sc.name, "label": sc.label, "input": row["inputSha256"]}
            ),
            capture_group=SYNTHETIC_GROUP,
        )
        visibility = Visibility(coverage=sc.coverage, snaplen=snaplen)
        window_end = fb.T0 + mods["live_ids"].SingleSourceFlood.seconds
        for mechanism in ("v1", "shadow"):
            ledger.append(
                Session(
                    scenario_id=f"synthetic.{sc.name}",
                    scenario_version=1,
                    mechanism=mechanism,
                    reference=reference,
                    visibility=visibility,
                    # ``timed`` keeps offline wall time; it is never a live latency.
                    observation=_observation(row[mechanism], window_end, seconds),
                    input_sha256=row["inputSha256"],
                )
            )


def cic2018(registry: ScenarioRegistry, ledger: Ledger, path: Path = CIC2018_EVIDENCE) -> None:
    raw = path.read_bytes()
    evidence_sha = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw)
    for context in sorted({u["context"] for u in data["units"]}):
        label = "ddos" if context.startswith("DDoS") else "benign"
        kind, cls = _kind(label)
        registry.register(
            Scenario(
                id=f"cic2018.{context}",
                version=1,
                kind=kind,  # type: ignore[arg-type]
                expected_class=cls,
                expected_detectors=DETECTORS.get(cls or "", ()),
                required_coverage="unknown",
                description="CSE-CIC-IDS2018 21 Feb, schedule context; development data",
            )
        )
    for u in data["units"]:
        if u.get("status") == "not_reached":
            continue
        unit_class = "ddos" if u["context"].startswith("DDoS") else None
        unit_sha = hashlib.sha256(f"{evidence_sha}:{u['part']}:{u['start']}".encode()).hexdigest()
        reference = ReferenceLabel(
            source="schedule_context",
            label_class=unit_class,
            # The schedule gives an interval, not a per-unit onset: no latency.
            onset=None,
            reference_sha256=hashlib.sha256(f"{evidence_sha}:schedule".encode()).hexdigest(),
            capture_group=CIC2018_GROUP,
        )
        for mechanism, coverage in (
            ("v1", "both_directions"),
            ("shadow_both_directions", "both_directions"),
            ("shadow_unknown", "unknown"),
        ):
            ledger.append(
                Session(
                    scenario_id=f"cic2018.{u['context']}",
                    scenario_version=1,
                    mechanism=mechanism,
                    reference=reference,
                    visibility=Visibility(coverage=coverage, snaplen=65535),
                    observation=_observation(u[mechanism], u["start"] + 10.0),
                    input_sha256=unit_sha,
                )
            )


def build(
    *, with_synthetic: bool = True, with_cic2018: bool = True
) -> tuple[ScenarioRegistry, Ledger]:
    registry = ScenarioRegistry()
    ledger = Ledger(registry)
    if with_synthetic:
        synthetic(registry, ledger)
    if with_cic2018 and CIC2018_EVIDENCE.is_file():
        cic2018(registry, ledger)
    return registry, ledger


def run() -> dict[str, Any]:
    out: dict[str, Any] = {}
    _, syn = build(with_cic2018=False)
    out["synthetic"] = report(syn, ("v1", "shadow"))
    _, cic = build(with_synthetic=False)
    out["cic2018"] = report(cic, ("v1", "shadow_both_directions", "shadow_unknown"))
    # Untimed by default: wall time varies per run and would change the ledger head.
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(json.dumps(run(), indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
