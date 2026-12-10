"""Build the root filesystem of the dedicated offline Zeek WSL distribution (agnobet-zeek-wsl-v1).

The filesystem is the official ``zeek/zeek:9.0.2`` linux/amd64 image, flattened without Docker:

* every blob is fetched by its pinned digest from Docker Hub and rejected unless its SHA-256 and size match;
* the image layers are applied in order with OCI whiteout semantics (``.wh.<name>`` and ``.wh..wh..opq``);
* the pinned AgNobet files (wsl.conf, sandbox.sh, agnobet.zeek) are added on top;
* the result is refused unless every tool the sandbox needs is present.

Usage (needs network; run only with the user's approval):
    python -I build_rootfs.py fetch <blob-dir>
    python -I build_rootfs.py build <blob-dir> <out.tar>
"""

from __future__ import annotations

import hashlib
import io
import json
import posixpath
import sys
import tarfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
REGISTRY = "https://registry-1.docker.io"
REPOSITORY = "zeek/zeek"
TAG = "9.0.2"
INDEX_DIGEST = "sha256:3e411089767bdcb3c5e6c07c1326d8bbad95a7a5515c7fc345ca48373ca66366"
MANIFEST_DIGEST = "sha256:72ce114e08861889004732ca3f65744eb9b5b6ac69940e9633c58a496eb0f320"
CONFIG = ("sha256:10906000a51fade29192fbf3be0d49458e77b375c6b997c945b921f4162d5115", 5927)
LAYERS = (
    ("sha256:83a14706aa6dc5a1958140b7c111f1132c1a7a878582f851dee1e6d03c8674f0", 30847889),
    ("sha256:a2cfce79a53365d0d18e8c55b9821b86a01e94577ecb0f49b0aa7074644abbbf", 202),
    ("sha256:f12e9cb38550790c428e9e4da3be0219b37f28367c360c834cd6262461547007", 205),
    ("sha256:3ad2226f487ee173a45c6944fe5de3da160dfc1ea0992cccaa59b24fe395c0e9", 210),
    ("sha256:a41c93ebaec21debaa5e6076b7cdb5721585641763c2ccc013ec92762b1827fc", 90949751),
    ("sha256:0268ceb56864fa73cacfda529ce3a5159cc4797a302b8700c424c4a85ff23580", 43934109),
)
EXTRAS = {  # path in the distribution -> (source, mode, pinned sha256)
    "etc/wsl.conf": (HERE / "wsl.conf", 0o644, None),
    "opt/agnobet/sandbox.sh": (HERE / "sandbox.sh", 0o755, None),
    "opt/agnobet/agnobet.zeek": (REPO / "sensors" / "zeek" / "agnobet.zeek", 0o644,
                                 "1ea7a1f5ddeea17d51ca37dd0ce59a29bef9316f31234167d8029f3e44a83d6a"),
}
EXTRA_DIRS = ("opt", "opt/agnobet", "opt/agnobet/in", "opt/agnobet/out")
REQUIRED_TOOLS = ("sh", "tar", "mount", "umount", "unshare", "setpriv", "timeout", "base64", "sha256sum", "du",
                  "cut", "tr", "cat", "id", "grep", "chmod", "mkdir", "rmdir", "kill", "awk", "sort")
BIN_DIRS = ("usr/bin", "bin", "usr/sbin", "sbin")
MAX_BLOB = 256 * 2**20


class BuildError(RuntimeError):
    pass


def _sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------------ fetch (network)

def _token() -> str:
    url = f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{REPOSITORY}:pull"
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)["token"]


def _get(path: str, token: str, accept: str | None = None) -> urllib.request.addinfourl:
    req = urllib.request.Request(f"{REGISTRY}/v2/{REPOSITORY}/{path}", headers={"Authorization": f"Bearer {token}"})
    if accept:
        req.add_header("Accept", accept)
    return urllib.request.urlopen(req, timeout=120)


