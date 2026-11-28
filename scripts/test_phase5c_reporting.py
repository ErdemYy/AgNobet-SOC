# Security reporting tests; assertions never run in application code.
# ruff: noqa: S101
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import pytest

from scripts.phase5c_reporting import redact_report, redirect_junit
from scripts.phase5c_secret_scan import scan
from scripts.phase5c_validate import ROOT, environment, validate_profile


def test_utf16_redaction_preserves_xml_failure() -> None:
    value = "synthetic-wide-credential"
    raw = (
        '<?xml version="1.0" encoding="utf-16"?><testsuite failures="1">'
        f"<failure>postgresql://qa:{value}@localhost/db {value}</failure></testsuite>"
    ).encode("utf-16")
    sanitized = redact_report(raw, {value.encode()})
    assert value not in sanitized.decode("utf-16")
    assert ElementTree.fromstring(sanitized).attrib["failures"] == "1"  # noqa: S314


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16-le", "utf-16-be"])
def test_secret_scan_detects_wide_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, encoding: str
) -> None:
    from scripts import phase5c_secret_scan

    value = b"synthetic-wide-credential"
    report = tmp_path / "private-fixture.log"
    report.write_bytes(value.decode().encode(encoding))
    monkeypatch.setattr(phase5c_secret_scan, "known_values", lambda: {value})
    monkeypatch.setattr(subprocess, "check_output", lambda *args, **kwargs: str(report).encode())
    result = scan()
    assert result["status"] == "FAIL"
    assert result["findings"] == [{"path": str(report), "classification": "known_runtime_secret"}]


def test_secret_scan_detects_wide_private_key_marker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import phase5c_secret_scan

    report = tmp_path / "private-fixture.log"
    marker = "-----BEGIN " + "PRIVATE KEY-----"
    report.write_bytes(marker.encode("utf-16"))
    monkeypatch.setattr(phase5c_secret_scan, "known_values", set)
    monkeypatch.setattr(subprocess, "check_output", lambda *args, **kwargs: str(report).encode())
    result = scan()
    assert result["status"] == "FAIL"
    assert result["findings"] == [{"path": str(report), "classification": "private_key"}]


def test_traceback_redaction_keeps_failed_result_and_valid_xml() -> None:
    value = b"fixture-secret-16bytes"
    raw = (
        b'<testsuite tests="1" failures="1"><testcase><failure>'
        b"postgresql+asyncpg://qa:"
        + value
        + b"@localhost/db "
        + value
        + b"</failure></testcase></testsuite>"
    )
    sanitized = redact_report(raw, {value})
    assert value not in sanitized
    root = ElementTree.fromstring(sanitized)  # noqa: S314 - fixed synthetic bytes
    assert root.attrib["failures"] == "1"
    assert b"REDACTED_CONNECTION_URL" in sanitized
    assert b"postgresql+asyncpg://" not in sanitized
    unknown = redact_report(
        b'redis://qa:other-password@localhost/7 {"token":"fixture-token"}', set()
    )
    assert b"other-password" not in unknown
    assert b"fixture-token" not in unknown


def test_public_junit_is_redirected_and_cannot_overwrite_evidence(tmp_path: Path) -> None:
    root = tmp_path / "reports"
    root.mkdir()
    target = root / "output.xml"
    private = tmp_path / "private"
    args, destination = redirect_junit([f"--junitxml={target}"], private, root)
    assert destination == target
    assert args == [f"--junitxml={private / 'junit.xml'}"]
    target.write_text("existing evidence")
    with pytest.raises(ValueError, match="fresh_report_destination"):
        redirect_junit([f"--junitxml={target}"], private, root)
    with pytest.raises(ValueError, match="fresh_report_destination"):
        redirect_junit([f"--junitxml={tmp_path / 'outside.xml'}"], private, root)


def profile() -> dict[str, str]:
    tag = "0123456789ab"
    return {
        "tag": tag,
        "database_url": f"postgresql+asyncpg://qa@127.0.0.1:5432/agnobet_phase5c_{tag}_test",
        "redis_url": "redis://qa:synthetic@127.0.0.1:17380/7",
        "folder": str(ROOT / tag),
        "container": f"agnobet-phase5c-{tag}-redis",
    }


def test_manifest_rejects_development_and_foreign_resources() -> None:
    valid = profile()
    validate_profile(valid)
    for key, value in [
        ("database_url", "postgresql+asyncpg://qa@127.0.0.1:5432/agnobet"),
        ("redis_url", "redis://qa:synthetic@127.0.0.1:6380/7"),
        ("folder", str(ROOT / "foreign")),
        ("container", "agnobet-redis-1"),
        (
            "soc_url",
            "postgresql+asyncpg://qa@foreign.invalid:5432/agnobet_phase5c_soc_0123456789ab_test",
        ),
    ]:
        with pytest.raises(ValueError, match="owned_phase5c_manifest"):
            validate_profile({**valid, key: value})


def test_inherited_runtime_secret_mount_cannot_override_isolated_urls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key in ("DATABASE_URL", "REDIS_URL", "WORKER_REDIS_URL"):
        monkeypatch.setenv(f"AGNOBET_{key}_FILE", "development-mount-must-not-enter-test-child")
    result = environment(profile())
    assert result["AGNOBET_DATABASE_URL"] == profile()["database_url"]
    assert result["AGNOBET_REDIS_URL"] == profile()["redis_url"]
    assert not any(
        result.get(f"AGNOBET_{key}_FILE")
        for key in ("DATABASE_URL", "REDIS_URL", "WORKER_REDIS_URL")
    )
