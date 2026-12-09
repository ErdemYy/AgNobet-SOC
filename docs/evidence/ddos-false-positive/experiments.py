"""Offline DDoS false-positive hardening experiments. Threshold and scoring are unchanged."""
import json, os, sys
from pathlib import Path
from cases import load, ctx, tgt
from ddos_relative_window import DdosShadowDetector, FIXED_DDOS_THRESHOLD as T

c, s = load()
ben28 = sorted(ctx(c["p1"], "Benign") + ctx(c["p2"], "Benign"), key=lambda r: r["start_utc"])
fr10 = tgt(s["Friday reference context"]["observations"], "target-10")
CASES = {  # name: (warmup pool, evaluated rows, is_attack)
    "2018_HOIC": (ben28, ctx(c["p2"], "DDoS-HOIC"), True),
    "2018_LOIC_UDP": (ben28, ctx(c["p1"], "DDoS-LOIC-UDP"), True),
    "2017_Fri_DDoS": (fr10, tgt(s["Friday DDoS scenario context"]["observations"], "target-10"), True),
    "2017_Wed_DoS": (fr10, tgt(s["Wednesday DoS scenario context"]["observations"], "target-10"), True),
    "2018_Benign_28": (ben28[:60], ben28[60:], False),
}
W = Path(os.environ["LOCALAPPDATA"]) / "AgNobet/professional-soc-live/wifi-benign-30min-20261208/profile/validation"
wifi = json.loads(next(W.glob("*.json")).read_text(encoding="utf-8"))["detectors"]["ddos_relative_window"]["rows"]
WIFI_FLAGS = [r["falseAlarm"] for r in wifi]
WIFI_PKTS = [r["activity"] for r in wifi]
WIFI_HOURS = 1799.68 / 3600

def scores(warm, ev, *, warmup=12, freeze=True):
    if len(warm) < warmup:
        return None
    d = DdosShadowDetector(source="offline_replay", min_warmup=warmup, freeze_after_warmup=freeze)
    for w in warm[:warmup]:
        d.observe(w)
    out = []
    for w in ev:
        e = d.observe(w)
        if e is not None and e.get("score") is not None:
            out.append((e["score"], e["dataQuality"]["baselineReliability"], w))
    return out

def runs(flags, gap=0):
    """Episodes: runs of candidates; windows separated by <= gap non-candidates are merged."""
    eps, cur, quiet = [], None, 0
    for i, f in enumerate(flags):
        if f:
            if cur is not None and quiet <= gap:
                cur[1] = i
            else:
                cur = [i, i]; eps.append(cur)
            quiet = 0
        else:
            quiet += 1
    return eps

def persist(flags, k):
    """Online k-consecutive rule: window i raises only if windows i-k+1..i are all candidates."""
    return [i >= k - 1 and all(flags[i - k + 1:i + 1]) for i in range(len(flags))]

def first(flags):
    return next((i for i, f in enumerate(flags) if f), None)

R = {"threshold": T, "experiments": {}}
base = {n: scores(w, e) for n, (w, e, _) in CASES.items()}
F = {n: [sc >= T for sc, _, _ in v] for n, v in base.items()}

R["experiments"]["E0_reproduce"] = {n: {"evaluated": len(v), "candidates": sum(F[n]), "rate": round(sum(F[n]) / len(v), 4),
                                         "maxScore": max(sc for sc, _, _ in v)} for n, v in base.items()}
R["experiments"]["E0_reproduce"]["wifi_30min"] = {"evaluated": len(wifi), "candidates": sum(WIFI_FLAGS),
                                                   "perHour": round(sum(WIFI_FLAGS) / WIFI_HOURS, 2)}

