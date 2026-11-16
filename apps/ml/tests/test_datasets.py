"""Dataset downloader safety, offline (httpx.MockTransport): host allowlist,
off-host redirects, size cap, size mismatch, atomic writes, checksum drift."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from agnobet_ml import datasets
from agnobet_ml.datasets import AcquisitionError, RemoteFile, SharePointShare

LANDING = "https://unsw-my.sharepoint.com/personal/x/_layouts/onedrive.aspx?id=%2Froot"


def share(handler: httpx.MockTransport) -> SharePointShare:
    return SharePointShare(client=httpx.Client(transport=handler, follow_redirects=True))


def transport(body: bytes = b"data", redirect_to: str | None = None) -> httpx.MockTransport:
    def handle(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/$value") or "GetFileByServerRelativeUrl" in str(req.url):
            if redirect_to and "$value" in str(req.url):
                return httpx.Response(302, headers={"Location": redirect_to})
            if "$value" in str(req.url):
                return httpx.Response(200, content=body)
        if req.url.host == "evil.example":
            return httpx.Response(200, content=body)
        return httpx.Response(
            302 if "/:f:/" in req.url.path else 200,
            headers={"Location": LANDING} if "/:f:/" in req.url.path else {},
        )

    return httpx.MockTransport(handle)


def test_only_the_allowlisted_host_is_accepted() -> None:
    with pytest.raises(AcquisitionError, match="host_not_allowed"):
        SharePointShare("https://evil.example/share")
    s = share(transport())
    assert s.root == "/root"


def test_download_is_atomic_size_checked_and_hashed(tmp_path: Path) -> None:
    s = share(transport(b"x" * 1000))
    target = tmp_path / "f.csv"
    sha, size = s.download(RemoteFile("f.csv", "/root/f.csv", 1000), target)
    assert (sha, size) == (hashlib.sha256(b"x" * 1000).hexdigest(), 1000)
    assert target.read_bytes() == b"x" * 1000
    assert not list(tmp_path.glob("*.part"))
    with pytest.raises(AcquisitionError, match="size_mismatch"):
        s.download(RemoteFile("g.csv", "/root/g.csv", 999), tmp_path / "g.csv")
    assert not (tmp_path / "g.csv").exists()
    assert not list(tmp_path.glob("*.part"))


def test_size_cap_and_off_host_redirect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(datasets, "MAX_FILE_BYTES", 10)
    with pytest.raises(AcquisitionError, match="file_too_large"):
        share(transport(b"y" * (2 << 20))).download(
            RemoteFile("h", "/root/h", None), tmp_path / "h"
        )
    assert not list(tmp_path.iterdir())
    with pytest.raises(AcquisitionError, match="redirected_off_host"):
        share(transport(redirect_to="https://evil.example/x")).download(
            RemoteFile("i", "/root/i", None), tmp_path / "i"
        )
    assert not (tmp_path / "i").exists()


def test_refetch_detects_a_changed_local_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    local = tmp_path / "a.csv"
    local.write_bytes(b"tampered!")
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {
                "files": [
                    {"name": "a.csv", "bytes": 9, "sha256": hashlib.sha256(b"original").hexdigest()}
                ]
            }
        )
    )

    class FakeShare:
        def file(self, rel: str) -> RemoteFile:
            return RemoteFile("a.csv", "/root/a.csv", 9)

    monkeypatch.setattr(datasets, "SharePointShare", FakeShare)
    with pytest.raises(AcquisitionError, match=r"checksum_changed:a\.csv"):
        datasets.fetch_unsw(("a.csv",), out=tmp_path)
