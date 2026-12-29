"""MASTER-14B. Brings one approved archive of an independent source to this computer and unpacks
from it only what is measured: raw packets and the publisher's labels.

    python -m research.ai.independent_fetch list                            nothing is sent or read
    python -m research.ai.independent_fetch ready <id>                      looks only
    python -m research.ai.independent_fetch download <id> --recording-finished
    python -m research.ai.independent_fetch unpack <id> --recording-finished
    python -m research.ai.independent_fetch declare <id> <who read the licence>

Neither a download nor unpacking begins while a recorder runs, without ``--recording-finished``
(the user's word, not this program's guess), for an archive the user has not approved, or when the
disk would come under its reserve. Nothing from an archive is ever run. The archive holds real
malicious traffic: it stays in ``%LOCALAPPDATA%\\AgNobet\\independent`` and never enters Git or a
package.
"""

import json
import re
import shutil
import sys
import tarfile
import time
import urllib.request
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from http.client import HTTPException
from pathlib import Path
from typing import IO, Any, NamedTuple
from urllib.parse import urlsplit

from research.ai import independent
from research.ai.independent import Unfit, need
from research.ai.own_day import recorder_runs

RECORD, CHUNK, RESERVE = "https://zenodo.org/records/7958259", 1 << 20, 20 * 2**30
GROWTH = 170 / 80  # the publisher's own two sizes of the whole set; a rough estimate for one file
MOST_FILES, MOST_GROWTH = 200, 8
LINES, LARGE = 3, 2 * 2**30  # the publisher answers each connection slowly; three are still few
TRIES, PAUSE = 40, 15  # a line that breaks off
CITATION = (
    "Bendl, Štěpán, Valeros, Veronica, & Garcia, Sebastian. (2023). CTU-SME-11: a labeled dataset "
    "with real benign and malicious network traffic mimicking a small medium-size enterprise "
    "environment (1.0.0) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.7958259"
)
LICENCE = "CC BY 4.0, https://creativecommons.org/licenses/by/4.0/"
CHANGES = (
    "Changes: raw packets and labels were taken out of the archive, the days' label files were "
    "joined, and ten-second numerical summaries were derived. The authors do not endorse this use."
)
type Json = dict[str, Any]


class Archive(NamedTuple):
    device: str
    bytes: int
    md5: str
    host: str
    approved: bool  # by the user, on 27 December 2026, for after the third day's recording

    @property
    def name(self) -> str:
        return f"CTU-SME-11_{self.device}_v1.0.0.tar.bz2"


WINDOWS = "Experiment-VM-Microsoft-Windows7"
SOURCES = {
    "ctu-sme-11-win7ad-1": Archive(
        WINDOWS + "AD-1", 1581328775, "c97f72da16c46c5176bac52ad2101f0f", "192.168.1.108", True),
    "ctu-sme-11-win7full-1": Archive(
        WINDOWS + "full-1", 5332089210, "e4c0d3abe56c15257bf019824f202284", "192.168.1.105", True),
    "ctu-sme-11-win7full-2": Archive(
        WINDOWS + "full-2", 7824166863, "ee231ffdab9db4b0d0c04d03103217ce", "192.168.1.106", False),
    "ctu-sme-11-win7full-3": Archive(
        WINDOWS + "full-3", 5909950935, "91c0bbf728c153cfd2e40752316fcf7b", "192.168.1.107", False),
    "ctu-sme-11-ubuntu2204-1": Archive(
        "Experiment-VM-Linux-Ubuntu2204-1", 10214420301, "58532d5d7f56fc8ba9fed4153b1d8ffe",
        "192.168.1.109", False),
    "ctu-sme-11-macbook-1": Archive(
        "Hardware-Laptop-MacOS-Macbook-Air13in2015-1", 23655864871,
        "4622a93fb6370330ae8fdd741fe84656", "192.168.1.101", False),
}  # fmt: skip
PACKETS, LABELS = re.compile(r"(?:^|/)raw/[^/]+\.pcap$"), re.compile(r"(?:^|/)conn\.log\.labeled$")


