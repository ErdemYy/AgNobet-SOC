"""Dataset acquisition with provenance (Phase 3B, docs/ml/dataset-catalog.md).

Only UNSW-NB15 is acquired: its flow features were produced partly with
Bro (Zeek) and overlap AgNobet's runtime telemetry (feature-contract.md).
CSE-CIC-IDS2018 and CICIoT2023 were evaluated and *not* downloaded (their
CICFlowMeter / DPKT features depend on per-packet timing and sizes that the
runtime does not observe).

Source: the publisher's official anonymous SharePoint share linked from
https://research.unsw.edu.au/projects/unsw-nb15-dataset. Terms: "Free use of
the UNSW-NB15 dataset for academic research purposes is hereby granted in
perpetuity"; commercial use needs the authors' agreement; five papers must
be cited. The data is NOT redistributed by this repository: it is downloaded
into the git-ignored ``data/ml/raw`` and verified by SHA-256.

The downloader only talks to the allowlisted host over HTTPS, streams with a
size cap, writes atomically and records every file's checksum and size in a
manifest (``manifest.json``) together with the acquisition date.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit

import httpx

from agnobet_api.config import REPO_ROOT

DATA_DIR = REPO_ROOT / "data" / "ml"
RAW_DIR = DATA_DIR / "raw"
ALLOWED_HOST = "unsw-my.sharepoint.com"
UNSW_SHARE = (
    "https://unsw-my.sharepoint.com/:f:/g/personal/z5025758_ad_unsw_edu_au/"
    "EnuQZZn3XuNBjgfcUu4DIVMBLCHyoLHqOswirpOQifr1ag?e=gKWkLS"
)
UNSW_SITE = "https://unsw-my.sharepoint.com/personal/z5025758_ad_unsw_edu_au"
MAX_FILE_BYTES = 400 * 1024 * 1024
USER_AGENT = "AgNobet-ML-research/0.1 (academic dataset acquisition)"


@dataclass(frozen=True, slots=True)
class RemoteFile:
    name: str
    path: str
    """Server-relative path inside the share."""
    size: int | None


UNSW_FILES = (
    "CSV Files/UNSW-NB15_1.csv",
    "CSV Files/UNSW-NB15_2.csv",
    "CSV Files/UNSW-NB15_3.csv",
    "CSV Files/UNSW-NB15_4.csv",
    "CSV Files/NUSW-NB15_features.csv",
    "CSV Files/UNSW-NB15_LIST_EVENTS.csv",
)
"""The full flow records (keep source/destination addresses and timestamps,
which group- and time-aware splitting needs) plus the feature description."""


class AcquisitionError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class SharePointShare:
    """Read-only access to a publisher's *anonymous* folder share."""

    def __init__(self, share_url: str = UNSW_SHARE, client: httpx.Client | None = None) -> None:
        if urlsplit(share_url).hostname != ALLOWED_HOST:
            raise AcquisitionError("host_not_allowed")
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(120, connect=20),
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        )
        landing = self.client.get(share_url)
        final = urlsplit(str(landing.url))
        if final.hostname != ALLOWED_HOST or landing.status_code != 200:
            raise AcquisitionError("share_unavailable")
        ids = parse_qs(final.query).get("id")
        if not ids:
            raise AcquisitionError("share_layout_changed")
        self.root = ids[0]

    def _api(self, path: str) -> Any:
        url = f"{UNSW_SITE}/_api/web/{path}"
        r = self.client.get(url, headers={"Accept": "application/json;odata=nometadata"})
        if r.status_code != 200:
            raise AcquisitionError(f"listing_http_{r.status_code}")
        return r.json()

    def list(self, relative: str) -> list[RemoteFile]:
        path = f"{self.root}/{relative}"
        data = self._api(f"GetFolderByServerRelativeUrl('{quote(path)}')/Files")
        return [
            RemoteFile(f["Name"], f"{path}/{f['Name']}", int(f.get("Length") or 0) or None)
            for f in data["value"]
        ]

    def file(self, relative: str) -> RemoteFile:
        path = f"{self.root}/{relative}"
        meta = self._api(f"GetFileByServerRelativeUrl('{quote(path)}')")
        return RemoteFile(meta["Name"], path, int(meta.get("Length") or 0) or None)

    def download(self, remote: RemoteFile, target: Path) -> tuple[str, int]:
        """Stream to ``target`` atomically; returns (sha256, bytes)."""
        url = f"{UNSW_SITE}/_api/web/GetFileByServerRelativeUrl('{quote(remote.path)}')/$value"
        tmp = target.with_suffix(target.suffix + ".part")
        digest = hashlib.sha256()
        size = 0
        target.parent.mkdir(parents=True, exist_ok=True)
        with self.client.stream("GET", url) as r:
            if urlsplit(str(r.url)).hostname != ALLOWED_HOST:
                raise AcquisitionError("redirected_off_host")
            if r.status_code != 200:
                raise AcquisitionError(f"download_http_{r.status_code}")
            with tmp.open("wb") as fh:
                for chunk in r.iter_bytes(1 << 20):
                    size += len(chunk)
                    if size > MAX_FILE_BYTES:
                        fh.close()
                        tmp.unlink(missing_ok=True)
                        raise AcquisitionError("file_too_large")
                    digest.update(chunk)
                    fh.write(chunk)
        if remote.size is not None and remote.size != size:
            tmp.unlink(missing_ok=True)
            raise AcquisitionError("size_mismatch")
        tmp.replace(target)
        return digest.hexdigest(), size


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_unsw(files: tuple[str, ...] = UNSW_FILES, out: Path | None = None) -> dict[str, Any]:
    """Download (or re-verify) the selected files and write the manifest."""
    target_dir = out or RAW_DIR / "unsw-nb15"
    manifest_path = target_dir / "manifest.json"
    previous: dict[str, Any] = (
        json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    )
    known = {f["name"]: f for f in previous.get("files", [])}
    share = SharePointShare()
    entries = []
    for rel in files:
        remote = share.file(rel)
        local = target_dir / remote.name
        if (
            local.exists()
            and remote.name in known
            and local.stat().st_size == known[remote.name]["bytes"]
        ):
            sha = sha256_file(local)
            if sha != known[remote.name]["sha256"]:
                raise AcquisitionError(f"checksum_changed:{remote.name}")
            entries.append(known[remote.name])
            continue
        sha, size = share.download(remote, local)
        entries.append(
            {
                "name": remote.name,
                "source_path": remote.path,
                "bytes": size,
                "sha256": sha,
                "acquired_at": datetime.now(UTC).isoformat(),
            }
        )
    manifest = {
        "dataset": "UNSW-NB15",
        "publisher": "UNSW Canberra Cyber (Moustafa & Slay)",
        "landing_page": "https://research.unsw.edu.au/projects/unsw-nb15-dataset",
        "share": UNSW_SHARE,
        "license": "Free for academic research use; commercial use requires the authors' "
        "agreement; cite the five papers listed on the landing page. Not redistributed.",
        "files": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


BRO_DAYS = ("BRO Files 22-1-2015", "BRO Files 17-2-2015")
BRO_EXCLUDED = {
    ("BRO Files 22-1-2015", 11): "202 MB single hour (traffic burst); excluded to bound "
    "download, memory and training time on the shared workstation"
}


def fetch_unsw_bro(
    out: Path | None = None, max_hour_bytes: int = 50 * 1024 * 1024
) -> dict[str, Any]:
    """Download the publisher's hourly Bro ``conn.log`` files (runtime-equivalent
    features). Oversized hours are skipped and listed in the manifest."""
    target_dir = (out or RAW_DIR / "unsw-nb15") / "bro"
    share = SharePointShare()
    entries: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for day in BRO_DAYS:
        folders = share._api(
            f"GetFolderByServerRelativeUrl('{quote(share.root + '/BRO Files/' + day)}')/Folders"
        )
        for hour in sorted(int(f["Name"]) for f in folders["value"]):
            conn = [f for f in share.list(f"BRO Files/{day}/{hour}") if f.name == "conn.log"]
            if not conn:
                skipped.append({"day": day, "hour": hour, "reason": "no conn.log"})
                continue
            remote = conn[0]
            if (day, hour) in BRO_EXCLUDED or (remote.size or 0) > max_hour_bytes:
                skipped.append(
                    {
                        "day": day,
                        "hour": hour,
                        "bytes": remote.size,
                        "reason": BRO_EXCLUDED.get((day, hour), "over size cap"),
                    }
                )
                continue
            local = target_dir / day.replace(" ", "_") / f"{hour:02d}" / "conn.log"
            if local.exists() and local.stat().st_size == remote.size:
                sha, size = sha256_file(local), remote.size or 0
            else:
                sha, size = share.download(remote, local)
            entries.append(
                {
                    "day": day,
                    "hour": hour,
                    "path": str(local.relative_to(target_dir)),
                    "bytes": size,
                    "sha256": sha,
                    "source_path": remote.path,
                    "acquired_at": datetime.now(UTC).isoformat(),
                }
            )
    manifest = {"dataset": "UNSW-NB15 Bro conn logs", "files": entries, "skipped": skipped}
    (target_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
