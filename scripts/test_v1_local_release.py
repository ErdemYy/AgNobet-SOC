# ruff: noqa: S101
from __future__ import annotations

import json
import socket
from zipfile import ZipFile

import pytest

from scripts import v1_local_release as release


def test_preflight_identifies_an_occupied_non_app_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        # Keep the socket occupied but reject HTTP quickly rather than waiting on a server.
        import threading

        def close_request():
            connection, _ = listener.accept()
            with connection:
                connection.recv(4096)

        thread = threading.Thread(target=close_request)
        thread.start()
        try:
            assert release.probe(port)["state"] == "port_occupied"
        finally:
            thread.join(timeout=5)


def test_image_inventory_distinguishes_absent_and_wrong_digest(monkeypatch):
    monkeypatch.setattr(release, "pins", lambda: ({"postgres": "test@sha256:a"}, {}))

    def absent(*args):
        raise release.ReleaseError("unavailable")

    monkeypatch.setattr(release, "run", absent)
    assert release.image_inventory()["postgres"]["state"] == "image_missing"
    monkeypatch.setattr(release, "run", lambda *args: 'sha256:a|linux/amd64|["test@sha256:b"]')
    assert release.image_inventory()["postgres"]["state"] == "image_digest_mismatch"
    monkeypatch.setattr(release, "run", lambda *args: 'sha256:a|linux/amd64|["test@sha256:a"]')
    assert release.image_inventory()["postgres"]["state"] == "ok"


def zip_with_row(path, name, payload, sha):
    files = {name: {"bytes": len(payload), "sha256": sha}}
    manifest = {
        "format": 1,
        "files": files,
        "payload_sha256": release.digest(release.canonical(files)),
    }
    with ZipFile(path, "w") as archive:
        archive.writestr(release.MANIFEST, json.dumps(manifest))
        archive.writestr(name, payload)


def test_verifier_rejects_tampered_bytes(tmp_path):
    path = tmp_path / "bad.zip"
    zip_with_row(path, "uv.lock", b"abcd", release.digest(b"aabb"))
    with pytest.raises(release.ReleaseError, match="checksum"):
        release.verify(path)


@pytest.mark.parametrize("name", ["../outside", "C:/outside", "dir\\child", "dir/file."])
def test_verifier_rejects_unsafe_windows_paths(tmp_path, name):
    path = tmp_path / "bad.zip"
    zip_with_row(path, name, b"test", release.digest(b"test"))
    with pytest.raises(release.ReleaseError, match="invalid_bundle_path"):
        release.verify(path)


def test_manifest_verifies_without_git_or_docker(tmp_path):
    path = tmp_path / "bundle.zip"
    zip_with_row(path, "uv.lock", b"locked", release.digest(b"locked"))
    result = release.verify(path)
    assert result["state"] == "verified"
    assert result["zip_sha256"] == release.digest(path.read_bytes())


@pytest.mark.parametrize(
    ("version", "image", "state"),
    [
        ("8.2.11", "legacy", "legacy_aof_recovery_review_required"),
        ("8.4.8", "candidate", "ok"),
        ("8.4.8", "different", "version_mismatch"),
    ],
)
def test_runtime_reports_redis_recovery_gate(monkeypatch, version, image, state):
    def run(*args):
        if args[-1] == "agnobet-postgres-1":
            raise release.ReleaseError("postgres_unavailable")
        if args[-1] == "agnobet-redis-1":
            command = json.dumps(["redis-server", "/etc/redis/agnobet.conf"])
            ports = json.dumps({"6379/tcp": [{"HostIp": "127.0.0.1"}]})
            return f"{command}|{ports}|healthy|{image}"
        return f"Redis server v={version} sha=00000000:1"

    monkeypatch.setattr(release, "run", run)
    candidate = {"state": "ok", "id": "candidate", "reference": "redis@candidate"}
    assert release.runtime_inventory(candidate)["redis"]["state"] == state
