"""MASTER-14B. Bringing an archive here: on tiny invented archives, without a network."""

import hashlib
import io
import json
import tarfile
from types import SimpleNamespace

import pytest

from research.ai import independent
from research.ai import independent_fetch as fetch
from research.ai.independent import Unfit

NAME, DAY = "ctu-sme-11-win7ad-1", "CTU-SME-11_X/2023-02-2"
HEAD = "#fields\tts\tid.orig_h\tid.orig_p\tid.resp_h\tid.resp_p\tproto\tduration\tlabel\n"


def packed(files, links=()):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:bz2") as tar:
        for name, body in files:
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
        for name, target in links:
            info = tarfile.TarInfo(name)
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)
    return out.getvalue()


def ordinary():
    return [
        (DAY + "1/zeek/conn.log.labeled", (HEAD + "second\n").encode()),
        (DAY + "1/raw/b.pcap", b"later"),
        (DAY + "0/raw/a.pcap", b"earlier"),
        (DAY + "0/zeek/conn.log.labeled", (HEAD + "first\n").encode()),
        (DAY + "0/zeek/dns.log", b"not wanted"),
        (DAY + "0/artifacts/run-me.exe", b"never written"),
    ]


class Answer(io.BytesIO):
    status = 200


@pytest.fixture
def place(tmp_path, monkeypatch):
    """A computer with room, no recorder, and an approved archive of our own making."""
    monkeypatch.setattr(independent, "store", lambda: tmp_path)
    monkeypatch.setattr(fetch, "recorder_runs", lambda: False)
    monkeypatch.setattr(fetch, "free", lambda _: 10**12)

    def make(raw=None, approved=True, **change):
        raw = packed(ordinary()) if raw is None else raw
        facts = {"bytes": len(raw), "md5": hashlib.md5(raw).hexdigest()} | change  # noqa: S324
        archive = fetch.Archive("X", facts["bytes"], facts["md5"], "192.168.1.108", approved)
        monkeypatch.setitem(fetch.SOURCES, NAME, archive)
        return raw, tmp_path / NAME, archive

    return make


def server(raw, seen=None, ranges=True, cut=None):
    def answer(url, begin):
        if seen is not None:
            seen.append((url, begin))
        body = Answer(raw[begin if ranges else 0 :][:cut])
        body.status = 206 if begin and ranges else 200
        return body

    return answer


def refused(code, job, *args):
    with pytest.raises(Unfit) as why:
        job(*args)
    assert str(why.value) == code


# -------------------------------------------------------------------------- when nothing may begin
@pytest.mark.parametrize("job", [fetch.download, fetch.unpack])
def test_nothing_begins_without_every_permission(place, monkeypatch, job):
    place(approved=False)
    refused("archive_not_approved_by_the_user", job, NAME, True)
    place()
    refused("say_recording_finished_only_after_the_user_did", job, NAME, False)
    monkeypatch.setattr(fetch, "recorder_runs", lambda: True)
    refused("a_recorder_is_running", job, NAME, True)
    monkeypatch.setattr(fetch, "recorder_runs", lambda: False)
    monkeypatch.setattr(fetch, "free", lambda _: fetch.RESERVE)
    refused("disk_reserve", job, NAME, True)
    refused("source_not_known", job, "something-else", True)


def test_only_the_two_archives_the_user_approved_are_open():
    assert [k for k, a in fetch.SOURCES.items() if a.approved] == [
        "ctu-sme-11-win7ad-1", "ctu-sme-11-win7full-1"]  # fmt: skip
    assert sum(a.bytes for a in fetch.SOURCES.values() if a.approved) == 6_913_417_985
    assert all(len(a.md5) == 32 for a in fetch.SOURCES.values())


# ------------------------------------------------------------------------------------- the download
def test_a_download_is_named_only_when_it_is_the_publishers(place):
    raw, folder, archive = place()
    seen = []
    told = fetch.download(NAME, True, server(raw, seen))
    assert told["md5"] == "matches"
    assert (folder / archive.name).read_bytes() == raw
    assert seen == [(f"{fetch.RECORD}/files/{archive.name}?download=1", 0)]
    credit = (folder / "KAYNAK.txt").read_text("utf-8")
    for part in ("Bendl", "10.5281/zenodo.7958259", "licenses/by/4.0", "Changes:", "not endorse"):
        assert part in credit
    refused("already_downloaded", fetch.download, NAME, True, server(raw))


