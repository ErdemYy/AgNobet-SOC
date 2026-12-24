"""What the real Suricata and Zeek containers do with recorded files, step by step (RC4).

    python -m scripts.engine_offline_check --work <new folder> --result <new file>

Runs the pinned local images through the product's own code, on two synthetic captures that the
repository builds itself. The containers have no network; nothing is sent, captured or downloaded.
Reading, output, parsing, sensor identity and time are judged apart. Then lines of the real output
are lost, repeated, damaged or late, and the effect is measured. The path from Redis to the API is
the subject of ``scripts.v1_local_rehearsal``; nothing here claims it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from agnobet_correlator.scenario import write_scenario
from agnobet_detector.config import DetectorSettings, load_config
from agnobet_detector.engine import Engine as Detector
from agnobet_ingest import normalize as n
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.engines import Engine, EngineStatus, build_command, engine_version, run_engine
from agnobet_ingest.fixture import write_fixture
from agnobet_ingest.pcap import PcapRejected, validate_pcap
from agnobet_ingest.pipeline import ruleset_id
from agnobet_schema import NetworkEvent, Origin
from agnobet_schema.models import SensorKind
from scripts.v1_local_acceptance import engine_images, require

BAD_LINES = {
    "cut_line": (b'{"timestamp": "2026-01-0', "invalid_json"),
    "not_text": (b"\xff\xfe\x00garbage", "invalid_json"),
    "not_an_object": (b"[1, 2]", "not_an_object"),
}


def identity(events: list[NetworkEvent]) -> list[str]:
    return sorted(str(e.id) for e in events)


def detect(events: list[NetworkEvent], held_back: int = 0) -> dict:
    """Signals of the main system's detector; the last ``held_back`` events come after the end."""
    engine = Detector(load_config(), DetectorSettings(_env_file=None))
    first = events[: len(events) - held_back]
    for event in first:
        engine.process(event)
    engine.finish()
    answers = Counter(engine.process(e) for e in events[len(first) :])
    signals, late = engine.take()
    return {
        "signals": sorted(
            f"{s.signal.rule_id}|{s.row['src_ip']}|{s.row['dst_ip']}" for s in signals
        ),
        "late_answers": dict(answers),
        "late_records": len(late),
        "late_reasons": sorted({record.reason for record in late}),
    }


def one_capture(settings: IngestSettings, pcap: Path, versions: dict[Engine, str]) -> dict:
    info = validate_pcap(pcap, max_bytes=settings.max_pcap_bytes)
    run = uuid4()
    folder = settings.runs_dir / run.hex
    (folder / "input").mkdir(parents=True)
    shutil.copyfile(pcap, folder / "input" / "capture.pcap")
    found: dict = {"pcap_sha256": info.sha256, "packets": info.packet_count, "engines": {}}
    events: list[NetworkEvent] = []
    for engine in Engine:
        argv = build_command(settings, engine, folder, "x")
        require(argv[argv.index("--network") + 1] == "none", "The container would have a network.")
        ran = run_engine(settings, engine, folder, run.hex, versions[engine])
        context = n.NormalizeContext(
            run, info.sha256, Origin.LAB_SIMULATION, datetime.now(UTC), versions[engine],
            ruleset_id(settings),
        )  # fmt: skip
        source = ran.output_dir / "eve.json" if engine is Engine.SURICATA else ran.output_dir
        read = n.normalize_suricata if engine is Engine.SURICATA else n.normalize_zeek
        result = read(source, context)
        times = [e.observed_at for e in result.events]
        found["engines"][engine.value] = {
            "process": {"status": ran.status.value, "exit_code": ran.exit_code,
                        "seconds": ran.duration_seconds, "network": "none"},
            "output_lines": ran.log_files,
            "parsing": {"records": result.records, "events": len(result.events),
                        "duplicates": result.duplicates, "skipped": dict(result.skipped),
                        "rejected": len(result.rejections)},
            "sensor_identity": {e.sensor_id for e in result.events}
            == {n.sensor_id(SensorKind(engine.value))}
            and {e.provenance.origin for e in result.events} == {Origin.LAB_SIMULATION}
            and {e.source.engine_version for e in result.events} == {versions[engine]},
            "time": {"first": min(times).isoformat(), "last": max(times).isoformat()},
        }  # fmt: skip
        require(ran.status is EngineStatus.SUCCEEDED, f"{engine.value}: {ran.error_code}")
        found[f"_{engine.value}"] = (read, source, context, result)
        events += result.events
    found["_events"] = events
    return found


