"""Faz 5B: light, training-free domain-shift audit of the botnet flow features on EXISTING aligned CTU-13 rows.

For every agnobet-pcap-flow-v1 feature, a rank AUC (Mann-Whitney) is computed:
  * label AUC inside scenario 6 (Menti) and inside scenario 12 (NSIS): Botnet vs Normal,
  * domain AUC: Normal flows of scenario 6 vs Normal flows of scenario 12.
A feature is called "shift-robust candidate" only if it separates labels in BOTH scenarios in the SAME direction
(|AUC-0.5| >= 0.2) while the two benign populations stay similar (|domain AUC-0.5| <= 0.15). This is a screening
heuristic, not a model; no model is trained and the botnet detector stays blocked.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "deploy" / "professional-live"))
from pcap_features import FEATURES

ROOT = Path(os.environ["LOCALAPPDATA"]) / "AgNobet/professional-soc-live/abc-botnet-ddos-20261207/aligned_a"


def load(name):
    path = ROOT / f"{name}.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows, hashlib.sha256(path.read_bytes()).hexdigest()


def auc(pos, neg):
    """Rank AUC with ties counted half; P(pos > neg)."""
    if not pos or not neg:
        return None
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    rank_sum, i, n = 0.0, 0, len(allv)
    while i < n:
        j = i
        while j < n and allv[j][0] == allv[i][0]:
            j += 1
        mid = (i + j + 1) / 2
        rank_sum += mid * sum(1 for k in range(i, j) if allv[k][1])
        i = j
    return round((rank_sum - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)), 4)


def split(rows, idx):
    """Missing values (e.g. a rate on a zero-length flow) are left out and counted, never imputed."""
    bot = [r["values"][idx] for r in rows if r["label"] == "Botnet" and r["values"][idx] is not None]
    norm = [r["values"][idx] for r in rows if r["label"] == "Normal" and r["values"][idx] is not None]
    return bot, norm


s6, h6 = load("sc06-menti")
s12, h12 = load("sc12-nsis")
out = {"inputs": {"sc06-menti.jsonl": h6, "sc12-nsis.jsonl": h12},
       "counts": {"sc06": {lab: sum(r["label"] == lab for r in s6) for lab in ("Botnet", "Normal")},
                  "sc12": {lab: sum(r["label"] == lab for r in s12) for lab in ("Botnet", "Normal")}},
       "features": {}}
for i, name in enumerate(FEATURES):
    b6, n6 = split(s6, i)
    b12, n12 = split(s12, i)
    a6, a12, dom = auc(b6, n6), auc(b12, n12), auc(n6, n12)
    same_dir = a6 is not None and a12 is not None and (a6 - 0.5) * (a12 - 0.5) > 0
    robust = same_dir and abs(a6 - 0.5) >= 0.2 and abs(a12 - 0.5) >= 0.2 and abs(dom - 0.5) <= 0.15
    out["features"][name] = {"labelAuc_sc06": a6, "labelAuc_sc12": a12, "benignDomainAuc_sc06_vs_sc12": dom,
                             "sameDirection": same_dir, "shiftRobustCandidate": robust,
                             "missingValues": sum(r["values"][i] is None for r in s6 + s12)}
out["shiftRobustCandidates"] = [n for n, v in out["features"].items() if v["shiftRobustCandidate"]]
out["note"] = ("Two CTU-13 scenarios from one 2011 network only. A feature passing this screen is a candidate for a future "
               "pre-registered experiment, not evidence that a model would transfer to a home network.")
(Path(__file__).resolve().parent / "botnet-domain-shift.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
print(json.dumps(out, indent=1))
