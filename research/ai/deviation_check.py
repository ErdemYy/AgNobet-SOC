"""MASTER-07. A learned model's real score beside V1's unchanged decision, in one offline command.

    python -m research.ai.deviation_check                the kept recording, else invented traffic
    python -m research.ai.deviation_check synthetic      prepare, train, save, load, replay, compare
    python -m research.ai.deviation_check recorded       one device's first 45 minutes of a day the
                                                         model did not see in training
    ... --json <file>                                    writes the same result as JSON

No capture, no network, no administrator right. The packets go through the product's ``Capture`` and
V1 detectors twice: alone, and with the shadow queue, a new worker process that reads the pinned
model file, and the device inventory (fed by an invented cache). The product itself pins no model;
the pin used here lives in this command only.
"""
# ruff: noqa: RUF001 - the printed result is Turkish

import argparse
import hashlib
import json
import math
import random
import secrets
import shutil
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from importlib import import_module
from ipaddress import ip_address
from pathlib import Path
from typing import Any

from research.ai import bench3, sensor
from research.ai import deviation as dv
from research.ai import deviation_data as data
from research.ai.fast import FastWindows
from research.ai.features import Record
from research.detection.release_parity import stable

START = 1_700_000_000.0
SYNTHETIC_HOST = "10.9.0.20"
SYNTHETIC = "SYNTHETIC_PIPELINE_ONLY"
BATCH = 256


# ------------------------------------------------------------------------------- invented traffic
def frame(src: str, dst: str, sport: int, dport: int, flags: int, proto: int, size: int) -> Record:
    from research.ai.tests.test_ai_fast import frame as make

    body = make(src, dst, sport, dport, flags=flags, proto=proto)
    return 0.0, len(body) + size, body


def ordinary(seed: int, seconds: int, strange_from: int | None = None) -> Iterator[Record]:
    """One invented computer: pages in bursts, lookups and quiet minutes. From ``strange_from`` on
    it also tries many addresses it never contacted before."""
    rng = random.Random(seed)  # noqa: S311 - repeatable, not a secret
    now, port = 0.0, 40_000
    out: list[Record] = []

    def add(at: float, a: str, b: str, sp: int, dp: int, flags: int, proto: int, size: int) -> None:
        out.append((START + at, *frame(a, b, sp, dp, flags, proto, size)[1:]))

    while now < seconds:
        busy = 0.4 + 0.6 * math.sin(now / 900) ** 2
        now += rng.expovariate(busy)
        port = 40_000 + (port + 1) % 20_000
        peer = f"203.0.113.{1 + int(rng.paretovariate(1.2)) % 60}"
        add(now, SYNTHETIC_HOST, "10.9.0.1", port, 53, 0, 17, 0)
        add(now + 0.01, "10.9.0.1", SYNTHETIC_HOST, 53, port, 0, 17, 90)
        add(now + 0.02, SYNTHETIC_HOST, peer, port, 443, 2, 6, 0)
        add(now + 0.05, peer, SYNTHETIC_HOST, 443, port, 18, 6, 0)
        for i in range(rng.randrange(2, 9)):
            add(now + 0.1 + i / 50, peer, SYNTHETIC_HOST, 443, port, 16, 6, rng.randrange(1400))
            add(now + 0.11 + i / 50, SYNTHETIC_HOST, peer, port, 443, 16, 6, 0)
        if strange_from is not None and now > strange_from:
            for i in range(rng.randrange(8, 16)):
                other = f"198.51.{rng.randrange(100, 104)}.{rng.randrange(1, 255)}"
                add(now + i / 40, SYNTHETIC_HOST, other, port + i, 8443, 2, 6, 0)
    yield from sorted(out, key=lambda r: r[0])


# --------------------------------------------------------------------------- through the product
class Cache:
    """An invented neighbour cache in the place of the Windows one."""

    def __init__(self, host: str) -> None:
        product: Any = import_module("network_inventory")
        base = host.rsplit(".", 1)[0]
        self.rows = [
            product.Neighbor(
                ip_address(f"{base}.{n}"), b"\x00\x00\x5e\x00\x53" + bytes([n]), "stale", False
            )
            for n in range(100, 140)
        ]

    def read(self, _interface: str) -> tuple[list[Any], int]:
        return self.rows, 0


