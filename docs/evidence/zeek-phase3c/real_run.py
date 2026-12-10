"""Faz 3C: real Zeek 9.0.2 (WSL sandbox) + native Suricata 8.0.8 on the lab fixture; compare and check SOC chain."""
import json, subprocess, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "deploy" / "professional-live"), str(REPO / "deploy" / "professor-demo"),
                str(REPO / "apps" / "ingest" / "src"), str(REPO / "packages" / "schema" / "src")]
import wsl_zeek as wz  # noqa: E402
import windows_budget as wb  # noqa: E402
import soc_engine  # noqa: E402
from soc_engine import LIVE_ORIGINS, SENSOR_ZEEK_ID, LocalSocStore  # noqa: E402
from test_soc_engine_and_api import _make_users  # noqa: E402
from agnobet_ingest.fixture import write_fixture  # noqa: E402

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=False)
REF = REPO / "data" / "runs" / "596049a42fd34173b3c3377437254190" / "zeek"
GIB = 1024**3
report = {"started_at": datetime.now(timezone.utc).isoformat()}


def free():
    return round(wb.snapshot(OUT).ram / GIB, 3)


# 1) stop our distribution and wait until the WSL VM is gone, so "before WSL starts" is a real measurement
wz.terminate()
t0 = time.time()
while time.time() - t0 < 240:
    if "vmmemwsl" not in subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout.lower():
        break
    time.sleep(3)
report["vm_stopped_after_s"] = round(time.time() - t0, 1)
report["vm_still_running"] = "vmmemwsl" in subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True,
                                                          text=True).stdout.lower()
report["free_ram_gib_before_wsl"] = free()

pcap = OUT / "capture.pcap"
write_fixture(pcap)
root = OUT / "root"; (root / "ids_runs").mkdir(parents=True)
t = time.perf_counter()
run_dir = wz.analyze(pcap, root / "ids_runs", origin="lab_simulation", classification="lab_fixture",
                     display_name="agnobet-lab-fixture.pcap")
report["analyze_s"] = round(time.perf_counter() - t, 2)
report["free_ram_gib_after_run"] = free()
manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
report["manifest_engines"] = manifest["engines"]
report["origin"] = manifest.get("origin"); report["classification"] = manifest.get("classification")
report["pcap"] = manifest.get("pcap")

# 2) compare with the 14 Nov Zeek 9.0.1 reference
VOLATILE = {"uid", "fuid", "uids", "conn_uids"}


def records(path):
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            out.append({k: v for k, v in json.loads(line).items() if k not in VOLATILE})
    return out


zdir = run_dir / "zeek"
cmp = {}
for log in sorted({p.name for p in REF.glob("*.log")} | {p.name for p in zdir.glob("*.log")}):
    new = records(zdir / log) if (zdir / log).exists() else None
    old = records(REF / log) if (REF / log).exists() else None
    entry = {"ref_9_0_1": None if old is None else len(old), "new_9_0_2": None if new is None else len(new)}
    if new is not None and old is not None:
        canon = lambda r: json.dumps(r, sort_keys=True)  # noqa: E731
        entry["identical_records"] = len({canon(r) for r in new} & {canon(r) for r in old})
        nk = set().union(*map(set, new)) if new else set(); ok = set().union(*map(set, old)) if old else set()
        entry["fields_only_in_new"] = sorted(nk - ok); entry["fields_only_in_ref"] = sorted(ok - nk)
        diffs = []
        for a, b in zip(sorted(new, key=canon), sorted(old, key=canon)):
            d = {k: [b.get(k), a.get(k)] for k in set(a) | set(b) if a.get(k) != b.get(k)}
            if d:
                diffs.append(d)
        entry["differences_ref_vs_new"] = diffs[:5]
    cmp[log] = entry
report["comparison"] = cmp
key = {"conn.log": ("id.orig_h", "id.orig_p", "id.resp_h", "id.resp_p", "proto", "service", "conn_state",
                    "community_id"),
       "dns.log": ("query", "qtype_name", "rcode_name", "answers"), "http.log": ("method", "host", "uri", "status_code"),
       "ssh.log": ("client", "server", "version"), "ssl.log": ("server_name", "version", "established")}
report["records"] = {log: [{k: r.get(k) for k in fields} for r in records(zdir / log)]
                     for log, fields in key.items() if (zdir / log).exists()}

# 3) SOC: ingest, events, signals, incident evidence chain
store = LocalSocStore(OUT / "profile", root, _make_users())
run_id = manifest["run_id"]
events = [e for e in store.events if e["run_id"] == run_id]
zeek = [e for e in events if e["engine"] == "zeek"]
suri = [e for e in events if e["engine"] == "suricata"]
flows_z = {e["community_id"] for e in zeek if e["kind"] == "flow"}
flows_s = {e["community_id"] for e in suri if e["kind"] == "flow"}
sig = [s for s in store.signals if run_id in s.get("run_ids", [])]
incs = [i for i in store.incidents_by_id.values() if {s["id"] for s in i["signals"]} & {s["id"] for s in sig}]
report["soc"] = {
    "events_total": len(events), "zeek_events": len(zeek), "suricata_events": len(suri),
    "zeek_kinds": sorted({e["kind"] for e in zeek}), "origins": sorted({e["origin"] for e in events}),
    "any_live_origin": any(e["origin"] in LIVE_ORIGINS for e in events),
    "zeek_sensor_id_ok": all(e["provenance"]["sensor_id"] == SENSOR_ZEEK_ID for e in zeek),
    "zeek_flows": len(flows_z), "shared_community_ids_with_suricata": len(flows_z & flows_s),
    "run_record": {k: v for k, v in store.runs[run_id].items() if "zeek" in k or k in ("origin", "status")},
    "signals": sorted({s["rule"] for s in sig}), "incidents": len(incs),
    "evidence_chain": store.incident_evidence(incs[0]["id"])["chain"] if incs else None,
}
report["free_ram_gib_end"] = free()
(OUT / "report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
print(json.dumps(report, indent=1, default=str))
