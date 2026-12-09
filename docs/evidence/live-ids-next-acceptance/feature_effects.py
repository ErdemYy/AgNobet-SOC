"""Offline, descriptive effect of non-volume features on the fixed DDoS shadow score.

Nothing here selects a threshold or a rule. Threshold, score formula and 12-window frozen warm-up are
the accepted ones. The four Wi-Fi candidates are used only in part C, as constraints on a "volume-only"
explanation; no value is fitted to them.

A. Score decomposition per offline case: how much of each candidate's score comes from the packet-rate
   terms vs. the tuple-surge and protocol-drift terms.
B. Feature distributions and attack-vs-benign rank AUC (descriptive, in-sample on the existing
   acceptance cases, so not evidence of generalisation): protocol shares, source diversity,
   destination concentration, packets per flow, temporal continuity, baseline reliability.
C. Wi-Fi 30 min: which unrecorded baselines (median / p90 inbound pps) would make "packet rate alone"
   consistent with the recorded candidates; and how much non-volume score A4 would then need.

Run: python -I feature_effects.py  (reads address-free window rows only; writes feature-effects.json)
"""
import json
import math
import os
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ddos-false-positive"))
sys.path.insert(0, str(HERE.parents[2] / "deploy" / "professional-live"))

from cases import ctx, load, tgt  # noqa: E402
from ddos_relative_window import FIXED_DDOS_THRESHOLD as T, DdosShadowDetector, TargetBaseline  # noqa: E402

c, s = load()
ben28 = sorted(ctx(c["p1"], "Benign") + ctx(c["p2"], "Benign"), key=lambda r: r["start_utc"])
fr10 = tgt(s["Friday reference context"]["observations"], "target-10")
CASES = {
    "2018_HOIC": (ben28, ctx(c["p2"], "DDoS-HOIC"), True),
    "2018_LOIC_UDP": (ben28, ctx(c["p1"], "DDoS-LOIC-UDP"), True),
    "2017_Fri_DDoS": (fr10, tgt(s["Friday DDoS scenario context"]["observations"], "target-10"), True),
    "2017_Wed_DoS": (fr10, tgt(s["Wednesday DoS scenario context"]["observations"], "target-10"), True),
    "2018_Benign_28": (ben28[:60], ben28[60:], False),
}


def decompose(warm, ev):
    """Same frozen 12-window baseline as the detector; returns per-window score terms."""
    b = TargetBaseline()
    for w in warm[:12]:
        b.update(w, force_benign_warmup=True)
    b.frozen = True
    det = DdosShadowDetector(source="offline_replay", min_warmup=12, freeze_after_warmup=True)
    for w in warm[:12]:
        det.observe(w)
    out = []
    for w in ev:
        evt = det.observe(w)
        if evt is None or evt.get("score") is None:
            continue
        v = b.extract_relative(w)["values"]
        log_pps, _, p90, log_tup, _, tcp, udp, icmp, drift, dest, ppf = v
        terms = {"volume": 0.5 * max(0.0, log_pps) + 0.2 * math.log1p(max(0.0, p90)),
                 "tuples": 0.0 if log_tup is None else 0.3 * max(0.0, log_tup),
                 "protocolDrift": 0.5 * drift}
        total = round(sum(terms.values()), 4)
        assert abs(total - evt["score"]) < 1e-3, (total, evt["score"])
        out.append({"score": evt["score"], "terms": terms, "tcp": tcp, "udp": udp, "dest": dest, "ppf": ppf,
                    "sources": w.get("visibly_distinct_sources"), "tuples": w.get("distinct_inbound_tuples"),
                    "pps": w.get("packets_per_second", 0.0), "reliability": evt["dataQuality"]["baselineReliability"]})
    return out


def q(vals, p):
    vals = sorted(v for v in vals if v is not None)
    return None if not vals else round(vals[min(len(vals) - 1, int(round(p * (len(vals) - 1))))], 4)


def auc(pos, neg):
    """P(attack value > benign value); 0.5 = no separation. Ties count half."""
    pos, neg = [v for v in pos if v is not None], [v for v in neg if v is not None]
    if not pos or not neg:
        return None
    ordered = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    rank, i, rsum = 1, 0, 0.0
    while i < len(ordered):
        j = i
        while j < len(ordered) and ordered[j][0] == ordered[i][0]:
            j += 1
        avg = (rank + rank + (j - i) - 1) / 2
        rsum += avg * sum(1 for k in range(i, j) if ordered[k][1])
        rank += j - i
        i = j
    return round((rsum - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)), 4)


def runs(flags):
    out, cur = [], 0
    for f in flags:
        if f:
            cur += 1
        elif cur:
            out.append(cur)
            cur = 0
    if cur:
        out.append(cur)
    return out


