"""Feature parity: UNSW-NB15 CSV records vs the publisher's own Bro (Zeek) logs.

Joins Bro ``conn.log`` rows to CSV flows on the 5-tuple and start second
(rows whose key is not unique on either side are dropped), then measures,
per canonical input of the feature contract, how often the dataset value
equals the value AgNobet would read from Zeek at runtime. This is the
evidence that a model trained on the CSV sees the same quantities at
inference — not proof that our Zeek 9 output equals the 2015 Bro output
for other traffic (documented limitation).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from agnobet_ml import features

BRO_FIELDS = [
    "ts",
    "uid",
    "id_orig_h",
    "id_orig_p",
    "id_resp_h",
    "id_resp_p",
    "proto",
    "service",
    "duration",
    "orig_bytes",
    "resp_bytes",
    "conn_state",
    "local_orig",
    "missed_bytes",
    "history",
    "orig_pkts",
    "orig_ip_bytes",
    "resp_pkts",
    "resp_ip_bytes",
    "tunnel_parents",
]

CHECKS: dict[str, tuple[str, str, float]] = {
    # canonical input: (csv column, bro column, relative tolerance)
    "orig_pkts": ("spkts", "orig_pkts", 0.0),
    "resp_pkts": ("dpkts", "resp_pkts", 0.0),
    "orig_ip_bytes": ("sbytes", "orig_ip_bytes", 0.0),
    "resp_ip_bytes": ("dbytes", "resp_ip_bytes", 0.0),
    "duration": ("dur", "duration", 0.05),
}
COUNTER_CHECKS: dict[str, tuple[str, str]] = {
    # the wrong-unit alternatives, reported to show why they are not used
    "orig_payload_bytes_vs_sbytes": ("sbytes", "orig_bytes"),
    "resp_payload_bytes_vs_dbytes": ("dbytes", "resp_bytes"),
}


def read_bro_conn(path: Path) -> pd.DataFrame:
    return pd.read_csv(
        path,
        sep="\t",
        comment="#",
        header=None,
        names=BRO_FIELDS,
        na_values=["-"],
        low_memory=False,
    )


def join(csv: pd.DataFrame, bro: pd.DataFrame) -> pd.DataFrame:
    c = csv.copy()
    b = bro.copy()
    c["sport"] = pd.to_numeric(c["sport"], errors="coerce").astype("Int64")
    c["dsport"] = pd.to_numeric(c["dsport"], errors="coerce").astype("Int64")
    c["k"] = (
        c.srcip.astype(str)
        + "|"
        + c.sport.astype(str)
        + "|"
        + c.dstip.astype(str)
        + "|"
        + c.dsport.astype(str)
        + "|"
        + c.proto.astype(str)
        + "|"
        + c.stime.astype("int64").astype(str)
    )
    b["k"] = (
        b.id_orig_h.astype(str)
        + "|"
        + b.id_orig_p.astype(str)
        + "|"
        + b.id_resp_h.astype(str)
        + "|"
        + b.id_resp_p.astype(str)
        + "|"
        + b.proto.astype(str)
        + "|"
        + b.ts.astype("int64").astype(str)
    )
    c = c[~c.duplicated("k", keep=False)]
    b = b[~b.duplicated("k", keep=False)]
    return c.merge(b, on="k", suffixes=("_csv", "_bro"))


def measure(csv: pd.DataFrame, bro: pd.DataFrame) -> dict[str, Any]:
    t0, t1 = float(bro.ts.min()) - 5, float(bro.ts.max()) + 5
    window = csv[(csv.stime >= t0) & (csv.stime <= t1)]
    m = join(window, bro)
    out: dict[str, Any] = {
        "csv_rows_in_window": len(window),
        "bro_rows": len(bro),
        "matched": len(m),
        "matched_share": round(len(m) / max(1, len(window)), 4),
        "matched_attack_rows": int(m["label"].sum()) if len(m) else 0,
        "checks": {},
        "rejected_alternatives": {},
    }
    for name, (cc, bc, tol) in CHECKS.items():
        a = pd.to_numeric(m[cc], errors="coerce").astype(float)
        b = pd.to_numeric(m[bc], errors="coerce").astype(float)
        if name == "duration":
            b = b.fillna(0.0)
            ok = (a - b).abs() <= np.maximum(0.01, tol * a.abs())
        else:
            ok = (a - b).abs() <= tol * np.maximum(1.0, b.abs())
        out["checks"][name] = round(float(ok.mean()) if len(m) else 0.0, 6)
    out["checks_by_label"] = {}
    for label, name in ((0, "benign"), (1, "attack")):
        sub = m[m["label"] == label] if len(m) else m
        res: dict[str, Any] = {"rows": len(sub)}
        for cname, (cc, bc, tol) in CHECKS.items():
            a = pd.to_numeric(sub[cc], errors="coerce").astype(float)
            b = pd.to_numeric(sub[bc], errors="coerce").astype(float)
            if cname == "duration":
                ok = (a - b.fillna(0.0)).abs() <= np.maximum(0.01, tol * a.abs())
            else:
                ok = (a - b).abs() <= tol * np.maximum(1.0, b.abs())
            res[cname] = round(float(ok.mean()), 6) if len(sub) else None
        out["checks_by_label"][name] = res
    svc_csv = [features._service(v) for v in m["service_csv"]]
    svc_bro = [features._service(v) for v in m["service_bro"]]
    out["checks"]["service"] = round(
        float(np.mean([x == y for x, y in zip(svc_csv, svc_bro, strict=True)])) if len(m) else 0.0,
        6,
    )
    for name, (cc, bc) in COUNTER_CHECKS.items():
        a = pd.to_numeric(m[cc], errors="coerce")
        b = pd.to_numeric(m[bc], errors="coerce")
        out["rejected_alternatives"][name] = round(float((a == b).mean()) if len(m) else 0.0, 6)
    st = pd.crosstab(m["state"], m["conn_state"]) if len(m) else pd.DataFrame()
    out["argus_state_to_zeek_conn_state"] = {
        str(k): {str(c): int(v) for c, v in row.items() if v} for k, row in st.iterrows()
    }
    return out


def verdict(reports: list[dict[str, Any]], minimum: float = 0.99) -> dict[str, Any]:
    """A canonical input is *verified* when it agrees on ≥ ``minimum`` of matched
    flows in every measured hour **and** on the attack flows alone, and at least
    one hour contains attack flows (a model must see the same quantities for the
    class it is meant to detect)."""
    keys = [*CHECKS, "service"]
    per = {k: min(r["checks"][k] for r in reports) for k in keys}
    attack_rows = [
        r["checks_by_label"]["attack"] for r in reports if r["checks_by_label"]["attack"]["rows"]
    ]
    per_attack = {k: min(a[k] for a in attack_rows) for k in CHECKS} if attack_rows else {}
    attacks = sum(r["matched_attack_rows"] for r in reports)
    return {
        "minimum_agreement": per,
        "minimum_agreement_attack_flows": per_attack,
        "verified": all(v >= minimum for v in per.values())
        and all(v >= minimum for v in per_attack.values())
        and attacks > 0,
        "matched_flows": sum(r["matched"] for r in reports),
        "matched_attack_flows": attacks,
        "threshold": minimum,
    }
