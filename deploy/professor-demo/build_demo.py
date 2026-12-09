"""Assemble a professor demo alongside a byte-exact verified product RC."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = Path(__file__).resolve().parent
REPO = SOURCE.parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from v1_local_release import verify as verify_product  # noqa: E402

BASE_SHA = "1ec92fef38ccea32dae3dc899118973dfeee7a8b8b099b97305a59c949820da4"
PYTHON_SHA = "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"
MANIFEST = "DEMO_MANIFEST.json"
DEMO_SOURCES = (
    "demo_server.py", "windows_budget.py", "fixture.json", "web/index.html", "web/demo.js", "web/demo.css",
)


def require(test, why):
    if not test:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checksum(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def clean_name(name):
    path = PurePosixPath(name)
    require(name == path.as_posix() and not path.is_absolute() and
            not re.search(r'[:\\<>|?*"\x00-\x1f]', name) and
            not any(part in (".", "..") or part.endswith((".", " "))
                    or PureWindowsPath(part).is_reserved() for part in path.parts), "unsafe member")
    return name


def collect(base, runtime):
    proof = verify_product(base)
    require(proof["zip_sha256"] == BASE_SHA and proof["files"] == 951, "product source identity mismatch")
    require(checksum(runtime) == PYTHON_SHA, "embedded Python identity mismatch")
    with ZipFile(base) as archive:
        product = {f"product/{clean_name(name)}": archive.read(name) for name in archive.namelist()}
    with ZipFile(runtime) as archive:
        bundled = {}
        for name in archive.namelist():
            require("/" not in name and not name.lower().endswith((".pem", ".key")), "unexpected runtime file")
            bundled["demo/runtime/" + clean_name(name)] = archive.read(name)
        require({"demo/runtime/python.exe", "demo/runtime/LICENSE.txt"} <= bundled.keys(),
                "Python entrypoint or redistribution license missing")
    demo = {"demo/" + name: (SOURCE / name).read_bytes() for name in DEMO_SOURCES}
    demo["demo/fixture.sha256"] = (digest(demo["demo/fixture.json"]) + "\n").encode("ascii")
    demo["demo/web/soc.css"] = product["product/apps/web/src/app/soc.css"]
    demo["demo/web/icon.svg"] = product["product/apps/web/src/app/icon.svg"]
    return product | bundled | demo | {
        "Agnobet-Demo.cmd": (SOURCE / "Agnobet-Demo.cmd").read_bytes().replace(b"\r\n", b"\n")
        .replace(b"\n", b"\r\n"),
        "docs/DEMO_GUIDE_TR.md": (REPO / "docs/DEMO_GUIDE_TR.md").read_bytes(),
    }


def verify_and_extract(bundle, target):
    require(not target.exists(), "extraction folder already exists")
    with ZipFile(bundle) as archive:
        manifest = json.loads(archive.read(MANIFEST))
        names = archive.namelist()
        require(set(names) == manifest["files"].keys() | {MANIFEST} and
                len(names) == len({name.casefold() for name in names}) == len(manifest["files"]) + 1,
                "demo member inventory mismatch")
        for name in names:
            clean_name(name)
        target.mkdir()
        for name in names:
            dest = target / name
            require(dest.resolve().is_relative_to(target), "unsafe extraction target")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as output, archive.open(name) as data:
                shutil.copyfileobj(data, output)
            if name != MANIFEST:
                require(checksum(dest) == manifest["files"][name], f"demo hash mismatch: {name}")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("product", "runtime", "bundle", "extract"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    target = args.extract.resolve()
    output = args.bundle.resolve()
    require(not output.is_relative_to(REPO) and not target.is_relative_to(REPO)
            and not output.exists() and not target.exists(), "use new output paths outside the checkout")
    data = collect(args.product, args.runtime)
    for name in data:
        clean_name(name)
    require(len(data) == len({name.casefold() for name in data}), "Windows filename collision")
    manifest = {"profile":"DEMO_LOW_MEMORY","base_rc_sha256":BASE_SHA,"python_archive_sha256":PYTHON_SHA,
                "fixture_sha256":digest(data["demo/fixture.json"]),
                "files":{name:digest(content) for name,content in sorted(data.items())}}
    data[MANIFEST] = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    with output.open("xb") as stream, ZipFile(stream, "w") as bundle:
        for name, content in sorted(data.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=6)
    checked = verify_and_extract(output, target)
    print(json.dumps({"status":"verified","files":len(checked["files"]),"sha256":checksum(output),
                      "fixture_sha256":checked["fixture_sha256"],"bytes":output.stat().st_size},indent=2))


if __name__ == "__main__":
    main()
