"""Feature contract ``agnobet-flow-v1`` (docs/ml/feature-contract.md).

One transformation, two adapters:

* :func:`from_unsw` maps UNSW-NB15 flow records to the canonical input
  columns;
* :func:`from_zeek_conn` maps AgNobet's persisted Zeek ``conn`` observations
  to the same columns;
* :func:`build` turns canonical columns into the model matrix. Training and
  inference call the *same* function, so derived features cannot diverge.

Canonical inputs and their verified equivalences (parity measured on the
publisher's own Bro logs, ``agnobet-ml parity``):

======================  ====================  ==========================  =========
canonical               UNSW-NB15             Zeek conn (runtime)         parity
======================  ====================  ==========================  =========
``duration``            ``dur``               ``conn.duration``           99.99 %
``orig_pkts``           ``spkts``             ``conn.orig_pkts``          100 %
``resp_pkts``           ``dpkts``             ``conn.resp_pkts``          100 %
``orig_ip_bytes``       ``sbytes``            ``conn.orig_ip_bytes``      100 %
``resp_ip_bytes``       ``dbytes``            ``conn.resp_ip_bytes``      100 %
``transport``           ``proto``             observation ``transport``   exact
``service``             ``service``           ``conn.service``            100 %
``dst_port``            ``dsport``            observation ``dst_port``    exact
======================  ====================  ==========================  =========

``sbytes`` equals Zeek's **IP-level** byte counters, not ``orig_bytes``
(payload): using the payload counters would silently change units.

Excluded (unsupported at runtime or label-leaking): Argus ``state`` (no
one-to-one mapping to Zeek ``conn_state``), TTLs, TCP windows/sequence
bases, RTT/handshake timing, jitter and inter-packet times, loss counters,
``ct_*`` "last 100 connections" aggregates (environment-dependent ordering
semantics), HTTP/FTP depth fields, addresses, ports as raw identifiers,
timestamps, ``attack_cat`` and ``label``.

Missing data: a required input missing → the row is not scorable
(abstention at inference, rejection in datasets). ``duration`` is optional:
Zeek leaves it unset for single-packet connections, where the defined value
is 0 (first == last packet); for multi-packet connections a missing
duration stays NaN (LightGBM's native missing handling, the same as in
training) and the rate features are NaN. Nothing else is substituted.
"""

from __future__ import annotations

from typing import Any, Final

import numpy as np
import pandas as pd

SCHEMA: Final = "agnobet-flow-v1"
TRANSPORTS: Final = ("tcp", "udp", "icmp", "other")
SERVICES: Final = ("none", "dns", "http", "ssl", "ssh", "smtp", "ftp", "ftp-data", "pop3", "other")
PORT_CLASSES: Final = ("none", "well_known", "registered", "dynamic")
REQUIRED: Final = ("orig_pkts", "resp_pkts", "orig_ip_bytes", "resp_ip_bytes", "transport")
NUMERIC: Final = (
    "duration_s",
    "orig_pkts",
    "resp_pkts",
    "orig_ip_bytes",
    "resp_ip_bytes",
    "mean_orig_pkt_bytes",
    "mean_resp_pkt_bytes",
    "orig_ip_bytes_per_s",
    "resp_ip_bytes_per_s",
    "resp_byte_share",
    "resp_pkt_share",
)
CATEGORICAL: Final = ("transport", "service", "dst_port_class")
FEATURES: Final = (*NUMERIC, *CATEGORICAL)
LEAKAGE_EXCLUDED: Final = (
    "srcip",
    "sport",
    "dstip",
    "dsport",
    "stime",
    "ltime",
    "attack_cat",
    "label",
    "sttl",
    "dttl",
    "ct_state_ttl",
    "state",
)


def _service(value: Any) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "none"
    s = str(value).strip().lower().split(",")[0]
    if s in ("", "-"):
        return "none"
    return s if s in SERVICES else "other"


def _transport(value: Any) -> str:
    s = str(value).strip().lower()
    return s if s in ("tcp", "udp", "icmp") else "other"


def _port_class(value: Any) -> str:
    try:
        p = int(str(value), 0) if isinstance(value, str) else int(value)
    except (TypeError, ValueError):
        return "none"
    if not 0 <= p <= 65535:
        return "none"
    return "well_known" if p < 1024 else ("registered" if p < 49152 else "dynamic")


