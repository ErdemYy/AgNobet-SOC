"""Rehearse the secure Redis Compose service using synthetic, isolated data."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import traceback
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import httpx
from pydantic import SecretStr
from redis import Redis
from redis.exceptions import AuthenticationError, NoPermissionError

from agnobet_api.config import Settings
from agnobet_api.main import create_app
from scripts.phase5cr_redis_secure import (
    DEFAULT_DISABLED,
    HEALTH_USER,
    docker,
    hash_rule,
    named_roles,
    stage_credentials,
)

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "docker-compose.redis-secure.yml"
STREAM = "agnobet:network-events:r9b"
GROUP = "r9b-persisters"
KEY = "agnobet:auth:fail:r9b"
API = "agnobet_api_v1"
WORKER = "agnobet_worker_v1"
OPERATOR = "agnobet_r9b_test_operator"
OLD_IMAGE = "redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95"
PATCHED_IMAGE = (
    "agnobet-redis@sha256:54c0b4474eaab9c1e4c1511bffa8fb606fa5bb09577d339d4494b28aaa987d1b"
)
PG_IMAGE = "postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94"


def require(condition: bool, label: str) -> None:
    if not condition:
        raise RuntimeError(label)


def wait_for(check: Callable[[], bool], label: str, timeout: float = 45) -> None:
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        if check():
            return
        time.sleep(0.25)
    raise RuntimeError(label)


def refuse(check: Callable[[], object], error: type[Exception], label: str) -> None:
    try:
        check()
    except error:
        return
    raise RuntimeError(label)


def files_hash(folder: Path) -> dict[str, str]:
    result = {}
    for file in sorted(folder.rglob("*")):
        if file.is_file():
            with file.open("rb") as stream:
                result[file.relative_to(folder).as_posix()] = hashlib.file_digest(
                    stream,
                    "sha256",
                ).hexdigest()
    return result


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Rehearsal:
    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(exist_ok=False)
        self.tag = "agnobet-r9b-" + uuid4().hex[:10]
        users = ("default", API, WORKER, OPERATOR, HEALTH_USER, "r9b_db")
        self.passwords = {user: secrets.token_urlsafe(32) for user in users}
        self.credentials = "agnobet-redis-secure-credentials-" + self.tag
        self.legacy_credentials = self.credentials + "-legacy"
        self.backup_credentials = self.credentials + "-backup"
        self.roles = named_roles(
            "\n".join(
                [
                    f"user {API} on {hash_rule(self.passwords[API])} "
                    "%RW~agnobet:auth:fail:* %R~agnobet:network-events:* "
                    "-@all +ping +incr +incrby +xlen +xinfo +client|setinfo",
                    f"user {WORKER} on {hash_rule(self.passwords[WORKER])} "
                    "%RW~agnobet:network-events:* "
                    "-@all +ping +xgroup +xadd +xreadgroup +xpending +xlen +xinfo +client|setinfo",
                ]
            )
        )
        self.extra_acl = [
            f"user {HEALTH_USER} on {hash_rule(self.passwords[HEALTH_USER])} "
            "resetkeys resetchannels -@all +ping",
            f"user {OPERATOR} on {hash_rule(self.passwords[OPERATOR])} ~* "
            "-@all +ping +get +dbsize +scan +xrange +xinfo +xpending +info +save "
            "+bgrewriteaof +acl|getuser +acl|users +acl|dryrun +client|setinfo",
        ]

    def client(self, port: int, user: str | None) -> Redis:
        return Redis(
            host="127.0.0.1",
            port=port,
            username=user,
            password=self.passwords[user] if user is not None else None,
            decode_responses=True,
            socket_timeout=3,
        )

    @contextmanager
    def instance(
        self,
        label: str,
        image: str,
        data: Path,
        credentials: str,
        *,
        rdb_only: bool = False,
    ) -> Iterator[tuple[int, str, list[str]]]:
        data.mkdir(exist_ok=True)
        project = f"{self.tag}-{label}"
        env_file = self.root / f"{label}.env"
        env_file.write_text(
            f"AGNOBET_REDIS_SECURE_IMAGE={image}\nAGNOBET_REDIS_SECURE_PORT=0\n"
            f"AGNOBET_REDIS_SECURE_DATA={project}-unused\n"
            f"AGNOBET_REDIS_SECURE_CREDENTIALS={credentials}\n",
            encoding="ascii",
        )
        options: dict = {"volumes": [{"type": "bind", "source": str(data), "target": "/data"}]}
        if rdb_only:
            options["command"] = ["redis-server", "/etc/redis/agnobet.conf", "--appendonly", "no"]
        overlay = self.root / f"{label}.json"
        overlay.write_text(json.dumps({"services": {"redis": options}}), encoding="utf-8")
        compose = [
            "compose",
            "-p",
            project,
            "--env-file",
            str(env_file),
            "-f",
            str(COMPOSE),
            "-f",
            str(overlay),
        ]
        # Force the test-specific settings even if the caller exported cutover settings.
        guarded = (
            "AGNOBET_REDIS_SECURE_IMAGE",
            "AGNOBET_REDIS_SECURE_PORT",
            "AGNOBET_REDIS_SECURE_DATA",
            "AGNOBET_REDIS_SECURE_CREDENTIALS",
        )
        require(not any(os.environ.get(k) for k in guarded), "inherited_cutover_settings")
        name = f"{project}-redis-1"
        try:
            docker(*compose, "up", "-d", "--no-deps", "--no-build", "--pull", "never", "redis")
            self.healthy(name)
            port = int(docker(*compose, "port", "redis", "6379").decode().rsplit(":", 1)[-1])
            require(port not in (6379, 6380), "not_isolated_redis_port")
            yield port, name, compose
        finally:
            docker(*compose, "stop", "-t", "8", "redis")

    def healthy(self, name: str) -> None:
        wait_for(
            lambda: (
                docker("inspect", name, "--format", "{{.State.Health.Status}}").decode().strip()
                == "healthy"
            ),
            "docker_redis_health",
        )

    def secure_state(self, port: int, name: str, credentials: str) -> None:
        with self.client(port, "default") as client:
            refuse(client.ping, AuthenticationError, "old_default_accepted")
        with self.client(port, None) as client:
            refuse(client.ping, AuthenticationError, "unauthenticated_ping_accepted")
        with self.client(port, HEALTH_USER) as client:
            require(client.ping(), "health_ping")
            refuse(lambda: client.xlen(STREAM), NoPermissionError, "health_can_read_stream")
            refuse(client.info, NoPermissionError, "health_can_run_info")
        with self.client(port, API) as api, self.client(port, WORKER) as worker:
            require(api.ping() and worker.ping(), "named_app_ping")
            require(api.xlen(STREAM) == worker.xlen(STREAM) == 3, "named_app_stream_read")
            refuse(
                lambda: api.xadd(STREAM, {"probe": "denied"}),
                NoPermissionError,
                "api_can_write_stream",
            )
            for client in (api, worker):
                refuse(client.acl_users, NoPermissionError, "app_can_administer_acl")
        with self.client(port, OPERATOR) as client:
            account = client.acl_getuser("default")
            require("off" in account["flags"] and not account["passwords"], "default_acl")
            probe = client.acl_getuser(HEALTH_USER)
            require(
                probe["commands"] == ["+ping"]
                and not probe["keys"]
                and "+@all" not in probe["categories"],
                "probe_acl_scope",
            )
        metadata = json.loads(docker("inspect", name))[0]
        config = metadata["Config"]
        require(
            all(password not in json.dumps(config) for password in self.passwords.values()),
            "secret_in_docker_configuration",
        )
        require(
            "--requirepass" not in config["Cmd"]
            and not any(
                entry.startswith(("REDIS_PASSWORD=", "REDISCLI_AUTH=")) for entry in config["Env"]
            ),
            "redis_secret_in_argv_or_environment",
        )
        mount = next(m for m in metadata["Mounts"] if m["Destination"] == "/run/agnobet-redis")
        require(not mount["RW"] and mount["Name"] == credentials, "credential_mount")
        permissions = docker(
            "exec",
            name,
            "stat",
            "-c",
            "%u:%g:%a",
            "/run/agnobet-redis",
            "/run/agnobet-redis/users.acl",
            "/run/agnobet-redis/health.password",
        )
        require(
            permissions.decode().splitlines() == ["999:1000:700"] + ["999:1000:600"] * 2,
            "credential_permissions",
        )

    def state(self, port: int) -> tuple[str, str]:
        with self.client(port, OPERATOR) as client:
            records = client.xrange(STREAM)
            (group,) = client.xinfo_groups(STREAM)
            pending = client.xpending_range(STREAM, GROUP, "-", "+", 100)
            require(len(records) == 3 and len(pending) == group["pending"] == 1, "stream_or_pel")
            stable_pending = [
                {k: v for k, v in entry.items() if k != "time_since_delivered"} for entry in pending
            ]
            acl = {user: client.acl_getuser(user) for user in sorted(client.acl_users())}
            group_data = [
                group["name"],
                group["consumers"],
                group["last-delivered-id"],
                group["entries-read"],
                group["lag"],
            ]
            return digest(
                [client.get(KEY), client.dbsize(), records, group_data, stable_pending]
            ), digest(acl)

    def run(self) -> None:
        stage_credentials(
            OLD_IMAGE,
            self.legacy_credentials,
            [
                f"user default on {hash_rule(self.passwords['default'])} ~* &* +@all",
                *self.roles,
                *self.extra_acl,
            ],
            self.passwords[HEALTH_USER],
        )
        stage_credentials(
            OLD_IMAGE,
            self.credentials,
            [
                DEFAULT_DISABLED,
                *self.roles,
                *self.extra_acl,
            ],
            self.passwords[HEALTH_USER],
        )
        original = self.root / "data-source"
        with self.instance("legacy", OLD_IMAGE, original, self.legacy_credentials) as (port, _, __):
            with self.client(port, "default") as client:
                require(client.ping(), "synthetic_old_credential_baseline")
            with self.client(port, API) as api, self.client(port, WORKER) as worker:
                require(api.incr(KEY) == 1, "api_normal_write")
                worker.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
                for index in range(3):
                    worker.xadd(STREAM, {"fixture": str(index)})
                worker.xreadgroup(GROUP, "r9b-worker", {STREAM: ">"}, count=1)
            # Writers are closed. Rewriting coalesces consumer-group state into the base.
            with self.client(port, OPERATOR) as client:
                previous = client.info("persistence")["aof_rewrites"]
                client.bgrewriteaof()

                def rewritten() -> bool:
                    info = client.info("persistence")
                    return bool(
                        info["aof_rewrites"] > previous
                        and not (info["aof_rewrite_in_progress"] or info["aof_rewrite_scheduled"])
                        and info["aof_last_bgrewrite_status"]
                        == info["aof_last_write_status"]
                        == "ok"
                    )

                wait_for(rewritten, "redis_aof_rewrite")
                require(client.save(), "redis_rdb_save")
            expected_data, _ = self.state(port)
        backup = self.root / "backup"
        shutil.copytree(original, backup)
        backup_hashes = files_hash(backup)
        require(backup_hashes == files_hash(original), "backup_hash_mismatch")
        manifest = backup / "appendonlydir" / "appendonly.aof.manifest"
        parts = [line.split()[1] for line in manifest.read_text(encoding="ascii").splitlines()]
        require(
            len(parts) >= 2
            and set(parts)
            == {p.name for p in manifest.parent.iterdir() if p.name != manifest.name},
            "aof_manifest_parts",
        )
        require((backup / "dump.rdb").stat().st_size > 0, "redis_rdb_missing")
        # redis-check-aof opens parts for writing even without --fix.
        docker(
            "run",
            "--rm",
            "--network",
            "none",
            "--tmpfs",
            "/data",
            "--tmpfs",
            "/scratch",
            "--mount",
            f"type=bind,source={backup},target=/backup,readonly",
            "--entrypoint",
            "sh",
            OLD_IMAGE,
            "-ec",
            "cp -a /backup/. /scratch/ && "
            "redis-check-aof /scratch/appendonlydir/appendonly.aof.manifest && "
            "redis-check-rdb /scratch/dump.rdb",
        )
        require(files_hash(backup) == backup_hashes, "backup_checker_modified_input")
        acl_bytes = docker(
            "run",
            "--rm",
            "--network",
            "none",
            "--tmpfs",
            "/data",
            "--mount",
            f"type=volume,source={self.credentials},target=/acl,readonly",
            "--user",
            "999:1000",
            "--entrypoint",
            "cat",
            OLD_IMAGE,
            "/acl/users.acl",
        )
        expected_acl_hash = hashlib.sha256(acl_bytes).hexdigest()
        stage_credentials(
            OLD_IMAGE,
            self.backup_credentials,
            acl_bytes.decode("ascii").splitlines(),
            self.passwords[HEALTH_USER],
        )
        docker(
            "run",
            "--rm",
            "--network",
            "none",
            "--tmpfs",
            "/data",
            "--mount",
            f"type=volume,source={self.backup_credentials},target=/acl,readonly",
            "--user",
            "65534:65534",
            "--entrypoint",
            "sh",
            OLD_IMAGE,
            "-ec",
            "test ! -r /acl/users.acl && test ! -r /acl/health.password",
        )
        print(
            f"Legacy auth baseline, writer quiescence, completed AOF rewrite, "
            f"{len(parts)} manifest parts and RDB checked.",
            flush=True,
        )

        # Switch the same isolated data directory first, then test a real restart.
        with self.instance("secure", OLD_IMAGE, original, self.credentials) as (
            port,
            name,
            compose,
        ):
            self.secure_state(port, name, self.credentials)
            secured_state = self.state(port)
            require(secured_state[0] == expected_data, "cutover_data_mismatch")
            require(
                hashlib.sha256(
                    docker("exec", name, "cat", "/run/agnobet-redis/users.acl")
                ).hexdigest()
                == expected_acl_hash,
                "acl_file_mismatch",
            )
            docker(*compose, "restart", "redis")
            self.healthy(name)
            port = int(docker(*compose, "port", "redis", "6379").decode().rsplit(":", 1)[-1])
            self.secure_state(port, name, self.credentials)
            require(self.state(port) == secured_state, "restart_state_mismatch")
            print(
                "Secure cutover and restart: Docker health, auth/ACL, permissions and data PASS.",
                flush=True,
            )
            self.api_smoke(port)
        for label, image, rdb in (
            ("candidate", PATCHED_IMAGE, False),
            ("rollback", OLD_IMAGE, False),
            ("rdb", OLD_IMAGE, True),
        ):
            copy = self.root / f"data-{label}"
            shutil.copytree(backup, copy)
            require(files_hash(copy) == backup_hashes, "restore_input_hash")
            with self.instance(label, image, copy, self.backup_credentials, rdb_only=rdb) as (
                port,
                name,
                _,
            ):
                self.secure_state(port, name, self.backup_credentials)
                require(self.state(port) == secured_state, "restored_data_or_acl_hash")
                require(
                    hashlib.sha256(
                        docker("exec", name, "cat", "/run/agnobet-redis/users.acl")
                    ).hexdigest()
                    == expected_acl_hash,
                    "restored_acl_file_hash",
                )
            print(
                f"{label}: isolated restore, 3 stream entries / 1 PEL, ACL/data hash PASS.",
                flush=True,
            )
        (self.root / "evidence.json").write_text(
            json.dumps(
                {
                    "project": self.tag,
                    "files": backup_hashes,
                    "acl_file_hash": expected_acl_hash,
                    "data_hash": secured_state[0],
                    "acl_state_hash": secured_state[1],
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def api_smoke(self, redis_port: int) -> None:
        name = self.tag + "-pg"
        pg_password = self.passwords["r9b_db"]
        source = self.root / "synthetic-pg-password"
        source.write_text(pg_password + "\n", encoding="ascii")
        docker(
            "run",
            "--rm",
            "-d",
            "--name",
            name,
            "--label",
            "agnobet.scope=r9b-rehearsal",
            "--tmpfs",
            "/var/lib/postgresql/data",
            "-p",
            "127.0.0.1::5432",
            "--mount",
            f"type=bind,source={source},target=/pg-password,readonly",
            "-e",
            "POSTGRES_USER=r9b",
            "-e",
            "POSTGRES_PASSWORD_FILE=/pg-password",
            PG_IMAGE,
        )
        try:
            pg_port = int(docker("port", name, "5432/tcp").decode().rsplit(":", 1)[-1])
            require(pg_port != 5432, "not_isolated_postgres_port")

            def ready() -> bool:
                try:
                    docker("exec", name, "pg_isready", "-h", "127.0.0.1", "-U", "r9b")
                except RuntimeError:
                    return False
                return True

            wait_for(ready, "synthetic_postgres_readiness")
            pg_url = f"postgresql+asyncpg://r9b:{pg_password}@127.0.0.1:{pg_port}/r9b"
            redis_url = f"redis://{API}:{self.passwords[API]}@127.0.0.1:{redis_port}/0"
            env = {k: v for k, v in os.environ.items() if not k.startswith("AGNOBET_")}
            env.update(AGNOBET_DATABASE_URL=pg_url, AGNOBET_REDIS_URL=redis_url, AGNOBET_ENV="test")
            migrate = (
                "import os; from alembic.config import main; "
                "from agnobet_api.config import get_settings; "
                "assert get_settings().database_url.get_secret_value() == "
                "os.environ['AGNOBET_DATABASE_URL']; main()"
            )
            migrated = subprocess.run(  # noqa: S603 - fixed interpreter and synthetic target
                [sys.executable, "-c", migrate, "-c", "apps/api/alembic.ini", "upgrade", "head"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                check=False,
                timeout=90,
            )
            require(migrated.returncode == 0, "synthetic_migration_failed")
            asyncio.run(api_health(pg_url, redis_url))
            print(
                "Real API HTTP liveness/readiness 200/200, isolated PostgreSQL and Redis up.",
                flush=True,
            )
        finally:
            docker("stop", "-t", "8", name)
            source.unlink()


async def api_health(pg_url: str, redis_url: str) -> None:
    app = create_app(
        Settings(
            _env_file=None,
            env="test",
            database_url=SecretStr(pg_url),
            redis_url=SecretStr(redis_url),
        )
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
        ) as client,
    ):
        live = await client.get("/health/live")
        ready = await client.get("/health/ready")
        require(live.status_code == ready.status_code == 200, "api_http_health")
        require(
            {k: v["status"] for k, v in ready.json()["checks"].items()}
            == {"database": "up", "redis": "up"},
            "api_dependencies",
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_dir", type=Path, help="A new directory outside the repository")
    args = parser.parse_args()
    root = args.evidence_dir.resolve()
    if root == ROOT or ROOT in root.parents:
        parser.error("evidence_dir must be outside the repository")
    try:
        Rehearsal(root).run()
    except Exception as exc:
        label = exc.args[0] if type(exc) is RuntimeError else type(exc).__name__
        frame = next(
            item
            for item in reversed(traceback.extract_tb(exc.__traceback__))
            if item.filename == __file__
        )
        print(f"Redis rehearsal failed at {frame.name}:{frame.lineno} ({label}).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
