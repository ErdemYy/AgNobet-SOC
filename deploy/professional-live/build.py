"""Assemble and verify a new Windows archive outside the repository."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import stat
from zipfile import ZIP_DEFLATED, ZipFile

from model_lab import PINS, verified
import package_policy
import release_version
import third_party
from pcap_features import FEATURES, SCHEMA

SOURCE = Path(__file__).resolve().parent
REPO = SOURCE.parents[1]
PYTHON_SHA = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
NAME = "Agnobet-Professional-SOC-Live-AI-Final-Windows.zip"
CICIDS_NAME = "Agnobet-Professional-SOC-CICIDS2017-Validation-Windows.zip"
SHOWCASE_NAME = "Agnobet-Professional-SOC-Showcase-v1-Windows.zip"
MANIFEST = "WINDOWS_LIVE_MANIFEST.json"
SCENARIOS_PCAP = "agnobet-detection-scenarios.pcap"
# Every local module the packaged launcher/server imports (directly or transitively).
# `windows_budget.py` is copied separately from deploy/professor-demo. `attack_lab.py` (Attack Test Lab, owner request
# 2026-12-14) and the `virtual_lab.py` isolation checks it uses generate traffic only between 127.77.0.0/24 loopback
# lab addresses, after proving from the routing table that this subnet stays on the loopback pseudo-interface.
RUNTIME_MODULES = (
    "launch.py", "server.py", "soc_api.py", "soc_contract.py", "soc_engine.py",
    "ddos_relative_window.py", "windows_job.py", "capture.py", "model_lab.py",
    "capture_quality.py", "runtime_contracts.py",
    "model_worker.py", "model_runtime.py", "pcap_features.py", "showcase.py",
    "cicids2017.py", "cicids2017_fanin.py", "cicids2017_target_windows.py",
    "live_ids.py", "threat_coverage.py", "live_alerts.py", "live_measurement.py", "live_validation.py", "live_network.py",
    "ids_engines.py", "native_suricata.py", "wsl_zeek.py", "capture_spool.py", "capture_pipeline.py",
    "disk_encryption.py", "capture_service.py", "demo_studio.py", "npcap_preflight.py",
    "secure_profile.py", "release_version.py", "account_store.py", "shortcut.py", "tablet_link.py",
    "attack_lab.py", "virtual_lab.py", "lab_reference.py", "lab_run_archive.py", "lab_timing.py",
    "lab_preregistration.py", "least_privilege.py", "resource_state.py", "reply_observation.py",
    "ai_shadow.py", "ai_shadow_worker.py", "ai_shadow_models.py", "ai_deviation.py",
    "ai_research.py", "ai_lesson.py", "ai_lesson_models.py", "ai_lesson_worker.py",
    "ai_explain.py", "ai_periods.py", "ai_replay.py", "ai_replay_run.py", "ai_replay_worker.py", "ai_trial.py", "ai_trial_catalog.py", "ai_trial_models.py", "ai_trial_run.py", "ai_trial_worker.py",
    "network_inventory.py", "device_memory.py", "router_clients.py", "network_watch.py",
    "device_kinds.py",
)
# AI-03: the shadow process computes its windows with the research extractor itself, not with a
# copy of it.
SHADOW_EXTRACTOR = ("features.py", "features2.py", "fast.py")
# B18: the main system's own file decides whether a Zeek log is lost, here as well.
ZEEK_SOURCE = REPO / "apps" / "ingest" / "src" / "agnobet_ingest" / "zeek_source.py"
# Pinned offline engine configuration copied next to the runtime (soc_engine.SENSORS_ROOT). The engines
# themselves are never bundled: Suricata comes from its signed MSI, Zeek from the user-approved WSL import.
ENGINE_CONFIG_FILES = package_policy.ENGINE_CONFIG_FILES


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def keep(name):
    lower = name.lower()
    return (not lower.startswith(".env") and not lower.endswith((".key", ".pem", ".pyc", ".pyo"))
            and lower not in {"__pycache__", ".git", "tests", "cache"})


def copy_tree(source, destination):
    shutil.copytree("\\\\?\\" + str(source.resolve()), "\\\\?\\" + str(destination.resolve()),
                    ignore=lambda _, names: [name for name in names if not keep(name)])


def copy_web(source, web):
    # Next's Windows standalone trace contains absolute pnpm junctions.
    # Materialize the traced packages at the common Node resolution root.
    standalone = source / "standalone"
    copy_tree(standalone / "apps" / "web" / source.name, web / "apps" / "web" / source.name)
    for name in ("server.js", "package.json"):
        shutil.copyfile(standalone / "apps" / "web" / name, web / "apps" / "web" / name)
    modules = web / "node_modules"
    store = standalone / "node_modules" / ".pnpm"
    for entry in sorted(store.iterdir()):
        if entry.name == "node_modules":
            continue
        name = entry.name[:entry.name.index("@", 1)].replace("+", "/", 1)
        if entry.name.startswith("semver@7."):
            continue
        copy_tree(entry / "node_modules" / name, modules / name)
    sharp_semver, = store.glob("semver@7.*")
    copy_tree(sharp_semver / "node_modules" / "semver", modules / "sharp" / "node_modules" / "semver")
    shutil.copyfile(REPO / "apps" / "web" / "node_modules" / "next" / "license.md", modules / "next" / "license.md")
    relocate_standalone_paths(web / "apps" / "web", source.name, REPO)
    check_no_runtime_disk_cache(web / "apps" / "web")


# Next writes the build machine's absolute project paths into the standalone config (server.js and
# required-server-files.json). The bundle keeps the same layout (tracing root `app/web`, project
# `app/web/apps/web`) and server.js chdirs to the project directory, so each known field is mapped onto its
# bundle-relative equivalent. Anything unexpected is refused; package_policy.audit() still scans every file.
_ROOT_FIELDS = (("outputFileTracingRoot",), ("turbopack", "root"), ("repoRoot",))
_NEXT_CONFIG_LINE = re.compile(r"^const nextConfig = (\{.*\})\r?$", re.M)


def _relocate_config(config, build_root):
    for keys in _ROOT_FIELDS:
        node = config
        for key in keys[:-1]:
            node = node.get(key) if isinstance(node, dict) else None
        if not isinstance(node, dict) or keys[-1] not in node:
            raise ValueError(f"Next standalone config lacks {'.'.join(keys)}")
        value = node[keys[-1]]
        if not isinstance(value, str) or Path(value) != build_root:
            raise ValueError(f"Next standalone {'.'.join(keys)} is not the build root")
        node[keys[-1]] = "../.."


def check_no_runtime_disk_cache(project):
    """The shipped Next config must keep the install folder read-only at run time (Phase 4J): route/ISR cache in
    memory only (experimental.isrFlushToDisk=false) and no image optimizer cache (images.unoptimized=true)."""
    matches = _NEXT_CONFIG_LINE.findall((Path(project) / "server.js").read_bytes().decode("utf-8"))
    if len(matches) != 1:
        raise ValueError("Standalone server.js must define exactly one nextConfig")
    config = json.loads(matches[0])
    if (config.get("experimental") or {}).get("isrFlushToDisk") is not False:
        raise ValueError("Next route cache would be written into the install folder (isrFlushToDisk)")
    if (config.get("images") or {}).get("unoptimized") is not True:
        raise ValueError("Next image optimizer cache would be written into the install folder (images.unoptimized)")


def relocate_standalone_paths(project, dist_name, build_root):
    """Replace the build root in the standalone config with bundle-relative paths, deterministically."""
    build_root = Path(build_root)
    server = project / "server.js"
    text = server.read_bytes().decode("utf-8")  # keep the original line endings
    matches = _NEXT_CONFIG_LINE.findall(text)
    if len(matches) != 1:
        raise ValueError("Next standalone server.js must embed exactly one nextConfig")
    config = json.loads(matches[0])
    if json.dumps(config, separators=(",", ":"), ensure_ascii=False) != matches[0]:
        raise ValueError("Next standalone server.js config is not canonical JSON")
    _relocate_config(config, build_root)
    relocated = json.dumps(config, separators=(",", ":"), ensure_ascii=False)
    text = text.replace(matches[0], relocated, 1)
    required = project / dist_name / "required-server-files.json"
    raw = required.read_bytes().decode("utf-8")
    files = json.loads(raw)
    if json.dumps(files, indent=2, ensure_ascii=False) != raw:
        raise ValueError("Next required-server-files.json is not canonical JSON")
    _relocate_config(files["config"], build_root)
    if Path(files.get("appDir", "")) != build_root / "apps" / "web":
        raise ValueError("Next required-server-files.json appDir is not the build project")
    files["appDir"] = "."
    raw = json.dumps(files, indent=2, ensure_ascii=False)
    for name, content in (("server.js", text), ("required-server-files.json", raw)):
        folded = content.casefold()
        if any(form.casefold() in folded for form in
               (str(build_root), build_root.as_posix(), str(build_root).replace("\\", "\\\\"))):
            raise ValueError(f"Next standalone {name} still carries the build root")
    server.write_bytes(text.encode("utf-8"))
    required.write_bytes(raw.encode("utf-8"))


# Next.js bakes `/api` and `/health` rewrites into routes-manifest.json at build time. The packaged
# web server must proxy to the local Windows API (server.API_HOST); a frontend built with the default
# Docker API origin (127.0.0.1:8000) starts fine but every API call fails with 500.
API_ORIGIN = "http://127.0.0.1:47632"


def check_web_api_origin(dist):
    """Refuse a Next build whose baked API rewrites do not target the local Windows API."""
    rewrites = json.loads((dist / "routes-manifest.json").read_text(encoding="utf-8"))["rewrites"]
    if isinstance(rewrites, dict):
        rewrites = [rule for group in rewrites.values() for rule in group]
    targets = {rule["source"]: rule["destination"] for rule in rewrites}
    for prefix in ("/api", "/health"):
        if targets.get(f"{prefix}/:path*") != f"{API_ORIGIN}{prefix}/:path*":
            raise ValueError(f"Web build proxies {prefix} to {targets.get(prefix + '/:path*')!r}; rebuild with "
                             f"AGNOBET_API_INTERNAL_URL={API_ORIGIN} and NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE=1")


path_name = package_policy.safe_name  # one definition of a safe bundle path (Phase 4F)


FONT_LICENSES = ("Poppins-OFL.txt", "Outfit-OFL.txt", "JetBrainsMono-OFL.txt")


def check_font_licenses(public):
    """The bundled OFL fonts may only ship together with their license texts and manifest."""
    folder = public / "licenses" / "fonts"
    manifest = folder / "fonts-manifest.json"
    if not manifest.is_file():
        raise ValueError("Font license manifest missing")
    needed = {entry["licenseFile"].rsplit("/", 1)[-1] for entry in json.loads(manifest.read_text(encoding="utf-8"))}
    for name in needed | set(FONT_LICENSES):
        text = (folder / name).read_text(encoding="utf-8") if (folder / name).is_file() else ""
        if "SIL OPEN FONT LICENSE Version 1.1" not in text:
            raise ValueError(f"Font license missing or not OFL 1.1: {name}")


def stage_runtime(app: Path) -> None:
    """Use the same Python runtime inventory for isolated validation and full packaging."""
    sources = [SOURCE / name for name in RUNTIME_MODULES]
    sources.append(SOURCE.parent / "professor-demo" / "windows_budget.py")
    sources.append(ZEEK_SOURCE)
    if len({p.name.casefold() for p in sources}) != len(sources):
        raise ValueError("duplicate_runtime_module")
    for path in sources:
        if not path.is_file() or path.is_symlink() or (app / path.name).exists():
            raise ValueError(f"invalid_runtime_module:{path.name}")
    for path in sources:
        with path.open("rb") as src, (app / path.name).open("xb") as dest:
            shutil.copyfileobj(src, dest)
    extractor = app / "research" / "ai"
    extractor.mkdir(parents=True)
    for name in SHADOW_EXTRACTOR:
        path = REPO / "research" / "ai" / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"invalid_shadow_extractor:{name}")
        shutil.copyfile(path, extractor / name)


def stage(args):
    output = args.stage.resolve()
    if output.is_relative_to(REPO):
        raise ValueError("Candidate staging must be outside the working tree")
    check_web_api_origin(args.web)
    output.mkdir()
    app = output / "app"
    app.mkdir()
    copy_web(args.web, app / "web")
    web = app / "web" / "apps" / "web"
    # One release version (Phase 4J): the shipped UI must have been built from the source version.
    version = release_version.source_version(REPO)
    release_version.check_web_build(web, version)
    (output / release_version.RELEASE_FILE).write_text(
        json.dumps(release_version.release_record(version), indent=2) + "\n", encoding="utf-8")
    copy_tree(args.web / "static", web / args.web.name / "static")
    public = REPO / "apps" / "web" / "public"
    if public.exists():
        copy_tree(public, web / "public")
    check_font_licenses(web / "public")
    if not (web / "server.js").is_file():
        raise ValueError("Original SOC standalone entry point missing")
    python = app / "python"
    python.mkdir()
    if digest(args.python) != PYTHON_SHA:
        raise ValueError("Python embed archive checksum mismatch")
    with ZipFile(args.python) as runtime:
        for member in runtime.infolist():
            path = path_name(member.filename)
            if len(path.parts) != 1 or not keep(path.name):
                raise ValueError("Unexpected embedded Python member")
            (python / path.name).write_bytes(runtime.read(member))
    (python / "python312._pth").write_text("python312.zip\n.\n..\npackages\n", encoding="ascii")
    packages = python / "packages"
    packages.mkdir()
    sites = REPO / ".venv" / "Lib" / "site-packages"
    for name in ("lightgbm", "lightgbm-4.7.0.dist-info", "numpy", "numpy-2.5.4.dist-info", "numpy.libs",
                 "scipy", "scipy-1.18.1.dist-info", "scipy.libs", "narwhals", "narwhals-2.28.0.dist-info"):
        copy_tree(sites / name, packages / name)
    node = app / "node"
    node.mkdir()
    shutil.copyfile(args.node, node / "node.exe")
    shutil.copyfile(args.node_license, node / "LICENSE.txt")
    stage_runtime(app)
    shutil.copyfile(SOURCE / "agnobet.ico", app / "agnobet.ico")  # desktop shortcut icon
    # Demo Studio recorded results (hash-pinned in demo_studio.RECORDED_SHA256; refused at runtime if changed).
    (app / "demo").mkdir()
    shutil.copyfile(SOURCE / "demo" / "recorded-results.json", app / "demo" / "recorded-results.json")
    ids_dest = app / "ids_runs"
    for run_src in (
        REPO / "data" / "e2e-test" / "runs" / "ed147e2d03dc43b58c31e93847e42f47",
        REPO / "data" / "runs" / "596049a42fd34173b3c3377437254190",
    ):
        if (run_src / "manifest.json").is_file():
            target_run = ids_dest / run_src.name
            target_run.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(run_src / "manifest.json", target_run / "manifest.json")
            for sub in ("suricata", "zeek"):
                sub_src = run_src / sub
                if sub_src.is_dir():
                    sub_dst = target_run / sub
                    sub_dst.mkdir(parents=True, exist_ok=True)
                    for log_file in sub_src.iterdir():
                        if log_file.is_file() and log_file.suffix in (".json", ".log"):
                            shutil.copyfile(log_file, sub_dst / log_file.name)
    # Canonical LF, no BOM, pinned bytes: refused here, before anything is copied (Phase 4F).
    problems = package_policy.check_engine_config(REPO / "sensors")
    if problems:
        raise package_policy.PackagePolicyError(problems)
    for rel in ENGINE_CONFIG_FILES:
        target = app / "sensors" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / "sensors" / rel, target)
    sys.path.insert(0, str(REPO / "apps" / "ingest" / "src"))
    from agnobet_ingest.fixture import write_fixture  # deterministic lab fixture, SHA-256 checked at runtime

    write_fixture(app / "fixtures" / "agnobet-lab-fixture.pcap")
    # Demo Studio's second synthetic recording (Phase 4I-R, B3): copied only if it is byte-for-byte the pinned file.
    scenarios = REPO / "data" / "e2e-test" / "fixtures" / SCENARIOS_PCAP
    if digest(scenarios) != package_policy.ALLOWED_PCAPS["app/fixtures/" + SCENARIOS_PCAP]:
        raise ValueError("Detection scenarios PCAP does not match its pin")
    shutil.copyfile(scenarios, app / "fixtures" / SCENARIOS_PCAP)
    models = REPO / "data" / "ml" / "models"
    for name in PINS:
        raw, _, _, _ = verified(name, models)
        directory = app / "models" / name
        directory.mkdir(parents=True)
        for filename, content in raw.items():
            (directory / filename).write_bytes(content)
    shutil.copyfile(args.evaluation, app / "evaluation.json")
    if args.cicids_evaluation:
        report = json.loads(args.cicids_evaluation.read_bytes())
        if report["source"] != "CICIDS2017" or report["schema"] != SCHEMA or tuple(report["features"]) != FEATURES:
            raise ValueError("CICIDS2017 evaluation schema mismatch")
        shutil.copyfile(args.cicids_evaluation, app / "cicids2017-evaluation.json")
    if args.showcase:
        from showcase import PIN, catalog

        if not args.cicids_evaluation:
            raise ValueError("Showcase requires shared live feature counters")
        directory = app / "showcase"
        directory.mkdir()
        # Phase 4J-R: the CIC-IDS2017 PCAP excerpts are not redistributed. Only the catalogue, the derived target
        # window evidence and the research model ship; the replay of a missing excerpt is shown as not distributed.
        shutil.copyfile(args.showcase / "index.json", directory / "index.json")
        if (args.showcase / "ddos_friday_extended.json").is_file():
            shutil.copyfile(args.showcase / "ddos_friday_extended.json", directory / "ddos_friday_extended.json")
        for source, dest in (("portscan-research.json", "portscan.json"), ("portscan-research.model.txt", "portscan.txt")):
            shutil.copyfile(args.portscan / source, directory / dest)
        descriptor = catalog(app)
        if digest(directory / "portscan.txt") != PIN or any(
            digest(directory / "ddos_friday_extended.json") != case["sha256"]
            for name, case in descriptor["cases"].items() if name == "ddos_friday_extended"
        ):
            raise ValueError("Showcase artefact integrity mismatch")
        if any(directory.glob("*.pcap*")):
            raise ValueError("CIC-IDS2017 excerpts must not be packaged")
        shutil.copyfile(REPO / "docs" / "PROFESSOR_SOC_SHOWCASE_TR.md", output / "PROFESSOR_SOC_SHOWCASE_TR.md")
    cmd = (SOURCE / "Agnobet-Professional-SOC.cmd").read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    (output / "Agnobet-Professional-SOC.cmd").write_bytes(cmd)
    shutil.copyfile(REPO / "docs" / "WINDOWS_KULLANIM_TR_EN.md", output / "BENI_OKU_README.md")
    third_party.write(output, REPO / "apps" / "web", args.python.name.split("-")[1])


def archive(source, output, extracted):
    # Every entry is inspected before the manifest is written or the archive exists (fail-closed, Phase 4F).
    policy = package_policy.audit(source)
    manifest = {}
    for file in source.rglob("*"):
        if file.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Reparse point in staging: {file}")
        if file.is_file():
            manifest[path_name(file.relative_to(source).as_posix()).as_posix()] = digest(file)
    if len(manifest) != len({name.casefold() for name in manifest}):
        raise ValueError("Windows path collision")
    withheld = sorted(name for name, value in manifest.items() if value in package_policy.WITHHELD_PCAPS)
    if withheld:  # second, independent check on the exact bytes that would enter the archive (Phase 4J-R)
        raise ValueError(f"Withheld CIC-IDS2017 excerpt in package: {withheld}")
    with ZipFile(output, "x", compression=ZIP_DEFLATED, compresslevel=5) as bundle:
        for name in sorted(manifest):
            bundle.write(source / name, name)
        bundle.writestr(MANIFEST, json.dumps(manifest, indent=2))
    with ZipFile(output) as bundle:
        if len(bundle.namelist()) != len(manifest) + 1 or set(bundle.namelist()) != manifest.keys() | {MANIFEST}:
            raise ValueError("Archive inventory mismatch")
        extracted.mkdir()
        for name in bundle.namelist():
            target = extracted / path_name(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as dest, bundle.open(name) as data:
                shutil.copyfileobj(data, dest)
            if name != MANIFEST and digest(target) != manifest[name]:
                raise ValueError(f"Extracted payload hash mismatch: {name}")
    return {"bytes": output.stat().st_size, "files": len(manifest), "sha256": digest(output), "policy": policy,
            "unpacked_bytes": sum((source / name).stat().st_size for name in manifest)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("web", "python", "node", "node_license", "evaluation", "stage", "delivery", "extracted"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--cicids-evaluation", type=Path)
    parser.add_argument("--showcase", type=Path)
    parser.add_argument("--portscan", type=Path)
    parser.add_argument("--archive-name", help="explicit archive file name (Agnobet-*-Windows.zip)")
    args = parser.parse_args()
    if args.archive_name is not None and (
        not re.fullmatch(r"Agnobet-[A-Za-z0-9.-]{1,80}-Windows\.zip", args.archive_name)
        or "final" in args.archive_name.casefold()
    ):
        parser.error("Archive name must be Agnobet-<label>-Windows.zip and must not claim a final release")
    if args.archive_name is not None:
        try:
            release_version.check_archive_name(args.archive_name, release_version.source_version(REPO))
        except release_version.ReleaseVersionError as exc:
            parser.error(str(exc))
    if bool(args.showcase) != bool(args.portscan):
        parser.error("Showcase replay inputs and PortScan evidence must be supplied together")
    if any(path.resolve().is_relative_to(REPO) for path in (args.stage, args.delivery, args.extracted)):
        parser.error("Use dedicated candidate paths outside the working tree")
    stage(args)
    args.delivery.mkdir(exist_ok=True)
    name = args.archive_name or (SHOWCASE_NAME if args.showcase else CICIDS_NAME if args.cicids_evaluation else NAME)
    print(json.dumps(archive(args.stage, args.delivery / name, args.extracted), indent=2))