def damage(kept: tuple, work: Path) -> dict:
    """The same real output, read again after something happened to its files."""
    read, source, context, clean = kept
    single = source.is_file()

    def again(name: str, change) -> n.NormalizationResult:
        copy = work / f"{context.engine_version}-{name}"
        if single:
            copy.mkdir()
            shutil.copyfile(source, copy / source.name)
        else:
            shutil.copytree(source, copy, ignore=shutil.ignore_patterns("*.txt"))
        change(copy)
        return read(copy / source.name if single else copy, context)

    main = source.name if single else "conn.log"
    baseline = identity(clean.events)
    out: dict = {}

    def twice(folder: Path) -> None:
        path = folder / main
        path.write_bytes(path.read_bytes() * 2)

    result = again("repeated", twice)
    out["repeated_lines"] = {"lines_repeated": result.duplicates,
                             "new_events": len(result.events) - len(baseline),
                             "same_events": identity(result.events) == baseline}  # fmt: skip

    def spoil(folder: Path) -> None:
        with (folder / main).open("ab") as fh:
            for line, _ in BAD_LINES.values():
                fh.write(line + b"\n")

    result = again("damaged", spoil)
    codes = sorted(r.code for r in result.rejections)
    require(codes == sorted(c for _, c in BAD_LINES.values()), "Damaged lines were not refused.")
    out["damaged_lines"] = {"added": len(BAD_LINES), "rejected": len(result.rejections),
                            "reasons": sorted({r.code for r in result.rejections}),
                            "same_events": identity(result.events) == baseline}  # fmt: skip

    def turn(folder: Path) -> None:
        path = folder / main
        path.write_bytes(b"".join(reversed(path.read_bytes().splitlines(keepends=True))))

    result = again("late", turn)
    out["lines_out_of_order"] = {"rejected": len(result.rejections),
                                 "same_events": identity(result.events) == baseline}  # fmt: skip
    if single:
        try:
            again("missing", lambda folder: (folder / main).unlink())
            out["missing_file"] = "accepted"
        except FileNotFoundError:
            out["missing_file"] = "stops with an error; no empty result"
    else:
        result = again("missing", lambda folder: (folder / main).unlink())
        lost = Counter(e.source.log_file for e in clean.events)[main]
        out["missing_conn_log"] = {
            "events_lost": len(baseline) - len(result.events), "conn_events": lost,
            "rejected": len(result.rejections),
            "loss_named_in_result": "conn" in result.source_gaps,
            "others_without_transport": sum(e.transport.value == "other" for e in result.events),
        }  # fmt: skip
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    args = parser.parse_args()
    if args.work.exists() or args.result.exists():
        parser.error("work folder and result file must be new")
    args.work.mkdir(parents=True)
    images = engine_images(False)  # local images only; also checks both versions in the binaries
    settings = IngestSettings(
        _env_file=None, data_dir=args.work / "data",
        suricata_image=images["suricata"]["id"], zeek_image=images["zeek"]["id"],
    )  # fmt: skip
    versions = {engine: engine_version(settings, engine) for engine in Engine}
    report: dict = {
        "label": "TEST / OFFLINE", "scope": "synthetic captures, containers without network",
        "versions": {k.value: v for k, v in versions.items()},
        "images": {k: images[k]["id"] for k in ("suricata", "zeek")},
    }  # fmt: skip
    broken = args.work / "broken.pcap"
    broken.write_bytes(b"not a capture" * 40)
    try:
        validate_pcap(broken, max_bytes=settings.max_pcap_bytes)
        report["damaged_capture"] = "accepted"
    except PcapRejected as exc:
        report["damaged_capture"] = f"refused before any engine: {exc.code}"
    for name, write in (("fixture", write_fixture), ("scenario", write_scenario)):
        found = one_capture(settings, write(args.work / f"{name}.pcap"), versions)
        if name == "scenario":
            # Events of one instant keep one order, so the held-back part is the same in every run.
            events = sorted(
                found["_events"],
                key=lambda e: (e.observed_at, e.source.log_file, e.source.line_number),
            )
            whole, turned = detect(events), detect(events[::-1])
            cut = detect(events, held_back=50)
            repeated = detect([e for e in events for _ in (0, 1)])
            found["detector"] = {
                "signals": len(whole["signals"]),
                "rules": dict(Counter(s.split("|")[0] for s in whole["signals"])),
                "same_signals_out_of_order": turned["signals"] == whole["signals"],
                "same_signals_when_repeated": repeated["signals"] == whole["signals"],
                "events_after_the_end": {k: v for k, v in cut.items() if k != "signals"},
            }
            for engine in Engine:
                kept = found[f"_{engine.value}"]
                found["engines"][engine.value]["damage"] = damage(kept, args.work)
        report[name] = {k: v for k, v in found.items() if not k.startswith("_")}
    body = json.dumps(report, indent=1, ensure_ascii=False)
    args.result.write_text(body + "\n", encoding="utf-8", newline="\n")
    print(body)
    print("sha256", hashlib.sha256((body + "\n").encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
