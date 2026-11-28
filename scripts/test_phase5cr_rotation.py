"""Rotation must fail closed before live changes; synthetic values only."""

# ruff: noqa: S101 - test assertions
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts import phase5cr_rotate_operator as rotation


def receipt(now: datetime) -> tuple[dict, dict]:
    plan = {"plan_id": "synthetic-plan", "container_id": "synthetic-container"}
    approval = {
        "approved": True,
        "approved_by": "synthetic-test-user",
        "approved_at": now.isoformat(),
        "plan_id": plan["plan_id"],
        "container_id": plan["container_id"],
        "role": "agnobet",
        "operations": ["alter-role-password", "update-config-files"],
        "operator_clients_quiesced": True,
    }
    return plan, approval


@pytest.mark.parametrize(
    "field",
    [
        "approved",
        "approved_by",
        "plan_id",
        "container_id",
        "role",
        "operations",
        "operator_clients_quiesced",
        "expired",
        "future",
        "naive",
    ],
)
def test_authorization_rejects_incomplete_stale_or_wider_scope(field: str) -> None:
    now = datetime.now(UTC)
    plan, approval = receipt(now)
    if field == "expired":
        approval["approved_at"] = (now - timedelta(days=2)).isoformat()
    elif field == "future":
        approval["approved_at"] = (now + timedelta(minutes=1)).isoformat()
    elif field == "naive":
        approval["approved_at"] = now.replace(tzinfo=None).isoformat()
    elif field in {"approved", "operator_clients_quiesced"}:
        approval[field] = False
    elif field == "operations":
        approval[field].append("restart-services")
    else:
        approval[field] = ""
    with pytest.raises((ValueError, TypeError)):
        rotation.authorize(plan, approval, now)


def test_authorization_accepts_only_current_bound_receipt() -> None:
    now = datetime.now(UTC)
    plan, approval = receipt(now)
    rotation.authorize(plan, approval, now)


def test_dotenv_updates_targeted_role_without_global_secret_replacement() -> None:
    old, new = "syntheticOldPassword", "syntheticNewPassword"
    raw = (
        f"POSTGRES_PASSWORD='{old}' # keep comment\r\n"
        f"AGNOBET_DATABASE_URL=postgresql+asyncpg://agnobet:{old}@127.0.0.1:5432/agnobet\r\n"
        f"REDIS_PASSWORD={old}\r\n"
        f"OTHER=postgresql://other:{old}@127.0.0.1:5432/other\r\n"
    ).encode()
    result = rotation.patch_config(Path(".env"), raw, old, new)
    assert f"POSTGRES_PASSWORD='{new}' # keep comment\r\n".encode() in result
    assert f"agnobet:{new}@".encode() in result
    assert f"REDIS_PASSWORD={old}".encode() in result
    assert f"other:{old}@".encode() in result


def test_json_updates_only_matching_operator_urls() -> None:
    raw = json.dumps(
        {
            "operator_url": "postgresql://agnobet:syntheticOld@localhost:5432/test",
            "runtime_url": "postgresql://runtime:syntheticOld@localhost:5432/test",
            "note": "syntheticOld",
        }
    ).encode()
    changed = json.loads(
        rotation.patch_config(Path("state.json"), raw, "syntheticOld", "syntheticNew")
    )
    assert "syntheticNew" in changed["operator_url"]
    assert "syntheticOld" in changed["runtime_url"]
    assert changed["note"] == "syntheticOld"


def test_remote_operator_reference_is_not_rewritten() -> None:
    with pytest.raises(ValueError, match="unexpected_operator_endpoint"):
        rotation.change_url(
            "postgresql://agnobet:syntheticOld@remote.example:5432/test",
            "syntheticOld",
            "syntheticNew",
        )


