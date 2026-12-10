"""Phase 4B: RAM/CPU measurement around one real unified run driven through the capture pipeline.

Input: the verified lab fixture only, written by a fake producer into the spool (no adapter, no capture).
Gates (unchanged, Phase 3C approval): available RAM >= 5.5 GiB before start, Docker Desktop not running.
Only the agnobet-zeek-9.0.2 distribution is terminated afterwards. Samples every 0.5 s:

* Windows available (GetPerformanceInfo), free+zero list and standby list (NtQuerySystemInformation 0x50),
  commit headroom, CPU busy %;
* vmmemWSL working set (tasklist), i.e. the WSL VM as Windows sees it.
"""
import csv
import ctypes as c
import json
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "deploy" / "professional-live"))
sys.path.append(str(REPO / "deploy" / "professor-demo"))
import capture_pipeline as cp  # noqa: E402
import ids_engines as ie  # noqa: E402
import windows_budget as wb  # noqa: E402
from soc_engine import LocalSocStore  # noqa: E402
from test_soc_engine_and_api import _make_users  # noqa: E402

GIB, PAGE = 1024**3, 4096
NO_WINDOW = 0x08000000


class SML(c.Structure):
    _fields_ = [("zero", c.c_size_t), ("free", c.c_size_t), ("modified", c.c_size_t), ("modnowrite", c.c_size_t),
                ("bad", c.c_size_t), ("standby", c.c_size_t * 8), ("repurposed", c.c_size_t * 8),
                ("modpf", c.c_size_t)]


def lists():
    s = SML()
    if c.windll.ntdll.NtQuerySystemInformation(0x50, c.byref(s), c.sizeof(s), None) != 0:
        return None, None
    return (s.zero + s.free) * PAGE, sum(s.standby) * PAGE


def vmmem_mib():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq vmmemWSL", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True, creationflags=NO_WINDOW).stdout
    if "vmmemWSL" not in out:
        return 0
    return int("".join(ch for ch in out.strip().split('","')[-1] if ch.isdigit())) // 1024


def docker_running():
    out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                         creationflags=NO_WINDOW).stdout.lower()
    return any(n in out for n in ("docker desktop.exe", "com.docker.backend.exe"))


samples, phase, stop = [], ["baseline"], threading.Event()


def cpu(prev, snap):
    try:
        return round(wb.cpu_between(prev, snap), 1)
    except wb.BudgetError:  # no elapsed CPU time between two very close samples
        return None


def sampler():
    prev = wb.snapshot(str(HERE))
    stop.wait(0.5)
    while not stop.is_set():
        snap = wb.snapshot(str(HERE))
        freezero, standby = lists()
        samples.append({"t": round(time.time(), 2), "phase": phase[0], "available_mib": snap.ram // 2**20,
                        "free_zero_mib": (freezero or 0) // 2**20, "standby_mib": (standby or 0) // 2**20,
                        "commit_headroom_mib": snap.commit // 2**20, "cpu_busy_pct": cpu(prev, snap),
                        "vmmem_wsl_mib": vmmem_mib()})
        prev = snap
        stop.wait(0.5)


class FakeProc:
    def poll(self):
        return None

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0


