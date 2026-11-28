"""Backup tooling must not silently target development for another server URL."""

# ruff: noqa: S101
import json
import subprocess

import pytest

from scripts.phase5b_database import postgres


def test_alternate_port_requires_explicit_owned_container(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AGNOBET_PG_TOOLS_CONTAINER", raising=False)
    with pytest.raises(RuntimeError, match="explicit_owned"):
        postgres("pg_dump", "postgresql://qa@127.0.0.1:15433/agnobet_phase5cr_regression_test")


@pytest.mark.parametrize("mismatch", ["label", "port", "host", "stopped", "database", "none"])
def test_owned_container_identity_and_endpoint_are_bound(
    monkeypatch: pytest.MonkeyPatch, mismatch: str
) -> None:
    container = "agnobet-phase5cr-01234567-postgres"
    monkeypatch.setenv("AGNOBET_PG_TOOLS_CONTAINER", container)
    info = {
        "Config": {"Labels": {"agnobet.phase5cr": "other" if mismatch == "label" else "01234567"}},
        "State": {"Running": mismatch != "stopped"},
        "NetworkSettings": {
            "Ports": {
                "5432/tcp": [
                    {"HostIp": "127.0.0.1", "HostPort": "5432" if mismatch == "port" else "15433"}
                ]
            }
        },
    }
    executed = []

    def run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        executed.append(args)
        if args[1] == "inspect":
            return subprocess.CompletedProcess(args, 0, json.dumps([info]).encode(), b"")
        return subprocess.CompletedProcess(args, 0, b"synthetic-dump", b"")

    monkeypatch.setattr(subprocess, "run", run)
    host = "remote.invalid" if mismatch == "host" else "127.0.0.1"
    database = "agnobet" if mismatch == "database" else "agnobet_authtest_01234567"
    url = f"postgresql://qa@{host}:15433/{database}"
    if mismatch == "none":
        assert postgres("pg_dump", url) == b"synthetic-dump"
        assert executed[-1][5] == container
        assert "--no-owner" in executed[-1]
    else:
        with pytest.raises(RuntimeError):
            postgres("pg_dump", url)
        assert all(args[1] == "inspect" for args in executed)
