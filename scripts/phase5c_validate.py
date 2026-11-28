"""New Phase 5C resources only. No drop, development migration or shared restart."""

# Local operator IO and fixed subprocesses, never an HTTP execution path.
# ruff: noqa: ASYNC240, S603
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from dotenv import dotenv_values
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from scripts.phase5b_database import snapshot
from scripts.phase5c_reporting import redact_report, redirect_junit
from scripts.phase5c_secret_scan import known_values

ROOT = Path("data/phase5c")


def private_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        sid = (
            subprocess.check_output(
                [shutil.which("whoami") or "whoami", "/user", "/fo", "csv", "/nh"], text=True
            )
            .strip()
            .split(",")[-1]
            .strip('"')
        )
        subprocess.run(
            [
                shutil.which("icacls") or "icacls",
                str(path),
                "/inheritance:r",
                "/grant:r",
                f"*{sid}:(OI)(CI)F",
                "*S-1-5-18:(OI)(CI)F",
            ],
            check=True,
            capture_output=True,
        )
    else:
        path.chmod(0o700)


def state() -> dict[str, str]:
    result: dict[str, str] = json.loads((ROOT / "latest.json").read_text(encoding="utf-8"))
    validate_profile(result)
    return result


def validate_profile(profile: dict[str, str]) -> None:
    tag = profile["tag"]
    database = urlsplit(profile["database_url"])
    redis = urlsplit(profile["redis_url"])
    soc = urlsplit(profile.get("soc_url", profile["database_url"]))
    if (
        not re.fullmatch(r"[a-f0-9]{12}", tag)
        or database.scheme != "postgresql+asyncpg"
        or database.hostname not in {"127.0.0.1", "localhost"}
        or database.port != 5432
        or database.path != f"/agnobet_phase5c_{tag}_test"
        or redis.scheme != "redis"
        or redis.hostname != "127.0.0.1"
        or redis.port != 17380
        or redis.path != "/7"
        or not redis.password
        or Path(profile["folder"]).resolve() != (ROOT / tag).resolve()
        or profile["container"]
        not in {f"agnobet-phase5c-{tag}-redis", f"agnobet-phase5c-{tag}-redis-persistent"}
        or (
            "soc_url" in profile
            and (
                soc.scheme != database.scheme
                or soc.hostname != database.hostname
                or soc.port != database.port
                or soc.path != f"/agnobet_phase5c_soc_{tag}_test"
            )
        )
    ):
        raise ValueError("owned_phase5c_manifest_required")


def environment(profile: dict[str, str]) -> dict[str, str]:
    inherited = {
        key: value
        for key, value in os.environ.items()
        if key
        not in {
            "AGNOBET_DATABASE_URL_FILE",
            "AGNOBET_REDIS_URL_FILE",
            "AGNOBET_WORKER_REDIS_URL_FILE",
        }
    }
    return {
        **inherited,
        "AGNOBET_ENV": "test",
        "AGNOBET_DATABASE_URL": profile["database_url"],
        "AGNOBET_REDIS_URL": profile["redis_url"],
        "AGNOBET_WORKER_REDIS_URL": profile["redis_url"],
        "AGNOBET_E2E_DATABASE_URL": profile.get("soc_url", profile["database_url"]),
        "AGNOBET_E2E_REDIS_URL": profile["redis_url"],
        "PW_CHANNEL": "chrome",
        "PW_WORKERS": "2",
        "AGNOBET_PHASE5C_ARTIFACT_DIR": str(Path(profile["folder"]).resolve()),
        "PW_API_PORT": "18000",
        "PW_WEB_PORT": "13000",
        "AGNOBET_API_INTERNAL_URL": "http://127.0.0.1:18000",
        "AGNOBET_WEB_DIST_DIR": f".next-phase5c-{profile['tag']}",
    }


async def provision() -> None:
    private_directory(ROOT)
    if (ROOT / "latest.json").exists():
        raise ValueError("existing_phase5c_resources_preserved")
    tag = uuid4().hex[:12]
    folder = ROOT / tag
    private_directory(folder)
    baseline = dotenv_values(".env")
    operator = baseline.get("AGNOBET_OPERATOR_DATABASE_URL") or baseline.get("AGNOBET_DATABASE_URL")
    if not operator:
        raise ValueError("explicit_operator_configuration_required")
    name = f"agnobet_phase5c_{tag}_test"
    url = urlunsplit(urlsplit(operator)._replace(path=f"/{name}"))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 17380))
    before = await snapshot(operator)
    (folder / "development-before.json").write_text(json.dumps(before, indent=2))
    password = secrets.token_urlsafe(32)
    (folder / "redis.conf").write_text(
        "port 6379\nappendonly yes\nappendfsync always\ndir /data\n"
        f"user default on #{hashlib.sha256(password.encode()).hexdigest()} ~* &* +@all\n",
        encoding="utf-8",
    )
    container = f"agnobet-phase5c-{tag}-redis"
    docker = shutil.which("docker")
    if not docker:
        raise ValueError("docker_required")
    await asyncio.to_thread(
        subprocess.run,
        [
            docker,
            "run",
            "-d",
            "--name",
            container,
            "--label",
            f"agnobet.phase5c={tag}",
            "--user",
            "999:999",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "--memory",
            "128m",
            "--cpus",
            "1",
            "-p",
            "127.0.0.1:17380:6379",
            "--mount",
            f"type=volume,src={container}-data,dst=/data",
            "--mount",
            f"type=bind,src={(folder / 'redis.conf').resolve()},"
            "dst=/etc/redis/phase5c.conf,readonly",
            "redis:8.2-alpine",
            "redis-server",
            "/etc/redis/phase5c.conf",
        ],
        check=True,
        capture_output=True,
    )
    profile = {
        "tag": tag,
        "database_url": url,
        "redis_url": f"redis://default:{password}@127.0.0.1:17380/7",
        "container": container,
        "folder": str(folder),
        "operator_url": operator,
    }
    redis = Redis.from_url(profile["redis_url"])
    try:
        for _ in range(40):
            try:
                await redis.ping()
                break
            except (RedisError, OSError):
                await asyncio.sleep(0.25)
        else:
            raise RuntimeError("isolated_redis_not_ready")
    finally:
        await redis.aclose()
    engine = create_async_engine(operator, isolation_level="AUTOCOMMIT", hide_parameters=True)
    try:
        async with engine.connect() as connection:
            await connection.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        await engine.dispose()
    with (ROOT / "latest.json").open("x", encoding="utf-8") as output:
        json.dump(profile, output)
    await run(
        [sys.executable, "-m", "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"],
        profile,
        "provision",
    )
    print(json.dumps({"status": "PASS", "database": name, "redis_port": 17380, "tag": tag}))