def main():
    first = wb.snapshot(str(HERE))
    if first.ram < int(5.5 * GIB) or docker_running():
        print(json.dumps({"status": "blocked", "available_gib": round(first.ram / GIB, 2),
                          "docker_running": docker_running()}))
        return 2
    t = threading.Thread(target=sampler, daemon=True)
    t.start()
    time.sleep(15)
    result = {}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        store = LocalSocStore(tmp / "profile", tmp / "root", _make_users())
        consents = cp.SpoolConsentStore(tmp / "c.json")
        adapter = {"id": "AGNOBET-VIRTUAL-LAB-LOOPBACK", "lab": True, "ready": True}
        _, created = consents.create({"interface": adapter["id"], "durationMinutes": 5, "scope": "phase 4b ram probe",
                                      "rawPcapToDisk": True, "quotaMiB": 64, "retentionHours": 1, "snaplen": 512,
                                      "acknowledgement": cp.ACKNOWLEDGEMENT}, {"id": "probe", "role": "admin"}, [adapter])
        consent = consents.redeem(created["token"], adapter["id"])
        pl = cp.CapturePipeline(tmp / "profile" / "pcap-spool", store.engine_runs_dir,
                                tmp / "profile" / "pcap-spool-ledger.jsonl", sink=store.add_run,
                                budget=lambda: wb.keep_running(wb.snapshot(str(tmp))), origin="lab_simulation",
                                classification="lab_fixture")
        pl.start(consent, adapter, popen=lambda *a, **k: FakeProc(), args_builder=lambda *a: ["fake-dumpcap"])
        raw = ie.fixture_pcap(tmp / "fx").read_bytes()
        (pl.dirs["incoming"] / "agnobet_00001_20261210120000.pcap").write_bytes(raw)
        phase[0] = "pipeline_run"
        t0 = time.perf_counter()
        pl.stop("probe_complete")
        pl.tick()
        result["pipeline_s"] = round(time.perf_counter() - t0, 3)
        result["finalize"] = pl.finalize()
        ledger = cp.Ledger(tmp / "profile" / "pcap-spool-ledger.jsonl").entries()
        analysis = next(e for e in ledger if e["event"] == "analysis")
        manifest = json.loads((store.engine_runs_dir / next(p.name for p in store.engine_runs_dir.iterdir())
                               / "manifest.json").read_text(encoding="utf-8"))
        keep = ("version", "status", "platform", "duration_s", "memory_peak_bytes", "memory_limit_mib",
                "cpu_usage_usec", "oom_kill", "pids_peak", "exit_code")
        result["engines"] = {k: {f: v.get(f) for f in keep if f in v} for k, v in manifest["engines"].items()}
        result["ledger_events"] = [e["event"] + (":" + e["status"] if e.get("status") else "")
                                   + (":" + e["reason"] if e.get("reason") else "") for e in ledger]
        result["analysis_status"] = analysis["status"]
        summary = next(r for r in store.unified_summary()["runs"] if r["run_id"] == analysis["run_id"])
        result["soc"] = {"records": summary["records"], "shared_flows": summary["shared_flows"],
                         "signals": summary["signals"]["total"], "incidents": summary["incidents"]}
    phase[0] = "after_run_vm_up"
    time.sleep(20)
    subprocess.run(["wsl.exe", "--terminate", "agnobet-zeek-9.0.2"], capture_output=True, creationflags=NO_WINDOW)
    phase[0] = "after_terminate"
    time.sleep(90)
    stop.set()
    t.join()
    with (HERE / "ram_samples.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(samples[0]))
        w.writeheader()
        w.writerows(samples)
    phases = {}
    for name in ("baseline", "pipeline_run", "after_run_vm_up", "after_terminate"):
        rows = [s for s in samples if s["phase"] == name]
        if rows:
            phases[name] = {k: {"min": min(v), "median": statistics.median(v), "max": max(v)}
                            for k in ("available_mib", "free_zero_mib", "standby_mib", "vmmem_wsl_mib",
                                      "commit_headroom_mib", "cpu_busy_pct")
                            if (v := [r[k] for r in rows if r[k] is not None])} | {"samples": len(rows)}
    tail = [s for s in samples if s["phase"] == "after_terminate"][-10:]
    result["phases"] = phases
    result["last_5s_after_terminate"] = {k: statistics.median(r[k] for r in tail)
                                         for k in ("available_mib", "vmmem_wsl_mib", "standby_mib")}
    result["gates"] = {"start_available_gib": round(first.ram / GIB, 2), "zeek_gate_gib": 5.5,
                       "host_reserve_gib": wb.HOST_RESERVE / GIB, "docker_running": False}
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
