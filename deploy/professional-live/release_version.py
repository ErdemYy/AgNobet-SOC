"""One release version for the whole Windows delivery (Phase 4J).

The single source is ``apps/web/package.json`` ``version`` (SemVer, e.g. ``1.3.0-rc.3``). The web bundle already
reads it at build time (``src/lib/env.ts``); the packaged Next standalone keeps a copy of that same file, so the
API reads the version from the very package.json the shipped UI was built from. Everything else is derived:

* package label   ``v1.3.0-rc3``                                  (``-rc.N`` -> ``-rcN``)
* archive name    ``Agnobet-1.3.0-rc.3-Windows.zip`` (``Agnobet-SOC-Delivery-v…`` before 2.0.0-rc.1)
* ``RELEASE.json`` at the package root, hashed in WINDOWS_LIVE_MANIFEST.json like every other file

``build.py`` refuses a release whose archive name, standalone package.json or label disagree (fail-closed).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA = "agnobet-release-v1"
PRODUCT = "AgNobet SOC Delivery"
RELEASE_FILE = "RELEASE.json"
SEMVER = re.compile(r"(0|[1-9]\d{0,3})\.(0|[1-9]\d{0,3})\.(0|[1-9]\d{0,3})(?:-rc\.([1-9]\d{0,2}))?")
ARCHIVE_VERSION = re.compile(r"-v?\d+\.\d+\.\d+", re.I)
WEB_PACKAGE = Path("apps") / "web" / "package.json"


class ReleaseVersionError(ValueError):
    pass


def parse(version: object) -> str:
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise ReleaseVersionError(f"release version is not MAJOR.MINOR.PATCH[-rc.N]: {version!r}")
    return version


def read_package_version(package_json: Path) -> str:
    try:
        data = json.loads(Path(package_json).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReleaseVersionError(f"release version source unreadable: {type(exc).__name__}") from exc
    return parse(data.get("version") if isinstance(data, dict) else None)


def source_version(repo: Path) -> str:
    return read_package_version(Path(repo) / WEB_PACKAGE)


def package_label(version: str) -> str:
    major_minor_patch, _, rc = parse(version).partition("-rc.")
    return f"v{major_minor_patch}" + (f"-rc{rc}" if rc else "")


def archive_name(version: str) -> str:
    return f"Agnobet-{parse(version)}-Windows.zip"


def check_archive_name(name: str, version: str) -> None:
    """A delivery archive, or any archive name that carries a version, must carry exactly this version."""
    if name.startswith("Agnobet-SOC-Delivery-") or ARCHIVE_VERSION.search(name):
        if name != archive_name(version):
            raise ReleaseVersionError(f"archive name {name!r} does not match release {archive_name(version)!r}")


def check_web_build(standalone_web: Path, version: str) -> None:
    """The packaged Next standalone must have been built from this same version."""
    built = read_package_version(Path(standalone_web) / "package.json")
    if built != version:
        raise ReleaseVersionError(f"web build version {built!r} does not match release {version!r}")


def release_record(version: str) -> dict:
    return {"schema": SCHEMA, "product": PRODUCT, "version": parse(version), "packageLabel": package_label(version),
            "archiveName": archive_name(version), "versionSource": WEB_PACKAGE.as_posix()}


def runtime_version(app: Path, repo: Path | None = None) -> str | None:
    """Version for /health/ready: the packaged standalone's package.json, else the repository source. None if
    neither is readable or valid (the UI then shows the version as unknown instead of guessing)."""
    packaged = (Path(app) / "web").is_dir()               # installed package: never look outside it
    candidate = Path(app) / "web" / WEB_PACKAGE if packaged else (Path(repo) / WEB_PACKAGE if repo else None)
    try:
        return read_package_version(candidate) if candidate is not None else None
    except ReleaseVersionError:
        return None