R = {"threshold": T, "note": "descriptive only; no threshold or rule is chosen here", "A_decomposition": {},
     "B_features": {}, "C_wifi_volume_only": {}}
rows = {n: decompose(w, e) for n, (w, e, _) in CASES.items()}
FEATURES = {"pps": "pps", "tcpShare": "tcp", "udpShare": "udp", "visiblyDistinctSources": "sources",
            "distinctInboundTuples": "tuples", "packetsPerFlow": "ppf", "destinationFraction": "dest"}

for n, v in rows.items():
    cand = [r for r in v if r["score"] >= T]
    lengths = runs([r["score"] >= T for r in v])
    R["A_decomposition"][n] = {
        "evaluated": len(v), "candidates": len(cand),
        "candidatesPassingOnVolumeTermsAlone": sum(r["terms"]["volume"] >= T for r in cand),
        "candidatesNeedingTupleOrProtocolTerms": sum(r["terms"]["volume"] < T for r in cand),
        "meanTermShareInCandidates": {k: round(statistics.mean(r["terms"][k] / r["score"] for r in cand), 4) for k in
                                      ("volume", "tuples", "protocolDrift")} if cand else None,
        "continuity": {"episodes": len(lengths), "candidatesInRunsOf2plus": sum(x for x in lengths if x >= 2),
                       "candidatesInRunsOf3plus": sum(x for x in lengths if x >= 3), "longestRun": max(lengths, default=0)},
        "baselineReliability": sorted({r["reliability"] for r in v}),
    }
    R["B_features"][n] = {name: {"p10": q([r[k] for r in v], .1), "median": q([r[k] for r in v], .5), "p90": q([r[k] for r in v], .9)}
                          for name, k in FEATURES.items()}
benign = rows["2018_Benign_28"]
R["B_features"]["auc_vs_2018_Benign_28"] = {
    n: {name: auc([r[k] for r in rows[n]], [r[k] for r in benign]) for name, k in FEATURES.items()}
    for n in CASES if CASES[n][2]}

# C. Wi-Fi: recorded facts only (window packet counts, candidate flags, session max score).
pps_a4, pps_top_noncand, pps_a2, max_score = 13213 / 5, 5203 / 5, 37136 / 5, 3.8624


def vol(pps, med, p90):
    return 0.5 * max(0.0, math.log1p(pps) - math.log1p(med)) + 0.2 * math.log1p(pps / max(p90, 1.0))


grid, need = [], []
for med in [x / 4 for x in range(0, 2001)]:           # 0 .. 500 inbound pps
    for ratio in (1.0, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0):  # p90 / median
        p90 = max(med * ratio, med)
        ok = vol(pps_a4, med, p90) >= T and vol(pps_top_noncand, med, p90) < T and vol(pps_a2, med, p90) <= max_score + 1e-9
        if ok:
            grid.append((med, ratio))
        # Recorded facts that hold whatever the other terms are: score(A2) >= volume(A2) and
        # score(A2) <= session max. Under that, how much non-volume score must A4 have had?
        if vol(pps_a2, med, p90) <= max_score + 1e-9:
            need.append(max(0.0, T - vol(pps_a4, med, p90)))
meds = [g[0] for g in grid]
R["C_wifi_volume_only"] = {
    "constraints": "volume(A4) >= t, volume(top non-candidate) < t, volume(A2) <= recorded session max score",
    "feasible": bool(grid),
    "feasibleBaselineMedianInboundPps": [min(meds), max(meds)] if meds else None,
    "feasibleP90OverMedianRatios": sorted({g[1] for g in grid}),
    "minimumNonVolumeScoreA4Needed": round(min(need), 4) if need else None,
    "volumeGapA2minusA4Min": round(min(vol(pps_a2, m / 4, m / 4 * r) - vol(pps_a4, m / 4, m / 4 * r)
                                       for m in range(0, 2001) for r in (1.0, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0)), 4),
    "recordedMaxMinusThreshold": round(max_score - T, 4),
    "extraNonVolumeScoreA4NeedsAt": {f"median={m},p90={m * 2}": {
        "a4": round(max(0.0, T - vol(pps_a4, m, m * 2)), 4),
        "consistentWithRecordedMax": vol(pps_a2, m, m * 2) <= max_score + 1e-9} for m in (5, 10, 20, 30, 45, 60)},
    "context": "warm-up minute carried ~62 pps in both directions together; the inbound share was not recorded",
}

(HERE / "feature-effects.json").write_text(json.dumps(R, indent=1) + "\n", encoding="utf-8")
print(json.dumps(R, indent=1))
