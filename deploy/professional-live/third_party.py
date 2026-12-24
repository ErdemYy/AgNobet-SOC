"""Licence texts and an inventory of the third-party parts of the Windows package (build time).

The Next.js file trace copies the code a package runs, not its licence file, and the browser code
is one bundle. So the notices are collected from the installed packages: the dependency closure of
``apps/web`` (what the bundle was built from), the code Next.js itself vendors, the embedded Python
with its libraries, Node.js and the fonts. A package without a licence file is listed with the
licence it declares; nothing is guessed.
"""

import hashlib
import json
from email.parser import Parser
from pathlib import Path

NOTICES = "THIRD_PARTY_NOTICES.txt"
INVENTORY = "COMPONENTS.json"
# Under a third-party prefix of package_policy: licence texts carry their authors' own addresses.
FOLDER = "app/web/node_modules"
LICENCE_NAMES = ("license", "licence", "copying", "notice")
# The trained research models of the Model Lab. Terms as recorded in apps/ml datasets.py.
MODEL_DATA = (
    "UNSW-NB15 (N. Moustafa, J. Slay, 2015; UNSW Canberra). The package holds two models trained "
    "on it for research and no row of the data. Recorded terms: free use for academic research; "
    "commercial use needs the authors' agreement; the publisher's papers must be cited. "
    "https://research.unsw.edu.au/projects/unsw-nb15-dataset"
)


def licence_files(folder):
    return sorted(
        (
            p
            for p in Path(folder).iterdir()
            if p.is_file() and p.name.lower().split(".")[0].split("-")[0] in LICENCE_NAMES
        ),
        key=lambda p: p.name.lower(),
    )


def _text(path):
    return Path(path).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").strip()


def _declared(meta):
    value = meta.get("license")
    return value.get("type", "") if isinstance(value, dict) else value or "not declared"


def web_packages(project):
    """Every package reachable from the project's own dependencies, as pnpm installed them."""
    project = Path(project).resolve()
    found, queue = {}, [(project, name) for name in _wanted(project)]
    while queue:
        parent, name = queue.pop()
        # pnpm keeps a package's dependencies next to it, the project's own below node_modules.
        places = [parent / "node_modules" / name]
        if "node_modules" in parent.parts:
            store = parent.parent.parent if parent.parent.name.startswith("@") else parent.parent
            places.append(store / name)
        place = next((p for p in places if (p / "package.json").is_file()), None)
        if place is None:
            continue  # an optional build for another platform
        place = place.resolve()
        meta = json.loads((place / "package.json").read_text(encoding="utf-8"))
        key = meta["name"], meta["version"]
        if key not in found:
            found[key] = {
                "name": key[0],
                "version": key[1],
                "licence": _declared(meta),
                "texts": [_text(p) for p in licence_files(place)],
            }
            queue += [(place, dep) for dep in _wanted(place)]
    return [found[key] for key in sorted(found)]


def _wanted(folder):
    meta = json.loads((Path(folder) / "package.json").read_text(encoding="utf-8"))
    return [*meta.get("dependencies", {}), *meta.get("optionalDependencies", {})]


def vendored(shipped_next, installed_next):
    """The libraries precompiled into Next.js that are in the package, with their texts."""
    out = []
    root = Path(shipped_next) / "dist" / "compiled"
    for folder in sorted(root.glob("*")) + sorted(root.glob("@*/*")):
        source = Path(installed_next) / folder.relative_to(shipped_next)
        if (
            folder.is_dir()
            and source.is_dir()
            and (texts := [_text(p) for p in licence_files(source)])
        ):
            meta = (
                json.loads((source / "package.json").read_text(encoding="utf-8"))
                if (source / "package.json").is_file()
                else {}
            )
            out.append(
                {
                    "name": folder.relative_to(root).as_posix(),
                    "version": meta.get("version") or "in Next.js",
                    "licence": _declared(meta),
                    "texts": texts,
                }
            )
    return out


def python_packages(folder):
    out = []
    for info in sorted(Path(folder).glob("*.dist-info")):
        meta = Parser().parsestr((info / "METADATA").read_text(encoding="utf-8"), headersonly=True)
        texts = [
            _text(p)
            for p in sorted(info.rglob("*"))
            if p.is_file() and p.name.lower().split(".")[0] in LICENCE_NAMES
        ]
        declared = (
            meta.get("License-Expression")
            or (meta.get("License") or "see text").strip().split("\n")[0]
        )
        out.append(
            {"name": meta["Name"], "version": meta["Version"], "licence": declared, "texts": texts}
        )
    return out


def write(output, web_project, python_version):
    """Write both files into the staged package and return the inventory."""
    output = Path(output)
    app = output / "app"
    groups = {
        "web": web_packages(web_project),
        "nextVendored": vendored(
            app / "web" / "node_modules" / "next", Path(web_project) / "node_modules" / "next"
        ),
        "python": python_packages(app / "python" / "packages"),
        "runtime": [
            {
                "name": "Python (embeddable)",
                "version": python_version,
                "licence": "PSF-2.0",
                "texts": [_text(app / "python" / "LICENSE.txt")],
            },
            {
                "name": "Node.js",
                "version": "node.exe",
                "licence": "MIT and others, see text",
                "texts": [_text(app / "node" / "LICENSE.txt")],
            },
        ],
    }
    fonts = app / "web" / "apps" / "web" / "public" / "licenses" / "fonts"
    groups["fonts"] = [
        {
            "name": p.stem.removesuffix("-OFL"),
            "version": "bundled",
            "licence": "OFL-1.1",
            "texts": [_text(p)],
        }
        for p in sorted(fonts.glob("*-OFL.txt"))
    ]
    texts = {}
    lines = [
        "Third-party software in this package",
        "",
        "AgNobet itself is under the MIT licence. The components below keep their own licences.",
        "Suricata, Zeek and Npcap are NOT part of this package.",
        "",
        "Research models",
        MODEL_DATA,
        "",
    ]
    inventory = {"schema": "agnobet-components-v1", "modelData": MODEL_DATA, "components": []}
    for group, items in groups.items():
        lines += ["", f"== {group} =="]
        for item in items:
            marks = []
            for text in item["texts"]:
                mark = hashlib.sha256(text.encode()).hexdigest()[:12]
                texts.setdefault(mark, text)
                marks.append(mark)
            lines.append(
                f"{item['name']} {item['version']} | {item['licence']} | "
                + (
                    ", ".join(f"text {m}" for m in marks)
                    or "no licence file in the published package"
                )
            )
            inventory["components"].append(
                {
                    "group": group,
                    "name": item["name"],
                    "version": item["version"],
                    "licence": item["licence"],
                    "licenceTexts": marks,
                }
            )
    for mark, text in texts.items():
        lines += ["", "=" * 78, f"text {mark}", "=" * 78, text]
    folder = output / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / NOTICES).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (folder / INVENTORY).write_text(
        json.dumps(inventory, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return inventory
