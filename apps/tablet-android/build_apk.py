"""Build the AgNobet tablet viewer APK with the Android SDK command-line tools.

No Gradle and no network.

    python apps/tablet-android/build_apk.py <output-folder>

Needs: Android SDK (build-tools 36, platform android-36) under %LOCALAPPDATA%\\Android\\Sdk or
ANDROID_HOME, a JDK 17 (javac, keytool), and Pillow for the launcher icon (rendered from the web
app's logo, scripts/make_shortcut_icon.py).

The signing key is created once in %LOCALAPPDATA%\\AgNobet\\android-signing (outside the repository)
and reused so that later builds install as updates. Its random store password sits next to it in
the same per-user folder.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
VERSION_NAME = json.loads((REPO / "apps/web/package.json").read_text(encoding="utf-8"))["version"]
MIN_SDK, TARGET_SDK = "29", "35"
ICON_SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def version_code(name: str) -> str:
    """2.0.0-rc.15 is 20015 and 2.0.0 is 20099. Until rc.9 the numbers were 140 to 199, so every
    step is an update."""
    major, minor, patch, rc = re.fullmatch(r"(\d+)\.(\d)\.(\d)(?:-rc\.(\d{1,2}))?", name).groups()
    return str(int(major + minor + patch) * 100 + (int(rc) if rc else 99))


def sdk() -> Path:
    root = Path(
        os.environ.get("ANDROID_HOME") or Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk"
    )
    if not (root / "platforms" / "android-36" / "android.jar").is_file():
        raise SystemExit(f"Android SDK platform android-36 not found under {root}")
    return root


def run(*cmd, **kw):
    print("+", " ".join(str(c) for c in cmd[:3]), "…")
    subprocess.run([str(c) for c in cmd], check=True, **kw)  # noqa: S603 - fixed SDK tools


def signing_key() -> tuple[Path, Path]:
    folder = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "android-signing"
    folder.mkdir(parents=True, exist_ok=True)
    store, secret = folder / "agnobet-tablet.p12", folder / "store-pass.txt"
    if not store.is_file():
        secret.write_text(secrets.token_urlsafe(24), encoding="ascii")
        run(
            "keytool",
            "-genkeypair",
            "-keystore",
            store,
            "-storetype",
            "PKCS12",
            "-alias",
            "agnobet",
            "-keyalg",
            "EC",
            "-groupname",
            "secp256r1",
            "-validity",
            "10000",
            "-dname",
            "CN=AgNobet Tablet",
            "-storepass:file",
            secret,
        )
    return store, secret


def icons(res: Path) -> None:
    sys.path.insert(0, str(REPO / "scripts"))
    from make_shortcut_icon import render
    from PIL import Image

    big = render()
    for density, size in ICON_SIZES.items():
        folder = res / f"mipmap-{density}"
        folder.mkdir(parents=True, exist_ok=True)
        big.resize((size, size), Image.LANCZOS).save(folder / "ic_launcher.png")


def build(out: Path) -> Path:
    root = sdk()
    tools = root / "build-tools" / "36.0.0"
    android_jar = root / "platforms" / "android-36" / "android.jar"
    work = out / "work"
    if work.exists():
        shutil.rmtree(work)
    res, gen, classes, dex = (work / n for n in ("res", "gen", "classes", "dex"))
    for d in (res, gen, classes, dex):
        d.mkdir(parents=True)
    icons(res)

    run(tools / "aapt2.exe", "compile", "--dir", res, "-o", work / "res.zip")
    run(
        tools / "aapt2.exe",
        "link",
        "-o",
        work / "base.apk",
        "-I",
        android_jar,
        "--manifest",
        HERE / "AndroidManifest.xml",
        "--java",
        gen,
        "--min-sdk-version",
        MIN_SDK,
        "--target-sdk-version",
        TARGET_SDK,
        "--version-code",
        version_code(VERSION_NAME),
        "--version-name",
        VERSION_NAME,
        work / "res.zip",
    )
    sources = [*sorted((HERE / "src").rglob("*.java")), *sorted(gen.rglob("*.java"))]
    run(
        "javac",
        "-source",
        "11",
        "-target",
        "11",
        "-Xlint:-options",
        "-encoding",
        "UTF-8",
        "-classpath",
        android_jar,
        "-d",
        classes,
        *sources,
    )
    run(
        "cmd",
        "/c",
        tools / "d8.bat",
        "--release",
        "--min-api",
        MIN_SDK,
        "--lib",
        android_jar,
        "--output",
        dex,
        *sorted(classes.rglob("*.class")),
    )

    unsigned = work / "unsigned.apk"
    shutil.copyfile(work / "base.apk", unsigned)
    with zipfile.ZipFile(unsigned, "a", zipfile.ZIP_DEFLATED) as apk:
        apk.write(dex / "classes.dex", "classes.dex")
    aligned = work / "aligned.apk"
    run(tools / "zipalign.exe", "-p", "-f", "4", unsigned, aligned)

    store, secret = signing_key()
    final = out / f"AgNobet-Tablet-v{VERSION_NAME}.apk"
    run(
        "cmd",
        "/c",
        tools / "apksigner.bat",
        "sign",
        "--ks",
        store,
        "--ks-pass",
        f"file:{secret}",
        "--out",
        final,
        aligned,
    )
    run(
        "cmd",
        "/c",
        tools / "apksigner.bat",
        "verify",
        "--verbose",
        final,
        stdout=subprocess.DEVNULL,
    )
    shutil.rmtree(work)
    print(final)
    return final


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
