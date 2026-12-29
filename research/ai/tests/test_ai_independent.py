"""MASTER-13. The adapter for a labelled source, on invented traffic with invented labels."""

import hashlib
import json
import re

import pytest

from research.ai import deviation_check as check
from research.ai import deviation_data as data
from research.ai import external, independent_eval, iot23, sensor
from research.ai import independent as own

NAME, SECONDS = "invented-source", 1800
HEAD = [
    "ts", "uid", "id.orig_h", "id.orig_p", "id.resp_h", "id.resp_p", "proto", "service",
    "duration", "orig_bytes", "label", "detailedlabel",
]  # fmt: skip


def traffic():
    rows = check.ordinary(3, SECONDS)  # its frames end behind the headers; a capture's do not
    return [
        (at, wire, frame + bytes(max(0, min(wire, 128) - len(frame)))) for at, wire, frame in rows
    ]


def flow_lines(rows, bad_from, skip=()):
    """One labelled flow for every pair of ends, malicious when it begins after ``bad_from``."""
    decode, seen = sensor.capture_module().endpoints, {}
    for stamp, wire, frame in rows:
        h = decode(frame, wire)
        if h is None or h.protocol not in ("TCP", "UDP"):
            continue
        key = iot23.flow_key(h.protocol.lower(), h.src, h.sport, h.dst, h.dport)
        seen.setdefault(key, [stamp, stamp, h])[1] = stamp
    yield "#separator \\x09"
    yield "\t".join(["#fields", *HEAD])
    for i, (begin, end, h) in enumerate(seen.values()):
        if i in skip:
            continue
        label = "Malicious" if begin >= bad_from else "Benign"
        ends = (h.src, h.sport, h.dst, h.dport, h.protocol.lower())
        row = (begin, f"C{i}", *ends, "-", end - begin, "-", label, "x")
        yield "\t".join(map(str, row))


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(own, "store", lambda: tmp_path)
    folder = tmp_path / NAME
    (folder / "packets").mkdir(parents=True)
    (folder / "labels").mkdir()
    rows = traffic()
    data.pcap(folder / "packets" / "one.pcap", rows)

    def write(lines=None, **change):
        text = "\n".join(lines or flow_lines(rows, rows[0][0] + SECONDS / 2)) + "\n"
        path = folder / "labels" / "conn.log.labeled"
        path.write_text(text, encoding="utf-8", newline="\n")
        told = own.EXAMPLE | {
            "id": NAME, "title": "Invented", "publisher": "nobody", "accessed": "2026-12-26",
            "licenceReadBy": "test", "publisherFamilies": ["invented"],
            "host": check.SYNTHETIC_HOST,
            "files": [pin(folder / "packets" / "one.pcap", name="packets/one.pcap")],
            "labels": pin(path, file="labels/conn.log.labeled")
            | {"kind": "zeek", "offsetSeconds": 0},
        } | change  # fmt: skip
        (folder / "source.json").write_text(json.dumps(told), encoding="utf-8")
        return folder

    return write


def pin(path, **more):
    raw = path.read_bytes()
    return more | {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def test_labels_meet_packets_and_windows_fit_the_models(source):
    folder = source()
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    found = own.check(NAME)
    assert found["packetsWithALabel"] == 1.0
    assert found["usable"] > 100
    assert found["usableByLabel"]["benign"] > 30
    assert found["usableByLabel"]["malicious"] > 30
    # half an hour is too short to train on, and that is what it says
    assert found["verdict"] == "NOT_USABLE"
    assert found["problems"] == ["too_little_benign_time_to_train"]
    assert {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()} == before
    said = json.dumps(found)
    assert check.SYNTHETIC_HOST not in said
    assert not re.search(r"\d+\.\d+\.\d+\.\d+", said)


def test_the_rows_are_those_of_the_models_and_carry_no_hint(source):
    folder = source()
    told = own.about(folder)
    rows = list(own.windows(folder, told, own.digests(folder, told), own.Counter()))
    assert set(rows[0]) == {"start", "values", "missing", "quality", "label"}
    usable, _ = own.method.judge(rows)
    assert {len(values) for _, values in usable} == {22}


def test_a_flow_without_a_label_never_becomes_benign(source):
    source(lines=list(flow_lines(traffic(), float("inf"), skip=set(range(0, 10_000, 2)))))
    found = own.check(NAME)
    assert found["packetsWithALabel"] < 0.9
    assert "labels_do_not_meet_the_packets" in found["problems"]
    assert found["usableByLabel"].get("unknown", 0) > 0


def test_a_written_timeline_labels_the_whole_computer(source):
    begin = traffic()[0][0]
    spans = [{"from": begin - 1, "to": begin + 600, "label": "benign"},
             {"from": begin + 900, "to": begin + SECONDS, "label": "malicious"}]  # fmt: skip
    source(labels={"kind": "spans", "source": "x", "offsetSeconds": 0, "spans": spans})
    found = own.check(NAME)["usableByLabel"]
    assert found["malicious"] > found["unknown"] > 0  # five minutes nobody spoke about


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"seenInDevelopment": True}, "already_used"),
        ({"publisherFamilies": ["CICIDS2017"]}, "already_used"),
        ({"title": "IoT-23 part"}, "already_used"),
        ({"licenceReadBy": own.EXAMPLE["licenceReadBy"]}, "licence_not_read"),
        ({"accessed": "YYYY-MM-DD"}, "access_date_missing"),
        ({"url": "http://mirror.example"}, "official_url_missing"),
        ({"host": "the laptop"}, "host_invalid"),
        ({"extra": 1}, "source_json_fields"),
        ({"files": [{"name": "../x.pcap", "bytes": 1, "sha256": "0"}]}, "file_outside_the_source"),
        ({"files": []}, "file_missing"),
    ],
)
def test_a_source_that_may_not_be_used_is_refused_with_a_code(source, change, code):
    source(**change)
    with pytest.raises(own.Unfit, match=code):
        own.check(NAME)


