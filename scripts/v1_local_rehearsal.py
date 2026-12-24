"""Rehearse install, restart and restore on a disposable local Compose project."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from agnobet_api.audit_checkpoint import checkpoint
from agnobet_api.backup_archive import BackupRejected, open_backup, seal_backup
from scripts import v1_local_acceptance as a
from scripts.phase5b_database import snapshot
from scripts.v1_local_release import (
    ROOT,
    canonical,
    digest,
    image_inventory,
    local_docker,
    model_inventory,
)

DATABASE = "agnobet_v1_rehearsal_test"
CHECKPOINT_USER = "agnobet_rehearsal_checkpoint"
VOLUMES = {"postgres", "maintenance", "rollback", "redis", "aof", "rdb"}
CHILD = a.ISOLATED_PYTHON + "from agnobet_api.__main__ import main; main()"


class Lab:
    def __init__(
        self,
        work: Path,
        stack: ExitStack,
        evidence: dict,
        prepare: bool,
        *,
        acl_diagnostics: bool = False,
    ):
        self.work, self.evidence = work, evidence
        self.tag = uuid4().hex[:12]
        self.name = f"agnobet-v1r-{self.tag}"
        self.credentials = f"agnobet-redis-secure-credentials-v1r-{self.tag}"
        self.pg_password, self.api_password, self.worker_password, self.health_password = (
            secrets.token_urlsafe(32) for _ in range(4)
        )
        self.checkpoint_password = secrets.token_urlsafe(32)
        self.env = {
            key: value
            for key, value in os.environ.items()
            if not key.upper().startswith(("AGNOBET_", "COMPOSE_", "PW_", "PYTHONPATH"))
        }
        local_docker()
        self.images = a.engine_images(prepare)
        a.require(
            all(item["state"] == "ok" for item in image_inventory().values()),
            "Pinned image inventory did not match.",
        )
        a.require(
            all(a.digest(ROOT / path) == sha for path, sha in a.CONFIG_DIGESTS.items()),
            "Pinned configuration file did not match.",
        )
        self.evidence.update(project=self.name, images=self.images, models=model_inventory())
        self.path = work / "compose.json"
        (work / "empty.env").touch()
        pg_secret = work / "pg.password"
        pg_secret.write_text(self.pg_password + "\n", encoding="ascii")
        a.require(
            not a.docker(
                "ps", "-aq", "--filter", f"label=com.docker.compose.project={self.name}"
            ).strip(),
            "Compose name is already in use.",
        )
        a.require(
            not a.docker(
                "volume", "ls", "-q", "--filter", f"label=com.docker.compose.project={self.name}"
            ).strip(),
            "Compose volume name is already in use.",
        )
        a.require(
            not a.docker(
                "network", "ls", "-q", "--filter", f"label=com.docker.compose.project={self.name}"
            ).strip(),
            "Compose network name is already in use.",
        )
        roles = a.named_roles(
            "\n".join(
                f"user {user} on {a.hash_rule(password)} -@all {a.ROLE_RULES[user]}"
                for user, password in (
                    (a.API_USER, self.api_password),
                    (a.WORKER, self.worker_password),
                )
            )
        )
        a.stage_credentials(
            self.images["redis"]["id"],
            self.credentials,
            [
                a.DEFAULT_DISABLED,
                *roles,
                f"user {a.HEALTH_USER} on {a.hash_rule(self.health_password)} "
                "resetkeys resetchannels -@all +ping",
                f"user {CHECKPOINT_USER} on {a.hash_rule(self.checkpoint_password)} "
                "resetkeys resetchannels -@all +info +bgrewriteaof +save"
                + (
                    f" +acl|log +client|setinfo +ttl +type %R~{a.TELEMETRY_STREAM}"
                    if acl_diagnostics
                    else ""
                ),
            ],
            self.health_password,
        )
        stack.callback(self.remove_credentials)
        services = {
            name: self.pg_service(name, pg_secret)
            for name in ("postgres", "maintenance", "rollback")
        }
        services.update({name: self.redis_service(name) for name in ("redis", "aof", "rdb")})
        self.path.write_bytes(
            canonical(
                {
                    "services": services,
                    "volumes": {name: {} for name in sorted(VOLUMES)}
                    | {
                        "credentials": {"external": True, "name": self.credentials},
                    },
                }
            )
        )
        stack.callback(self.cleanup)

    def pg_service(self, name: str, secret: Path) -> dict:
        return dict(
            image=self.images["postgres"]["reference"],
            pull_policy="never",
            environment={
                "POSTGRES_USER": "v1lab",
                "POSTGRES_DB": DATABASE,
                "POSTGRES_PASSWORD_FILE": "/run/secrets/pg-password",
            },
            ports=["127.0.0.1::5432"],
            volumes=[
                f"{name}:/var/lib/postgresql/data",
                {
                    "type": "bind",
                    "source": str(secret),
                    "target": "/run/secrets/pg-password",
                    "read_only": True,
                    "bind": {"create_host_path": False},
                },
            ],
            healthcheck={
                "test": ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "v1lab", "-d", DATABASE],
                "interval": "1s",
                "timeout": "2s",
                "retries": 30,
            },
        )

    def redis_service(self, name: str) -> dict:
        command = ["redis-server", "/etc/redis/agnobet.conf"]
        if name == "rdb":
            command += ["--appendonly", "no"]
        return dict(
            image=self.images["redis"]["reference"],
            pull_policy="never",
            user="999:1000",
            read_only=True,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            command=command,
            ports=["127.0.0.1::6379"],
            volumes=[
                f"{name}:/data",
                "credentials:/run/agnobet-redis:ro",
                {
                    "type": "bind",
                    "source": str(ROOT / "deploy/local-redis/redis.conf"),
                    "target": "/etc/redis/agnobet.conf",
                    "read_only": True,
                    "bind": {"create_host_path": False},
                },
            ],
            healthcheck={
                "test": [
                    "CMD-SHELL",
                    'test "$$(REDISCLI_AUTH="$$(cat /run/agnobet-redis/health.password)" '
                    f'redis-cli --user {a.HEALTH_USER} --raw ping 2>/dev/null)" = PONG',
                ],
                "interval": "1s",
                "timeout": "2s",
                "retries": 30,
            },
        )

    def compose(self, *args: str, payload: bytes | None = None) -> bytes:
        return a.docker(
            "compose",
            "--env-file",
            str(self.work / "empty.env"),
            "-p",
            self.name,
            "-f",
            str(self.path),
            *args,
            payload=payload,
        )

    def cleanup(self):
        self.compose("down", "--volumes", "--timeout", "8")

    def remove_credentials(self):
        label = '{{index .Labels "agnobet.scope"}}'
        a.require(
            a.docker("volume", "inspect", "--format", label, self.credentials).strip()
            == b"redis-secure-credentials",
            "Unknown credential volume owner.",
        )
        a.docker("volume", "rm", self.credentials)

    def volume(self, name: str) -> str:
        a.require(name in VOLUMES, "Unknown isolated volume.")
        volume = f"{self.name}_{name}"
        labels = json.loads(a.docker("volume", "inspect", "--format", "{{json .Labels}}", volume))
        a.require(
            labels.get("com.docker.compose.project") == self.name
            and labels.get("com.docker.compose.volume") == name,
            "Unexpected volume owner.",
        )
        return volume

    def up(self, *names: str):
        self.compose("up", "-d", "--wait", "--wait-timeout", "38", *names)

    def redis_volume(self, name: str, script: str, payload: bytes | None = None) -> bytes:
        return a.docker(
            "run",
            "--rm",
            "-i",
            "--pull",
            "never",
            "--network",
            "none",
            "--read-only",
            "--user",
            "0:0",
            "--mount",
            f"type=volume,source={self.volume(name)},target=/data",
            "--entrypoint",
            "sh",
            self.images["redis"]["id"],
            "-ec",
            script,
            payload=payload,
        )

    def prepare_redis(self, name: str, payload: bytes | None = None):
        self.compose("create", name)
        self.redis_volume(
            name,
            'test -z "$(ls -A /data)" && '
            + ("tar -xf - -C /data && " if payload is not None else "")
            + "chown -R 999:1000 /data && chmod 700 /data",
            payload,
        )
        self.up(name)

    def port(self, name: str, internal: int) -> int:
        container = self.compose("ps", "-q", name).decode().strip()
        a.require(re.fullmatch(r"[0-9a-f]{12,64}", container), "Unknown isolated container.")
        return a.port(container, internal)

    def pg_url(self, name: str) -> str:
        return (
            f"postgresql+asyncpg://v1lab:{self.pg_password}@127.0.0.1:"
            f"{self.port(name, 5432)}/{DATABASE}"
        )

    def redis_url(self, name: str, worker: bool = False) -> str:
        user, password = (
            (a.WORKER, self.worker_password) if worker else (a.API_USER, self.api_password)
        )
        return f"redis://{user}:{password}@127.0.0.1:{self.port(name, 6379)}/0"

    def runtime(self, pg: str = "postgres", redis: str = "redis") -> dict[str, str]:
        return self.env | {
            "AGNOBET_ENV": "test",
            "AGNOBET_DATABASE_URL": self.pg_url(pg),
            "AGNOBET_REDIS_URL": self.redis_url(redis),
            "AGNOBET_WORKER_REDIS_URL": self.redis_url(redis, worker=True),
            "AGNOBET_DATA_DIR": str(self.work / "data"),
            "AGNOBET_SENSORS_DIR": str(ROOT / "sensors"),
            "AGNOBET_SURICATA_IMAGE": self.images["suricata"]["id"],
            "AGNOBET_ZEEK_IMAGE": self.images["zeek"]["id"],
            "AGNOBET_CORS_ORIGINS": a.ORIGIN,
            "AGNOBET_ALLOWED_HOSTS": "127.0.0.1",
            "AGNOBET_SESSION_COOKIE_SECURE": "true",
            "AGNOBET_TELEMETRY_ACCESS": "local_only",
            "AGNOBET_LOG_LEVEL": "WARNING",
        }

    def pg(self, name: str, tool: str, *args: str, payload: bytes | None = None):
        return self.compose(
            "exec", "-T", name, tool, "-U", "v1lab", "-d", DATABASE, *args, payload=payload
        )

    def sql(self, name: str, statement: str) -> str:
        return (
            self.pg(name, "psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-c", statement)
            .decode()
            .strip()
        )

    def redis_state(self, name: str) -> dict:
        with Redis.from_url(self.redis_url(name, worker=True), socket_timeout=5) as client:
            stream = client.xrange(a.TELEMETRY_STREAM)
            groups = [
                {k: v for k, v in group.items() if k != "consumers"}
                for group in client.xinfo_groups(a.TELEMETRY_STREAM)
            ]
            return {
                "stream_sha256": digest(repr(stream).encode()),
                "rows": len(stream),
                "groups": json.loads(json.dumps(groups, default=lambda v: v.decode())),
                "detector_dlq": client.xlen(a.DETECTION_DLQ),
            }

    def checkpoint_redis(self, name: str = "redis"):
        """Flush group cursor state into both formats after the writers have stopped."""
        with Redis(
            host="127.0.0.1",
            port=self.port(name, 6379),
            username=CHECKPOINT_USER,
            password=self.checkpoint_password,
            socket_timeout=8,
        ) as client:
            before = client.info("persistence")
            a.require(
                not before["aof_rewrite_in_progress"] and not before["aof_rewrite_scheduled"],
                "An AOF checkpoint was already active.",
            )
            client.bgrewriteaof()
            deadline = time.monotonic() + 35
            while time.monotonic() < deadline:
                state = client.info("persistence")
                if (
                    not state["aof_rewrite_in_progress"]
                    and not state["aof_rewrite_scheduled"]
                    and state["aof_rewrites"] > before["aof_rewrites"]
                ):
                    a.require(
                        state["aof_last_bgrewrite_status"] == "ok"
                        and state["aof_last_write_status"] == "ok"
                        and client.save(),
                        "AOF or RDB checkpoint did not complete.",
                    )
                    return
                time.sleep(0.2)
        raise a.AcceptanceError("AOF checkpoint timed out.")

    def secure_probe(self, name: str):
        port = self.port(name, 6379)
        with Redis(
            host="127.0.0.1",
            port=port,
            username=a.HEALTH_USER,
            password=self.health_password,
            socket_timeout=3,
        ) as client:
            a.require(client.ping(), "Redis health account cannot ping.")
            a.secure_redis_probe(client, port, self.api_password)


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def wait_http(url: str, processes: list[subprocess.Popen], status: int = 200):
    deadline = time.monotonic() + 50
    with httpx.Client(timeout=5, trust_env=False) as client:
        while time.monotonic() < deadline:
            a.require(all(process.poll() is None for process in processes), "App service stopped.")
            try:
                if client.get(url).status_code == status:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.35)
    raise a.AcceptanceError(f"Readiness timeout for HTTP {status}.")


@contextmanager
def services(env: dict, api: int, web: int):
    processes = []
    try:
        for command, cwd in [
            ([sys.executable, "-c", CHILD], ROOT),
            (
                [
                    "node",
                    "node_modules/next/dist/bin/next",
                    "start",
                    "--hostname",
                    "127.0.0.1",
                    "--port",
                    str(web),
                ],
                ROOT / "apps/web",
            ),
        ]:
            executable = shutil.which(command[0])
            a.require(executable, "Host executable unavailable.")
            processes.append(
                subprocess.Popen(  # noqa: S603 - fixed local app entry points
                    [executable, *command[1:]],
                    cwd=cwd,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            )
        for port in (api, web):
            wait_http(f"http://127.0.0.1:{port}/health/ready", processes)
        yield processes
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def session(web: int, accounts: dict) -> dict[str, str]:
    base = f"http://127.0.0.1:{web}"
    with httpx.Client(base_url=base, timeout=10, trust_env=False) as client:
        a.require(
            client.get("/api/v1/telemetry/summary").status_code == 401,
            "Anonymous request was not rejected.",
        )
        response = client.post(
            "/api/v1/auth/login",
            headers={"Origin": base},
            json={key: accounts["analyst"][key] for key in ("username", "password")},
        )
        a.require(response.status_code == 200, "Analyst login failed.")
        cookies = {"Cookie": "; ".join(f"{key}={value}" for key, value in client.cookies.items())}
        a.require(
            bool(client.cookies)
            and client.get("/api/v1/auth/session", headers=cookies).status_code == 200
            and client.get("/api/v1/admin/users", headers=cookies).status_code == 403,
            "Analyst session or RBAC verification failed.",
        )
        return cookies


def run_browser(lab: Lab, env: dict, web: int) -> dict:
    config = lab.work / "playwright.cjs"
    config.write_text(
        "module.exports="
        + json.dumps(
            {
                "testDir": (ROOT / "apps/web/e2e").as_posix(),
                "workers": 1,
                "timeout": 60000,
                "outputDir": (lab.work / "browser").as_posix(),
                "use": {
                    "baseURL": f"http://127.0.0.1:{web}",
                    "channel": "msedge",
                    "launchOptions": {"args": ["--enable-unsafe-swiftshader"]},
                },
            }
        ),
        encoding="utf-8",
    )
    command = [
        "node",
        "node_modules/@playwright/test/cli.js",
        "test",
        "--config",
        str(config),
        "investigation.spec.ts",
        "ml.spec.ts",
        "sensor-operations.spec.ts",
        "orbital.spec.ts",
        "--grep",
        "analyst follows persisted evidence|research evidence round trip|"
        "admin preparation approval|sensor evidence opens Orbital|context loss",
    ]
    result = subprocess.run(  # noqa: S603 - fixed application test command
        command,
        cwd=ROOT / "apps/web",
        env=env,
        check=False,
        capture_output=True,
        timeout=235,
    )
    match = re.search(rb"(\d+) passed", result.stdout)
    a.require(
        result.returncode == 0 and match and int(match[1]) == 7,
        "Browser acceptance failed or did not execute every scenario.",
    )
    return {"passed": int(match[1]), "engine": "Edge Chromium", "widths": [390, 1440]}


def pg_backup(lab: Lab, source: str, revision: str, key: bytes) -> bytes:
    payload = lab.pg(source, "pg_dump", "--format=custom", "--no-owner", "--no-acl")
    return seal_backup({"pg.dump": payload}, {"migration": revision}, key)


def pg_restore(lab: Lab, target: str, encrypted: bytes, revision: str, key: bytes):
    files, manifest = open_backup(encrypted, key)
    a.require(
        manifest.get("migration") == revision and set(files) == {"pg.dump"},
        "Unexpected restore archive.",
    )
    a.require(
        lab.sql(target, "SELECT to_regclass('public.alembic_version') IS NULL;") == "t",
        "Restore target is not empty.",
    )
    lab.pg(
        target,
        "pg_restore",
        "--exit-on-error",
        "--single-transaction",
        "--no-owner",
        "--no-acl",
        payload=files["pg.dump"],
    )


def audit_state(lab: Lab, name: str) -> dict:
    """The chained audit digest the application itself exports."""

    async def read() -> dict:
        engine = create_async_engine(lab.pg_url(name), hide_parameters=True)
        try:
            async with AsyncSession(engine) as session, session.begin():
                found = await checkpoint(session)
                return {"count": found.count, "sha256": found.sha256, "migration": found.migration}
        finally:
            await engine.dispose()

    return asyncio.run(read())


def full_copy(lab: Lab, encrypted: bytes, key: bytes):
    """What the table comparison does not show: identity, audit chain, evidence, refusals."""
    identity = "SELECT system_identifier FROM pg_control_system()"
    a.require(
        lab.sql("postgres", identity) != lab.sql("maintenance", identity)
        and lab.port("postgres", 5432) != lab.port("maintenance", 5432),
        "Source and restore target are the same server.",
    )
    source, copy = audit_state(lab, "postgres"), audit_state(lab, "maintenance")
    a.require(source["count"] > 0 and source == copy, "The audit checkpoint differs.")
    run = UUID(lab.evidence["pcap"]["run_id"]).hex
    capture = (lab.work / "data" / "runs" / run / "input" / "capture.pcap").read_bytes()
    name = f"evidence/{run}.pcap"
    sealed = seal_backup({name: capture}, {"sha256": digest(capture)}, key)
    files, manifest = open_backup(sealed, key)
    recorded = lab.sql("maintenance", "SELECT pcap_sha256 FROM analysis_runs")
    a.require(
        digest(files[name]) == manifest["sha256"] == recorded,
        "Restored evidence differs from the digest in the restored database.",
    )
    refused = {}
    for fault, data, used in (
        ("wrong_key", encrypted, AESGCM.generate_key(bit_length=256)),
        ("changed_byte", encrypted[:-1] + bytes([encrypted[-1] ^ 1]), key),
        ("truncated", encrypted[: len(encrypted) // 2], key),
    ):
        try:
            pg_restore(lab, "rollback", data, "0012", used)
        except BackupRejected:
            refused[fault] = True
        else:
            raise a.AcceptanceError("A damaged or foreign archive was accepted.")
    a.require(
        lab.sql("rollback", "SELECT to_regclass('public.alembic_version') IS NULL;") == "t",
        "A refused archive reached the restore target.",
    )
    lab.evidence["full_copy"] = {
        "separate_servers": True,
        "audit_checkpoint_match": True,
        "audit_events": source["count"],
        "evidence_file_match": True,
        "refused_before_restore": refused,
    }


def migrate(env: dict, direction: str, revision: str):
    a.python_module(env, "alembic", "-c", "apps/api/alembic.ini", direction, revision)


def maintenance(lab: Lab):
    key = AESGCM.generate_key(bit_length=256)
    head = asyncio.run(snapshot(lab.pg_url("postgres")))
    lab.up("maintenance", "rollback")
    initial = pg_backup(lab, "postgres", "0012", key)
    pg_restore(lab, "maintenance", initial, "0012", key)
    a.require(
        asyncio.run(snapshot(lab.pg_url("maintenance"))) == head,
        "Initial maintenance copy differs from source.",
    )
    full_copy(lab, initial, key)
    env = lab.runtime("maintenance")
    migrate(env, "downgrade", "0011")
    baseline = asyncio.run(snapshot(lab.pg_url("maintenance")))
    index = "ix_detection_signals_event_ids"
    a.require(
        lab.sql("maintenance", "SELECT version_num FROM alembic_version") == "0011"
        and lab.sql("maintenance", f"SELECT to_regclass('public.{index}') IS NULL") == "t",
        "0011 baseline did not match.",
    )
    encrypted = pg_backup(lab, "maintenance", "0011", key)
    pg_restore(lab, "rollback", encrypted, "0011", key)
    a.require(
        asyncio.run(snapshot(lab.pg_url("rollback"))) == baseline,
        "0011 rollback target differs from the backup.",
    )
    # Deliberately make the real migration fail in the isolated copy.
    lab.sql("maintenance", "CREATE INDEX ix_detection_signals_event_ids ON detection_signals (id)")
    try:
        migrate(env, "upgrade", "0012")
    except a.AcceptanceError:
        a.require(
            asyncio.run(snapshot(lab.pg_url("maintenance"))) == baseline,
            "Failed migration changed the 0011 revision or table content.",
        )
    else:
        raise a.AcceptanceError("Duplicate-index failure was not reproduced.")
    lab.sql("maintenance", "DROP INDEX ix_detection_signals_event_ids")
    migrate(env, "upgrade", "0012")
    a.require(
        lab.sql("maintenance", "SELECT version_num FROM alembic_version") == "0012"
        and lab.sql("maintenance", f"SELECT pg_get_indexdef('public.{index}'::regclass)")
        .lower()
        .find("using gin (event_ids)")
        > 0,
        "0012 or the GIN index is missing.",
    )
    event_id = UUID(lab.sql("maintenance", "SELECT event_ids[1] FROM detection_signals LIMIT 1"))
    # event_id has been parsed as a UUID; the SQL command never accepts free text.
    query = f"EXPLAIN SELECT id FROM detection_signals WHERE event_ids @> ARRAY['{event_id}'::uuid]"  # noqa: S608
    normal = lab.sql("maintenance", query)
    forced = lab.sql("maintenance", "SET enable_seqscan=off; " + query)
    a.require(index in forced, "The GIN index cannot serve the membership predicate.")
    lab.compose("restart", "maintenance")
    lab.up("maintenance")
    migrated = asyncio.run(snapshot(lab.pg_url("maintenance")))
    a.require(migrated == head, "Content changed during migration or restart.")
    a.require(
        asyncio.run(snapshot(lab.pg_url("rollback"))) == baseline,
        "Rollback target lost its baseline.",
    )
    a.require(
        lab.sql(
            "maintenance",
            "SELECT count(*) FROM pg_constraint WHERE contype='f' AND NOT convalidated",
        )
        == "0",
        "A foreign key is not validated.",
    )
    lab.evidence["postgres_recovery"] = {
        "old_revision": "0011",
        "new_revision": "0012",
        "tables": len(head),
        "source_matches_migrated_after_restart": True,
        "rollback_matches_old_schema": True,
        "duplicate_index_failure_preserved_revision_and_rows": True,
        "encrypted_backup_sha256": digest(encrypted),
        "gin": index,
        "planner_default": normal.replace(str(event_id), "<observation>"),
        "planner_index_eligible": forced.replace(str(event_id), "<observation>"),
        "tables_with_counts": {name: row["count"] for name, row in head.items()},
        "snapshot_sha256": digest(canonical(head)),
    }


def redis_restore(lab: Lab, expected: dict):
    lab.compose("stop", "redis")
    for name, command in [
        (
            "aof",
            "test -s /data/dump.rdb && test -d /data/appendonlydir && "
            "tar -cf - -C /data appendonlydir dump.rdb",
        ),
        ("rdb", "test -s /data/dump.rdb && tar -cf - -C /data dump.rdb"),
    ]:
        raw = lab.redis_volume("redis", command)
        key = AESGCM.generate_key(bit_length=256)
        encrypted = seal_backup({"redis.tar": raw}, {"mode": name}, key)
        files, manifest = open_backup(encrypted, key)
        a.require(manifest.get("mode") == name, "Redis archive mode mismatch.")
        lab.prepare_redis(name, files["redis.tar"])
        lab.secure_probe(name)
        a.require(lab.redis_state(name) == expected, "Restored Redis stream or groups differ.")
        lab.evidence.setdefault("redis_recovery", {})[name] = {
            "archive_sha256": digest(encrypted),
            "logical_match": True,
        }
    lab.up("redis")
    lab.secure_probe("redis")
    a.require(lab.redis_state("redis") == expected, "Redis stream changed after restart.")
    lab.evidence["redis_recovery"]["restart_match"] = True
    lab.evidence["redis_recovery"]["stream"] = expected


def rehearse(lab: Lab, browser: bool):
    lab.evidence["step"] = "clean_install"
    lab.up("postgres")
    lab.prepare_redis("redis")
    lab.secure_probe("redis")
    runtime = lab.runtime()
    a.require(
        lab.sql("postgres", "SHOW server_version").startswith("17.6")
        and f"v={a.REDIS_VERSION} "
        in lab.compose("exec", "-T", "redis", "redis-server", "--version").decode(),
        "Pinned database runtime version mismatch.",
    )
    a.exercise(runtime, lab.work, lab.evidence.setdefault("pcap", {}))
    accounts = json.loads((lab.work / "accounts.json").read_text())["accounts"]
    for model in ("flow-bro-2026.11.1", "flow-csv-2026.11.1"):
        a.cli(runtime, "ml", "register", model)
        verified = a.cli(runtime, "ml", "verify", model)
        a.require(
            verified.get("verified") or verified.get("ok") or verified.get("artifact_sha256"),
            "ML artifact did not verify.",
        )
    a.cli(runtime, "ml", "infer", "flow-bro-2026.11.1")
    api, web = free_port(), free_port()
    a.require(api != web, "Loopback port allocation collided.")
    web_origin = f"http://127.0.0.1:{web}"
    compatibility = ROOT / "scripts/desktop-launcher/next-config-compat.cjs"
    env = runtime | {
        "AGNOBET_API_PORT": str(api),
        "AGNOBET_API_INTERNAL_URL": f"http://127.0.0.1:{api}",
        "AGNOBET_CORS_ORIGINS": web_origin,
        "AGNOBET_WEB_DIST_DIR": f".next-phase5c-{lab.tag}",
        "NODE_OPTIONS": f'--require="{compatibility.as_posix()}"',
        "NEXT_TELEMETRY_DISABLED": "1",
        "PW_ACCOUNTS_FILE": str(lab.work / "accounts.json"),
    }
    lab.evidence["step"] = "locked_web_build"
    pnpm = shutil.which("pnpm")
    a.require(pnpm, "pnpm is unavailable.")
    built = subprocess.run(  # noqa: S603 - fixed executable and application build script
        [pnpm, "build"],
        cwd=ROOT / "apps/web",
        env=env,
        timeout=240,
        capture_output=True,
        check=False,
    )
    a.require(built.returncode == 0, "Locked Next.js build failed.")
    lab.evidence["step"] = "browser_and_restart"
    with services(env, api, web) as processes:
        cookies = session(web, accounts)
        if browser:
            lab.evidence["browser"] = run_browser(lab, env, web)
        for dependency in ("postgres", "redis"):
            lab.compose("pause", dependency)
            try:
                wait_http(f"{web_origin}/health/ready", processes, 503)
            finally:
                lab.compose("unpause", dependency)
            wait_http(f"{web_origin}/health/ready", processes)
            lab.evidence.setdefault("readiness_recovery", {})[dependency] = [503, 200]
    before = asyncio.run(snapshot(lab.pg_url("postgres")))
    redis_before = lab.redis_state("redis")
    lab.checkpoint_redis()
    a.require(lab.redis_state("redis") == redis_before, "Redis changed while checkpointing.")
    lab.compose("stop", "redis", "postgres")
    lab.up("postgres", "redis")
    a.require(
        asyncio.run(snapshot(lab.pg_url("postgres"))) == before,
        "PostgreSQL rows changed after restart.",
    )
    redis_after = lab.redis_state("redis")
    lab.evidence["redis_restart_comparison"] = {"before": redis_before, "after": redis_after}
    a.require(redis_after == redis_before, "Redis state changed after restart.")
    env.update(
        {
            key: value
            for key, value in lab.runtime().items()
            if key.endswith(("_DATABASE_URL", "_REDIS_URL"))
        }
    )
    with services(env, api, web), httpx.Client(timeout=5, trust_env=False) as client:
        a.require(
            client.get(f"{web_origin}/api/v1/auth/session", headers=cookies).status_code == 200,
            "An existing analyst session did not survive restart.",
        )
    lab.evidence["lifecycle"] = {
        "api_ready": True,
        "web_ready": True,
        "postgres_restart": True,
        "redis_restart": True,
        "existing_session_survived": True,
    }
    lab.evidence["step"] = "postgres_restore_and_migration"
    maintenance(lab)
    # Check the current API against the migrated copy with existing analyst credentials.
    backend = lab.runtime("maintenance")
    result = asyncio.run(
        a.api_evidence(backend, accounts["analyst"], lab.evidence["pcap"]["run_id"])
    )
    lab.evidence["postgres_recovery"]["api_observations"] = result["orbital_observations"]
    lab.evidence["step"] = "redis_aof_and_rdb_restore"
    redis_restore(lab, redis_before)
    lab.evidence["step"] = "cleanup"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--prepare-images", action="store_true")
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    output = args.result.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        parser.error("result must be a new external file")
    evidence: dict = {"scope": "isolated_loopback_synthetic", "status": "failed"}
    try:
        # The accepted engine runner bind-mounts PCAPs from this checkout's data directory.
        parent = ROOT / "data"
        a.require(parent.resolve() == parent, "The workspace data path is indirect.")
        parent.mkdir(exist_ok=True)
        with (
            tempfile.TemporaryDirectory(prefix="v1-release-", dir=parent) as temporary,
            ExitStack() as stack,
        ):
            work = Path(temporary)
            a.private_directory(work)
            lab = Lab(work, stack, evidence, args.prepare_images)
            rehearse(lab, args.browser)
        evidence["status"] = "passed"
    except (
        RuntimeError,
        OSError,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
        RedisError,
        httpx.HTTPError,
    ) as exc:
        evidence["error"] = str(exc) if isinstance(exc, a.AcceptanceError) else type(exc).__name__
    with output.open("xb") as stream:
        stream.write(canonical(evidence))
    print(json.dumps({"status": evidence["status"], "error": evidence.get("error")}))
    return int(evidence["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
