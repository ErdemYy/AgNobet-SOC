"""Read-only diagnostics and reproducible source packaging for the local release."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "V1_LOCAL_MANIFEST.json"
CHECKPOINTS = (
    "V1_RELEASE_READINESS_CHECKLIST.md",
    "V1_RELEASE_CANDIDATE_PLAN.md",
    "V1_RC1_TEST_MATRIX.md",
)
RC2_REVIEW_REPORTS = {
    "docs/reports/V1_PHASE_4D_REPORT.md",
    "docs/reports/V1_RC2_TEST_MATRIX.md",
    "docs/reports/V1_RC2_OPEN_ISSUES.md",
}
RC2_CHECKPOINT_PATHS = RC2_REVIEW_REPORTS | {
    "apps/web/src/components/incidents/incident-detail-view.test.tsx",
}
MODELS = {
    "flow-bro-2026.11.1": "6e8d744a3a96f219b75d241c39753d0d19ee040443ed35f75d2a5b85f5e8bc16",
    "flow-csv-2026.11.1": "dffaba425a7b4a295d654068b85a1cae9d2b68bf5c8578b9b485f0a815ee6176",
}
REQUIRED = {
    ".env.example",
    "uv.lock",
    "pnpm-lock.yaml",
    "deploy/local-redis/redis.conf",
    "docker-compose.redis-secure.yml",
    "docs/runbooks/V1_LOCAL_INSTALL.md",
    "docs/runbooks/V1_LOCAL_RECOVERY.md",
}


class ReleaseError(ValueError):
    """A diagnostic safe to emit without subprocess output."""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(*args: str, timeout: int = 15) -> str:
    executable = shutil.which(args[0])
    if executable is None:
        raise ReleaseError(f"{Path(args[0]).stem}: missing")
    try:
        result = subprocess.run(  # noqa: S603 - fixed argument vectors
            [executable, *args[1:]], cwd=ROOT, capture_output=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ReleaseError(f"{Path(args[0]).stem}: unavailable") from None
    if result.returncode:
        raise ReleaseError(f"{Path(args[0]).stem}: failed")
    return result.stdout.decode("utf-8").strip()


def pins() -> tuple[dict[str, str], dict[str, str]]:
    # Read the existing acceptance pins without importing project dependencies.
    tree = ast.parse((ROOT / "scripts/v1_local_acceptance.py").read_text(encoding="utf-8"))
    names = {"PG_IMAGE", "REDIS_IMAGE", "SURICATA_PARENT", "ZEEK_UPSTREAM", "CONFIG_DIGESTS"}
    values = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id in names
    }
    return {
        "postgres": values["PG_IMAGE"],
        "redis": values["REDIS_IMAGE"],
        "suricata": values["SURICATA_PARENT"],
        "zeek": values["ZEEK_UPSTREAM"],
    }, values["CONFIG_DIGESTS"]


def relative_path(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if (
        path.is_absolute()
        or not path.parts
        or ".." in path.parts
        or path.as_posix() != name
        or re.search(r"[:\\\x00-\x1f]", name)
        or any(part.endswith((" ", ".")) for part in path.parts)
    ):
        raise ReleaseError("invalid_bundle_path")
    return path


def safe_file(name: str) -> Path:
    path = ROOT / relative_path(name)
    if path.resolve() != path or not path.is_file():
        raise ReleaseError(f"missing_or_indirect_file:{name}")
    return path


def model_inventory() -> dict[str, str]:
    result = {}
    for model, identity in MODELS.items():
        prefix = f"data/ml/models/{model}"
        name = f"{prefix}/manifest.json"
        raw = safe_file(name).read_bytes()
        manifest = json.loads(raw)
        expected = manifest.get("files", {})
        if (
            manifest.get("model_id") != model
            or manifest.get("schema") != "agnobet-flow-v1"
            or set(expected) != {"model.txt", "calibration.json", "report.json"}
            or digest(json.dumps(expected, sort_keys=True).encode()) != identity
        ):
            raise ReleaseError("model_manifest_mismatch")
        for item, sha in expected.items():
            path = f"{prefix}/{item}"
            if digest(safe_file(path).read_bytes()) != sha:
                raise ReleaseError("model_artifact_digest_mismatch")
            result[path] = sha
        result[name] = digest(raw)
    return result


def local_docker() -> str:
    context = run("docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
    override = os.environ.get("DOCKER_HOST") if not os.environ.get("DOCKER_CONTEXT") else None
    if not (override or context).startswith(("npipe:////./pipe/", "unix:///")):
        raise ReleaseError("docker_context_not_local")
    result = run(
        "docker", "version", "--format", "{{.Server.Version}} {{.Server.Os}} {{.Server.Arch}}"
    )
    if not re.fullmatch(r"[\d.]+(?:[-+\w.]*) linux amd64", result):
        raise ReleaseError("docker_platform_mismatch")
    return result


def image_inventory() -> dict[str, dict[str, str]]:
    images = {}
    for name, ref in pins()[0].items():
        try:
            raw = run(
                "docker",
                "image",
                "inspect",
                "--format",
                "{{.Id}}|{{.Os}}/{{.Architecture}}|{{json .RepoDigests}}",
                ref,
            )
        except ReleaseError:
            images[name] = {"reference": ref, "state": "image_missing"}
            continue
        image, platform, digests = raw.split("|")
        valid = ref in (json.loads(digests) or []) and platform == "linux/amd64"
        images[name] = {
            "reference": ref,
            "id": image,
            "state": "ok" if valid else "image_digest_mismatch",
        }
    return images


def probe(port: int) -> dict:
    opener = build_opener(ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/health/ready", timeout=3) as response:
            if response.status == 200 and json.load(response).get("status") == "ready":
                return {"state": "ready"}
    except HTTPError as exc:
        if exc.code == 503:
            return {"state": "application_unready"}
    except (OSError, ValueError):
        pass
    with socket.socket() as sock:
        sock.settimeout(0.5)
        occupied = sock.connect_ex(("127.0.0.1", port)) == 0
    return {"state": "port_occupied" if occupied else "port_available"}


def runtime_inventory(redis_candidate: dict[str, str]) -> dict:
    pg, redis = "agnobet-postgres-1", "agnobet-redis-1"
    result = {}
    try:
        label = run(
            "docker",
            "inspect",
            "--format",
            '{{index .Config.Labels "com.docker.compose.project"}}',
            pg,
        )
        if label != "agnobet":
            raise ReleaseError("unexpected_postgres_owner")
        version = run("docker", "exec", pg, "postgres", "--version")
        revision = run(
            "docker",
            "exec",
            pg,
            "sh",
            "-ec",
            'psql -X -Atq -U "$POSTGRES_USER" -d "$POSTGRES_DB" '
            '-c "select version_num from alembic_version"',
        )
        state = "ok" if revision == "0012" else "schema_migration_required"
        result["postgres"] = {
            "version": version,
            "revision": revision,
            "state": state if re.search(r"\b17\.6\b", version) else "version_mismatch",
        }
    except ReleaseError:
        result["postgres"] = {"state": "postgres_unready_or_schema_missing"}
    try:
        fmt = (
            "{{json .Config.Cmd}}|{{json .HostConfig.PortBindings}}|"
            "{{.State.Health.Status}}|{{.Image}}"
        )
        command, ports, health, image = run("docker", "inspect", "--format", fmt, redis).split("|")
        bind = json.loads(ports).get("6379/tcp", [])
        secure = (
            json.loads(command) == ["redis-server", "/etc/redis/agnobet.conf"]
            and len(bind) == 1
            and bind[0]["HostIp"] == "127.0.0.1"
        )
        version = re.search(
            r"v=([\d.]+)", run("docker", "exec", redis, "redis-server", "--version")
        )
        if health != "healthy":
            state = "redis_unready"
        elif redis_candidate["state"] == "ok" and image == redis_candidate["id"]:
            state = "ok"
        elif version and version[1] == "8.2.11":
            state = "legacy_aof_recovery_review_required"
        else:
            state = "version_mismatch"
        result["redis"] = {
            "version": version[1] if version else None,
            "candidate_image": redis_candidate["reference"],
            "state": state if secure else "secure_config_missing",
        }
    except (ReleaseError, KeyError, TypeError, ValueError):
        result["redis"] = {"state": "redis_unready_or_secure_config_missing"}
    return result


def preflight() -> dict:
    tools = {}
    package_manager = json.loads((ROOT / "package.json").read_text())["packageManager"]
    for name, args, minimum, exact in (
        ("python", (sys.executable, "--version"), (3, 12), None),
        ("uv", ("uv", "--version"), (0, 12), None),
        ("node", ("node", "--version"), (24, 0), None),
        ("pnpm", ("pnpm", "--version"), (0, 0), package_manager.split("@")[1]),
        ("compose", ("docker", "compose", "version", "--short"), (2, 0), None),
    ):
        try:
            raw = run(*args)
            match = re.search(r"(\d+)\.(\d+)(?:\.\d+)?", raw)
            valid = match and tuple(int(n) for n in match.groups()) >= minimum
            tools[name] = {
                "version": match[0] if match else None,
                "state": "ok" if valid and (exact is None or raw == exact) else "version_mismatch",
            }
        except ReleaseError:
            tools[name] = {"state": "unavailable" if shutil.which(args[0]) else "missing"}
    try:
        engine = {"version": local_docker(), "state": "ok"}
        images = image_inventory()
        runtime = runtime_inventory(images["redis"])
    except ReleaseError as exc:
        engine = {"state": "docker_unready", "reason": str(exc)}
        images, runtime = {}, {}
    try:
        models = {"state": "ok", "files": model_inventory()}
    except (ReleaseError, ValueError, OSError):
        models = {"state": "model_artifact_missing_or_invalid"}
    templates = {name: (ROOT / name).is_file() for name in REQUIRED if not name.endswith(".md")}
    for name, sha in pins()[1].items():
        path = ROOT / name
        templates[name] = path.is_file() and digest(path.read_bytes()) == sha
    return {
        "tools": tools,
        "docker": engine,
        "images": images,
        "runtime": runtime,
        "models": models,
        "templates": templates,
        "api": probe(8000),
        "web": probe(3000),
    }


def checkpoint_paths() -> set[str]:
    paths = set()
    for name in CHECKPOINTS:
        contents = safe_file(f"docs/reports/{name}").read_text(encoding="utf-8")
        paths.update(
            re.findall(r"^(?:(?:apps|docs|scripts)/[^\r\n]+|uv\.lock)$", contents, re.MULTILINE)
        )
    return paths


def bundle_paths() -> tuple[list[str], bool]:
    tracked = set(run("git", "ls-files", "-z", "--cached").split("\0")) - {""}
    changed = set(run("git", "diff", "--name-only", "-z", "HEAD").split("\0"))
    changed.update(run("git", "ls-files", "-z", "--others", "--exclude-standard").split("\0"))
    changed.discard("")
    if changed - checkpoint_paths() - RC2_CHECKPOINT_PATHS:
        raise ReleaseError("working_tree_contains_unreviewed_paths")
    # Results are written after testing the ZIP and can cite its hash without changing it.
    candidates = (tracked | changed) - RC2_REVIEW_REPORTS
    for name in candidates:
        path = relative_path(name)
        if (
            path.suffix.lower()
            in {".pcap", ".pcapng", ".rdb", ".aof", ".dump", ".key", ".pem", ".pfx", ".zip"}
            or name.startswith(("data/", ".git/", "apps/web/test-results/"))
            or (path.name.startswith(".env") and name != ".env.example")
        ):
            raise ReleaseError(f"excluded_bundle_path:{name}")
    if not candidates >= REQUIRED:
        raise ReleaseError("required_bundle_files_missing")
    return sorted(candidates | model_inventory().keys()), bool(changed)


def canonical(value: object) -> bytes:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True).encode() + b"\n"


def package(destination: Path) -> dict:
    destination = destination.resolve()
    if destination.is_relative_to(ROOT) or destination.suffix.lower() != ".zip":
        raise ReleaseError("zip_destination_must_be_outside_checkout")
    paths, dirty = bundle_paths()
    local_docker()
    images = image_inventory()
    if any(item["state"] != "ok" for item in images.values()):
        raise ReleaseError("image_inventory_incomplete")
    data = {name: safe_file(name).read_bytes() for name in paths}
    files = {name: {"bytes": len(value), "sha256": digest(value)} for name, value in data.items()}
    python_version = tomllib.loads(data["apps/api/pyproject.toml"].decode())["project"]["version"]
    version = json.loads(data["apps/web/package.json"])["version"]
    if re.sub(r"-rc\.(\d+)$", r"rc\1", version) != python_version:
        raise ReleaseError("api_web_version_mismatch")
    manifest = {
        "format": 1,
        "scope": "rc-review" if re.search(r"-rc\.\d+$", version) else "local_review",
        "project_version": version,
        "python_api_version": python_version,
        "git_base_commit": run("git", "rev-parse", "HEAD"),
        "working_tree_overlay": dirty,
        "migration_head": "0012",
        "images": images,
        "files": files,
        "payload_sha256": digest(canonical(files)),
    }
    with destination.open("xb") as output, ZipFile(output, "w") as archive:
        for name, value in sorted({**data, MANIFEST: canonical(manifest)}.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, value, compress_type=ZIP_DEFLATED, compresslevel=6)
    return verify(destination)


def verify(bundle: Path) -> dict:
    with ZipFile(bundle) as archive:
        if archive.getinfo(MANIFEST).file_size > 8 * 1024 * 1024:
            raise ReleaseError("bundle_manifest_too_large")
        manifest = json.loads(archive.read(MANIFEST))
        files = manifest["files"]
        if (
            not isinstance(files, dict)
            or manifest["format"] != 1
            or manifest["payload_sha256"] != digest(canonical(files))
        ):
            raise ReleaseError("invalid_bundle_manifest")
        for name in files:
            relative_path(name)
        names = archive.namelist()
        if len(names) != len(files) + 1 or set(names) != files.keys() | {MANIFEST}:
            raise ReleaseError("bundle_file_inventory_mismatch")
        if len(set(name.casefold() for name in names)) != len(names):
            raise ReleaseError("bundle_path_case_collision")
        for name, entry in files.items():
            info = archive.getinfo(name)
            with archive.open(info) as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            if entry != {"bytes": info.file_size, "sha256": checksum}:
                raise ReleaseError("bundle_file_checksum_mismatch")
    with bundle.open("rb") as stream:
        zip_sha = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "state": "verified",
        "payload_sha256": manifest["payload_sha256"],
        "zip_sha256": zip_sha,
        "files": len(files),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("preflight")
    commands.add_parser("package").add_argument("path", type=Path)
    commands.add_parser("verify").add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        result = (
            preflight()
            if args.command == "preflight"
            else package(args.path)
            if args.command == "package"
            else verify(args.path)
        )
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        print(
            json.dumps(
                {
                    "state": "failed",
                    "reason": str(exc) if isinstance(exc, ReleaseError) else type(exc).__name__,
                }
            )
        )
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