e1 = {}
for gap in (0, 1, 2):
    row = {n: {"episodes": len(runs(F[n], gap)), "longest": max((b - a + 1 for a, b in runs(F[n], gap)), default=0)} for n in CASES}
    we = runs(WIFI_FLAGS, gap)
    row["wifi_30min"] = {"episodes": len(we), "perHour": round(len(we) / WIFI_HOURS, 2), "lengths": [b - a + 1 for a, b in we]}
    e1[f"gap{gap}"] = row
R["experiments"]["E1_candidate_merging"] = e1

e2 = {}
for k in (2, 3, 4):
    row = {}
    for n, (_, _, attack) in CASES.items():
        p = persist(F[n], k)
        row[n] = {"raised": sum(p), "rate": round(sum(p) / len(p), 4), "episodes": len(runs(p, 1)),
                  "firstRaisedWindow": first(p), "firstCandidateWindow": first(F[n])}
    wp = persist(WIFI_FLAGS, k)
    row["wifi_30min"] = {"raised": sum(wp), "episodes": len(runs(wp, 1)), "perHour": round(len(runs(wp, 1)) / WIFI_HOURS, 2)}
    e2[f"k{k}"] = row
R["experiments"]["E2_min_persistence"] = e2

# E3: data quality gate - abstain unless the baseline is "established" (>= 24 windows).
e3 = {"gate_on_12_window_warmup": {}, "warmup_24_established": {}}
for n, (w, e, _) in CASES.items():
    v = base[n]
    kept = [sc >= T for sc, rel, _ in v if rel == "established"]
    e3["gate_on_12_window_warmup"][n] = {"evaluated": len(kept), "candidates": sum(kept), "abstained": len(v) - len(kept)}
    v24 = scores(w, e, warmup=24)
    e3["warmup_24_established"][n] = ({"status": "not_testable", "reason": f"only {len(w)} benign warm-up windows"} if v24 is None else
        {"evaluated": len(v24), "candidates": sum(sc >= T for sc, _, _ in v24), "rate": round(sum(sc >= T for sc, _, _ in v24) / len(v24), 4),
         "maxScore": max(sc for sc, _, _ in v24)})
e3["wifi_30min"] = {"status": "not_testable", "reason": "live baseline froze after 12 windows; every evaluated window was warmup_minimal; per-window features were not recorded"}
R["experiments"]["E3_data_quality_gate"] = e3

# E4: normal-traffic drift - keep updating the baseline after warm-up (anti-contamination gate on).
e4 = {}
for n, (w, e, _) in CASES.items():
    pool = w if n != "2018_Benign_28" else w
    v = scores(pool, e, freeze=False)
    fl = [sc >= T for sc, _, _ in v]
    e4[n] = {"evaluated": len(v), "candidates": sum(fl), "rate": round(sum(fl) / len(v), 4), "maxScore": max(sc for sc, _, _ in v)}
e4["wifi_30min"] = {"status": "not_testable", "reason": "per-window protocol shares and tuple counts were not recorded"}
R["experiments"]["E4_adaptive_baseline"] = e4

# E5: absolute packet-rate floor equal to the smallest Wi-Fi candidate (diagnostic, not proposed).
floor_pps = min(p for p, f in zip(WIFI_PKTS, WIFI_FLAGS) if f) / 5
e5 = {"floor_pps": floor_pps}
for n in CASES:
    pps = [wd["packets_per_second"] for _, _, wd in base[n]]
    kept = [f and p >= floor_pps for f, p in zip(F[n], pps)]
    e5[n] = {"candidates": sum(F[n]), "candidatesAboveFloor": sum(kept), "recallLoss": round(1 - (sum(kept) / sum(F[n]) if sum(F[n]) else 1), 4),
             "attackPpsMedian": sorted(pps)[len(pps) // 2]}
e5["wifi_30min"] = {"candidatesAboveFloor": sum(WIFI_FLAGS), "note": "floor is defined by the Wi-Fi data itself; any floor that removes them is tuned on the same record"}
R["experiments"]["E5_absolute_rate_floor"] = e5

print(json.dumps(R, indent=1))