def known(name: str) -> Archive:
    need(name in SOURCES, "source_not_known")
    return SOURCES[name]


def free(folder: Path) -> int:
    while not folder.exists():
        folder = folder.parent
    return shutil.disk_usage(folder).free


def allowed(name: str, finished: bool, extra: int) -> tuple[Path, Archive]:
    """Every reason not to begin, before the first byte."""
    archive, folder = known(name), independent.store() / name
    need(archive.approved, "archive_not_approved_by_the_user")
    need(finished, "say_recording_finished_only_after_the_user_did")
    need(not recorder_runs(), "a_recorder_is_running")
    need(free(folder) - extra >= RESERVE, "disk_reserve")
    return folder, archive


def ready(name: str) -> Json:
    archive, folder = known(name), independent.store() / name
    whole = archive.bytes * (1 + GROWTH)
    return {
        "archive": archive.name, "bytes": archive.bytes, "approved": archive.approved,
        "recorderRuns": recorder_runs(), "estimatedGiB": round(whole / 2**30, 1),
        "freeGiB": round(free(folder) / 2**30, 1), "reserveGiB": RESERVE >> 30,
        "diskIsEnough": free(folder) - whole >= RESERVE,
        "downloaded": (folder / archive.name).is_file(), "citation": CITATION, "licence": LICENCE,
    }  # fmt: skip


# ---------------------------------------------------------------------------------------- download
def opened(url: str, begin: int) -> Any:
    """Only Zenodo, only HTTPS, also after a redirect. The request names no person."""
    request = urllib.request.Request(url, headers={"User-Agent": "python-urllib"})  # noqa: S310
    if begin:
        request.add_header("Range", f"bytes={begin}-")
    answer = urllib.request.urlopen(request, timeout=60)  # noqa: S310 - checked right below
    at = urlsplit(answer.geturl())
    if at.scheme != "https" or not (at.hostname == "zenodo.org"
                                    or str(at.hostname).endswith(".zenodo.org")):  # fmt: skip
        answer.close()
        raise Unfit("download_left_the_publisher")
    return answer


def line(url: str, path: Path, span: tuple[int, int], whole: int,
         fetch: Callable[[str, int], Any]) -> None:  # fmt: skip
    """One connection brings the bytes of ``span`` and goes on where an earlier try broke off."""
    begin, end = span
    have = path.stat().st_size if path.is_file() else 0
    if begin + have >= end:
        return
    with closing(fetch(url, begin + have)) as answer:
        if begin + have and answer.status != 206:
            need(begin == 0, "server_cannot_go_on")
            have = 0  # the server begins again, and so does the file
        with path.open("ab" if have else "wb") as out:
            # Only the last line reads past its end: a longer file must not go unnoticed.
            while block := answer.read(CHUNK if end == whole else min(CHUNK, end - begin - have)):
                have += len(block)
                need(begin + have <= end, "archive_size_differs")
                out.write(block)
                if have % (256 * CHUNK) < len(block):
                    need(not recorder_runs(), "a_recorder_is_running")
                    need(free(path.parent) >= RESERVE, "disk_reserve")
                    print(f"{(begin + have) / whole:.0%}", file=sys.stderr, flush=True)


def patiently(*job: Any) -> None:
    """A broken line is taken up again where it ended; what the checks refuse is not."""
    for left in range(TRIES, -1, -1):
        try:
            return line(*job)
        except (OSError, HTTPException):
            if not left:
                raise
            time.sleep(PAUSE)


def join(part: Path, pieces: list[Path], ends: list[int]) -> None:
    """``part`` is always the file's unbroken beginning, so a joining that broke off goes on."""
    for piece, begin, end in zip(pieces, ends, ends[1:], strict=False):
        have = part.stat().st_size
        if begin <= have < end:
            with piece.open("rb") as rest, part.open("ab") as out:
                rest.seek(have - begin)
                shutil.copyfileobj(rest, out, CHUNK)


