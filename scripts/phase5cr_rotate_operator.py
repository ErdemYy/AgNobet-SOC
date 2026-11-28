"""Staged local operator rotation. Prepare is safe; apply requires a user receipt.

Never print connection URLs, credentials, password verifiers or raw DB errors.
No service restart, session termination, role grant or database recreation.
"""

# Local operator CLI: filesystem operations are intentional; not an async server.
# ruff: noqa: ASYNC240
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit
from uuid import uuid4

import asyncpg  # type: ignore[import-untyped]  # upstream package has no type marker
from dotenv import dotenv_values

from scripts.phase5b_database import snapshot
from scripts.phase5c_validate import private_directory

ROOT = Path(__file__).resolve().parents[1]
PLAN_ROOT = ROOT / "data/phase5cr/r4/rotation"
TARGET = "agnobet-postgres-1"
ROLE = "agnobet"
SOURCE_PATHS = (
    Path(".env"),
    Path("data/phase5b/laboratory-operator.json"),
    Path("data/phase5c/latest.json"),
)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def change_url(value: str, old: str, new: str) -> str:
    if not value.startswith(("postgresql://", "postgresql+asyncpg://")):
        return value
    parts = urlsplit(value)
    if parts.username != ROLE or unquote(parts.password or "") != old:
        return value
    if parts.hostname not in {"127.0.0.1", "localhost"} or parts.port != 5432:
        raise ValueError("unexpected_operator_endpoint")
    host = parts.netloc.rsplit("@", 1)[1]
    return urlunsplit(parts._replace(netloc=f"{ROLE}:{quote(new, safe='')}@{host}"))


def patch_config(path: Path, raw: bytes, old: str, new: str) -> bytes:
    text = raw.decode("utf-8")
    if path.name == ".env":
        values = dotenv_values(stream=__import__("io").StringIO(text))
        for key, value in values.items():
            if not value:
                continue
            replacement = (
                new if key == "POSTGRES_PASSWORD" and value == old else change_url(value, old, new)
            )
            if replacement != value:
                # Preserve comments and all unrelated bytes, including line endings.
                pattern = (
                    rf"^([ \t]*(?:export[ \t]+)?{re.escape(key)}[ \t]*=[ \t]*)([^\r\n]*)(\r?\n|$)"
                )

                def replace_line(
                    match: re.Match[str], previous: str = value, updated: str = replacement
                ) -> str:
                    if previous not in match[2]:
                        raise ValueError("escaped_dotenv_value_requires_manual_review")
                    return match[1] + match[2].replace(previous, updated, 1) + match[3]

                text, count = re.subn(pattern, replace_line, text, flags=re.MULTILINE)
                if count != 1:
                    raise ValueError("unique_dotenv_assignment_required")
        return text.encode("utf-8")

    def walk(value: object) -> object:
        if isinstance(value, dict):
            return {key: walk(item) for key, item in value.items()}
        if isinstance(value, list):
            return [walk(item) for item in value]
        return change_url(value, old, new) if isinstance(value, str) else value

    return (json.dumps(walk(json.loads(text)), indent=2) + "\n").encode()


def inspect_target() -> dict[str, object]:
    executable = shutil.which("docker")
    if not executable:
        raise ValueError("docker_required")
    process = subprocess.run(  # noqa: S603 - fixed local Docker argv; no shell
        [executable, "inspect", TARGET], capture_output=True, check=False, timeout=30
    )
    if process.returncode:
        raise ValueError("target_unavailable")
    info = json.loads(process.stdout)[0]
    if (
        info["Config"]["Labels"].get("com.docker.compose.project") != "agnobet"
        or not info["State"]["Running"]
        or info["Config"]["Labels"].get("com.docker.compose.service") != "postgres"
    ):
        raise ValueError("target_identity_mismatch")
    return {"container_id": info["Id"], "image": info["Image"]}


def private_plan(path: Path) -> Path:
    resolved = path.resolve()
    if resolved.parent != PLAN_ROOT.resolve():
        raise ValueError("fresh_private_rotation_plan_required")
    return resolved


