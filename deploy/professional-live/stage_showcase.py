"""Reuse the verified offline-replay showcase from an already validated Windows package.

The source tree does not carry the CICIDS2017 header-only excerpts, so `/windows/replay`
answers 404 there. This script copies them from a clean-extracted package into
`deploy/professional-live/showcase/` (git-ignored) after checking every byte:

* each file must match the package's `WINDOWS_LIVE_MANIFEST.json`, and
* each file must match the digests pinned below (independent of the package), and
* each case file must match the digest that the pinned `index.json` declares.

Nothing is downloaded and no raw PCAP is read: only the bounded excerpts that
`prepare_showcase.py` already produced are copied. Replay results stay `offline_replay`.

Usage (from deploy/professional-live):
    python stage_showcase.py <extracted-package-dir> [--dest <dir>]
"""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile

from showcase import PIN, catalog

ROOT = Path(__file__).resolve().parent

# Digests of the showcase verified in windows-claude-full-soc-20261208 (see
# docs/reports/AGNOBET_PRODUCT_COMPLETION_TRACKER_TR.md). Case files are pinned twice:
# here and through the pinned index.json.
PINNED = {
    "index.json": "c0d3de8a988673469fa91a641de2d4b94f581815c35d4b4b81166d31e475938c",
    "portscan.json": "70651740befc664db72467f08007d4d535e77900b7d071665de198a5e675cacd",
    "portscan.txt": PIN,
    "portscan.pcap": "6c529ee4a0e8994ae81399dfb512fc0cab955f12fd5fae77e7c4201cf26c3e84",
    "dos.pcap": "8fa08805822298763fb07480c454f75cb08f65715cdd89ece6a5a441c7f3acf4",
    "ddos.pcap": "c9890ffa24ffe7e19416d174db556947e86eb69ad957011de0ae589534e7d974",
    "ddos_friday_extended.json": "92d8453aeeb7728343db0e57de07bd8e011a5a7b3380e2ebf865fa0711bddfa9",
}
# Shared live feature counters the showcase build requires (build.py --cicids-evaluation).
EVALUATION = ("cicids2017-evaluation.json", "1a09524120a5c706bd4ec02e2a623eb814e6497e9daf363f51d69d833a6aa471")
FILE_LIMIT = 4 * 1024 * 1024
MANIFEST_LIMIT = 4 * 1024 * 1024


class StageError(ValueError):
    pass


def _read(path, limit=FILE_LIMIT):
    if path.is_symlink() or not path.is_file():
        raise StageError(f"missing:{path.name}")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise StageError(f"too_large:{path.name}")
    return raw


def verify_package(package, pinned=PINNED, evaluation=EVALUATION):
    """Return {relative name: bytes} for the showcase files after all integrity checks."""
    package = Path(package)
    manifest = json.loads(_read(package / "WINDOWS_LIVE_MANIFEST.json", MANIFEST_LIMIT))
    if not isinstance(manifest, dict):
        raise StageError("manifest_shape")
    files = {}
    wanted = {f"showcase/{name}": digest for name, digest in pinned.items()}
    if evaluation:
        wanted[evaluation[0]] = evaluation[1]
    for name, digest in wanted.items():
        raw = _read(package / "app" / name)
        actual = sha256(raw).hexdigest()
        if manifest.get(f"app/{name}") != actual:
            raise StageError(f"manifest_mismatch:{name}")
        if actual != digest:
            raise StageError(f"pin_mismatch:{name}")
        files[name] = raw
    index = json.loads(files["showcase/index.json"])
    for case, info in index.items():
        name = f"showcase/{case}.json" if case == "ddos_friday_extended" else f"showcase/{case}.pcap"
        if name not in files or sha256(files[name]).hexdigest() != info.get("sha256"):
            raise StageError(f"index_mismatch:{case}")
    return files


def stage(package, dest=ROOT, pinned=PINNED, evaluation=EVALUATION):
    """Copy the verified files under `dest` (showcase/ + evaluation), atomically per directory."""
    files = verify_package(package, pinned, evaluation)
    dest = Path(dest)
    target = dest / "showcase"
    if target.exists():
        raise StageError("showcase_exists")
    staging = Path(tempfile.mkdtemp(prefix=".showcase-", dir=dest))
    try:
        (staging / "showcase").mkdir()
        for name, raw in files.items():
            if name.startswith("showcase/"):
                (staging / name).write_bytes(raw)
        if catalog(staging) is None:  # same parser and manifest checks the server uses
            raise StageError("catalog_unreadable")
        if evaluation:
            out = dest / evaluation[0]
            if out.exists() and sha256(out.read_bytes()).hexdigest() != evaluation[1]:
                raise StageError("evaluation_conflict")
            if not out.exists():
                out.write_bytes(files[evaluation[0]])
        os.replace(staging / "showcase", target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("package", type=Path, help="clean-extracted Windows package (contains WINDOWS_LIVE_MANIFEST.json)")
    parser.add_argument("--dest", type=Path, default=ROOT)
    args = parser.parse_args()
    target = stage(args.package, args.dest)
    print(json.dumps({"staged": str(target), "files": sorted(PINNED), "source": "offline_replay"}))


if __name__ == "__main__":
    main()
