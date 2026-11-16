"""Unit tests: feature contract, parity, split protocol, metrics, calibration,
training determinism, registry integrity, scoring/abstention, drift, host
baselines. No database (see test_integration.py)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from agnobet_ml import anomaly, drift, features, infer, parity, prepare, registry, train

from .synth import FEB, JAN, trained_artifact

SRC = Path(__file__).resolve().parents[1] / "src" / "agnobet_ml"


@pytest.fixture(scope="module")
def art(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    return trained_artifact(tmp_path_factory.mktemp("ml"))


def zeek_row(**attrs: Any) -> dict[str, Any]:
    base = {
        "conn.orig_pkts": 3,
        "conn.resp_pkts": 3,
        "conn.orig_ip_bytes": 300,
        "conn.resp_ip_bytes": 900,
        "conn.duration": 0.5,
        "conn.service": "http",
    }
    base.update(attrs)
    return {
        "attributes": {k: v for k, v in base.items() if v is not None},
        "transport": "tcp",
        "dst_port": 80,
    }


# --------------------------------------------------------------------------- A. feature contract


def test_feature_contract_excludes_identifiers_and_labels() -> None:
    assert features.SCHEMA == "agnobet-flow-v1"
    assert len(features.FEATURES) == len(set(features.FEATURES)) == 14
    for leak in (
        "srcip",
        "dstip",
        "sport",
        "dsport",
        "stime",
        "ltime",
        "label",
        "attack_cat",
        "sttl",
        "dttl",
        "state",
    ):
        assert leak not in features.FEATURES


def test_runtime_and_training_adapters_produce_identical_vectors() -> None:
    zeek = features.from_zeek_conn([zeek_row(), zeek_row(**{"conn.service": "dns,http"})])
    bro = features.from_bro(
        pd.DataFrame(
            {
                "duration": [0.5, 0.5],
                "orig_pkts": [3, 3],
                "resp_pkts": [3, 3],
                "orig_ip_bytes": [300, 300],
                "resp_ip_bytes": [900, 900],
                "proto": ["tcp", "tcp"],
                "service": ["http", "dns"],
                "id_resp_p": [80, 80],
            }
        )
    )
    np.testing.assert_array_equal(features.build(zeek), features.build(bro))
    x = features.build(zeek)[0]
    f = dict(zip(features.FEATURES, x, strict=True))
    assert f["mean_orig_pkt_bytes"] == 100
    assert f["resp_byte_share"] == pytest.approx(0.75)
    assert f["resp_ip_bytes_per_s"] == pytest.approx(1800)


def test_missing_and_invalid_values_are_never_imputed() -> None:
    c = features.from_zeek_conn(
        [
            zeek_row(**{"conn.orig_ip_bytes": None}),  # required missing
            zeek_row(**{"conn.duration": None}),  # multi-packet: stays NaN
            zeek_row(**{"conn.duration": None, "conn.orig_pkts": 1, "conn.resp_pkts": 0}),  # single
            zeek_row(**{"conn.resp_pkts": -4}),  # invalid → missing
            zeek_row(**{"conn.orig_pkts": "NaN"}),
            zeek_row(**{"conn.service": "gopher"}),
        ]
    )
    ok = features.scorable(c).tolist()
    assert ok == [False, True, True, False, False, True]
    assert np.isnan(c["duration"].iloc[1])
    assert c["duration"].iloc[2] == 0.0
    assert c["service"].iloc[5] == "other"
    x = features.build(c)
    assert np.isnan(x[1, features.FEATURES.index("orig_ip_bytes_per_s")])


@pytest.mark.parametrize(
    ("port", "cls"),
    [
        (None, "none"),
        (22, "well_known"),
        (8080, "registered"),
        (50000, "dynamic"),
        (70000, "none"),
        ("0x16", "well_known"),
    ],
)
def test_port_classes(port: Any, cls: str) -> None:
    assert features._port_class(port) == cls


# --------------------------------------------------------------------------- B. parity


def _parity_frames(attack_bytes_off: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    n = 50
    csv = pd.DataFrame(
        {
            "srcip": [f"10.0.0.{i}" for i in range(n)],
            "sport": list(range(1000, 1000 + n)),
            "dstip": ["10.0.1.1"] * n,
            "dsport": [80] * n,
            "proto": ["tcp"] * n,
            "stime": [FEB + i for i in range(n)],
            "spkts": [3] * n,
            "dpkts": [2] * n,
            "sbytes": [300] * n,
            "dbytes": [200] * n,
            "dur": [1.0] * n,
            "service": ["http"] * n,
            "state": ["FIN"] * n,
            "label": [1 if i % 5 == 0 else 0 for i in range(n)],
        }
    )
    bro = pd.DataFrame(
        {
            "ts": csv.stime + 0.3,
            "id_orig_h": csv.srcip,
            "id_orig_p": csv.sport,
            "id_resp_h": csv.dstip,
            "id_resp_p": csv.dsport,
            "proto": csv.proto,
            "orig_pkts": csv.spkts,
            "resp_pkts": csv.dpkts,
            "orig_ip_bytes": np.where((csv.label == 1) & attack_bytes_off, 999, csv.sbytes),
            "resp_ip_bytes": csv.dbytes,
            "orig_bytes": csv.sbytes - 120,
            "resp_bytes": csv.dbytes - 80,
            "duration": csv.dur,
            "service": csv.service,
            "conn_state": ["SF"] * n,
        }
    )
    return csv, bro


def test_parity_verified_only_when_attack_flows_agree() -> None:
    good = parity.measure(*_parity_frames(False))
    assert good["matched"] == 50
    assert good["checks"]["orig_ip_bytes"] == 1.0
    assert good["rejected_alternatives"]["orig_payload_bytes_vs_sbytes"] == 0.0
    assert parity.verdict([good])["verified"] is True
    bad = parity.measure(*_parity_frames(True))
    assert bad["checks"]["orig_ip_bytes"] == 0.8  # overall looks fine-ish …
    assert bad["checks_by_label"]["attack"]["orig_ip_bytes"] == 0.0  # … attacks do not
    v = parity.verdict([bad])
    assert v["verified"] is False
    assert v["minimum_agreement_attack_flows"]["orig_ip_bytes"] == 0.0


def test_parity_drops_ambiguous_join_keys() -> None:
    csv, bro = _parity_frames(False)
    bro = pd.concat([bro, bro.iloc[[0]]])
    assert len(parity.join(csv, bro)) == 49


# --------------------------------------------------------------------------- C. split protocol


def test_capture_holdout_split_is_disjoint_group_aware_and_time_ordered() -> None:
    rng = np.random.default_rng(3)
    stime = np.concatenate(
        [JAN + rng.uniform(0, 30 * 3600, 3000), FEB + rng.uniform(0, 21 * 3600, 7000)]
    )
    s = prepare.assign_splits(stime)
    allidx = np.concatenate(list(s.values()))
    assert len(allidx) == len(stime) == len(set(allidx.tolist()))
    assert (stime[s["test"]] < prepare.PERIOD_SPLIT).all()
    for k in ("train", "valid", "calib"):
        assert (stime[s[k]] >= prepare.PERIOD_SPLIT).all()
        assert (np.diff(stime[s[k]]) >= 0).all()
    t0 = float(stime[s["train"]].min())

    def hour(idx: np.ndarray) -> set[int]:
        return {int(h) for h in (stime[idx] - t0) // 3600}

    assert hour(s["train"]).isdisjoint(hour(s["valid"]))
    assert hour(s["valid"]).isdisjoint(hour(s["calib"]))
    assert hour(s["valid"]) == {4, 11, 18}
    assert hour(s["calib"]) == {6, 13, 20}


# --------------------------------------------------------------------------- D. metrics


def test_threshold_metrics_match_hand_computation() -> None:
    y = np.array([1, 1, 1, 0, 0, 0, 0, 0])
    p = np.array([0.9, 0.8, 0.2, 0.7, 0.1, 0.1, 0.1, 0.1])
    m = train.at_threshold(y, p, 0.5)
    assert m["confusion"] == {"tp": 2, "fp": 1, "fn": 1, "tn": 4}
    assert m["per_class"]["attack"]["precision"] == pytest.approx(2 / 3, abs=1e-5)
    assert m["fpr"] == pytest.approx(0.2)
    assert m["fnr"] == pytest.approx(1 / 3, abs=1e-6)
    b = train.alert_budget(
        m, {"alert_budget": {"flows_per_day": 1000, "attack_prevalences": [0.1]}}
    )[0]
    # tp = (2/3)·100, fp = 0.2·900
    assert b["expected_alerts_per_day"] == round(66.667 + 180)
    assert b["precision_at_assumed_prevalence"] == pytest.approx(0.6667 / 2.4667, abs=1e-3)


def test_reliability_is_zero_for_perfect_calibration() -> None:
    rng = np.random.default_rng(1)
    p = rng.random(200_000)
    y = (rng.random(200_000) < p).astype(int)
    ece, curve = train.reliability(y, p, 10)
    assert ece < 0.01
    assert len(curve) == 10


def test_calibrators_round_trip_through_json_only() -> None:
    rng = np.random.default_rng(2)
    m = rng.normal(0, 2, 5000)
    y = (rng.random(5000) < 1 / (1 + np.exp(-m))).astype(int)
    for method in ("sigmoid", "isotonic"):
        c = train.fit_calibrator(method, m, y)
        c2 = train.Calibrator.from_json(json.loads(json.dumps(c.to_json())))
        np.testing.assert_allclose(c.apply(m), c2.apply(m))
        assert ((c.apply(m) >= 0) & (c.apply(m) <= 1)).all()
    with pytest.raises(ValueError, match="unknown"):
        train.Calibrator.from_json({"method": "pickle", "params": {}})


# --------------------------------------------------------------------------- E. training + report


def test_training_report_is_complete_and_threshold_comes_from_calibration(
    art: dict[str, Any],
) -> None:
    r = art["report"]
    assert r["schema"] == features.SCHEMA
    assert r["calibration"]["chosen"] in ("sigmoid", "isotonic")
    t = r["test"]
    for k in ("pr_auc", "roc_auc", "brier", "ece", "reliability", "bootstrap_95", "alert_budget"):
        assert t[k] is not None, k
    op = t["at"]["operating"]
    assert {"confusion", "per_class", "macro_f1", "weighted_f1", "fpr", "fnr"} <= set(op)
    assert op["threshold"] == round(r["thresholds"]["operating"], 6)
    assert "operating_rule" in r["thresholds"]
    base = r["baselines_on_test"]
    assert {"majority_class", "rule_unanswered_flow", "single_feature_stump"} <= set(base)
    assert op["per_class"]["attack"]["f1"] > base["majority_class"]["per_class"]["attack"]["f1"]
    assert r["explanations"]["method"]
    assert r["latency"]["batch_rows_per_s"] > 0


def test_training_is_byte_reproducible(art: dict[str, Any], tmp_path: Path) -> None:
    again = trained_artifact(tmp_path, art["model_id"])
    assert again["files"]["model.txt"] == art["files"]["model.txt"]
    assert again["files"]["calibration.json"] == art["files"]["calibration.json"]


def test_no_unsafe_deserialization_anywhere_in_the_package() -> None:
    for p in SRC.glob("*.py"):
        s = p.read_text(encoding="utf-8")
        for bad in (
            "import pickle",
            "import joblib",
            "from joblib",
            "pickle.load",
            "allow_pickle=True",
            "torch.load",
            " eval(",
            " exec(",
        ):
            assert bad not in s, (p.name, bad)


# --------------------------------------------------------------------------- F. registry


def test_registry_loads_only_verified_artifacts(art: dict[str, Any], tmp_path: Path) -> None:
    root = tmp_path / "models"
    shutil.copytree(art["models"], root)
    mid, files, sha = art["model_id"], art["files"], art["artifact_sha256"]
    m = registry.load(mid, files, sha, root)
    assert m.booster.num_trees() > 0
    assert m.feature_schema == features.SCHEMA
    with pytest.raises(registry.IntegrityError, match="artifact_outside_registry"):
        registry.load("../" + mid, files, sha, root)
    with pytest.raises(registry.IntegrityError, match="registry_mismatch"):
        registry.load(mid, files | {"model.txt": "0" * 64}, sha, root)
    with pytest.raises(registry.IntegrityError, match="artifact_hash_mismatch"):
        registry.load(mid, files, "f" * 64, root)
    with (root / mid / "model.txt").open("a", encoding="utf-8") as f:
        f.write("\n")
    with pytest.raises(registry.IntegrityError, match=r"checksum_mismatch:model\.txt"):
        registry.load(mid, files, sha, root)


def test_gates_report_each_failed_check(art: dict[str, Any]) -> None:
    cfg, _ = train.load_cfg()
    g = registry.evaluate_gates(art["report"], {"status": "failed"}, cfg["gates"])
    assert g["dataset_gates_passed"] is False
    assert g["checks"]["feature_parity"]["pass"] is False
    strict = cfg["gates"] | {"min_test_pr_auc": 1.01}
    g2 = registry.evaluate_gates(art["report"], {"status": "by_construction"}, strict)
    assert g2["checks"]["test_pr_auc"]["pass"] is False


# -------------------------------------------------------------------------- G. scoring + abstention


def test_scoring_abstains_and_explains(art: dict[str, Any]) -> None:
    m = registry.load(art["model_id"], art["files"], art["artifact_sha256"], art["models"])
    rows = [
        zeek_row(),
        zeek_row(**{"conn.resp_ip_bytes": None}),
        zeek_row(**{"conn.orig_pkts": 10**9, "conn.orig_ip_bytes": 10**12}),
        zeek_row(
            **{
                "conn.orig_pkts": 1,
                "conn.resp_pkts": 0,
                "conn.resp_ip_bytes": 0,
                "conn.orig_ip_bytes": 44,
                "conn.duration": None,
            }
        ),
    ]
    out = infer.score(m, rows)
    assert out[0]["reason"] is None
    assert 0 <= out[0]["probability"] <= 1
    assert out[1]["reason"] == "missing_required"
    assert out[1]["missing"] == ["resp_ip_bytes"]
    assert out[2]["reason"] == "out_of_distribution"
    assert len(out[2]["ood"]) >= 2
    assert "probability" not in out[1]
    assert "probability" not in out[2]
    e = out[0]["explanation"]
    assert len(e["top"]) == infer.TOP_K
    assert e["space"] == "raw_margin"
    total = e["base_value"] + sum(t["contribution"] for t in e["top"])
    assert np.isfinite(total)
    assert infer.score(m, []) == []


# --------------------------------------------------------------------------- H. drift


def test_psi_and_status() -> None:
    assert drift.psi([0.5, 0.5], [0.5, 0.5]) == pytest.approx(0.0)
    assert drift.psi([0.5, 0.5], [0.9, 0.1]) > drift.ALERT
    assert drift.status(0.05, 1000) == "stable"
    assert drift.status(0.15, 1000) == "warning"
    assert drift.status(0.3, 1000) == "alert"
    assert drift.status(0.3, 10) == "insufficient_data"


def test_drift_measure_against_own_reference(art: dict[str, Any]) -> None:
    m = registry.load(art["model_id"], art["files"], art["artifact_sha256"], art["models"])
    from .synth import flows

    raw, _ = flows(3000, 7)  # the training distribution
    rows = [
        {
            "attributes": {
                f"conn.{k}" if k != "duration" else "conn.duration": v
                for k, v in r.items()
                if k not in ("transport", "dst_port")
            }
            | {"conn.service": r["service"]},
            "transport": r["transport"],
            "dst_port": r["dst_port"],
        }
        for r in raw.to_dict("records")
    ]
    scored = infer.score(m, rows)
    inf = [
        {
            "outcome": "scored" if s["reason"] is None else "abstained",
            "features": s["features"],
            "probability": s.get("probability"),
            "above_threshold": s.get("above_threshold"),
        }
        for s in scored
    ]
    res = {(r["metric"], r["feature"]): r for r in drift.measure(m.reference, inf)}
    assert res[("psi", "orig_pkts")]["status"] == "stable"
    assert res[("psi", "transport")]["value"] < drift.WARN
    small = drift.measure(m.reference, inf[:50])
    assert all(r["status"] == "insufficient_data" for r in small)


# --------------------------------------------------------------------------- I. host baseline


def _window(
    flows: float = 40, ports: float = 3, ob: float = 4e4, fail: float = 0.02
) -> dict[str, float]:
    return {
        "flows": flows,
        "distinct_dst": 5,
        "distinct_dst_ports": ports,
        "orig_ip_bytes": ob,
        "resp_ip_bytes": 8e4,
        "failed_share": fail,
    }


def test_robust_z_cold_start_spike_and_mad_floor() -> None:
    cfg = anomaly.load_cfg()
    rng = np.random.default_rng(0)
    hist = [_window(flows=float(rng.integers(35, 45))) for _ in range(cfg["min_history"])]
    assert anomaly.judge(hist[:-1], _window(), cfg)["status"] == "insufficient_baseline"
    normal = anomaly.judge(hist, _window(flows=41), cfg)
    assert normal["status"] == "scored"
    assert normal["anomalous"] is False
    scan = anomaly.judge(hist, _window(flows=900, ports=700, fail=0.9), cfg)
    assert scan["anomalous"]
    assert {"flows", "distinct_dst_ports"} <= set(scan["deviations"])
    flat = [_window() for _ in range(20)]  # MAD == 0: floor prevents infinite z
    assert np.isfinite(anomaly.judge(flat, _window(flows=41), cfg)["score"])
    assert anomaly.judge(flat, _window(flows=41), cfg)["anomalous"] is False


def test_failure_burst_alone_is_detectable_on_the_share_scale() -> None:
    """Regression (config 2026.11.2): a share in [0, 1] under log1p could never
    reach the z threshold, so a pure failed-connection burst was invisible."""
    cfg = anomaly.load_cfg()
    hist = [_window(fail=0.0) for _ in range(cfg["min_history"])]
    burst = anomaly.judge(hist, _window(fail=1.0), cfg)
    assert burst["anomalous"]
    assert set(burst["deviations"]) == {"failed_share"}
    assert burst["deviations"]["failed_share"]["baseline_median"] == 0.0
    small = anomaly.judge(hist, _window(fail=0.1), cfg)  # ordinary noise stays quiet
    assert small["anomalous"] is False


def test_shared_address_detection() -> None:
    import ipaddress

    nets = [ipaddress.ip_network("10.9.0.0/24")]
    assert anomaly._shared("10.9.0.7", nets)
    assert not anomaly._shared("10.9.1.7", nets)
    assert not anomaly._shared("2001:db8::1", nets)


def test_anomaly_benchmark_is_deterministic_and_reported_honestly() -> None:
    a = anomaly.benchmark(seeds=(1,))
    b = anomaly.benchmark(seeds=(1,))
    assert a == b
    assert "synthetic" in a["note"]
    assert set(a["mean_f1"]) == {"robust_z", "isolation_forest"}
