"""Safe extraction of the ET Open archive: regular files only, no absolute paths, no '..', no links."""
import json, sys, tarfile, hashlib
from pathlib import Path, PurePosixPath
archive, dest = Path(sys.argv[1]), Path(sys.argv[2])
if dest.exists(): raise SystemExit(f"refusing to reuse {dest}")
dest.mkdir(parents=True)
members, rejected, total = [], [], 0
with tarfile.open(archive, "r:gz") as tf:
    for m in tf.getmembers():
        p = PurePosixPath(m.name)
        if m.isdir():
            continue
        if not m.isfile() or p.is_absolute() or ".." in p.parts or m.size > 100 * 2**20:
            rejected.append({"name": m.name, "type": m.type.decode() if isinstance(m.type, bytes) else str(m.type)}); continue
        target = dest.joinpath(*p.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        data = tf.extractfile(m).read()
        target.write_bytes(data); total += len(data)
        members.append({"name": m.name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
print(json.dumps({"files": len(members), "bytes": total, "rejected": rejected}, indent=1))
(dest.parent / "extract-manifest.json").write_text(json.dumps({"archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
    "files": members, "rejected": rejected}, indent=1), encoding="utf-8")
