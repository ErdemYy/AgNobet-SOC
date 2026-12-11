"""Faz 5B: computational comparison of the pre-registered DDoS configurations C0-C3 on EXISTING records only.

Reads the pre-registration (unchanged), the stored address-free window rows (cases.py) and the recorded 30-minute
Wi-Fi validation flags. Threshold, score formula and detector code are not changed. This is not an acceptance test:
the acceptance criteria need new independent benign sessions and attack data that do not exist yet.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
sys.path.insert(0, str(EVIDENCE / "ddos-false-positive"))
from cases import ctx, load, tgt  # noqa: E402
from ddos_relative_window import FIXED_DDOS_THRESHOLD as T  # noqa: E402
from ddos_relative_window import DdosShadowDetector

PRE = EVIDENCE / "threat-detection-phase5a" / "ddos-phase5b-preregistration.json"
pre = json.loads(PRE.read_text(encoding="utf-8"))
CONFIGS = pre["configurations"]
assert pre["frozenReference"]["threshold"] == T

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
W = Path(os.environ["LOCALAPPDATA"]) / "AgNobet/professional-soc-live/wifi-benign-30min-20261208/profile/validation"
wifi = json.loads(next(W.glob("*.json")).read_text(encoding="utf-8"))["detectors"]["ddos_relative_window"]["rows"]
WIFI_FLAGS = [r["falseAlarm"] for r in wifi]
WIFI_HOURS = 1799.68 / 3600


def candidates(warm, ev, warmup, freeze):
    if len(warm) < warmup:
        return None
    d = DdosShadowDetector(source="offline_replay", min_warmup=warmup, freeze_after_warmup=freeze)
    for w in warm[:warmup]:
        d.observe(w)
    out = []
    for w in ev:
        e = d.observe(w)
        if e is not None and e.get("score") is not None:
            out.append(e["score"] >= T)
    return out


def persist(flags, k):
    return [i >= k - 1 and all(flags[i - k + 1:i + 1]) for i in range(len(flags))]


def episodes(flags):
    n, prev = 0, False
    for f in flags:
        n += f and not prev
        prev = f
    return n


result = {"preregistrationSha256": hashlib.sha256(PRE.read_bytes()).hexdigest(), "threshold": T,
          "status": "computational_comparison_only_not_acceptance", "configs": {}}
for name, cfg in CONFIGS.items():
    row = {}
    for case, (warm, ev, attack) in CASES.items():
        flags = candidates(warm, ev, cfg["warmupWindows"], cfg["freezeAfterWarmup"])
        if flags is None:
            row[case] = {"status": "not_testable", "reason": f"only {len(warm)} benign warm-up windows, {cfg['warmupWindows']} needed"}
            continue
        raised = persist(flags, cfg["persistenceK"])
        row[case] = {"evaluated": len(raised), "raised": sum(raised), "rate": round(sum(raised) / len(raised), 4),
                     "episodes": episodes(raised), "kind": "attack_window_recall" if attack else "benign_window_fpr"}
    if cfg["warmupWindows"] == 12 and cfg["freezeAfterWarmup"]:
        wr = persist(WIFI_FLAGS, cfg["persistenceK"])
        row["wifi_30min"] = {"raised": sum(wr), "episodes": episodes(wr), "episodesPerHour": round(episodes(wr) / WIFI_HOURS, 2)}
    else:
        row["wifi_30min"] = {"status": "not_testable", "reason": "per-window features of the Wi-Fi session were not recorded; "
                                                                  "a different warm-up or adaptive baseline cannot be replayed"}
    result["configs"][name] = row

floor = {"2018_HOIC": "HOIC", "2018_LOIC_UDP": "LOIC-UDP", "2017_Fri_DDoS": "2017 Friday DDoS"}
c0 = result["configs"]["C0_current"]
check = {}
for name, row in result["configs"].items():
    if name == "C0_current":
        continue
    per = {}
    for case in floor:
        r = row[case]
        if "rate" not in r:
            per[case] = "not_testable"
        else:
            delta = round((r["rate"] - c0[case]["rate"]) * 100, 2)
            per[case] = {"deltaPercentagePoints": delta, "withinFloor": delta >= -2.0}
    check[name] = per
result["offlineRecallFloorCheck"] = check
result["note"] = ("Recall floor (pre-registered, 2 pp) is the only criterion computable on existing records. "
                  "FPR, false alarms per hour and effective-window criteria need new consented benign sessions.")
out = HERE / "ddos-c0-c3-comparison.json"
out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps(result, indent=1))