def test_a_changed_file_is_refused(source):
    folder = source()
    path = folder / "packets" / "one.pcap"
    raw = bytearray(path.read_bytes())
    raw[-1] ^= 1
    path.write_bytes(raw)
    with pytest.raises(own.Unfit, match="file_digest_differs"):
        own.check(NAME)


@pytest.mark.parametrize(
    ("lines", "code"),
    [
        (["1\t2\t3"], "labels_header_missing"),
        (["#fields\tts\tuid"], "labels_columns_missing"),
        (["\t".join(["#fields", *HEAD]), "1\t2"], "labels_row_unreadable"),
    ],
)
def test_labels_in_another_form_are_refused(source, lines, code):
    source(lines=lines)
    with pytest.raises(own.Unfit, match=code):
        own.check(NAME)


def test_columns_are_found_by_name_and_unknown_words_stay_unknown():
    order = [*reversed(HEAD)]
    cell = dict.fromkeys(HEAD, "-") | {
        "ts": "5", "id.orig_h": "10.0.0.1", "id.orig_p": "1", "id.resp_h": "10.0.0.2",
        "id.resp_p": "2", "proto": "tcp", "duration": "3", "label": "Background"}  # fmt: skip
    lines = ["\t".join(["#fields", *order]), "\t".join(cell[n] for n in order)]
    known = iot23.FlowLabels(own.zeek(lines))
    assert dict(known.census) == {"unknown": 1}
    key = iot23.flow_key("tcp", *(own.ip_address("10.0.0.1"), 1, own.ip_address("10.0.0.2"), 2))
    assert known.find(key, 6.0) == "unknown"


@pytest.mark.parametrize("shift", [0, 3600, -7200])
def test_a_constant_shift_of_the_clocks_is_told_and_never_applied(source, shift):
    rows = traffic()
    moved = [(at + shift, wire, frame) for at, wire, frame in rows]  # the labels' own clock
    lines = list(flow_lines(moved, moved[0][0] + SECONDS / 2))
    source(lines=lines)
    found = own.check(NAME)
    assert found["clock"]["shiftSeconds"] == pytest.approx(-shift, abs=0.01)
    told = "labels_and_packets_on_different_clocks" in found["problems"]
    assert told is (shift != 0)
    assert (found["packetsWithALabel"] == 1.0) is (shift == 0)
    source(lines=lines, labels=pin(own.store() / NAME / "labels" / "conn.log.labeled",
                                   file="labels/conn.log.labeled")
           | {"kind": "zeek", "offsetSeconds": shift})  # fmt: skip
    again = own.check(NAME)  # a person wrote the shift down: now both sides meet
    assert again["packetsWithALabel"] == 1.0
    assert again["clock"]["shiftSeconds"] == pytest.approx(0, abs=0.01)


def test_labelled_flows_without_packets_are_told(source):
    rows = traffic()
    lost = [(at, wire, frame.replace(b"\x0a\x09\x00\x01", b"\x0a\x09\x00\x02"))
            for at, wire, frame in rows]  # fmt: skip
    extra = [line for line in flow_lines(lost, float("inf")) if "10.9.0.2" in line]
    source(lines=[*flow_lines(rows, rows[0][0] + SECONDS / 2), *extra])
    found = own.check(NAME)
    assert len(extra) > 100
    assert "labelled_flows_without_packets" in found["problems"]


def test_the_publishers_own_digest_is_checked_beside_ours(source):
    folder = source()
    (folder / "download.tar").write_bytes(b"as published")
    told = {p["name"]: p for p in own.pins(NAME)}["download.tar"]
    archive = {k: told[k] for k in ("name", "bytes", "md5")}
    source(archive=archive)
    assert own.check(NAME)["packetsWithALabel"] == 1.0
    source(archive=archive | {"md5": "0" * 32})
    with pytest.raises(own.Unfit, match="archive_digest_differs"):
        own.check(NAME)


def test_preparing_replays_the_rules_and_tells_neither_alerts_nor_addresses(
    source, tmp_path, monkeypatch
):
    monkeypatch.setattr(external, "ROOT", tmp_path)
    monkeypatch.setattr(independent_eval.iot23, "store", lambda: tmp_path / "none")
    monkeypatch.setattr(own, "store", lambda: tmp_path / "independent")
    (tmp_path / "independent").mkdir()
    source().rename(tmp_path / "independent" / NAME)
    told = independent_eval.prepare(NAME)
    kept = independent_eval.prepared(NAME)
    assert told["ruleErrors"] == 0
    assert "signals" not in json.dumps(told)
    assert "alert" not in json.dumps(told)
    assert kept["rows"][0][0] == 0
    assert not re.search(r"\d+\.\d+\.\d+\.\d+", json.dumps(kept))
    rows = independent_eval.rows_of(kept)
    assert {r.label for r in rows} == {"benign", "malicious"}
    assert {r.kind for r in rows if r.label == "malicious"} == {"x"}
    again = independent_eval.prepare(NAME)
    assert (again, independent_eval.prepared(NAME)) == (told, kept)