def through_capture(
    rows: Iterable[Record], host: str, tap: Any = None, *,
    inventory: bool = False, wait: bool = False, every: float = 0.05,
) -> dict[str, Any]:  # fmt: skip
    """The product's capture object, detectors and alert book, with packet time as the clock.

    ``wait`` holds the replay back instead of filling the shadow's queue. ``every`` is the pause
    between two inventory steps in seconds; the product takes one."""
    capture_module: Any = sensor.capture_module()
    alerts: Any = import_module("live_alerts")
    places: Any = import_module("network_inventory")
    clock, signals = [0.0], []
    book = alerts.AlertEngine(None, clock=lambda: clock[0])

    def sink(signal: dict[str, Any]) -> dict[str, Any]:
        kept = json.loads(json.dumps(stable(signal)))
        done: dict[str, Any] = book.ingest(signal)
        signals.append(kept | {"decision": done["decision"]})
        return done

    local = frozenset({ip_address(host)})
    cap = capture_module.Capture(flow_features=False)
    cap.key, cap.ids_sink, cap.network_key = b"k" * 32, sink, b"n" * 32
    cap.selected, cap.started, cap.started_at = "offline", time.monotonic(), time.time()
    cap.adapters = [
        {"id": "offline", "name": "", "description": "", "ready": True, "addresses": local}
    ]
    cap.state = "running"
    cap.scopes = places.Scopes([f"{host.rsplit('.', 1)[0]}.0/24"]) if inventory else None
    if tap is not None:
        cap.shadow = type("Hook", (), {"begin": staticmethod(lambda *_: tap)})
    stop, steps, views = threading.Event(), [], Counter[str]()
    threads = []
    if inventory:
        made = places.Inventory(cap.inventory_input, lambda: None, neighbors=Cache(host))
        yes = dict.fromkeys(places.ACKNOWLEDGEMENTS, True)
        made.switch({"enabled": True, "sources": ["windows_neighbors"], "acknowledgements": yes}, 1)

        def ticking() -> None:
            while not stop.wait(every):
                begun = time.perf_counter()
                made.tick()
                steps.append((time.perf_counter() - begun) * 1000)

        def reading() -> None:
            while not stop.wait(every):
                views[made.view("admin", cap.inventory_session, lambda _: True)["state"]] += 1

        threads = [threading.Thread(target=t, daemon=True) for t in (ticking, reading)]
    cap._prepare_capture(local)
    for t in threads:
        t.start()
    base, first, count, last = time.monotonic(), None, 0, 0.0
    each: list[float] = []
    wall, cpu = time.perf_counter(), time.thread_time()
    mark = wall
    for record in rows:
        first = record[0] if first is None else first
        last = max(last, record[0])
        clock[0] = last
        if wait and count % 256 == 0:
            while len(tap.queue) > 10_000 and tap.state != "failed":
                time.sleep(0.002)
        cap.observe(record, local, base + record[0] - first)
        count += 1
        if count % BATCH == 0:
            before, mark = mark, time.perf_counter()
            each.append((mark - before) * 1000)
    spent = {"wall": time.perf_counter() - wall, "cpu": time.thread_time() - cpu}
    if tap is not None:
        tap.finish()
    cap.ids.finish()
    stop.set()
    for t in threads:
        t.join(5)
    keep = ("packets", "bytes", "protocols", "rate", "liveIds")
    status = {k: v for k, v in cap.status().items() if k in keep}
    summary = {k: v for k, v in book.summary()["alerts"]["live"].items() if k != "lastAlertAt"}
    told = {"signals": signals, "alerts": stable(book.alerts), "shadow": stable(book.shadow),
            "book": summary, "status": stable(status)}  # fmt: skip
    text = json.dumps(told, sort_keys=True, default=str)
    return {
        "packets": count, "signals": len(signals), "alerts": len(book.alerts),
        "byDetector": dict(Counter(s["detector"] for s in signals)),
        "decisions": summary["decisions"], "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "spent": spent, "batchMs": each, "inventorySteps": len(steps), "inventoryStepMs": steps,
        "inventoryViews": dict(views), "captureErrors": cap.ids_errors,
    }  # fmt: skip


def pin(path: Path, table: Any) -> dict[str, Any]:
    return {path.name: {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "id": table.id,
        "version": table.version, "task": table.task, "role": "shadow",
        "approval": "offline check only; not approved for the product",
    }}  # fmt: skip


