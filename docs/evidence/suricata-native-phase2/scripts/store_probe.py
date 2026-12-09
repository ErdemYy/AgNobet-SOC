import json, shutil, sys, tempfile, uuid
from pathlib import Path
APP = Path(r"%USERPROFILE%\Documents\AgNobet\deploy\professional-live"); sys.path.insert(0, str(APP))
from soc_engine import LocalSocStore, LIVE_ORIGINS
from test_soc_engine_and_api import _make_users
win = Path(sys.argv[1])
def store(with_win):
    tmp = Path(tempfile.mkdtemp(prefix="agn-probe-")); root = tmp / "root"; (root / "ids_runs").mkdir(parents=True)
    # the store reads static assets relative to root? copy nothing else; reuse APP for non-run assets is not needed
    if with_win:
        rid = str(uuid.uuid5(uuid.NAMESPACE_URL, "agnobet:probe:windows-native-suricata"))
        rd = root / "ids_runs" / rid.replace("-", ""); (rd / "suricata").mkdir(parents=True)
        shutil.copy(win, rd / "suricata" / "eve.json")
        (rd / "manifest.json").write_text(json.dumps({"run_id": rid, "origin": "lab_simulation", "classification": "lab_fixture",
            "pcap": {"display_name": "agnobet-lab-fixture.pcap", "sha256": "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c"},
            "engines": {"suricata": {"version": "8.0.8", "status": "succeeded"}, "zeek": {"status": "not_run"}},
            "ruleset": "agnobet-local-fixture-v1@sha256:502d69d60071", "analyzed_at": "2026-12-09T18:00:00Z", "started_at": "2026-12-09T18:00:00Z"}))
    return LocalSocStore(tmp / "profile", root, _make_users())
a, b = store(False), store(True)
for name, s in (("baseline", a), ("with_windows_run", b)):
    alerts = [x for x in s.signals if x["rule"].startswith("suricata_sid_")]
    print(name, "runs", len(s.runs), "events", len(s.events), "signals", len(s.signals), "sid_signals", len(alerts),
          "incidents", len(s.incidents_by_id), "origins", sorted({e["origin"] for e in s.events}),
          "live-origin events", sum(e["origin"] in LIVE_ORIGINS for e in s.events))
new_sigs = [x for x in b.signals if x["id"] not in {y["id"] for y in a.signals}]
print("new signals:", [(x["rule"], x["src_ip"], x["origin"], x["evidence_count"]) for x in new_sigs])
new_inc = [i for i in b.incidents_by_id.values() if i["id"] not in a.incidents_by_id]
print("new incidents:", len(new_inc))
chg = [i for i in b.incidents_by_id.values() if i["id"] in a.incidents_by_id and i["signal_count"] != a.incidents_by_id[i["id"]]["signal_count"]]
print("changed incidents:", [(i["id"][:8], a.incidents_by_id[i["id"]]["signal_count"], i["signal_count"], i["title_en"][:60]) for i in chg])