async def run(args: list[str], profile: dict[str, str], label: str) -> None:
    directory = Path(profile["folder"]) / f"{label}-{uuid4().hex[:8]}"
    directory.mkdir()
    artifact = directory / "runner.log"
    known = known_values()
    args, public_junit = redirect_junit(args, directory, Path("docs/reports"))
    env = environment(profile)
    env["AGNOBET_PHASE5C_ARTIFACT_DIR"] = str(directory.resolve())
    accounts = Path("apps/web/test-results") / f"phase5c-{profile['tag']}" / directory.name
    await asyncio.to_thread(private_directory, accounts)
    env["PW_ACCOUNTS_FILE"] = str((accounts / "accounts.json").resolve())
    env["PW_ARTIFACT_DIR"] = str((directory / "browser-artifacts").resolve())
    if label == "visual":
        screens = Path("docs/reports/phase-5c-screens") / directory.name
        screens.mkdir(parents=True)
        env["PHASE5C_SCREEN_DIR"] = str(screens.resolve())
        env["AGNOBET_PHASE5C_SENSOR_ID"] = profile["sensor_id"]
    with artifact.open("w", encoding="utf-8") as output:
        process = await asyncio.create_subprocess_exec(
            *args,
            env=env,
            stdout=output,
            stderr=output,
        )
        code = await process.wait()
    known |= known_values()
    artifact.write_bytes(redact_report(artifact.read_bytes(), known))
    private_junit = directory / "junit.xml"
    if public_junit is not None and private_junit.exists():
        sanitized = redact_report(private_junit.read_bytes(), known)
        private_junit.write_bytes(sanitized)
        with public_junit.open("xb") as report:
            report.write(sanitized)
    print(json.dumps({"action": label, "exit_code": code, "artifact": str(artifact)}))
    if code:
        raise SystemExit(code)


async def main() -> None:
    action = sys.argv[1]
    if action == "provision":
        await provision()
        return
    profile = state()
    if action == "integrity":
        before = json.loads((Path(profile["folder"]) / "development-before.json").read_text())
        after = await snapshot(profile["operator_url"])
        evidence = []
        engine = create_async_engine(profile["operator_url"], hide_parameters=True)
        try:
            async with engine.connect() as connection:
                rows = (
                    await connection.execute(
                        text("SELECT id,pcap_sha256 FROM analysis_runs ORDER BY id")
                    )
                ).all()
                for uid, expected in rows:
                    path = Path("data/runs") / uid.hex / "input/capture.pcap"
                    actual = (
                        hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
                    )
                    evidence.append(
                        {
                            "run_id": str(uid),
                            "expected_sha256": expected,
                            "actual_sha256": actual,
                            "match": actual == expected,
                        }
                    )
        finally:
            await engine.dispose()
        passed = before == after and all(item["match"] for item in evidence)
        report = {
            "status": "PASS" if passed else "FAIL",
            "before": before,
            "after": after,
            "source_pcaps": evidence,
            "source": "Mevcut development; salt okunur",
        }
        Path("docs/reports/phase-5c-data-integrity.json").write_text(json.dumps(report, indent=2))
        print(json.dumps({"status": report["status"], "tables": len(before)}))
        if not passed:
            raise SystemExit(1)
    elif action == "pytest":
        await run([sys.executable, "-m", "pytest", *sys.argv[2:]], profile, "pytest")
    elif action == "seed-soc":
        target = urlunsplit(
            urlsplit(profile["database_url"])._replace(
                path=f"/agnobet_phase5c_soc_{profile['tag']}_test"
            )
        )
        profile["soc_url"] = target
        await run([sys.executable, "scripts/phase5c_seed_lab.py"], profile, "seed")
        (ROOT / "latest.json").write_text(json.dumps(profile))
    elif action in {"e2e", "e2e-measured"}:
        if "soc_url" not in profile:
            raise ValueError("fresh_soc_snapshot_required")
        label = "e2e"
        if action == "e2e-measured":
            profile["soc_url"] = profile["database_url"]
            label = "visual"
        else:
            profile["database_url"] = profile["soc_url"]
        await run(
            ["pnpm.cmd", "--filter", "@agnobet/web", "exec", "playwright", "test", *sys.argv[2:]],
            profile,
            label,
        )
    elif action == "exec":
        await run(sys.argv[2:], profile, "exec")
    else:
        raise ValueError("unsupported_action")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        raise SystemExit("phase5c_action_failed_secret_details_suppressed") from None