def verify_manifest(manifest: bytes) -> None:
    if _sha256(manifest) != MANIFEST_DIGEST:
        raise BuildError("manifest digest mismatch")
    doc = json.loads(manifest)
    if (doc["config"]["digest"], doc["config"]["size"]) != CONFIG:
        raise BuildError("config descriptor differs from the pin")
    if tuple((x["digest"], x["size"]) for x in doc["layers"]) != LAYERS:
        raise BuildError("layer list differs from the pin")
    if any(x["mediaType"] != "application/vnd.docker.image.rootfs.diff.tar.gzip" for x in doc["layers"]):
        raise BuildError("unexpected layer media type")


def fetch_blob(token: str, digest: str, size: int, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size == size and _sha256(dest.read_bytes()) == digest:
        return
    h, n = hashlib.sha256(), 0
    tmp = dest.with_suffix(".part")
    with _get(f"blobs/{digest}", token) as r, open(tmp, "wb") as out:
        while chunk := r.read(1 << 20):
            n += len(chunk)
            if n > size or n > MAX_BLOB:
                tmp.unlink(missing_ok=True)
                raise BuildError(f"{digest} is larger than pinned")
            h.update(chunk)
            out.write(chunk)
    if n != size or "sha256:" + h.hexdigest() != digest:
        tmp.unlink(missing_ok=True)
        raise BuildError(f"{digest} failed size/SHA-256 verification")
    tmp.replace(dest)


def fetch(blob_dir: Path) -> dict:
    blob_dir.mkdir(parents=True, exist_ok=True)
    token = _token()
    with _get(f"manifests/{MANIFEST_DIGEST}", token,
              "application/vnd.docker.distribution.manifest.v2+json") as r:
        manifest = r.read(1 << 20)
    verify_manifest(manifest)
    (blob_dir / "manifest.json").write_bytes(manifest)
    for digest, size in (CONFIG, *LAYERS):
        fetch_blob(token, digest, size, blob_dir / digest.replace(":", "-"))
    config = json.loads((blob_dir / CONFIG[0].replace(":", "-")).read_bytes())
    labels = config["config"]["Labels"]
    if (config["os"], config["architecture"], labels.get("org.opencontainers.image.version")) != ("linux", "amd64", TAG):
        raise BuildError("image config is not linux/amd64 Zeek 9.0.2")
    return {"manifest": MANIFEST_DIGEST, "config": CONFIG[0], "layers": [d for d, _ in LAYERS],
            "revision": labels.get("org.opencontainers.image.revision"),
            "license": labels.get("org.opencontainers.image.licenses")}


# ------------------------------------------------------------------ flatten (offline)

def _norm(name: str) -> str:
    raw = name.replace("\\", "/")
    if raw.startswith("/"):
        raise BuildError(f"absolute path in layer: {name!r}")
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise BuildError(f"path traversal in layer: {name!r}")
    return "/".join(parts)


def _ancestors(path: str):
    while (path := posixpath.dirname(path)):
        yield path


def _members(layer: Path):
    with tarfile.open(layer, "r|gz") as tf:
        for m in tf:
            yield tf, m


def plan(layers: list[Path], reserved: set[str]) -> set[tuple[int, str]]:
    """Return the (layer, path) entries that survive, applying the layers in order (OCI semantics)."""
    seen, deleted, opaque, replaced = set(reserved), set(), set(), set()
    winners: set[tuple[int, str]] = set()
    for index in reversed(range(len(layers))):
        layer_deleted, layer_opaque, layer_nondir = set(), set(), set()
        for _tf, m in _members(layers[index]):
            path = _norm(m.name)
            if not path:
                continue
            base, parent = posixpath.basename(path), posixpath.dirname(path)
            if base == ".wh..wh..opq":
                layer_opaque.add(parent)
                continue
            if base.startswith(".wh."):
                layer_deleted.add(posixpath.join(parent, base[4:]))
                continue
            ancestors = set(_ancestors(path))
            if path in deleted or ancestors & (deleted | opaque | replaced) or path in seen:
                continue
            seen.add(path)
            winners.add((index, path))
            if not m.isdir():
                layer_nondir.add(path)
        deleted |= layer_deleted
        opaque |= layer_opaque
        replaced |= layer_nondir
    return winners


def _tool_present(names: set[str], links: dict[str, str], tool: str) -> bool:
    for d in BIN_DIRS:
        path = f"{d}/{tool}"
        for _ in range(8):  # follow usr-merge and alternatives symlinks inside the image
            if path in names:
                return True
            head = next((a for a in [path, *_ancestors(path)] if a in links), None)
            if head is None:
                break
            target = links[head]
            base = posixpath.dirname(head)
            resolved = _norm(target.lstrip("/")) if target.startswith("/") else _norm(posixpath.join(base, target))
            path = resolved + path[len(head):]
    return False


def build(layers: list[Path], out: Path) -> dict:
    extras = {}
    for dest, (src, mode, pin) in EXTRAS.items():
        data = src.read_bytes()
        if b"\r" in data:
            raise BuildError(f"{src.name} has CR line endings")
        if pin and hashlib.sha256(data).hexdigest() != pin:
            raise BuildError(f"{src.name} differs from its pin")
        extras[dest] = (data, mode)
    reserved = set(extras) | set(EXTRA_DIRS)
    winners = plan(layers, reserved)
    names, links, emitted = set(), {}, set()
    tmp = out.with_suffix(".part")
    with tarfile.open(tmp, "w", format=tarfile.PAX_FORMAT) as dst:
        for index, layer in enumerate(layers):
            for tf, m in _members(layer):
                path = _norm(m.name)
                if (index, path) not in winners:
                    continue
                m.name = path
                if m.islnk():
                    m.linkname = _norm(m.linkname)
                    if m.linkname not in emitted:
                        raise BuildError(f"hard link {path} points to a missing file {m.linkname}")
                if m.issym():
                    links[path] = m.linkname
                dst.addfile(m, tf.extractfile(m) if m.isreg() else None)
                emitted.add(path)
                names.add(path)
        for d in EXTRA_DIRS:
            info = tarfile.TarInfo(d)
            info.type, info.mode = tarfile.DIRTYPE, 0o755
            dst.addfile(info)
        for dest, (data, mode) in extras.items():
            info = tarfile.TarInfo(dest)
            info.size, info.mode = len(data), mode
            dst.addfile(info, io.BytesIO(data))
            names.add(dest)
    missing = [t for t in REQUIRED_TOOLS if not _tool_present(names, links, t)]
    if "usr/local/zeek/bin/zeek" not in names:
        missing.append("zeek")
    if missing:
        tmp.unlink(missing_ok=True)
        raise BuildError(f"root filesystem lacks required tools: {missing}")
    tmp.replace(out)
    digest = hashlib.sha256()
    with open(out, "rb") as fh:
        while chunk := fh.read(1 << 20):
            digest.update(chunk)
    return {"rootfs": out.name, "rootfs_sha256": digest.hexdigest(), "entries": len(names),
            "extras": {d: hashlib.sha256(v[0]).hexdigest() for d, v in extras.items()}}


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "fetch":
        print(json.dumps(fetch(Path(argv[1])), indent=1))
        return 0
    if len(argv) == 3 and argv[0] == "build":
        blob_dir = Path(argv[1])
        verify_manifest((blob_dir / "manifest.json").read_bytes())
        layers = []
        for digest, size in LAYERS:
            path = blob_dir / digest.replace(":", "-")
            if path.stat().st_size != size or _sha256(path.read_bytes()) != digest:
                raise BuildError(f"{digest} failed verification")
            layers.append(path)
        result = build(layers, Path(argv[2])) | {"image_manifest": MANIFEST_DIGEST, "image_index": INDEX_DIGEST}
        Path(argv[2]).with_suffix(".json").write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(json.dumps(result, indent=1))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