@pytest.mark.parametrize("ranges", [True, False])
def test_a_download_goes_on_where_it_broke_off(place, ranges):
    raw, folder, archive = place()
    refused("download_broke_off", fetch.download, NAME, True, server(raw, cut=40))
    assert not (folder / archive.name).exists()
    seen = []
    fetch.download(NAME, True, server(raw, seen, ranges))
    assert seen[0][1] == 40
    assert (folder / archive.name).read_bytes() == raw


def test_a_wrong_or_longer_file_is_never_used(place):
    raw, folder, archive = place(md5="0" * 32)
    refused("archive_digest_differs", fetch.download, NAME, True, server(raw))
    assert not (folder / archive.name).exists()
    assert not (folder / (archive.name + ".part")).exists()  # and not continued either
    raw, _, _ = place()
    refused("archive_size_differs", fetch.download, NAME, True, server(raw + b"more"))


def test_a_large_file_comes_over_three_lines_and_is_whole(place, monkeypatch):
    monkeypatch.setattr(fetch, "LARGE", 10)
    raw, folder, archive = place()
    seen = []
    refused("download_broke_off", fetch.download, NAME, True, server(raw, seen, cut=9))
    third = len(raw) // 3
    assert sorted(b for _, b in seen) == [0, third, len(raw) * 2 // 3]
    assert not (folder / archive.name).exists()
    again = []
    fetch.download(NAME, True, server(raw, again))
    assert sorted(b for _, b in again) == [9, third + 9, len(raw) * 2 // 3 + 9]
    assert (folder / archive.name).read_bytes() == raw
    assert sorted(p.name for p in folder.iterdir()) == sorted([archive.name, "KAYNAK.txt"])


def test_a_line_that_breaks_is_taken_up_and_a_refusal_is_not(place, monkeypatch):
    monkeypatch.setattr(fetch, "PAUSE", 0)
    raw, folder, archive = place()
    seen, whole = [], server(raw)

    class Broken(Answer):
        status = 200

        def read(self, size=-1):
            block = super().read(7)
            if not block:
                raise TimeoutError
            return block

    def answer(url, begin):
        seen.append(begin)
        return Broken(raw[:21]) if len(seen) == 1 else whole(url, begin)

    fetch.download(NAME, True, answer)
    assert seen == [0, 21]
    assert (folder / archive.name).read_bytes() == raw
    monkeypatch.setattr(fetch, "TRIES", 2)
    place(raw + b"other")
    seen.clear()

    def never(url, begin):
        seen.append(begin)
        raise ConnectionError

    (folder / archive.name).unlink()
    with pytest.raises(ConnectionError):
        fetch.download(NAME, True, never)
    assert seen == [0, 0, 0]
    seen.clear()
    refused("archive_size_differs", fetch.download, NAME, True, server(raw + b"others", seen))
    assert len(seen) == 1


def test_a_joining_that_broke_off_goes_on(place, monkeypatch):
    monkeypatch.setattr(fetch, "LARGE", 10)
    raw, folder, archive = place()
    folder.mkdir()
    ends = [len(raw) // 3, len(raw) * 2 // 3, len(raw)]
    part = folder / (archive.name + ".part")
    part.write_bytes(raw[: ends[0] + 5])  # five bytes of the second piece are already there
    part.with_name(part.name + "2").write_bytes(raw[ends[0] : ends[1]])
    part.with_name(part.name + "3").write_bytes(raw[ends[1] :])
    seen = []
    fetch.download(NAME, True, server(raw, seen))
    assert seen == []
    assert (folder / archive.name).read_bytes() == raw


def test_three_lines_accept_neither_another_file_nor_a_server_that_begins_again(place, monkeypatch):
    monkeypatch.setattr(fetch, "LARGE", 10)
    raw, folder, archive = place(md5="0" * 32)
    refused("archive_digest_differs", fetch.download, NAME, True, server(raw))
    assert [p.suffix for p in folder.iterdir()] == [".bad"]
    raw, _, _ = place()
    refused("archive_size_differs", fetch.download, NAME, True, server(raw + b"more"))
    refused("server_cannot_go_on", fetch.download, NAME, True, server(raw, ranges=False))
    assert not (folder / archive.name).exists()


def test_an_answer_from_elsewhere_is_closed_unread(monkeypatch):
    for url, fine in (("https://zenodo.org/x", True), ("http://zenodo.org/x", False),
                      ("https://zenodo.org.example/x", False)):  # fmt: skip
        answer = SimpleNamespace(geturl=lambda u=url: u, close=lambda: None)
        sent = []
        monkeypatch.setattr(fetch.urllib.request, "urlopen",
                            lambda r, timeout, a=answer, s=sent: s.append(r) or a)  # fmt: skip
        if fine:
            assert fetch.opened("https://zenodo.org/x", 7) is answer
            assert sent[0].get_header("Range") == "bytes=7-"
            assert sent[0].get_header("User-agent") == "python-urllib"
        else:
            refused("download_left_the_publisher", fetch.opened, "https://zenodo.org/x", 0)


# --------------------------------------------------------------------------------------- unpacking
def stored(place, raw):
    raw, folder, archive = place(raw)
    folder.mkdir(exist_ok=True)
    (folder / archive.name).write_bytes(raw)
    return folder


def test_only_packets_and_labels_leave_the_archive_in_the_order_of_the_days(place):
    folder = stored(place, packed(ordinary()))
    assert fetch.unpack(NAME, True)["packetFiles"] == 2
    assert [p.read_bytes() for p in sorted((folder / "packets").iterdir())] == [
        b"earlier", b"later"]  # fmt: skip
    joined = (folder / "labels" / "conn.log.labeled").read_text("utf-8")
    assert joined.index("first") < joined.index("second")
    assert joined.count("#fields") == 2
    there = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    assert there == {"packets/01.pcap", "packets/02.pcap", "labels/conn.log.labeled",
                     "icindekiler.txt", fetch.SOURCES[NAME].name}  # fmt: skip
    refused("already_unpacked", fetch.unpack, NAME, True)


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        (packed([("../raw/a.pcap", b"x")]), "archive_member_unsafe"),
        (packed([("/raw/a.pcap", b"x")]), "archive_member_unsafe"),
        (packed([("C:/raw/a.pcap", b"x")]), "archive_member_unsafe"),
        (packed([], [("d/raw/a.pcap", "C:/Windows/win.ini")]), "archive_member_unsafe"),
        (packed([("d/raw/a.pcap", b"\0" * 200_000)]), "archive_too_large"),
        (packed([("d/zeek/conn.log.labeled", b"x")]), "archive_without_packets"),
        (packed([("d/raw/a.pcap", b"x")]), "archive_without_labels"),
        (packed(ordinary())[:-30], "archive_broken"),
        (b"no archive at all", "archive_broken"),
    ],
)
def test_an_odd_archive_leaves_nothing_usable(place, raw, code):
    folder = stored(place, raw)
    refused(code, fetch.unpack, NAME, True)
    assert not (folder / "packets").exists()
    assert not (folder / "labels").exists()
    assert [p.name for p in folder.parent.iterdir()] == [NAME]


def test_a_try_that_broke_off_can_be_repeated(place, monkeypatch):
    folder = stored(place, packed(ordinary()))
    asked = iter([False, True])
    monkeypatch.setattr(fetch, "recorder_runs", lambda: next(asked, False))
    refused("a_recorder_is_running", fetch.unpack, NAME, True)
    assert fetch.unpack(NAME, True)["labelFiles"] == 2
    assert not (folder / "unpacking").exists()


def test_the_declaration_is_what_the_check_accepts_and_names_the_authors(place):
    folder = stored(place, packed(ordinary()))
    fetch.unpack(NAME, True)
    refused("licence_not_read", fetch.declare, NAME, " ")
    fetch.declare(NAME, "the user")
    told = json.loads((folder / "source.json").read_text("utf-8"))
    assert [f["name"] for f in told["files"]] == ["packets/01.pcap", "packets/02.pcap"]
    assert "Bendl" in told["publisher"]
    assert "licenses/by/4.0" in told["licence"]
    assert told["vantage"] == "unknown"  # nobody has seen it yet
    assert len(independent.digests(folder, independent.about(folder))) == 2
    refused("already_declared", fetch.declare, NAME, "the user")
