"""Independent check of rootfs.tar: forward OCI application (simple model), diff_ids, modes, whiteouts."""
import gzip, hashlib, json, sys, tarfile, posixpath
from pathlib import Path

blobs, rootfs = Path(sys.argv[1]), Path(sys.argv[2])
man = json.loads((blobs / "manifest.json").read_bytes())
cfg = json.loads((blobs / man["config"]["digest"].replace(":", "-")).read_bytes())
diff_ids = cfg["rootfs"]["diff_ids"]
model = {}  # path -> (type, mode, uid, gid, size, sha, linkname)
wh_count = opq_count = 0
deleted_paths = set()

def drop(prefix, keep_self=False):
    for p in [p for p in model if p == prefix or p.startswith(prefix + "/")]:
        if keep_self and p == prefix:
            continue
        del model[p]

for i, layer in enumerate(man["layers"]):
    path = blobs / layer["digest"].replace(":", "-")
    h = hashlib.sha256()
    with gzip.open(path, "rb") as g:
        while c := g.read(1 << 20):
            h.update(c)
    assert "sha256:" + h.hexdigest() == diff_ids[i], f"diff_id mismatch layer {i}"
    # first pass: whiteouts of this layer apply to lower layers only
    entries = []
    with tarfile.open(path, "r|gz") as tf:
        for m in tf:
            name = m.name.lstrip("./") if m.name.startswith("./") else m.name
            name = name.rstrip("/")
            data = tf.extractfile(m).read() if m.isreg() else b""
            entries.append((name, m, hashlib.sha256(data).hexdigest() if m.isreg() else None))
    for name, m, _ in entries:
        base, parent = posixpath.basename(name), posixpath.dirname(name)
        if base == ".wh..wh..opq":
            opq_count += 1
            drop(parent, keep_self=True)
        elif base.startswith(".wh."):
            wh_count += 1
            target = posixpath.join(parent, base[4:])
            deleted_paths.add(target)
            drop(target)
    for name, m, sha in entries:
        base = posixpath.basename(name)
        if not name or base.startswith(".wh."):
            continue
        if not m.isdir():
            drop(name)  # a non-dir replaces whatever was there, including a subtree
        elif name in model and model[name][0] != tarfile.DIRTYPE:
            drop(name)
        kind = tarfile.REGTYPE if m.type == tarfile.AREGTYPE else m.type
        model[name] = (kind, m.mode, m.uid, m.gid, m.size if m.isreg() else 0, sha,
                       m.linkname if (m.issym() or m.islnk()) else "")

out = {}
with tarfile.open(rootfs) as tf:
    for m in tf:
        name = m.name.rstrip("/")
        sha = hashlib.sha256(tf.extractfile(m).read()).hexdigest() if m.isreg() else None
        kind = tarfile.REGTYPE if m.type == tarfile.AREGTYPE else m.type
        out[name] = (kind, m.mode, m.uid, m.gid, m.size if m.isreg() else 0, sha,
                     m.linkname if (m.issym() or m.islnk()) else "")

extras = {"etc/wsl.conf", "opt/agnobet/sandbox.sh", "opt/agnobet/agnobet.zeek", "opt", "opt/agnobet",
          "opt/agnobet/in", "opt/agnobet/out", "etc"}
only_model = sorted(set(model) - set(out) - extras)
only_out = sorted(set(out) - set(model) - extras)
differ = sorted(p for p in set(model) & set(out) - extras if model[p] != out[p])
resurrected = sorted(p for p in out if p in deleted_paths and p not in model)
print(json.dumps({
    "diff_ids_verified": len(diff_ids), "whiteouts": wh_count, "opaque_markers": opq_count,
    "model_entries": len(model), "rootfs_entries": len(out),
    "only_in_model": only_model[:20], "only_in_rootfs": only_out[:20], "differ": differ[:20],
    "deleted_paths_resurrected": resurrected[:20],
    "whiteout_files_in_rootfs": [p for p in out if posixpath.basename(p).startswith(".wh.")][:5],
    "setuid_files": sorted(p for p, v in out.items() if v[0] == tarfile.REGTYPE and v[1] & 0o6000),
    "world_writable_non_sticky": sorted(p for p, v in out.items() if v[1] & 0o002 and not v[1] & 0o1000
                                         and v[0] != tarfile.SYMTYPE)[:20],
    "zeek": out.get("usr/local/zeek/bin/zeek", None) and {"mode": oct(out["usr/local/zeek/bin/zeek"][1]),
                                                         "sha256": out["usr/local/zeek/bin/zeek"][5]},
    "extras": {p: (oct(out[p][1]), out[p][2], out[p][5]) for p in sorted(extras) if p in out},
}, indent=1))
