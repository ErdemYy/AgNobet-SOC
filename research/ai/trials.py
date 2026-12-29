"""MASTER-13. Kayıt üzerinde model denemesi, komut satırından. / Model trials on stored recordings.

    python -m research.ai.trials prepare               bir kez: model ve kayıt dosyalarını hazırlar
    python -m research.ai.trials list                  denenebilecek modeller ve kayıtlar
    python -m research.ai.trials run <model> <kayıt>   dener ve özetini yazar
    python -m research.ai.trials run <model> <kayıt> --json <dosya>

The application's page "Model denemeleri" runs the same function on the same files. The files stay
on this computer, outside the project and outside every package: office traffic of a public data
set (CICIDS2017), alone or with a malware recording (IoT-23) laid over it on purpose.
"""

import argparse
import json
import sys
from collections.abc import Iterator, Sequence
from importlib import import_module
from pathlib import Path
from typing import Any

from research.ai import deviation_data as data
from research.ai import deviation_mix as mix
from research.ai import sensor, three_data, three_models
from research.ai.features import Record

catalog: Any = import_module("ai_trial_catalog")
COMPUTER = "H"
# id in the catalogue -> what it is made of: start of the clean part, malware, its half hour
RECIPES: dict[str, tuple[int, str | None, int]] = {
    "normal-1": (mix.STARTS[0], None, 0),
    "normal-2": (mix.STARTS[1], None, 0),
    "mixed-hide-and-seek": (mix.STARTS[0], "hide_and_seek", 0),
    "mixed-hakai": (mix.STARTS[0], "hakai", 21_600),
    "mixed-torii": (mix.STARTS[0], "torii", 0),
}
SOURCES = {
    "isolation-forest": f"isolation_forest-{COMPUTER}-{three_models.SEEDS[0]}",
    "autoencoder": f"autoencoder-{COMPUTER}-{three_models.SEEDS[0]}",
    "lightgbm": f"lightgbm-without-hide_and_seek-{three_models.SEEDS[0]}",
    "median": f"robust-{COMPUTER}-{three_models.SEEDS[0]}",
}


def rows(name: str) -> Iterator[Record]:
    start, family, later = RECIPES[name]
    return mix.mixed(COMPUTER, start, family, later)


def build(kind: str, name: str) -> Path:
    """One file from what the experiments left on this computer; into place only when whole."""
    path: Path = catalog.folder() / kind / f"{name}{catalog.ENDINGS[kind]}"
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".partial")
    if kind == "models":
        source = three_data.store() / "models" / f"{SOURCES[name]}.json"
        part.write_bytes(source.read_bytes())
    else:
        sensor.capture_module()
        data.pcap(part, rows(name))
    part.replace(path)
    return path


def prepare() -> dict[str, str]:
    """Makes what is missing or changed and compares every file with the reviewed digests."""
    out = {}
    for kind, known in (("models", catalog.MODELS), ("recordings", catalog.RECORDINGS)):
        for name, item in known.items():
            try:
                catalog.opened(kind, item)
                out[name] = "ready"
            except catalog.Unavailable:
                try:
                    build(kind, name)
                    catalog.opened(kind, item)
                    out[name] = "made"
                except FileNotFoundError:
                    out[name] = "source_missing"
                except catalog.Unavailable as why:
                    out[name] = str(why)
    return out


def pins() -> dict[str, Any]:
    """For the reviewer who fills the catalogue: digest and size of what would be made."""
    out: dict[str, Any] = {}
    for kind, names in (("models", SOURCES), ("recordings", RECIPES)):
        for name in names:
            raw = build(kind, name).read_bytes()
            out[name] = {"sha256": three_models.digest(raw), "bytes": len(raw)}
            if kind == "recordings":
                out[name]["packets"] = sum(1 for _ in sensor.records(_opened(raw)))
    return out


def _opened(raw: bytes) -> Any:
    import io

    return io.BytesIO(raw)


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def text(result: dict[str, Any]) -> str:
    """A short Turkish summary; the page tells the same with the same numbers."""
    model, recording = catalog.MODELS[result["model"]], catalog.RECORDINGS[result["recording"]]
    kind = (
        "normal trafik"
        if recording["malware"] is None
        else (f"yapay karışım ({recording['malware']}, {clock(recording['laidFrom'])}'dan sonra)")
    )
    both, time = result["comparison"], result["timing"]
    lines = [
        f"Model   : {result['model']} ({model['family']}, araştırma modeli)",
        f"Kayıt   : {result['recording']} — {kind}, {clock(result['seconds'])} dakika",
        f"Puan    : {result['scored']}/{result['windows']} pencere; "
        f"eşik {result['threshold']:.4f}; eşiği aşan {result['marked']}",
        f"Süre    : {time['totalMs'] / 1000:.1f} sn; ilk puan {time['firstScoreAfterSeconds']}. sn",
        "", "Modelin olağan dışı bulduğu bölümler:",
    ]  # fmt: skip
    lines += [f"  {clock(p['from'])}–{clock(p['to'])}  en yüksek {p['peak']:.4f}  "
              + ", ".join(d["name"] for d in p["drivers"]) for p in result["unusual"]] or [
                  "  yok"]  # fmt: skip
    lines += ["", "Sekiz kuralın aynı sürede verdiği uyarılar:"]
    lines += [f"  {clock(p['from'])}–{clock(p['to'])}  {p['detector']}"
              for p in result["rules"]["periods"]] or ["  yok"]  # fmt: skip
    shared = [f"İkisi de: {both['both']}", f"yalnız model: {both['onlyModel']}",
              f"yalnız kurallar: {both['onlyRules']}"]  # fmt: skip
    lines += ["", "   ".join(shared), "Bir işaret tek başına saldırı demek değildir. "
              "Canlı alarmlar değişmedi."]  # fmt: skip
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> None:
    plain = argparse.RawTextHelpFormatter
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=plain)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "list", "pins"):
        commands.add_parser(name)
    one = commands.add_parser("run")
    one.add_argument("model", choices=list(catalog.MODELS))
    one.add_argument("recording", choices=list(catalog.RECORDINGS))
    one.add_argument("--json", type=Path)
    given = parser.parse_args(arguments)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    if given.command == "run":
        worker: Any = import_module("ai_trial_worker")
        try:
            result = worker.result(given.model, given.recording)
        except catalog.Unavailable as why:
            raise SystemExit(f"{why}: python -m research.ai.trials prepare") from why
        if given.json:
            given.json.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        print(text(result))
    else:
        out = {"prepare": prepare, "list": catalog.public, "pins": pins}[given.command]()
        print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
