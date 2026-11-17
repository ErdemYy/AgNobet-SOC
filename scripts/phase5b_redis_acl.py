"""Explicit ACL rollout to this project's existing Redis volume only.

Uses its inspected port (6380 here), persists ACLs before a controlled restart,
and compares all sixteen database key counts. No FLUSH or unrelated container.
"""

# Bounded private configuration IO in an explicit operator-only command.
# ruff: noqa: ASYNC240, ASYNC230

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from dotenv import dotenv_values
from redis.asyncio import Redis
from redis.exceptions import NoPermissionError, RedisError

from agnobet_api.config import Settings


async def command(client: Redis, *args: str | int) -> Any:
    # redis-py's generic escape hatch has no annotations; isolate it here.
    return await client.execute_command(*args)  # type: ignore[no-untyped-call]


async def main() -> None:
    resume = sys.argv[1:] == ["--resume-project-acl"]
    if sys.argv[1:] != ["--apply-project-acl"] and not resume:
        raise RuntimeError("explicit_project_acl_authorization_required")
    baseline = {**dotenv_values(".env"), **dotenv_values(".env.local")}
    url = baseline.get("AGNOBET_OPERATOR_REDIS_URL") or Settings().redis_url.get_secret_value()
    if resume:
        saved = json.loads(Path("data/phase5b/redis-roles.json").read_text())
        url = saved["operator_url"]
    parts = urlsplit(url)
    if parts.hostname != "127.0.0.1" or parts.port != 6380:
        raise RuntimeError("inspected_project_redis_endpoint_required")
    path = Path("data/phase5b/redis-roles.json")
    if path.exists() and not resume:
        raise RuntimeError("existing_acl_rollout_requires_manual_review")
    admin = Redis.from_url(url)
    passwords = {
        role: secrets.token_urlsafe(32) for role in ("agnobet_api_v1", "agnobet_worker_v1")
    }
    identities: dict[str, str] = {"operator_url": url}
    if resume:
        identities = json.loads(await asyncio.to_thread(path.read_text))
        passwords = {role: urlsplit(identities[role]).password or "" for role in passwords}
    try:
        for role in passwords:
            if await admin.acl_getuser(role) is not None and not resume:
                raise RuntimeError("role_already_exists")
        before = []
        for index in range(16):
            await command(admin, "SELECT", index)
            before.append(await admin.dbsize())
        await command(admin, "SELECT", 0)
        commands = {
            "agnobet_api_v1": [
                "%RW~agnobet:auth:fail:*",
                "%R~agnobet:network-events:*",
                "%R~agnobet:detections:*",
                "+ping",
                "+select",
                "+mget",
                "+ttl",
                "+incr",
                "+incrby",
                "+expire",
                "+del",
                "+multi",
                "+exec",
                "+discard",
                "+xinfo",
                "+xlen",
                "+xpending",
                "+xrange",
                "+client|setinfo",
            ],
            "agnobet_worker_v1": [
                "%RW~agnobet:network-events:*",
                "%RW~agnobet:detections:*",
                "+ping",
                "+select",
                "+xgroup",
                "+xreadgroup",
                "+xread",
                "+xadd",
                "+xack",
                "+xautoclaim",
                "+xclaim",
                "+xpending",
                "+xinfo",
                "+xrange",
                "+xlen",
                "+exists",
                "+eval",
                "+multi",
                "+exec",
                "+discard",
                "+client|setinfo",
            ],
        }
        for role, password in passwords.items():
            await command(
                admin,
                "ACL",
                "SETUSER",
                role,
                "reset",
                "on",
                "#" + hashlib.sha256(password.encode()).hexdigest(),
                "-@all",
                *commands[role],
            )
            netloc = f"{role}:{password}@{parts.hostname}:{parts.port}"
            identities[role] = urlunsplit(parts._replace(netloc=netloc))
        # Redis 8 treats aclfile as immutable. Persist its hashed ACL LIST using
        # the existing container's unprivileged redis account, before restart.
        acl = (
            "\n".join(
                line.decode() if isinstance(line, bytes) else line
                for line in await admin.acl_list()
            )
            + "\n"
        )
        writer = await asyncio.create_subprocess_exec(
            "docker",
            "exec",
            "-u",
            "redis",
            "-i",
            "agnobet-redis-1",
            "sh",
            "-c",
            "umask 077; cat > /data/agnobet-users.acl",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await writer.communicate(acl.encode())
        if writer.returncode:
            raise RuntimeError("private_acl_file_write_failed")
        await admin.save()
        # Private inherited directory ACL; no plaintext credentials in report output.
        await asyncio.to_thread(path.write_text, json.dumps(identities))
    finally:
        await admin.aclose()
    process = await asyncio.create_subprocess_exec(
        "docker",
        "compose",
        "-f",
        "docker-compose.yml",
        "-f",
        "docker-compose.acl.yml",
        "up",
        "-d",
        "--no-deps",
        "redis",
        env={**os.environ, "REDIS_PORT": str(parts.port)},
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await process.communicate()
    if process.returncode:
        raise RuntimeError("project_redis_restart_failed_configuration_requires_operator_review")
    admin = Redis.from_url(url)
    try:
        for _attempt in range(30):
            try:
                await admin.ping()
                break
            except (OSError, RedisError):
                await asyncio.sleep(0.2)
        after = []
        for index in range(16):
            await command(admin, "SELECT", index)
            after.append(await admin.dbsize())
        if after != before:
            raise RuntimeError("redis_key_count_changed_during_restart")
        checks: dict[str, bool] = {"all_database_key_counts_preserved": True}
        for role in passwords:
            client = Redis.from_url(identities[role])
            try:
                checks[f"{role}_ping"] = bool(await client.ping())
                for name, args in {
                    "config_denied": ("CONFIG", "GET", "dir"),
                    "acl_denied": ("ACL", "LIST"),
                    "other_project_denied": ("XLEN", "other-project:events"),
                }.items():
                    try:
                        await command(client, *args)
                        checks[f"{role}_{name}"] = False
                    except NoPermissionError:
                        checks[f"{role}_{name}"] = True
                if role == "agnobet_api_v1":
                    try:
                        await client.xadd(
                            "agnobet:network-events:phase5b-forbidden", {"probe": "denied"}
                        )
                        checks["api_stream_write_denied"] = False
                    except NoPermissionError:
                        checks["api_stream_write_denied"] = True
            finally:
                await client.aclose()
        if not all(checks.values()):
            raise RuntimeError("redis_acl_gate_failed")
        with Path(".env.local").open("a", encoding="utf-8") as output:
            output.write(
                "\n# Phase 5B: API auth counters + read-only streams; separate worker ACL.\n"
            )
            output.write(f"AGNOBET_REDIS_URL={identities['agnobet_api_v1']}\n")
            output.write(f"AGNOBET_WORKER_REDIS_URL={identities['agnobet_worker_v1']}\n")
        await asyncio.to_thread(
            Path("data/phase5b/redis-acl-checks.json").write_text, json.dumps(checks, indent=2)
        )
        print(
            json.dumps({"passed": sum(checks.values()), "total": len(checks), "key_counts": after})
        )
    finally:
        await admin.aclose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        raise SystemExit("redis_acl_action_failed_secret_details_suppressed") from None
