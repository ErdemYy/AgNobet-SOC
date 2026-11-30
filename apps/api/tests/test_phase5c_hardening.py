"""Certificate state, file secrets, checkpoints and encrypted synthetic restore."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from agnobet_api.audit_checkpoint import checkpoint
from agnobet_api.backup_archive import (
    BackupRejected,
    open_backup,
    seal_backup,
    verify_restore_requirements,
)
from agnobet_api.certificate_lifecycle import certificate_status
from agnobet_api.config import Settings
from agnobet_api.runtime_secrets import runtime_file_secrets
from agnobet_api.sensor_trust_models import SensorCredential

from .conftest import AuthKit

NOW = datetime(2026, 11, 18, tzinfo=UTC)


@pytest.mark.parametrize(
    "kind", ["valid", "expiring_soon", "expired", "revoked", "not_verified", "unknown"]
)
def test_certificate_evidence_and_utc_boundaries(kind: str) -> None:
    credential = SensorCredential(
        authenticated_at=NOW - timedelta(hours=1),
        certificate_expires_at=NOW + timedelta(hours=2),
        revoked_at=None,
    )
    if kind == "unknown":
        credential.certificate_expires_at = None
    elif kind == "revoked":
        credential.revoked_at = NOW
    elif kind == "not_verified":
        credential.authenticated_at = None
    elif kind == "expired":
        credential.certificate_expires_at = NOW
    elif kind == "expiring_soon":
        credential.certificate_expires_at = NOW + timedelta(seconds=3600)
    result = certificate_status(credential, NOW, 3600)
    assert result.state == kind
    assert result == certificate_status(
        credential, NOW.astimezone(timezone(timedelta(hours=3))), 3600
    )
    if kind in {"not_verified", "unknown"}:
        assert result.remaining_seconds is None


def test_missing_certificate_and_naive_clock() -> None:
    assert certificate_status(None, NOW, 60).state == "unknown"
    with pytest.raises(ValueError, match="utc_clock"):
        certificate_status(None, datetime(2026, 11, 18), 60)


def test_secret_mount_precedes_environment_and_bad_mount_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "db.secret"
    value = "postgresql+asyncpg://fixture:synthetic-only@127.0.0.1/none"
    path.write_text(value, encoding="utf-8")
    path.chmod(0o600)
    monkeypatch.setenv("AGNOBET_DATABASE_URL_FILE", str(path))
    settings = Settings(_env_file=None, env="test", redis_url=SecretStr("redis://127.0.0.1:1/0"))
    assert settings.database_url.get_secret_value() == value
    assert value not in repr(settings)
    monkeypatch.setenv("AGNOBET_DATABASE_URL_FILE", str(tmp_path / "absent"))
    with pytest.raises(ValueError, match="runtime_secret_file") as exc:
        runtime_file_secrets()
    assert value not in str(exc.value)
    assert str(tmp_path) not in str(exc.value)


@pytest.mark.parametrize("value", ["", "CHANGE_ME", "line1\nline2", "x" * 8200])
def test_invalid_file_secret_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    path = tmp_path / "secret"
    path.write_text(value)
    path.chmod(0o600)
    monkeypatch.setenv("AGNOBET_DATABASE_URL_FILE", str(path))
    with pytest.raises(ValueError, match="runtime_secret_file"):
        runtime_file_secrets()


@pytest.mark.parametrize("fault", ["wrong_key", "tamper", "truncated", "wrong_header"])
def test_encrypted_archive_authentication(fault: str) -> None:
    key = AESGCM.generate_key(bit_length=256)
    original = seal_backup(
        {"database.dump": b"synthetic", "evidence/a.pcap": b"fixture"}, {"migration": "0011"}, key
    )
    assert b"synthetic" not in original
    assert open_backup(original, key)[0]["evidence/a.pcap"] == b"fixture"
    changed = original
    if fault == "wrong_key":
        key = AESGCM.generate_key(bit_length=256)
    elif fault == "tamper":
        changed = original[:-1] + bytes([original[-1] ^ 1])
    elif fault == "truncated":
        changed = original[:20]
    else:
        changed = b"X" + original[1:]
    with pytest.raises(BackupRejected):
        open_backup(changed, key)


@pytest.mark.parametrize("name", ["../a", "/a", "C:/a", "a\\b", "manifest.json"])
def test_backup_path_traversal_rejected(name: str) -> None:
    with pytest.raises(BackupRejected):
        seal_backup({name: b"fixture"}, {}, AESGCM.generate_key(bit_length=256))


@pytest.mark.parametrize("fault", ["migration", "missing_source", "changed_source"])
def test_restore_preflight_refuses_incompatible_or_missing_evidence(fault: str) -> None:
    files = {"database.dump": b"fixture", "evidence/source.pcap": b"synthetic"}
    metadata = {"migration": "0007" if fault == "migration" else "0011"}
    expected = hashlib.sha256(files["evidence/source.pcap"]).hexdigest()
    if fault == "missing_source":
        files.pop("evidence/source.pcap")
    elif fault == "changed_source":
        files["evidence/source.pcap"] = b"changed"
    with pytest.raises(BackupRejected):
        verify_restore_requirements(
            files,
            metadata,
            expected_migration="0011",
            evidence_hashes={"evidence/source.pcap": expected},
        )


@pytest.mark.integration
async def test_checkpoint_rbac_consistency_and_audited_export(kit: AuthKit) -> None:
    analyst = await kit.login("analyst")
    route = "/api/v1/admin/operations/audit/checkpoint"
    assert (await analyst.post(route)).status_code == 403
    admin = await kit.login("admin")
    async with AsyncSession(kit.app.state.engine) as session, session.begin():
        before = await checkpoint(session)
    async with AsyncSession(kit.app.state.engine) as session, session.begin():
        repeat = await checkpoint(session)
    assert (before.count, before.sha256) == (repeat.count, repeat.sha256)
    exported = await admin.post(route)
    assert exported.status_code == 200
    result = exported.json()
    assert result["external_immutable_anchor"] is False
    assert result["sha256"] == before.sha256
    assert "password" not in exported.text
    assert "token" not in exported.text
    async with AsyncSession(kit.app.state.engine) as session, session.begin():
        after = await checkpoint(session)
    assert after.count == before.count + 1
    assert after.sha256 != before.sha256


@pytest.mark.integration
async def test_checkpoint_export_audit_failure_is_closed(
    kit: AuthKit, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = await kit.login("admin")

    async def failed(*args: object, **kwargs: object) -> None:
        raise SQLAlchemyError("synthetic_audit_storage_failure")

    monkeypatch.setattr("agnobet_api.governance.audit_request", failed)
    response = await admin.post("/api/v1/admin/operations/audit/checkpoint")
    assert response.status_code == 503
    assert "synthetic_audit_storage_failure" not in response.text


@pytest.mark.integration
async def test_concurrent_checkpoints_are_consistent_and_recovery_is_scoped(kit: AuthKit) -> None:
    admin, analyst = await kit.login("admin"), await kit.login("analyst")
    route = "/api/v1/admin/operations/recovery/receipts"
    assert (await analyst.get(route)).status_code == 403
    assert (await admin.get(route)).status_code == 200

    async def read() -> tuple[int, str]:
        async with AsyncSession(kit.app.state.engine) as session, session.begin():
            result = await checkpoint(session)
            return result.count, result.sha256

    results = await asyncio.gather(read(), read(), read())
    assert len(set(results)) == 1


@pytest.mark.integration
async def test_relay_backoff_and_commit_before_ack_reconciliation(
    kit: AuthKit, tmp_path: Path
) -> None:
    from aiohttp import web
    from redis.asyncio import Redis

    from agnobet_api.lab_pki import LaboratoryPKI
    from agnobet_api.sensor_ingestion_models import SensorBatchReceipt
    from agnobet_ingest.config import IngestSettings
    from agnobet_ingest.sensor_delivery import relay_once, retry_dead_letter
    from agnobet_ingest.sensor_inbox import accept_batch, controlled_laboratory_application
    from agnobet_ingest.streams import StreamConsumer

    from .test_sensor_connection import enrolled
    from .test_sensor_inbox import payload

    pki = LaboratoryPKI(tmp_path)
    runner = web.AppRunner(controlled_laboratory_application(kit.app.state.engine), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 0, ssl_context=pki.server_context).start()
    redis = Redis.from_url(kit.settings.redis_url.get_secret_value())
    settings = IngestSettings(
        _env_file=None,
        stream=f"agnobet:test:{uuid4().hex}:events",
        dead_letter_stream=f"agnobet:test:{uuid4().hex}:dlq",
        consumer_group="phase5c",
        block_ms=10,
    )
    try:
        sensor, actor, client = await enrolled(
            kit, pki, f"https://127.0.0.1:{runner.addresses[0][1]}"
        )
        await client.close()
        body, peer = await payload(kit, sensor, actor, tmp_path)
        receipt = await accept_batch(kit.app.state.engine, peer, json.dumps(body).encode())
        async with AsyncSession(kit.app.state.engine) as session, session.begin():
            row = await session.get(SensorBatchReceipt, receipt["receipt_id"])
            assert row
            row.delivery_attempts = 2**31 - 1
            row.last_published_at = datetime.now(UTC) - timedelta(seconds=301)
        # A corrupt/exhausted counter cannot overflow SQL's exponential backoff.
        assert await relay_once(kit.app.state.engine, redis, settings) == "dead_letter"
        await retry_dead_letter(kit.app.state.engine, actor, str(receipt["receipt_id"]))
        async with AsyncSession(kit.app.state.engine) as session, session.begin():
            row = await session.get(SensorBatchReceipt, receipt["receipt_id"])
            assert row
            row.delivery_attempts = 2
            row.last_published_at = datetime.now(UTC) - timedelta(seconds=31)
        assert await relay_once(kit.app.state.engine, redis, settings) == "idle"
        async with AsyncSession(kit.app.state.engine) as session, session.begin():
            row = await session.get(SensorBatchReceipt, receipt["receipt_id"])
            assert row
            row.last_published_at = datetime.now(UTC) - timedelta(seconds=61)
        assert await relay_once(kit.app.state.engine, redis, settings) == "queued"
        await StreamConsumer(redis, kit.app.state.engine, settings).run(until_idle=True)
        # Reconciliation is immediate when DB rows already exist, even while the
        # next publication is subject to exponential backoff (commit/ACK gap).
        assert await relay_once(kit.app.state.engine, redis, settings) == "processed"
        assert await relay_once(kit.app.state.engine, redis, settings) == "idle"
    finally:
        await redis.delete(settings.stream, settings.dead_letter_stream)
        await redis.aclose()
        await runner.cleanup()


@pytest.mark.integration
async def test_encrypted_synthetic_database_and_evidence_restore(
    kit: AuthKit, tmp_path: Path
) -> None:
    # All AuthKit data is freshly generated synthetic QA data in this pytest run.
    # Never dump development or the historical SOC fixture databases.
    from scripts.phase5b_database import postgres, snapshot

    source = kit.settings.database_url.get_secret_value()
    assert str(kit.app.state.engine.url.database).startswith("agnobet_authtest_")
    before = await snapshot(source)
    async with AsyncSession(kit.app.state.engine) as session, session.begin():
        audit_before = await checkpoint(session)
    revision = audit_before.migration
    assert revision == kit.app.state.expected_revision
    dump = await asyncio.to_thread(postgres, "pg_dump", source)
    key = AESGCM.generate_key(bit_length=256)
    fixture = b"Synthetic source reference for isolated restore; no captured packets."
    encrypted = seal_backup(
        {"database.dump": dump, "evidence/synthetic.txt": fixture},
        {"tables": before, "migration": revision, "audit_sha256": audit_before.sha256},
        key,
    )
    archive = tmp_path / "synthetic.backup.aesgcm"
    archive.write_bytes(encrypted)  # no plaintext dump ever reaches disk
    files, metadata = open_backup(archive.read_bytes(), key)
    assert metadata["tables"] == before
    assert files["evidence/synthetic.txt"] == fixture
    verify_restore_requirements(
        files,
        metadata,
        expected_migration=revision,
        evidence_hashes={"evidence/synthetic.txt": hashlib.sha256(fixture).hexdigest()},
    )
    from sqlalchemy.engine import make_url

    target_name = f"agnobet_phase5c_restore_{uuid4().hex[:12]}_test"
    target = make_url(source).set(database=target_name).render_as_string(hide_password=False)
    operator = create_async_engine(source, isolation_level="AUTOCOMMIT", hide_parameters=True)
    try:
        async with operator.connect() as connection:
            await connection.execute(text(f'CREATE DATABASE "{target_name}"'))
    finally:
        await operator.dispose()
    await asyncio.to_thread(postgres, "pg_restore", target, payload=files["database.dump"])
    after = await snapshot(target)
    assert before == after
    restored = create_async_engine(target, hide_parameters=True)
    try:
        async with AsyncSession(restored) as session, session.begin():
            restored_checkpoint = await checkpoint(session)
            assert restored_checkpoint.sha256 == audit_before.sha256
            assert restored_checkpoint.migration == revision
            invalid_fks = await session.scalar(
                text("SELECT count(*) FROM pg_constraint WHERE contype='f' AND NOT convalidated")
            )
            assert invalid_fks == 0
    finally:
        await restored.dispose()
    # Preserve the freshly owned restore DB for review, never auto-drop it.
    report = {
        "status": "PASS",
        "source": "fresh AuthKit synthetic fixtures",
        "target_database": target_name,
        "encryption": "AES-256-GCM",
        "plaintext_dump_on_disk": False,
        "tables_equal": before == after,
        "table_count": len(after),
        "audit_equal": True,
        "migration": revision,
        "evidence_equal": True,
        "power_loss": "NOT TESTED",
    }
    artifact_dir = os.environ.get("AGNOBET_PHASE5C_ARTIFACT_DIR")
    if artifact_dir:
        await asyncio.to_thread(
            Path(artifact_dir, "backup-restore.json").write_text, json.dumps(report, indent=2)
        )