@pytest.mark.asyncio
async def test_unapproved_apply_never_touches_docker_or_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime.now(UTC)
    plan, approval = receipt(now)
    approval["approved"] = False
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    auth = tmp_path / "authorization.json"
    auth.write_text(json.dumps(approval))
    monkeypatch.setattr(
        rotation, "inspect_target", lambda: pytest.fail("docker must not be called")
    )
    monkeypatch.setattr(rotation, "control", lambda _: pytest.fail("SQL must not be called"))
    with pytest.raises(ValueError, match="authorization_required"):
        await rotation.apply(tmp_path, auth)
    assert not (tmp_path / "audit.jsonl").exists()


@pytest.mark.asyncio
async def test_authorized_synthetic_apply_publishes_only_staged_configs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rotation, "ROOT", tmp_path)
    folder = tmp_path / "plan"
    folder.mkdir()
    now = datetime.now(UTC)
    plan, approval = receipt(now)
    plan.update(
        {
            "plan_id": folder.name,
            "role": "agnobet",
            "image": "synthetic-image",
            "operator_url_without_password": "postgresql+asyncpg://agnobet@127.0.0.1:5432/agnobet",
            "tables_before": {"table": "synthetic-hash"},
            "sources": [],
        }
    )
    approval["plan_id"] = folder.name
    for index, relative in enumerate(rotation.SOURCE_PATHS):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        original, staged = b"original synthetic config", b"staged synthetic config"
        target.write_bytes(original)
        (folder / f"original-{index}").write_bytes(original)
        (folder / f"staged-{index}").write_bytes(staged)
        plan["sources"].append(
            {
                "path": str(relative),
                "original_sha256": rotation.digest(original),
                "staged_sha256": rotation.digest(staged),
            }
        )
    (folder / "plan.json").write_text(json.dumps(plan))
    (folder / "old-secret").write_text("syntheticOld")
    (folder / "new-secret").write_text("syntheticNew")
    auth = folder / "authorization.json"
    auth.write_text(json.dumps(approval))
    monkeypatch.setattr(
        rotation,
        "inspect_target",
        lambda: {"container_id": plan["container_id"], "image": plan["image"]},
    )
    statements = []

    def control(statement: str) -> str:
        statements.append(statement)
        return "0" if statement.startswith("SELECT count") else ""

    async def snapshot(_: str) -> dict:
        return plan["tables_before"]

    verified = []

    async def verify(*_: object) -> None:
        verified.append(True)

    monkeypatch.setattr(rotation, "control", control)
    monkeypatch.setattr(rotation, "snapshot", snapshot)
    monkeypatch.setattr(rotation, "verify", verify)
    await rotation.apply(folder, auth)
    assert len(statements) == 2
    assert "ALTER ROLE agnobet PASSWORD" in statements[1]
    assert "SET log_min_duration_statement=-1;\n" in statements[1]
    assert "SET log_min_duration_sample=-1;\n" in statements[1]
    assert "SET log_transaction_sample_rate=0;\n" in statements[1]
    assert verified == [True]
    for index, relative in enumerate(rotation.SOURCE_PATHS):
        assert (tmp_path / relative).read_bytes() == b"staged synthetic config"
        assert (folder / f"original-{index}").read_bytes() == b"original synthetic config"
    audit = (folder / "audit.jsonl").read_text()
    assert "syntheticOld" not in audit
    assert "syntheticNew" not in audit


@pytest.mark.asyncio
async def test_old_connection_failure_is_not_treated_as_password_revocation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "new-secret").write_text("syntheticNew")
    (tmp_path / "old-secret").write_text("syntheticOld")
    plan = {"operator_url_without_password": "postgresql://agnobet@127.0.0.1:5432/test"}

    async def probe(url: str) -> str:
        if "syntheticNew" in url:
            return "agnobet"
        raise ConnectionRefusedError("synthetic connection failure")

    monkeypatch.setattr(rotation, "connect_probe", probe)
    with pytest.raises(ConnectionRefusedError):
        await rotation.verify(tmp_path, plan)
    assert not (tmp_path / "audit.jsonl").exists()
