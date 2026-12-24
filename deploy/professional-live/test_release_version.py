"""Phase 4J: one release version; the build refuses any disagreement (archive name, web build, label)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import release_version as rv

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def test_source_is_the_web_package_and_labels_are_derived():
    version = rv.source_version(REPO)
    assert version == json.loads((REPO / "apps/web/package.json").read_text(encoding="utf-8"))["version"]
    assert rv.package_label("1.3.0-rc.3") == "v1.3.0-rc3" and rv.package_label("1.3.0") == "v1.3.0"
    assert rv.archive_name("1.3.0-rc.3") == "Agnobet-1.3.0-rc.3-Windows.zip"
    record = rv.release_record(version)
    assert record["version"] == version and record["archiveName"] == rv.archive_name(version)


@pytest.mark.parametrize("bad", ["1.3", "v1.3.0", "1.3.0-rc2", "1.3.0-beta.1", "01.3.0", "", None, 130])
def test_malformed_versions_are_refused(bad):
    with pytest.raises(rv.ReleaseVersionError):
        rv.parse(bad)


def test_archive_names_must_carry_exactly_the_release_version():
    rv.check_archive_name("Agnobet-1.3.0-rc.3-Windows.zip", "1.3.0-rc.3")
    rv.check_archive_name("Agnobet-Professional-SOC-Showcase-v1-Windows.zip", "1.3.0-rc.3")   # no semver: legacy name
    for name in ("Agnobet-1.3.0-rc.2-Windows.zip", "Agnobet-1.3.0-Windows.zip",
                 "Agnobet-SOC-Delivery-v1.3.0-rc2-Windows.zip",      # rc2 already exists and is immutable
                 "Agnobet-SOC-Delivery-v1.0.0-rc2-Windows.zip", "Agnobet-SOC-Delivery-Windows.zip",
                 "Agnobet-Other-v1.3.0-Windows.zip"):
        with pytest.raises(rv.ReleaseVersionError):
            rv.check_archive_name(name, "1.3.0-rc.3")


def test_web_build_from_another_version_is_refused(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"version": "1.0.0-rc.2"}), encoding="utf-8")
    with pytest.raises(rv.ReleaseVersionError):
        rv.check_web_build(tmp_path, "1.3.0-rc.3")
    (tmp_path / "package.json").write_text(json.dumps({"version": "1.3.0-rc.3"}), encoding="utf-8")
    rv.check_web_build(tmp_path, "1.3.0-rc.3")


def test_runtime_version_reads_the_packaged_ui_and_never_looks_outside_a_package(tmp_path):
    app, outside = tmp_path / "install" / "app", tmp_path
    (app / "web" / "apps" / "web").mkdir(parents=True)
    (outside / "apps" / "web").mkdir(parents=True)
    (outside / "apps" / "web" / "package.json").write_text(json.dumps({"version": "9.9.9"}), encoding="utf-8")
    assert rv.runtime_version(app, outside) is None                        # packaged copy missing: unknown
    (app / "web" / "apps" / "web" / "package.json").write_text(json.dumps({"version": "1.3.0-rc.3"}), encoding="utf-8")
    assert rv.runtime_version(app, outside) == "1.3.0-rc.3"
    assert rv.runtime_version(HERE, REPO) == rv.source_version(REPO)        # repository run


def test_build_cli_refuses_a_mismatched_archive_name_before_any_work(tmp_path):
    out = [tmp_path / n for n in ("web", "py.zip", "node.exe", "lic", "eval.json", "stage", "delivery", "extracted")]
    result = subprocess.run([sys.executable, "-B", str(HERE / "build.py"), *map(str, out),
                             "--archive-name", "Agnobet-SOC-Delivery-v1.3.0-rc2-Windows.zip"],
                            capture_output=True, text=True, cwd=HERE, timeout=120)
    assert result.returncode == 2 and "does not match release" in result.stderr
    assert not any(p.exists() for p in out)