def journal(folder: Path, stage: str) -> None:
    # Protected local audit evidence; deliberately no write to the 27 application audit rows.
    with (folder / "audit.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"time": datetime.now(UTC).isoformat(), "stage": stage}) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


async def prepare() -> Path:
    info = inspect_target()
    values = dotenv_values(ROOT / ".env")
    url = values.get("AGNOBET_OPERATOR_DATABASE_URL") or values.get("AGNOBET_DATABASE_URL")
    if not url:
        raise ValueError("operator_source_required")
    parts = urlsplit(url)
    if parts.username != ROLE or parts.hostname != "127.0.0.1" or parts.port != 5432:
        raise ValueError("fixed_local_operator_required")
    old = unquote(parts.password or "")
    if len(old) < 8:
        raise ValueError("operator_credential_required")
    folder = PLAN_ROOT / uuid4().hex
    private_directory(folder)
    new = secrets.token_urlsafe(48)
    (folder / "old-secret").write_text(old, encoding="utf-8")
    (folder / "new-secret").write_text(new, encoding="utf-8")
    entries = []
    for index, relative in enumerate(SOURCE_PATHS):
        source = ROOT / relative
        raw = source.read_bytes()
        staged = patch_config(relative, raw, old, new)
        if raw == staged:
            raise ValueError("expected_active_source_did_not_match")
        (folder / f"original-{index}").write_bytes(raw)
        (folder / f"staged-{index}").write_bytes(staged)
        entries.append(
            {"path": str(relative), "original_sha256": digest(raw), "staged_sha256": digest(staged)}
        )
    tables = await snapshot(url)
    pcaps = {
        str(p.relative_to(ROOT)): digest(p.read_bytes())
        for p in (ROOT / "data/runs").glob("*/input/capture.pcap")
    }
    plan = {
        "plan_id": folder.name,
        "role": ROLE,
        **info,
        "created_at": datetime.now(UTC).isoformat(),
        "operator_url_without_password": urlunsplit(
            parts._replace(netloc=f"{ROLE}@127.0.0.1:5432")
        ),
        "sources": entries,
        "tables_before": tables,
        "pcaps_before": pcaps,
        "state": "PREPARED; CREDENTIAL ROTATION PENDING",
    }
    (folder / "plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    # A template is deliberately unapproved; editing it is the user's separate authorization step.
    receipt = {
        "approved": False,
        "approved_by": "",
        "approved_at": "",
        "plan_id": folder.name,
        "container_id": info["container_id"],
        "role": ROLE,
        "operations": ["alter-role-password", "update-config-files"],
        "operator_clients_quiesced": False,
    }
    (folder / "authorization.example.json").write_text(
        json.dumps(receipt, indent=2), encoding="utf-8"
    )
    journal(folder, "PREPARED_WITHOUT_LIVE_MUTATION")
    return folder


def authorize(plan: dict[str, object], receipt: dict[str, object], now: datetime) -> None:
    operations = receipt.get("operations", [])
    if not isinstance(operations, list) or any(not isinstance(item, str) for item in operations):
        raise ValueError("explicit_current_user_authorization_required")
    approved_at = datetime.fromisoformat(str(receipt.get("approved_at", "")))
    if (
        receipt.get("approved") is not True
        or not receipt.get("approved_by")
        or receipt.get("operator_clients_quiesced") is not True
        or receipt.get("plan_id") != plan["plan_id"]
        or receipt.get("container_id") != plan["container_id"]
        or receipt.get("role") != ROLE
        or set(operations) != {"alter-role-password", "update-config-files"}
        or approved_at.tzinfo is None
        or not timedelta(0) <= now - approved_at <= timedelta(hours=24)
    ):
        raise ValueError("explicit_current_user_authorization_required")


def control(statement: str) -> str:
    executable = shutil.which("docker")
    if not executable:
        raise ValueError("docker_required")
    process = subprocess.run(  # noqa: S603 - fixed local Docker argv; no shell
        [
            executable,
            "exec",
            "-i",
            TARGET,
            "psql",
            "-X",
            "-qAt",
            "-U",
            ROLE,
            "-d",
            "postgres",
            "-v",
            "ON_ERROR_STOP=1",
        ],
        input=statement.encode(),
        capture_output=True,
        check=False,
        timeout=30,
    )
    if process.returncode:
        # Never write raw stderr: an ALTER ROLE error could contain secret SQL.
        raise RuntimeError("local_admin_control_failed")
    return process.stdout.decode().strip()


def plan_url(plan: dict[str, object], secret: str) -> str:
    parts = urlsplit(str(plan["operator_url_without_password"]))
    return urlunsplit(parts._replace(netloc=f"{ROLE}:{quote(secret, safe='')}@127.0.0.1:5432"))


async def connect_probe(url: str) -> str:
    connection = await asyncpg.connect(
        url.replace("postgresql+asyncpg://", "postgresql://"), timeout=10
    )
    try:
        async with connection.transaction(readonly=True):
            return str(await connection.fetchval("SELECT current_user"))
    finally:
        await connection.close()


async def verify(folder: Path, plan: dict[str, object]) -> None:
    new = (folder / "new-secret").read_text(encoding="utf-8")
    old = (folder / "old-secret").read_text(encoding="utf-8")
    if await connect_probe(plan_url(plan, new)) != ROLE:
        raise RuntimeError("new_credential_role_mismatch")
    try:
        await connect_probe(plan_url(plan, old))
    except asyncpg.InvalidPasswordError:
        pass
    else:
        raise RuntimeError("old_credential_not_rejected")
    sources = plan["sources"]
    if not isinstance(sources, list) or any(not isinstance(entry, dict) for entry in sources):
        raise ValueError("prepared_plan_scope_mismatch")
    for entry in sources:
        raw = (ROOT / entry["path"]).read_bytes()
        if digest(raw) != entry["staged_sha256"]:
            raise RuntimeError("dependent_config_not_updated")
        # Every matched operator database URL is checked using the actual new config.
        values = (
            dict(dotenv_values(ROOT / entry["path"]))
            if entry["path"] == ".env"
            else json.loads(raw)
        )
        for value in values.values():
            if (
                isinstance(value, str)
                and value.startswith(("postgresql://", "postgresql+asyncpg://"))
                and urlsplit(value).username == ROLE
                and await connect_probe(value) != ROLE
            ):
                raise RuntimeError("dependent_operator_database_unavailable")
    current = await snapshot(plan_url(plan, new))
    if current != plan["tables_before"]:
        raise RuntimeError("development_records_changed")
    pcaps = {
        str(p.relative_to(ROOT)): digest(p.read_bytes())
        for p in (ROOT / "data/runs").glob("*/input/capture.pcap")
    }
    if pcaps != plan["pcaps_before"]:
        raise RuntimeError("pcap_records_changed")
    from agnobet_api.config import Settings

    runtime = Settings().database_url.get_secret_value()
    expected_runtime_role = urlsplit(runtime).username
    if await connect_probe(runtime) != expected_runtime_role:
        raise RuntimeError("independent_application_runtime_did_not_recover")
    journal(folder, "VERIFIED_NEW_ACCEPTED_OLD_REJECTED_CONFIGS_RECOVERED_DATA_UNCHANGED")


async def apply(folder: Path, receipt_path: Path) -> None:
    plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    authorize(plan, receipt, datetime.now(UTC))
    if (
        plan.get("role") != ROLE
        or plan.get("plan_id") != folder.name
        or [entry["path"] for entry in plan["sources"]] != [str(path) for path in SOURCE_PATHS]
    ):
        raise ValueError("prepared_plan_scope_mismatch")
    if inspect_target() != {k: plan[k] for k in ("container_id", "image")}:
        raise ValueError("prepared_target_changed")
    for entry in plan["sources"]:
        if digest((ROOT / entry["path"]).read_bytes()) != entry["original_sha256"]:
            raise ValueError("configuration_changed_since_prepare")
    for index, entry in enumerate(plan["sources"]):
        if digest((folder / f"staged-{index}").read_bytes()) != entry["staged_sha256"]:
            raise ValueError("prepared_config_changed")
    if (
        control(
            "SELECT count(*) FROM pg_stat_activity "
            "WHERE usename='agnobet' AND client_addr IS NOT NULL;"
        )
        != "0"
    ):
        raise ValueError("operator_clients_must_be_quiescent")
    old = (folder / "old-secret").read_text(encoding="utf-8")
    if await snapshot(plan_url(plan, old)) != plan["tables_before"]:
        raise ValueError("data_changed_since_prepare")
    new = (folder / "new-secret").read_text(encoding="utf-8")
    if not new or any(
        c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in new
    ):
        raise ValueError("invalid_prepared_secret_format")
    journal(folder, "AUTHORIZED_APPLY_BEGIN")
    # Local socket DBA channel remains available independently of TCP password auth.
    # Values travel over stdin, never argv/env/log files. Suppress statement/error SQL logging.
    control(
        "SET log_statement='none';\n"
        "SET log_min_error_statement='panic';\n"
        "SET log_min_duration_statement=-1;\n"
        "SET log_min_duration_sample=-1;\n"
        "SET log_transaction_sample_rate=0;\n"
        "SET log_duration=off;\n"
        "SET log_parameter_max_length=0;\n"
        "SET log_parameter_max_length_on_error=0;\n"
        "ALTER ROLE agnobet PASSWORD '" + new + "';"
    )
    journal(folder, "PASSWORD_CHANGED_CONFIG_PUBLICATION_PENDING")
    for index, entry in enumerate(plan["sources"]):
        # Create the replacement inside the ACL-protected plan folder. Same-volume
        # replace preserves its restricted ACL instead of inheriting the repo ACL.
        temporary = folder / f"publish-{index}"
        shutil.copyfile(folder / f"staged-{index}", temporary)
        os.replace(temporary, ROOT / entry["path"])
    journal(folder, "CONFIGS_PUBLISHED_NO_SERVICE_RESTART")
    await verify(folder, plan)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "apply", "verify"))
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--authorization-file", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        folder = await prepare()
        print(
            json.dumps(
                {
                    "state": "CREDENTIAL ROTATION PENDING",
                    "plan": str(folder.relative_to(ROOT)),
                    "active_credential_changed": False,
                }
            )
        )
        return
    if not args.plan:
        raise ValueError("prepared_plan_required")
    folder = private_plan(args.plan)
    if args.action == "apply":
        if not args.authorization_file:
            raise ValueError("explicit_user_authorization_file_required")
        await apply(folder, args.authorization_file)
    else:
        await verify(folder, json.loads((folder / "plan.json").read_text(encoding="utf-8")))
    print(json.dumps({"state": "VERIFIED", "secret_values_printed": False}))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print(
            json.dumps(
                {
                    "state": "STOPPED_REVIEW_PRIVATE_STAGE_JOURNAL",
                    "error_type": type(error).__name__,
                    "secret_values_printed": False,
                }
            )
        )
        raise SystemExit(1) from None
