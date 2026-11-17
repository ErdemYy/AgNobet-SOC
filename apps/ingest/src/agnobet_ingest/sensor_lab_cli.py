"""Explicit loopback laboratory operator tool. No listener starts by default.

Secrets are read from private files/getpass, never argv, stdout or browser APIs.
This tool does not capture packets and cannot connect to non-loopback servers.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import re
import ssl
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import aiohttp
from aiohttp import web
from pydantic import BaseModel, ConfigDict, SecretStr
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.config import REPO_ROOT
from agnobet_api.lab_pki import LaboratoryPKI
from agnobet_api.sensor_limits import laboratory_engine
from agnobet_api.sensor_tls import server_context
from agnobet_api.sensor_trust import TrustStore
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.sensor_delivery import authorize_lab_fixture, relay_once, retry_dead_letter
from agnobet_ingest.sensor_inbox import controlled_laboratory_application
from agnobet_ingest.streams import StreamConsumer


class LaboratoryConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    database_url: SecretStr
    redis_url: SecretStr | None = None


def private_path(raw: str) -> Path:
    path = Path(raw).resolve()
    root = (REPO_ROOT / "data" / "phase5b").resolve()
    if root not in path.parents or Path(raw).is_symlink():
        raise ValueError("private_laboratory_path_required")
    return path


def verify_private_directory(path: Path) -> None:
    if os.name == "nt":
        import subprocess

        # Literal script and environment argument avoid path-to-shell interpolation.
        command = """$ErrorActionPreference='Stop';
        $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;
        $acl=Get-Acl -LiteralPath $env:AGNOBET_PRIVATE_DIRECTORY;
        $bad=@($acl.Access | Where-Object {
          $identity=$_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value;
          ($_.AccessControlType -eq 'Allow') -and ($identity -notin @($sid,'S-1-5-18'))
        }); if($bad.Count -ne 0){exit 2}"""
        process = subprocess.run(  # noqa: S603 - fixed executable, literal script, path via env
            [
                "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                command,
            ],
            env={**os.environ, "AGNOBET_PRIVATE_DIRECTORY": str(path)},
            capture_output=True,
            check=False,
        )
        if process.returncode:
            raise ValueError("private_directory_acl_required")
    elif path.stat().st_mode & 0o077:
        raise ValueError("private_directory_mode_required")


def config_file(raw: str) -> LaboratoryConfig:
    path = private_path(raw)
    verify_private_directory(path.parent)
    config = LaboratoryConfig.model_validate_json(path.read_bytes())
    parts = urlsplit(config.database_url.get_secret_value())
    if parts.hostname != "127.0.0.1" or not re.fullmatch(
        r"agnobet_[a-z0-9_]+_test", parts.path[1:]
    ):
        raise ValueError("isolated_laboratory_database_required")
    return config


def write_private(path: Path, document: dict[str, object]) -> None:
    verify_private_directory(path.parent)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write(json.dumps(document))
        output.flush()
        os.fsync(output.fileno())


def consume_delivery_file(path: Path, expected: bytes) -> None:
    """Remove only this explicitly consumed temporary delivery file, never evidence."""
    checked = private_path(str(path))
    verify_private_directory(checked.parent)
    if checked.read_bytes() != expected:
        raise ValueError("delivery_file_changed_not_removed")
    checked.unlink()


async def machine_runtime(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        privileged = await connection.scalar(
            text(
                "SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication "
                "OR has_schema_privilege(current_user,'public','CREATE') "
                "OR has_table_privilege(current_user,'audit_events','TRUNCATE') "
                "FROM pg_roles WHERE rolname=current_user"
            )
        )
        if privileged is not False:
            raise ValueError("unprivileged_laboratory_runtime_required")


async def send(args: argparse.Namespace) -> None:
    url = urlsplit(args.url)
    if (
        url.scheme != "https"
        or url.hostname != "127.0.0.1"
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.path not in {"", "/"}
    ):
        raise ValueError("loopback_https_base_url_required")
    context = ssl.create_default_context(cafile=str(private_path(args.ca)))
    await asyncio.to_thread(verify_private_directory, private_path(args.key).parent)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(str(private_path(args.certificate)), str(private_path(args.key)))
    if args.action == "enroll":
        ticket_path = private_path(args.ticket)
        verify_private_directory(ticket_path.parent)
        raw = ticket_path.read_bytes()
        suffix = "enroll"
    elif args.action == "heartbeat":
        raw = json.dumps(
            {
                "sensor_id": str(args.sensor),
                "sequence": args.sequence,
                "sent_at": datetime.now(UTC).isoformat(),
            }
        ).encode()
        suffix = "heartbeat"
    else:
        raw = private_path(args.batch).read_bytes()
        suffix = "batches"
    if len(raw) > 128 * 1024:
        raise ValueError("payload_too_large")
    async with (
        aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(ssl=context), timeout=aiohttp.ClientTimeout(total=10)
        ) as client,
        client.post(
            args.url.rstrip("/") + f"/sensor/v1/{suffix}",
            data=raw,
            headers={"Content-Type": "application/json"},
        ) as response,
    ):
        # Never echo a machine response or a credential into logs.
        success = response.status == {"enroll": 201, "heartbeat": 200, "batch": 202}[args.action]
        print(json.dumps({"http_status": response.status, "success": success}))
        if not success:
            raise ValueError("laboratory_request_refused")
        if args.action == "enroll":
            await asyncio.to_thread(consume_delivery_file, ticket_path, raw)


async def database_action(args: argparse.Namespace) -> None:
    config = await asyncio.to_thread(config_file, args.config)
    engine = laboratory_engine(config.database_url)
    try:
        if args.action == "ticket":
            destination = private_path(args.output)
            await asyncio.to_thread(verify_private_directory, destination.parent)
            if await asyncio.to_thread(destination.exists):
                raise ValueError("ticket_destination_exists")
            token = await TrustStore(engine).issue_ticket(args.sensor, args.enrollment, args.admin)
            await asyncio.to_thread(
                write_private,
                destination,
                {"enrollment_id": str(args.enrollment), "token": token.get_secret_value()},
            )
            print("one_time_ticket_delivered_to_private_file")
        elif args.action == "authorize-fixture":
            run = await authorize_lab_fixture(
                engine, args.admin, args.sensor, Path(args.fixture), args.event_budget
            )
            print(json.dumps({"run_id": str(run), "origin": "lab_simulation"}))
        elif args.action == "retry-dead-letter":
            await retry_dead_letter(engine, args.admin, args.receipt)
            print("dead_letter_retry_authorized_payload_retained")
        elif args.action == "serve":
            if not args.acknowledge_isolated_lab:
                raise ValueError("explicit_laboratory_acknowledgement_required")
            await machine_runtime(engine)
            await asyncio.to_thread(verify_private_directory, private_path(args.key).parent)
            context = server_context(
                private_path(args.ca), private_path(args.certificate), private_path(args.key)
            )
            runner = web.AppRunner(controlled_laboratory_application(engine), access_log=None)
            await runner.setup()
            try:
                await web.TCPSite(runner, "127.0.0.1", args.port, ssl_context=context).start()
                print(
                    json.dumps(
                        {
                            "listener": "127.0.0.1",
                            "port": args.port,
                            "scope": "synthetic_laboratory_only",
                        }
                    ),
                    flush=True,
                )
                await asyncio.Event().wait()
            finally:
                await runner.cleanup()
        else:
            await machine_runtime(engine)
            if config.redis_url is None:
                raise ValueError("isolated_redis_configuration_required")
            parts = urlsplit(config.redis_url.get_secret_value())
            if (
                parts.hostname != "127.0.0.1"
                or parts.port not in {6380, 16380}
                or parts.path not in {f"/{i}" for i in range(1, 16)}
            ):
                raise ValueError("isolated_project_redis_required")
            name = str(engine.url.database)
            settings = IngestSettings(
                _env_file=None,
                stream=f"agnobet:network-events:lab:{name}",
                dead_letter_stream=f"agnobet:network-events:lab:{name}:dlq",
                consumer_group="lab-persisters",
                block_ms=50,
                backpressure_wait_seconds=1,
            )
            redis = Redis.from_url(config.redis_url.get_secret_value())
            try:
                result = await relay_once(engine, redis, settings)
                if result == "queued":
                    await StreamConsumer(redis, engine, settings).run(until_idle=True)
                    result = await relay_once(engine, redis, settings)
                print(json.dumps({"relay": result}))
            finally:
                await redis.aclose()
    finally:
        await engine.dispose()


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        description="Agnobet isolated sensor laboratory; no live capture"
    )
    commands = root.add_subparsers(dest="action", required=True)
    init = commands.add_parser("pki-init")
    init.add_argument("--directory", required=True)
    issue = commands.add_parser("pki-client")
    issue.add_argument("--directory", required=True)
    issue.add_argument("--sensor", type=UUID, required=True)
    for action in ("ticket", "authorize-fixture", "serve", "relay-once", "retry-dead-letter"):
        command = commands.add_parser(action)
        command.add_argument("--config", required=True)
        if action in {"ticket", "authorize-fixture"}:
            command.add_argument("--sensor", type=UUID, required=True)
            command.add_argument("--admin", type=UUID, required=True)
        if action == "ticket":
            command.add_argument("--enrollment", type=UUID, required=True)
            command.add_argument("--output", required=True)
        if action == "retry-dead-letter":
            command.add_argument("--admin", type=UUID, required=True)
            command.add_argument("--receipt", required=True)
        if action == "authorize-fixture":
            command.add_argument("--fixture", required=True)
            command.add_argument("--event-budget", type=int, required=True)
        if action == "serve":
            command.add_argument("--acknowledge-isolated-lab", action="store_true")
            command.add_argument("--port", type=int, choices=range(1024, 65536), default=8443)
            for name in ("ca", "certificate", "key"):
                command.add_argument(f"--{name}", required=True)
    for action in ("enroll", "heartbeat", "batch"):
        command = commands.add_parser(action)
        for name in ("url", "ca", "certificate", "key"):
            command.add_argument(f"--{name}", required=True)
        if action == "enroll":
            command.add_argument("--ticket", required=True)
        elif action == "heartbeat":
            command.add_argument("--sensor", type=UUID, required=True)
            command.add_argument("--sequence", type=int, required=True)
        else:
            command.add_argument("--batch", required=True)
    return root


def main() -> None:
    args = parser().parse_args()
    try:
        if args.action in {"pki-init", "pki-client"}:
            directory = private_path(args.directory)
            password = SecretStr(getpass.getpass("Laboratory CA password (16+ characters): "))
            if args.action == "pki-init":
                directory.mkdir(exist_ok=False)
                authority = LaboratoryPKI(directory)
                authority.save_authority(password)
                print(
                    json.dumps(
                        {
                            "server_certificate": str(authority.server_certificate),
                            "server_key": str(authority.server_key),
                        }
                    )
                )
            else:
                verify_private_directory(directory)
                authority = LaboratoryPKI.load_authority(directory, password)
                certificate, key, fingerprint = authority.leaf(args.sensor)
                print(
                    json.dumps(
                        {"certificate": str(certificate), "key": str(key), "sha256": fingerprint}
                    )
                )
        elif args.action in {"enroll", "heartbeat", "batch"}:
            asyncio.run(send(args))
        else:
            asyncio.run(database_action(args))
    except KeyboardInterrupt:
        return
    except Exception:
        # Exceptions from SQL, TLS and schema libraries may contain secrets.
        print("laboratory_action_failed_no_secret_details")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