# --------------------------------------------------------------------------------------- the check
def synthetic(folder: Path) -> tuple[list[Record], str, dict[str, Path], dict[str, Any]]:
    """Prepare, train and save on invented traffic; then a new, partly strange hour to replay."""
    decode = sensor.capture_module().endpoints
    machine = FastWindows([ip_address(SYNTHETIC_HOST)], decode)
    pairs = [*machine.run(ordinary(1, 4 * 3600)), *machine.finish_pairs()]
    rows = [json.loads(data.line(v)) for _, v in pairs]
    train, calibration = dv.split(dv.judge(rows)[0])
    values = [v for _, v in train]
    model = dv.fit_forest(values, dv.SEEDS[0])
    files, gap = {}, 0.0
    for name, table in (
        ("isolation_forest", dv.export_forest(model, "isolation-synthetic")),
        ("robust", dv.fit_robust(values, "robust-synthetic")),
    ):
        fitted = dv.read(dv.raw(table))
        if name == "isolation_forest":
            gap = dv.largest_gap(fitted, model, values + [v for _, v in calibration])
        table["threshold"] = dv.operating_point([fitted.score(v) for _, v in calibration])
        files[name] = folder / f"{name}.json"
        files[name].write_bytes(dv.raw(table))
    facts = {"trainWindows": len(train), "calibrationWindows": len(calibration),
             "largestScoreGapToScikitLearn": gap}  # fmt: skip
    return list(ordinary(2, 2700, strange_from=2100)), SYNTHETIC_HOST, files, facts


