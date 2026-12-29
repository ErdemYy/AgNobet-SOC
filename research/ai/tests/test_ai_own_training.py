"""MASTER-09. The tool for own recordings, on invented traffic only."""

import json
import os
import re
import time

import pytest

from research.ai import deviation2 as method
from research.ai import deviation_check as check
from research.ai import deviation_data as data
from research.ai import deviation_mix as mix
from research.ai import own_training as own

HOST = check.SYNTHETIC_HOST
SCRIPT = method.first.ROOT / "scripts" / "kendi_kaydim.ps1"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(own, "recordings", lambda: tmp_path / "raw")
    monkeypatch.setattr(own, "store", lambda: tmp_path / "kept")
    monkeypatch.setattr(own, "starts", lambda *_: [])  # the malware files are not in the project
    return tmp_path


def recording(home, name, seconds=900, *, seed=3, own_network=True, age=3600):
    run = home / "raw" / name
    run.mkdir(parents=True)
    note = {"ownComputer": True, "ownNetwork": own_network, "address": HOST}
    (run / own.NOTE).write_text(json.dumps(note), encoding="utf-8-sig")
    rows = list(check.ordinary(seed, seconds))
    for i, part in enumerate((rows[: len(rows) // 2], rows[len(rows) // 2 :])):
        path = run / f"kayit_0000{i + 1}.pcap"
        data.pcap(path, part)
        os.utime(path, (time.time() - age,) * 2)
    return run


def test_two_files_of_one_recording_are_one_stream_and_only_numbers_stay(home):
    run = recording(home, "20261226-090000")
    out = own.prepare_all()
    assert (len(out["prepared"]), out["stillRecording"], out["unusable"]) == (1, 0, [])
    about = out["prepared"][0]
    rows = own.load(about["id"], "windows")
    whole = own.windows(check.ordinary(3, 900), HOST)
    assert [r["values"] for r in rows] == [r["values"] for r in whole]
    text = json.dumps(rows) + json.dumps(about)
    for word in ("10.9.0", "203.0.113", "kayit", "20261226", str(int(check.START))[:6]):
        assert word not in text
    assert rows[0]["start"] == 0
    assert own.prepare_all()["prepared"] == []  # each recording once
    assert own.purge("raw") == 1
    assert not run.exists()
    assert len(own.entries()) == 1


def test_a_running_recording_waits_and_one_without_the_statement_is_refused(home):
    recording(home, "20261226-090000", age=0)
    recording(home, "20261227-090000", own_network=False)
    out = own.prepare_all()
    assert out["stillRecording"] == 1
    assert out["prepared"] == []
    assert "your own" in out["unusable"][0]
    assert own.purge("raw") == 0  # nothing unread is ever deleted


def test_a_last_packet_cut_off_is_let_go_but_damage_inside_is_not(home):
    run = recording(home, "20261226-090000")
    last = own.files(run)[-1]
    raw = last.read_bytes()
    count = sum(1 for _ in own.packets(own.files(run)))
    last.write_bytes(raw[:-5])
    assert sum(1 for _ in own.packets(own.files(run))) == count - 1
    last.write_bytes(raw[:32] + b"\xff\xff\xff\xff" + raw[36:])  # an impossible packet size
    with pytest.raises(own.sensor.capture_module().CaptureError):
        list(own.packets(own.files(run)))


def test_parts_are_half_hours_and_a_short_rest_joins_the_last_one():
    rows = [(10 * i, []) for i in range(6 * 60)]
    assert [len(p) for p in own.halves(rows, 3600)] == [180, 180]
    assert [len(p) for p in own.halves(rows[:210], 2100)] == [210]
    assert [len(p) for p in own.halves(rows[:250], 2500)] == [180, 70]


def test_segments_leave_room_for_history_and_infection():
    assert own.starts(0, 2699) == []
    assert own.starts(0, 2700) == [900]
    found = own.starts(0, 6 * 3600)
    assert len(found) == own.SEGMENTS
    assert (found[0], found[-1]) == (mix.BEFORE, 6 * 3600 - mix.LASTS)


def test_busy_recordings_use_fewer_processes(tmp_path):
    path = tmp_path / "kayit_00001.pcap"
    path.write_bytes(b"\0" * 800_000)
    assert own.workers([path], 3600) == own.SEGMENTS
    assert own.workers([path], 1) == 1


def test_only_a_later_day_gets_mixtures(home, monkeypatch):
    asked = []
    monkeypatch.setattr(own, "starts", lambda *span: asked.append(span) or [])
    recording(home, "20261226-090000")
    recording(home, "20261226-150000", seed=4)
    assert len(own.prepare_all()["prepared"]) == 2
    assert asked == []
    recording(home, "20261227-090000", seed=5)
    assert len(own.prepare_all()["prepared"]) == 1
    assert len(asked) == 1


def entry(home, name, day, rows, mixtures=()):
    folder = home / "kept" / name
    folder.mkdir(parents=True)
    seconds = rows[-1]["start"] + 10
    about = {"schema": own.SCHEMA, "id": name, "day": day, "createdAt": day, "seconds": seconds,
             "usable": len(method.judge(rows)[0]), "deleteAfter": time.time() + 999}  # fmt: skip
    (folder / "source.json").write_text(json.dumps(about), encoding="utf-8")
    for kind, content in (("windows", rows), ("mixtures", list(mixtures))):
        with own.gzip.open(folder / f"{kind}.json.gz", "wt", encoding="utf-8") as out:
            json.dump(content, out)


@pytest.fixture(scope="module")
def rows():
    return own.windows(check.ordinary(5, 4 * 3600), HOST)


def test_the_last_day_never_trains(home, rows, monkeypatch):
    entry(home, "aa", 1, rows[: len(rows) // 2])
    entry(home, "bb", 1, rows[len(rows) // 2 :])
    assert own.train()["status"] == "TRAINED_NOT_TESTED"  # one day: nothing to test with
    entry(home, "cc", 2, rows[:500])
    seen = []

    def forest(values):
        seen.append(len(values))
        return lambda x: [0.0] * len(x)

    monkeypatch.setattr(method, "forest", forest)
    out = own.train()
    assert out["status"] == "TESTED"
    assert seen[0] == out["have"]["train"] == sum(e["usable"] for e in own.entries()[:2])
    assert out["shadow"] == "BLOCKED"
    assert (home / "kept" / "result.json").exists()


def test_too_little_traffic_trains_nothing(home, rows):
    entry(home, "aa", 1, rows[:700])
    out = own.train()
    assert out["status"] == "MORE_TRAINING_TRAFFIC_NEEDED"
    assert "threshold" not in out


def measured(share=0.01, hourly=1.0, noisy=0, missed=4):
    seen = {"hide_and_seek+0h": [missed, 4], "mirai+0h": [0, 4], "torii+0h": [4, 4]}
    return {"flaggedShare": share, "episodesPerHour": hourly, "cleanHalfHoursNoticed": [noisy, 8],
            "noticed": seen}  # fmt: skip


def test_decision_uses_the_limits_of_the_experiments():
    assert own.decide(measured())["result"] == "RESEARCH_CANDIDATE"
    for bad in ({"share": 0.021}, {"hourly": 2.1}, {"noisy": 1}, {"missed": 3}):
        assert own.decide(measured(**bad))["result"] == "REJECTED"
    assert own.decide(measured() | {"noticed": {}})["useful"] is False
    old = method.LIMITS
    assert {
        "flaggedShare": old["medianShare"], "episodesPerHour": old["medianEpisodesPerHour"],
        "cleanHalfHoursNoticed": old["controlNoticedShare"],
        "silentRuleNoticed": old["silentRuleNoticed"],
    } == own.LIMITS  # fmt: skip


def test_the_recorder_asks_first_and_takes_only_this_computers_packets():
    text = SCRIPT.read_text(encoding="utf-8-sig")
    code = "\n".join(line for line in text.splitlines() if not line.startswith("#"))
    assert code.index("Read-Host") < code.index("-FilePath $tool")
    assert code.count("$tool") == 3  # found, missing, started once
    assert "'ip and ether host '" in code
    assert re.search(r"'-p', .*'-F', 'pcap', '-s', '128', '-f', \S+\$filter", code)
    for limit in ('"files:$parts"', "Min(150,", "'duration:21600'", "'filesize:100000'", "6GB"):
        assert limit in code
    assert not re.search(r"Invoke-WebRequest|Invoke-RestMethod|Net\.WebClient|https?://", code)


SAID = (
    "Packets received/dropped on interface 'Wi-Fi': {}/{} (pcap:{}/dumpcap:0/flushed:0/ps_ifdrop:0)"
)


@pytest.mark.parametrize(
    ("log", "counts", "usable"),
    [
        (None, None, True),  # the first two days have no such record
        ("", None, False),  # the window was closed: nobody knows how many are missing
        (SAID.format(999_000, 1_000, 1_000), (999_000, 1_000), True),
        (SAID.format(998_999, 1_001, 1_001), (998_999, 1_001), False),
        (SAID.format(5_000_000, 0, 0), (5_000_000, 0), True),
    ],
)
def test_a_recording_that_misses_packets_or_does_not_say_is_not_used(home, log, counts, usable):
    run = recording(home, "20261226-090000")
    if log is not None:
        (run / own.LOG).write_text(log, encoding="utf-8")
    assert own.loss(run) == counts
    assert own.whole(run) is usable
    out = own.prepare_all()
    assert len(out["prepared"]) == usable
    if usable:
        assert out["prepared"][0]["packetsReceivedAndDropped"] == counts
    else:
        assert "packets are missing" in out["unusable"][0]


def test_mixtures_read_only_the_files_of_their_time_and_stay_the_same(home, monkeypatch):
    """The same windows as with all packets of the 45 minutes held in memory."""
    run = home / "raw" / "20261227-090000"
    run.mkdir(parents=True)
    rows = list(check.ordinary(5, 5400))
    for i in range(6):
        data.pcap(run / f"kayit_{i + 1:05}.pcap",
                  [r for r in rows if i * 900 <= r[0] - rows[0][0] < (i + 1) * 900])  # fmt: skip
    paths, start = own.files(run), int(rows[0][0]) + 2700
    low, high = start - mix.BEFORE, start + mix.LASTS
    seen = own.near(paths, low, high)
    assert 1 < len(seen) < len(paths)
    held = [r for r in own.packets(paths) if low <= r[0] < high]
    assert [r for r in own.packets(seen) if low <= r[0] < high] == held

    def laid(_family, later, _host, at):
        return iter([(at + 5.0 + later / 1000, r[1], r[2]) for r in rows[:50]])

    monkeypatch.setattr(own, "laid", laid)
    cases = own.mixtures((paths, HOST, start))
    assert len(cases) == len(mix.FAMILIES) * len(mix.LATER)
    for case in cases:
        whole = own.heapq.merge(held, laid("", case["later"], HOST, start), key=lambda r: r[0])
        assert case["windows"] == own.windows(whole, HOST)
