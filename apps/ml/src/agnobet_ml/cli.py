"""``agnobet-ml`` — research pipeline and shadow-inference CLI (ADR-008).

    agnobet-ml fetch {unsw,unsw-bro}       download (publisher share, checksummed)
    agnobet-ml prepare {csv,bro}           leakage-controlled splits
    agnobet-ml parity                      UNSW CSV vs publisher Bro logs
    agnobet-ml train {csv,bro}             train + evaluate + save artifact
    agnobet-ml reproduce {csv,bro} ID      retrain, compare model bytes with ID
    agnobet-ml register ID                 registry row (experimental/validated)
    agnobet-ml verify ID                   artifact integrity vs registry
    agnobet-ml status                      registered models
    agnobet-ml infer ID                    bounded shadow inference
    agnobet-ml drift ID --origin O         PSI / health window
    agnobet-ml anomaly [--origin O]        host baselines
    agnobet-ml anomaly-benchmark           robust z vs Isolation Forest (synthetic)

Nothing here activates a model; activation is an authenticated admin API action.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from typing import Any

from agnobet_ml.datasets import DATA_DIR, RAW_DIR, sha256_file

PARITY_PATH = DATA_DIR / "parity" / "unsw-csv-vs-bro.json"
REPORTS = DATA_DIR / "reports"
PARITY_HOURS = ("bro-22-1-2015-h14/conn.log", "bro-17-2-2015-h9/conn.log")
NAMES = {"bro": "Flow classifier (Zeek conn fields)", "csv": "Flow classifier (UNSW CSV, research)"}


def _print(obj: Any) -> None:
    print(json.dumps(obj, indent=2, default=str))


def _engine() -> Any:
    from sqlalchemy.ext.asyncio import create_async_engine

    from agnobet_api.config import Settings

    return create_async_engine(Settings().database_url.get_secret_value(), pool_size=2)


def cmd_parity(_: argparse.Namespace) -> int:
    from agnobet_ml import parity
    from agnobet_ml.prepare import load_csv

    raw = RAW_DIR / "unsw-nb15"
    csv, _rej = load_csv(raw)
    reports = []
    for rel in PARITY_HOURS:
        r = parity.measure(csv, parity.read_bro_conn(raw / rel))
        r["file"] = rel
        r["sha256"] = sha256_file(raw / rel)
        reports.append(r)
    out = {"hours": reports, "verdict": parity.verdict(reports)}
    PARITY_PATH.parent.mkdir(parents=True, exist_ok=True)
    PARITY_PATH.write_text(json.dumps(out, indent=2), encoding="utf-8")
    _print(out["verdict"])
    return 0


def parity_for(source: str) -> dict[str, Any]:
    if source == "bro":
        return {
            "status": "by_construction",
            "basis": "trained on the publisher's Bro conn.log fields that AgNobet reads from Zeek "
            "conn at runtime (orig/resp_pkts, orig/resp_ip_bytes, duration, proto, service, "
            "id.resp_p); labels joined from the CSV ground truth",
            "limitation": "2015 Bro 2.x vs Zeek 9.0.1 counter semantics assumed equal; "
            "not measured "
            "on identical traffic (UNSW PCAPs not downloaded)",
        }
    if not PARITY_PATH.exists():
        return {"status": "not_measured"}
    rep = json.loads(PARITY_PATH.read_text(encoding="utf-8"))
    return {
        "status": "verified" if rep["verdict"]["verified"] else "failed",
        "verdict": rep["verdict"],
        "by_label": [h["checks_by_label"] for h in rep["hours"]],
        "report_sha256": sha256_file(PARITY_PATH),
    }


def cmd_train(a: argparse.Namespace) -> int:
    from agnobet_ml import train

    cfg, _ = train.load_cfg()
    model_id = a.model_id or f"flow-{a.source}-{cfg['config_version']}"
    result = train.run(a.source)
    _print(train.save(model_id, result) | {"model_id": model_id})
    return 0


def cmd_reproduce(a: argparse.Namespace) -> int:
    from agnobet_ml import train

    original = json.loads(
        (train.MODELS_DIR / a.model_id / "manifest.json").read_text(encoding="utf-8")
    )
    tmp = REPORTS / "reproduce"
    result = train.run(a.source)
    saved = train.save(a.model_id, result, root=tmp)
    same = saved["files"]["model.txt"] == original["files"]["model.txt"]
    same_cal = saved["files"]["calibration.json"] == original["files"]["calibration.json"]
    out = {
        "model_id": a.model_id,
        "model_txt_identical": same,
        "calibration_identical": same_cal,
        "original": original["files"]["model.txt"],
        "retrained": saved["files"]["model.txt"],
    }
    _print(out)
    return 0 if same and same_cal else 1


async def _register(a: argparse.Namespace) -> int:
    from agnobet_ml import registry, train

    cfg, _ = train.load_cfg()
    source = "csv" if "-csv-" in a.model_id else "bro"
    db = _engine()
    try:
        async with db.begin() as conn:
            res = await registry.register(
                conn,
                a.model_id,
                name=NAMES[source],
                parity=parity_for(source),
                gates_cfg=cfg["gates"],
            )
    finally:
        await db.dispose()
    _print(res)
    return 0


async def _verify(a: argparse.Namespace) -> int:
    from sqlalchemy.ext.asyncio import AsyncSession

    from agnobet_api.ml_models import MLModel
    from agnobet_ml import registry

    db = _engine()
    try:
        async with AsyncSession(db) as session:
            m = await session.get(MLModel, a.model_id)
    finally:
        await db.dispose()
    if m is None:
        _print({"model_id": a.model_id, "ok": False, "error": "model_not_found"})
        return 1
    try:
        lm = registry.load(a.model_id, m.artifact_files, m.artifact_sha256)
    except registry.IntegrityError as e:
        _print({"model_id": a.model_id, "ok": False, "error": e.code})
        return 1
    _print(
        {
            "model_id": a.model_id,
            "ok": True,
            "artifact_sha256": lm.artifact_sha256,
            "trees": lm.booster.num_trees(),
            "calibration": lm.calibrator.method,
        }
    )
    return 0


async def _status(_: argparse.Namespace) -> int:
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession

    from agnobet_api.ml_models import MLModel

    db = _engine()
    try:
        async with AsyncSession(db) as session:
            rows = (await session.execute(select(MLModel).order_by(MLModel.id))).scalars().all()
    finally:
        await db.dispose()
    _print(
        [
            {
                "id": m.id,
                "status": m.status,
                "research_only": m.research_only,
                "reason": m.status_reason,
                "pr_auc": m.summary.get("pr_auc"),
                "artifact_sha256": m.artifact_sha256,
            }
            for m in rows
        ]
    )
    return 0


async def _infer(a: argparse.Namespace) -> int:
    from agnobet_ml import infer

    db = _engine()
    try:
        stats = await infer.run(
            db, a.model_id, batch=a.batch, max_rows=a.max_rows, deadline_s=a.deadline
        )
    except infer.InferenceRefused as e:
        _print({"model_id": a.model_id, "refused": e.code})
        return 2
    finally:
        await db.dispose()
    _print(stats.as_dict())
    return 0


async def _drift(a: argparse.Namespace) -> int:
    from agnobet_ml import drift, train

    rep = json.loads((train.MODELS_DIR / a.model_id / "report.json").read_text(encoding="utf-8"))
    db = _engine()
    try:
        res = await drift.run(db, a.model_id, origin=a.origin, report_reference=rep["reference"])
    finally:
        await db.dispose()
    _print(
        {k: v for k, v in res.items() if k != "metrics"}
        | {"psi": {r["feature"] or r["metric"]: [r["value"], r["status"]] for r in res["metrics"]}}
    )
    return 0


async def _anomaly(a: argparse.Namespace) -> int:
    from agnobet_ml import anomaly

    db = _engine()
    try:
        _print(await anomaly.run(db, origin=a.origin))
    finally:
        await db.dispose()
    return 0


def cmd_benchmark(_: argparse.Namespace) -> int:
    from agnobet_ml import anomaly

    res = anomaly.benchmark()
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "anomaly-benchmark.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    _print({k: res[k] for k in ("mean_f1", "mean_precision", "mean_recall")})
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="agnobet-ml", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("what", choices=("unsw", "unsw-bro"))
    pr = sub.add_parser("prepare")
    pr.add_argument("source", choices=("csv", "bro"))
    sub.add_parser("parity")
    t = sub.add_parser("train")
    t.add_argument("source", choices=("csv", "bro"))
    t.add_argument("--model-id")
    rp = sub.add_parser("reproduce")
    rp.add_argument("source", choices=("csv", "bro"))
    rp.add_argument("model_id")
    for name in ("register", "verify"):
        sub.add_parser(name).add_argument("model_id")
    sub.add_parser("status")
    i = sub.add_parser("infer")
    i.add_argument("model_id")
    i.add_argument("--batch", type=int, default=500)
    i.add_argument("--max-rows", type=int, default=50_000)
    i.add_argument("--deadline", type=float, default=300.0)
    d = sub.add_parser("drift")
    d.add_argument("model_id")
    d.add_argument("--origin", required=True)
    an = sub.add_parser("anomaly")
    an.add_argument("--origin")
    sub.add_parser("anomaly-benchmark")
    a = p.parse_args(argv)

    if a.cmd == "fetch":
        from agnobet_ml import datasets

        _print(datasets.fetch_unsw() if a.what == "unsw" else datasets.fetch_unsw_bro())
        return 0
    if a.cmd == "prepare":
        from agnobet_ml import prepare

        man = prepare.prepare(a.source)
        _print({k: man[k] for k in ("split_protocol", "splits") if k in man})
        return 0
    sync = {
        "parity": cmd_parity,
        "train": cmd_train,
        "reproduce": cmd_reproduce,
        "anomaly-benchmark": cmd_benchmark,
    }
    if a.cmd in sync:
        return sync[a.cmd](a)
    asyncs = {
        "register": _register,
        "verify": _verify,
        "status": _status,
        "infer": _infer,
        "drift": _drift,
        "anomaly": _anomaly,
    }
    return asyncio.run(asyncs[a.cmd](a))


if __name__ == "__main__":
    raise SystemExit(main())