def recorded() -> tuple[list[Record], str, dict[str, Path], dict[str, Any]]:
    letter = data.SAMPLE[1]
    results = json.loads((dv.EVIDENCE / "deviation-results.json").read_text(encoding="utf-8"))
    row = next(r for r in results["devices"] if r["device"] == letter)
    folder = data.store() / "models"
    files = {}
    for name in ("isolation_forest", "robust"):
        about = row["methods"][name]
        path = folder / about["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != about["sha256"]:
            raise SystemExit(f"{path.name}: not the file that was evaluated")
        files[name] = path
    with (data.store() / "sample.pcap").open("rb") as stream:
        rows = list(sensor.records(stream))
    facts = {"trainWindows": row["windows"]["train"],
             "calibrationWindows": row["windows"]["calibration"],
             "largestScoreGapToScikitLearn": row["methods"]["isolation_forest"]["largestScoreGap"],
             "planDecision": results["decision"]["isolation_forest"]}  # fmt: skip
    return rows, data.DEVICES[letter], files, facts


def check(kind: str, folder: Path) -> dict[str, Any]:
    rows, host, files, facts = synthetic(folder) if kind == "synthetic" else recorded()
    tables = {name: dv.read(path.read_bytes()) for name, path in files.items()}
    alone = through_capture(rows, host)
    results: dict[str, Any] = {}
    same = True
    for name, path in files.items():
        tap = bench3.shadow(host, pin(path, tables[name]), path.parent)
        tap.start()
        beside = through_capture(rows, host, tap, inventory=True, wait=True)
        tap.join(60)
        same &= beside["sha256"] == alone["sha256"]
        ready = {e["kind"]: (e["state"], e.get("reason")) for e in tap.about["evaluators"]}
        if tap.state != "finished" or ready.get("model", ("no_model",))[0] != "ready":
            raise SystemExit(f"{name}: the shadow process gave no answer: {tap.state}, "
                             f"{tap.reason}, {ready}, {dict(tap.skipped)}")  # fmt: skip
        machine = FastWindows([ip_address(host)], sensor.capture_module().endpoints)
        vectors = [v for _, v in [*machine.run(rows), *machine.finish_pairs()]]
        direct = [tables[name].judge(v.named(), v.missing, v.quality["flags"]) for v in vectors]
        got = [next(r for r in w["results"] if r["kind"] == "model") for w in tap.kept]
        pairs = zip(direct, got, strict=True)
        equal = all(a == (b["state"], b["reason"], b["score"]) for a, b in pairs)
        scored = [i for i, r in enumerate(got) if r["score"] is not None]
        if not scored:
            raise SystemExit(f"{name}: no window was scored ({tap.state}, {tap.reason})")
        ranked = sorted(scored, key=lambda i: got[i]["score"])

        def shown(i: int, vectors: Any = vectors, got: Any = got) -> dict[str, Any]:
            named = vectors[i].named()
            inputs = {n: named[n] for n in dv.product.NAMES}
            return {
                "window": i, "secondsFromStart": vectors[i].start - vectors[0].start,
                "score": got[i]["score"], "threshold": got[i]["threshold"],
                "state": got[i]["state"], "inputs": {
                    k: None if v is None else round(v, 4) for k, v in inputs.items()},
            }  # fmt: skip

        results[name] = {
            "model": {"id": tables[name].id, "version": tables[name].version,
                      "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "bytes": path.stat().st_size},
            "loadedInNewProcess": tap.about["evaluators"][1]["state"] == "ready",
            "processState": tap.state, "windows": len(got), "scored": len(scored),
            "flagged": sum(r["state"] == "candidate" for r in got),
            "abstained": dict(Counter(r["reason"] for r in got if r["state"] == "abstained")),
            "sameAsDirectComputation": equal, "queueLoss": sum(tap.skipped.values()),
            "typicalWindow": shown(ranked[len(ranked) // 2]), "highestWindow": shown(ranked[-1]),
        }  # fmt: skip
    v1 = {k: alone[k] for k in ("packets", "signals", "alerts", "decisions", "sha256")}
    return {
        "schema": "agnobet-deviation-check-v1",
        "dataKind": SYNTHETIC if kind == "synthetic" else "RECORDED_DEVELOPMENT_DATA",
        "scoreMeaning": "distance from the usual level; no probability and no attack verdict",
        "facts": facts, "models": results, "v1": v1 | {"identicalWithModelAndInventory": same},
        "productPinsAModel": bool(import_module("ai_shadow_models").PINNED_MODELS),
        "ok": same and all(r["sameAsDirectComputation"] and r["loadedInNewProcess"]
                           and r["queueLoss"] == 0 for r in results.values()),
    }  # fmt: skip


def told(result: dict[str, Any]) -> str:
    """The result for a person, in Turkish."""
    kind = {SYNTHETIC: "yapay trafik (yalnız hattın çalıştığını gösterir)"}
    lines = [
        f"Veri türü      : {kind.get(result['dataKind'], 'kayıtlı geliştirme verisi, tek cihaz')}",
        f"Eğitim penceresi: {result['facts']['trainWindows']}",
        "Puanın anlamı  : bu bilgisayarın olağan düzeyinden uzaklık; saldırı olasılığı değildir",
    ]
    for name, r in result["models"].items():
        lines += [
            "", f"Model: {name}  ({r['model']['id']}, {r['model']['version']})",
            f"  sha256 {r['model']['sha256'][:16]}…  yeni süreçte yüklendi: "
            f"{'evet' if r['loadedInNewProcess'] else 'HAYIR'}",
            f"  pencere {r['windows']}, puanlanan {r['scored']}, eşiği aşan {r['flagged']}, "
            f"çekimser {r['abstained']}",
            f"  doğrudan hesapla aynı: {'evet' if r['sameAsDirectComputation'] else 'HAYIR'}",
        ]  # fmt: skip
        for title, w in (("olağan", r["typicalWindow"]), ("en yüksek", r["highestWindow"])):
            i = w["inputs"]
            lines.append(
                f"  {title} pencere (+{w['secondsFromStart']} sn): puan {w['score']:.6f}, eşik "
                f"{w['threshold']:.6f} → {w['state']}; paket/sn {i['packets_per_second']}, "
                f"uzak uç {i['remote_hosts']}, denenen hedef (10 dk) {i['attempt_targets_10m']}"
            )
    v1 = result["v1"]
    lines += [
        "", f"V1 kuralları   : {v1['packets']} paket, {v1['signals']} sinyal, {v1['alerts']} alarm",
        "V1 kararı model ve envanter açıkken: "
        + ("DEĞİŞMEDİ" if v1["identicalWithModelAndInventory"] else "FARKLI"),
        f"Üründe onaylı model: {'var' if result['productPinsAModel'] else 'yok (gölge kapalı)'}",
        f"SONUÇ: {'TAMAM' if result['ok'] else 'BAŞARISIZ'}",
    ]  # fmt: skip
    return "\n".join(lines)


@contextmanager
def scratch() -> Iterator[Path]:
    """A new folder with the ordinary rights of TEMP. ``tempfile`` would give it to the owner and
    the administrators only; from an elevated shell the owner is the administrators group, and the
    shadow process, which runs without those rights, could not read its model there."""
    path = Path(tempfile.gettempdir()) / f"agnobet-m07-{secrets.token_hex(8)}"
    path.mkdir()
    try:
        yield path
    finally:
        shutil.rmtree(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kind", nargs="?", choices=("synthetic", "recorded"))
    parser.add_argument("--json", type=Path)
    given = parser.parse_args()
    kept = (data.store() / "sample.pcap").is_file() and (data.store() / "models").is_dir()
    kind = given.kind or ("recorded" if kept else "synthetic")
    with scratch() as folder:
        result = check(kind, folder)
    print(told(result))
    if given.json:
        given.json.write_text(dv.text(result), encoding="utf-8", newline="\n")
    return int(not result["ok"])


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