def download(name: str, finished: bool = False, fetch: Callable[[str, int], Any] = opened) -> Json:
    """Goes on where an earlier try broke off. The file gets its name only when size and MD5 are
    the publisher's."""
    folder, archive = allowed(name, finished, known(name).bytes)
    target = folder / archive.name
    need(not target.exists(), "already_downloaded")
    folder.mkdir(parents=True, exist_ok=True)
    part, begun = target.with_name(target.name + ".part"), time.monotonic()
    need(not part.is_file() or part.stat().st_size <= archive.bytes, "archive_size_differs")
    lines = LINES if archive.bytes > LARGE else 1
    ends = [archive.bytes * i // lines for i in range(1, lines + 1)]
    pieces = [part.with_name(f"{part.name}{i}") for i in range(2, lines + 1)]
    url = f"{RECORD}/files/{archive.name}?download=1"
    spans = list(zip([part, *pieces], [0, *ends], ends, strict=False))
    with ThreadPoolExecutor(lines) as pool:
        jobs = [pool.submit(patiently, url, path, (begin, end), archive.bytes, fetch)
                for path, begin, end in spans]  # fmt: skip
    for job in jobs:
        job.result()
    for path, begin, end in spans[1:]:
        need(begin + path.stat().st_size == end, "download_broke_off")
    join(part, pieces, ends)
    have = part.stat().st_size
    need(have == archive.bytes, "download_broke_off")
    if independent.digest(part, "md5") != archive.md5:
        part.rename(part.with_suffix(".bad"))  # never continued and never used
        for path in pieces:
            path.unlink()
        raise Unfit("archive_digest_differs")
    part.rename(target)
    for path in pieces:  # this program's own, now inside the whole file
        path.unlink()
    (folder / "KAYNAK.txt").write_text("\n".join((CITATION, LICENCE, CHANGES, "")), "utf-8")
    return {"archive": archive.name, "bytes": have, "md5": "matches",
            "seconds": round(time.monotonic() - begun)}  # fmt: skip


# ------------------------------------------------------------------------------------------ unpack
def wanted(tar: tarfile.TarFile, names: list[str]) -> Iterator[tuple[str, tarfile.TarInfo]]:
    """Ordinary files with the two expected names. Links, devices and odd paths are not followed."""
    for member in tar:
        path = member.name.replace("\\", "/").removeprefix("./")
        names.append(path)
        kind = "packets" if PACKETS.search(path) else "labels" if LABELS.search(path) else None
        if kind is None:
            continue
        need(member.isreg() and not path.startswith("/") and ":" not in path
             and ".." not in path.split("/"), "archive_member_unsafe")  # fmt: skip
        yield kind, member


def copy(stream: IO[bytes], path: Path, size: int) -> None:
    left = size
    with path.open("xb") as out:
        while left:
            block = stream.read(min(CHUNK, left))
            need(bool(block), "archive_broken")
            out.write(block)
            left -= len(block)


def unpack(name: str, finished: bool = False) -> Json:
    """One pass over the archive. Names inside it are never used as paths here."""
    folder, archive = allowed(name, finished, int(known(name).bytes * GROWTH))
    source = folder / archive.name
    need(source.is_file(), "archive_missing")
    need(source.stat().st_size == archive.bytes, "archive_size_differs")
    need(independent.digest(source, "md5") == archive.md5, "archive_digest_differs")
    need(not (folder / "packets").exists() and not (folder / "labels").exists(), "already_unpacked")
    work = folder / "unpacking"
    if work.exists():  # this program's own rest of a try that broke off
        shutil.rmtree(work)
    work.mkdir()
    total, names = 0, list[str]()
    found: list[tuple[str, str, Path]] = []
    try:
        with tarfile.open(source, "r|bz2") as tar:
            for kind, member in wanted(tar, names):
                total += member.size
                need(len(found) < MOST_FILES and member.size <= independent.MAX_FILE
                     and total <= MOST_GROWTH * archive.bytes, "archive_too_large")  # fmt: skip
                need(free(folder) - member.size >= RESERVE, "disk_reserve")
                need(not recorder_runs(), "a_recorder_is_running")
                stream = tar.extractfile(member)
                need(stream is not None, "archive_member_unsafe")
                place = work / f"{len(found)}.{kind}"
                copy(stream, place, member.size)  # type: ignore[arg-type]
                found.append((member.name.replace("\\", "/"), kind, place))
    except (tarfile.TarError, EOFError, OSError) as exc:
        raise Unfit("archive_broken") from exc
    finally:  # what the publisher packed, for a person to read when the two names do not fit
        (folder / "icindekiler.txt").write_text("\n".join(names) + "\n", "utf-8")
    found.sort()  # the days are in the paths, so their order is the order of time
    packets = [p for _, kind, p in found if kind == "packets"]
    labels = [p for _, kind, p in found if kind == "labels"]
    need(bool(packets), "archive_without_packets")
    need(bool(labels), "archive_without_labels")
    for part in ("packets", "labels"):
        (work / part).mkdir()
    for i, path in enumerate(packets, 1):
        path.rename(work / "packets" / f"{i:02}.pcap")
    with (work / "labels" / "conn.log.labeled").open("xb") as out:
        for path in labels:  # each begins with its own header, which the reader accepts
            with path.open("rb") as stream_:
                shutil.copyfileobj(stream_, out, CHUNK)
            out.write(b"\n")
            path.unlink()
    for part in ("packets", "labels"):
        (work / part).rename(folder / part)
    work.rmdir()
    return {"packetFiles": len(packets), "labelFiles": len(labels), "bytes": total}


def declare(name: str, reader: str) -> Json:
    """``source.json`` from what lies there. What nobody knows yet is written as unknown."""
    archive, folder = known(name), independent.store() / name
    path = folder / "source.json"
    need(not path.exists(), "already_declared")
    need(bool(reader.strip()), "licence_not_read")
    rows = {r["name"]: r for r in independent.pins(name)}
    label = rows.get("labels/conn.log.labeled")
    need(label is not None and archive.name in rows, "file_missing")
    told = {
        "schema": independent.SCHEMA, "id": name, "title": f"CTU-SME-11 (1.0.0), {archive.device}",
        "publisher": "Bendl, Š., Valeros, V., Garcia, S. (2023), Stratosphere Laboratory, "
                     "CTU Prague; Zenodo",
        "url": "https://doi.org/10.5281/zenodo.7958259", "accessed": date.today().isoformat(),
        "licence": LICENCE, "licenceReadBy": reader.strip(),
        "publisherFamilies": ["ctu-sme-11"], "seenInDevelopment": False, "vantage": "unknown",
        "host": archive.host,
        "files": [{k: r[k] for k in ("name", "bytes", "sha256")} for n, r in sorted(rows.items())
                  if n.startswith("packets/")],
        "labels": {"kind": "zeek", "file": "labels/conn.log.labeled",
                   "bytes": label["bytes"], "sha256": label["sha256"],  # type: ignore[index]
                   "offsetSeconds": 0},
        "archive": {"name": archive.name, "bytes": archive.bytes, "md5": archive.md5},
    }  # fmt: skip
    path.write_text(json.dumps(told, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    independent.about(folder)
    return {"written": path.name, "next": f"python -m research.ai.independent check {name}"}


def listed() -> list[Json]:
    return [{"id": k, "GB": round(a.bytes / 1e9, 2), "approved": a.approved}
            for k, a in SOURCES.items()]  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    words = [a for a in arguments if a != "--recording-finished"]
    finished = len(words) != len(arguments)
    try:
        match words:
            case ["list"]:
                told: Any = listed()
            case ["ready", name]:
                told = ready(name)
            case ["download", name]:
                told = download(name, finished)
            case ["unpack", name]:
                told = unpack(name, finished)
            case ["declare", name, reader]:
                told = declare(name, reader)
            case _:
                raise SystemExit(__doc__)
        print(json.dumps(told, indent=1, ensure_ascii=False))
    except Unfit as why:
        raise SystemExit(f"REFUSED: {why}") from why


if __name__ == "__main__":
    main(sys.argv[1:])
