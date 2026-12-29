"""MASTER-07. Usual-traffic windows from a recording of your own computer. Off unless asked for.

    python -m research.ai.deviation_own prepare <recording> --address <own address> [...]
                                        --own-computer --own-network
    python -m research.ai.deviation_own list
    python -m research.ai.deviation_own train <id>
    python -m research.ai.deviation_own purge <id> | --expired | --all

It records nothing and starts no capture: it reads a pcap or pcapng file that already exists, in
memory, and keeps only window summaries: the numbers of the v2 features, why one is missing, and
the quality of the window. No address, port, name, payload, file name or date is kept; window times
count from zero. Each recording is a network of its own and is never joined with another one.
Summaries are deleted after 14 days by the next command, or at once with ``purge``. Ctrl+C leaves
nothing behind. A model trained here stays in the research folder; the product does not read it.
"""

import argparse
import gzip
import hashlib
import json
import secrets
import shutil
import time
from collections import Counter
from ipaddress import ip_address
from pathlib import Path
from typing import Any

from research.ai import deviation as dv
from research.ai import deviation_data as data
from research.ai import sensor
from research.ai.fast import FastWindows
from research.ai.features2 import SCHEMA_SHA256

KEEP_DAYS = 14
SCHEMA = "agnobet-window-summary-v1"


def folder() -> Path:
    return data.store() / "own"


def entries() -> list[dict[str, Any]]:
    """What this tool made itself; any other folder is left alone."""
    out = []
    for path in sorted(folder().glob("*/source.json")):
        about = json.loads(path.read_text(encoding="utf-8"))
        if about.get("schema") == SCHEMA and about.get("id") == path.parent.name:
            out.append(about)
    return out


def purge(chosen: str | None = None, *, expired: bool = False) -> list[str]:
    now, gone = time.time(), []
    for about in entries():
        if about["id"] == chosen or (expired and now >= about["deleteAfter"]):
            shutil.rmtree(folder() / about["id"])
            gone.append(about["id"])
    return gone


def prepare(recording: Path, addresses: list[str], *, computer: bool, network: bool) -> Any:
    if not (computer and network):
        raise SystemExit(
            "needs --own-computer and --own-network: your own statement, not a default"
        )
    sensor.refuse_evaluation_data(recording)
    local = [ip_address(a) for a in addresses]
    machine = FastWindows(local, sensor.capture_module().endpoints)
    stats: Counter[str] = Counter()
    name = secrets.token_hex(6)
    part = folder() / f"{name}.partial"
    part.mkdir(parents=True)
    try:
        count, first, flags = 0, None, Counter[str]()
        with (
            sensor.open_recording(recording) as stream,
            gzip.open(part / "windows.jsonl.gz", "wt", encoding="utf-8") as out,
        ):

            def write(pairs: Any) -> None:
                nonlocal count, first
                for _, vector in pairs:
                    row = json.loads(data.line(vector))
                    first = row["start"] if first is None else first
                    row["start"] -= first
                    flags.update(row["quality"]["flags"])
                    count += 1
                    out.write(json.dumps(row, allow_nan=False) + "\n")

            write(machine.run(data.ordered(sensor.records(stream), stats)))
            write(machine.finish_pairs())
        if not count:
            raise SystemExit("no packet of the given address in this recording; nothing kept")
        now = time.time()
        about = {
            "schema": SCHEMA, "id": name, "source": "a recording the user owns, by own statement",
            "statements": {"ownComputer": True, "ownNetwork": True},
            "featureSchemaSha256": SCHEMA_SHA256, "windows": count, "packets": machine.count,
            "qualityFlags": dict(flags), "packetOrder": dict(stats),
            "createdAt": now, "deleteAfter": now + KEEP_DAYS * 86_400,
        }  # fmt: skip
        (part / "source.json").write_text(dv.text(about), encoding="utf-8", newline="\n")
        part.rename(folder() / name)
        return about
    finally:
        if part.is_dir():  # stopped or failed: nothing half-made stays
            shutil.rmtree(part)


def train(chosen: str) -> dict[str, Any]:
    """The two methods on one recording. Its own last part sets the threshold; nothing is tested."""
    if chosen not in {e["id"] for e in entries()}:
        raise SystemExit("unknown id; see list")
    home = folder() / chosen
    with gzip.open(home / "windows.jsonl.gz", "rt", encoding="utf-8") as lines:
        rows, reasons = dv.judge([json.loads(line) for line in lines])
    early, late = dv.split(rows)
    parts = {"train": len(early), "calibration": len(late)}
    out: dict[str, Any] = {"id": chosen, "windows": parts, "abstained": dict(reasons)}
    if any(n < dv.MINIMUM[k] for k, n in parts.items()):
        need = {k: dv.MINIMUM[k] for k in parts}
        return out | {"status": "INSUFFICIENT_DATA", "minimum": need, "models": []}
    values = [v for _, v in early]
    model = dv.fit_forest(values, dv.SEEDS[0])
    made = []
    for table in (dv.fit_robust(values, "robust-own"), dv.export_forest(model, "isolation-own")):
        fitted = dv.read(dv.raw(table))
        scores = [s for _, v in late if (s := fitted.score(v)) is not None]
        table["threshold"] = dv.operating_point(scores)
        raw = dv.raw(table)
        (home / f"{table['id']}.json").write_bytes(raw)
        made.append({"id": table["id"], "sha256": hashlib.sha256(raw).hexdigest(),
                     "threshold": table["threshold"]})  # fmt: skip
    gap = dv.largest_gap(dv.read(dv.raw(table)), model, values)
    if gap > dv.TOLERANCE:
        raise SystemExit(f"scores differ from scikit-learn by {gap}; not usable")
    return out | {"status": "TRAINED_NOT_EVALUATED", "models": made, "shadow": "BLOCKED"}


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("prepare")
    first.add_argument("recording", type=Path)
    first.add_argument("--address", nargs="+", required=True)
    first.add_argument("--own-computer", action="store_true")
    first.add_argument("--own-network", action="store_true")
    commands.add_parser("list")
    commands.add_parser("train").add_argument("id")
    last = commands.add_parser("purge")
    which = last.add_mutually_exclusive_group(required=True)
    which.add_argument("id", nargs="?")
    which.add_argument("--expired", action="store_true")
    which.add_argument("--all", action="store_true")
    given = parser.parse_args(arguments)
    gone = purge(expired=True)
    if given.command == "prepare":
        out = prepare(
            given.recording, given.address, computer=given.own_computer, network=given.own_network
        )
    elif given.command == "list":
        out = entries()
    elif given.command == "train":
        out = train(given.id)
    else:
        chosen = [e["id"] for e in entries()] if given.all else [given.id] if given.id else []
        out = {"deleted": gone + [x for c in chosen for x in purge(c)]}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
