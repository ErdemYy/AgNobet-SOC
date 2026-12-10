"""Phase 4A: one real offline unified run (lab fixture) through both engines; prints a redacted summary."""
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "deploy" / "professional-live"))
import ids_engines as ie  # noqa: E402
from soc_engine import LocalSocStore  # noqa: E402
from test_soc_engine_and_api import _make_users  # noqa: E402

with tempfile.TemporaryDirectory() as td:
    tmp = Path(td)
    health = ie.health()
    store = LocalSocStore(tmp / "profile", tmp / "root", _make_users())
    out = ie.analyze_offline(ie.fixture_pcap(tmp), store.engine_runs_dir, origin="lab_simulation",
                             classification="lab_fixture", display_name=ie.FIXTURE_NAME, require_zeek=True, state_dir=tmp)
    manifest = json.loads((Path(out["run_dir"]) / "manifest.json").read_text(encoding="utf-8"))
    added = store.add_run(out["run_dir"])
    again = ie.analyze_offline(ie.fixture_pcap(tmp / "b"), store.engine_runs_dir, origin="lab_simulation",
                               classification="lab_fixture", state_dir=tmp)
    summary = next(r for r in store.unified_summary()["runs"] if r["run_id"] == out["run_id"])
    sensors = {s["name"]: {"engine_version": s.get("engine_version"), "status": s.get("status"),
                           "observation_count": s.get("observation_count")} for s in store.sensors_by_id.values()}
    keep = ("version", "status", "platform", "duration_s", "peak_memory_mib", "memory_limit_mib", "cpu_usage_usec",
            "oom_kill", "exit_code", "binary_sha256", "image_manifest_digest", "error_code")
    engines = {k: {f: v.get(f) for f in keep if f in v} for k, v in manifest.get("engines", {}).items()}
    print(json.dumps({
        "health": {k: {"state": v["state"], "reason": v["reason"]} for k, v in health["engines"].items()},
        "run_id": out["run_id"], "pcap_sha256": manifest.get("pcap_sha256"), "engines": engines,
        "unified": manifest.get("unified"), "added_events": added.get("added_events"),
        "second_submit_duplicate": again["duplicate"], "summary": summary, "sensors": sensors,
    }, indent=2, default=str))