def canonical(df: pd.DataFrame) -> pd.DataFrame:
    """Validate canonical inputs: numbers finite and non-negative, else NaN
    (and the row then fails :func:`scorable` if the column is required)."""
    out = pd.DataFrame(index=df.index)
    for col in ("duration", "orig_pkts", "resp_pkts", "orig_ip_bytes", "resp_ip_bytes"):
        v = pd.to_numeric(df.get(col), errors="coerce").astype("float64")
        v[~np.isfinite(v) | (v < 0)] = np.nan
        out[col] = v
    single = (out["orig_pkts"].fillna(0) + out["resp_pkts"].fillna(0)) <= 1
    out.loc[out["duration"].isna() & single, "duration"] = 0.0
    out["transport"] = [_transport(v) for v in df.get("transport", pd.Series(index=df.index))]
    out["service"] = [_service(v) for v in df.get("service", pd.Series(index=df.index))]
    out["dst_port_class"] = [_port_class(v) for v in df.get("dst_port", pd.Series(index=df.index))]
    return out


def scorable(c: pd.DataFrame) -> pd.Series:
    """Rows with every required input present."""
    # ``transport`` is always defined ("other" when unknown); the counters are not.
    return c[["orig_pkts", "resp_pkts", "orig_ip_bytes", "resp_ip_bytes"]].notna().all(axis=1)


def build(c: pd.DataFrame) -> np.ndarray:
    """Canonical frame → float32 matrix in :data:`FEATURES` order. Categories are
    contract-defined integer codes (LightGBM categorical features)."""
    dur = c["duration"].to_numpy(dtype="float64")
    op, rp = c["orig_pkts"].to_numpy(dtype="float64"), c["resp_pkts"].to_numpy(dtype="float64")
    ob, rb = (
        c["orig_ip_bytes"].to_numpy(dtype="float64"),
        c["resp_ip_bytes"].to_numpy(dtype="float64"),
    )
    with np.errstate(divide="ignore", invalid="ignore"):
        cols = [
            dur,
            op,
            rp,
            ob,
            rb,
            np.where(op > 0, ob / op, np.nan),
            np.where(rp > 0, rb / rp, np.nan),
            np.where(dur > 0, ob / dur, np.nan),
            np.where(dur > 0, rb / dur, np.nan),
            np.where(ob + rb > 0, rb / (ob + rb), np.nan),
            np.where(op + rp > 0, rp / (op + rp), np.nan),
            np.array([TRANSPORTS.index(v) for v in c["transport"]], dtype="float64"),
            np.array([SERVICES.index(v) for v in c["service"]], dtype="float64"),
            np.array([PORT_CLASSES.index(v) for v in c["dst_port_class"]], dtype="float64"),
        ]
    m = np.column_stack(cols).astype("float32")
    m[~np.isfinite(m)] = np.nan
    return m


def from_unsw(df: pd.DataFrame) -> pd.DataFrame:
    return canonical(
        pd.DataFrame(
            {
                "duration": df["dur"],
                "orig_pkts": df["spkts"],
                "resp_pkts": df["dpkts"],
                "orig_ip_bytes": df["sbytes"],
                "resp_ip_bytes": df["dbytes"],
                "transport": df["proto"],
                "service": df["service"],
                "dst_port": df["dsport"],
            },
            index=df.index,
        )
    )


def from_zeek_conn(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """``rows``: {"attributes": {...}, "transport": str, "dst_port": int|None}."""

    def a(r: dict[str, Any], k: str) -> Any:
        return (r.get("attributes") or {}).get(k)

    return canonical(
        pd.DataFrame(
            {
                "duration": [a(r, "conn.duration") for r in rows],
                "orig_pkts": [a(r, "conn.orig_pkts") for r in rows],
                "resp_pkts": [a(r, "conn.resp_pkts") for r in rows],
                "orig_ip_bytes": [a(r, "conn.orig_ip_bytes") for r in rows],
                "resp_ip_bytes": [a(r, "conn.resp_ip_bytes") for r in rows],
                "transport": [r.get("transport") for r in rows],
                "service": [a(r, "conn.service") for r in rows],
                "dst_port": [r.get("dst_port") for r in rows],
            }
        )
    )


def from_bro(df: pd.DataFrame) -> pd.DataFrame:
    """Publisher's Bro ``conn.log`` rows (column names as in :mod:`parity`): the
    same Zeek fields :func:`from_zeek_conn` reads at runtime."""
    return canonical(
        pd.DataFrame(
            {
                "duration": df["duration"],
                "orig_pkts": df["orig_pkts"],
                "resp_pkts": df["resp_pkts"],
                "orig_ip_bytes": df["orig_ip_bytes"],
                "resp_ip_bytes": df["resp_ip_bytes"],
                "transport": df["proto_bro"] if "proto_bro" in df else df["proto"],
                "service": df["service_bro"] if "service_bro" in df else df["service"],
                "dst_port": df["id_resp_p"],
            },
            index=df.index,
        )
    )
