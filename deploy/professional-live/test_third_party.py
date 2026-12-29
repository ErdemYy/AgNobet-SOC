"""The licence notices name every bundled component and keep the publishers' own texts."""

import json
from pathlib import Path

import package_policy
import pytest
import third_party

WEB = Path(__file__).resolve().parents[2] / "apps" / "web"


def package(folder, name, version, licence, text=None, deps=()):
    folder.mkdir(parents=True)
    (folder / "package.json").write_text(
        json.dumps(
            {
                "name": name,
                "version": version,
                "license": licence,
                "dependencies": dict.fromkeys(deps, "*"),
            }
        ),
        encoding="utf-8",
    )
    if text:
        (folder / "LICENSE").write_text(text, encoding="utf-8")


def staged(tmp_path):
    out = tmp_path / "stage"
    for rel, text in (
        ("app/python/LICENSE.txt", "PSF text"),
        ("app/node/LICENSE.txt", "Node text"),
        ("app/web/apps/web/public/licenses/fonts/Outfit-OFL.txt", "OFL text"),
        (
            "app/python/packages/demo-1.0.dist-info/METADATA",
            "Name: demo\nVersion: 1.0\nLicense-Expression: MIT\n\nLicense: not a header",
        ),
        ("app/python/packages/demo-1.0.dist-info/licenses/LICENSE", "demo text"),
    ):
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_text(text, encoding="utf-8")
    return out


def test_the_closure_follows_nested_dependencies_and_keeps_every_text(tmp_path):
    project = tmp_path / "web"
    package(project, "web", "1", "MIT", deps=("a", "other-platform"))
    package(
        project / "node_modules" / "a",
        "a",
        "1.0",
        "MIT",
        "text of a, by someone@publisher.org",
        deps=("b",),
    )
    package(project / "node_modules" / "b", "b", "2.0", "ISC")
    out = staged(tmp_path)
    found = third_party.write(out, project, "3.12.10")
    rows = {(c["group"], c["name"], c["version"]): c for c in found["components"]}
    assert set(rows) == {
        ("web", "a", "1.0"),
        ("web", "b", "2.0"),
        ("python", "demo", "1.0"),
        ("runtime", "Python (embeddable)", "3.12.10"),
        ("runtime", "Node.js", "node.exe"),
        ("fonts", "Outfit", "bundled"),
    }
    text = (out / third_party.FOLDER / third_party.NOTICES).read_text(encoding="utf-8")
    for part in ("text of a, by someone@publisher.org", "demo text", "OFL text"):
        assert part in text
    assert "b 2.0 | ISC | no licence file in the published package" in text
    assert rows["python", "demo", "1.0"]["licence"] == "MIT"
    # Publishers' addresses stay in their texts without weakening the check of AgNobet's own files.
    assert package_policy.audit(out, user_markers=[])["files"]


@pytest.mark.skipif(
    not (WEB / "node_modules" / "next").exists(), reason="web packages are not installed"
)
def test_the_real_web_packages_are_all_named():
    found = {p["name"]: p for p in third_party.web_packages(WEB)}
    assert {"next", "react", "react-dom", "scheduler", "three", "@swc/helpers", "sharp"} <= set(
        found
    )
    assert all(
        "license" in " ".join(found[n]["texts"]).lower()
        for n in ("next", "react", "react-dom", "three")
    )
