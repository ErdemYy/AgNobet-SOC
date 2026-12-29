"""MASTER-14. The third day's counter and its first look, on invented traffic only."""
# ruff: noqa: RUF001 - what is shown is Turkish

import json
import sys
import threading
import time

import pytest

from research.ai import deviation_check as check
from research.ai import deviation_data as data
from research.ai import own_day as day
from research.ai import own_second as second
from research.ai import own_three as three
from research.ai import own_training as own
from research.ai.tests.test_ai_own_three import windows

HOST = check.SYNTHETIC_HOST


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(own, "recordings", lambda: tmp_path / "raw")
    monkeypatch.setattr(own, "store", lambda: tmp_path / "kept")
    return tmp_path


def run_folder(home, name="20261228-090000"):
    run = home / "raw" / name
    run.mkdir(parents=True)
    note = {"ownComputer": True, "ownNetwork": True, "address": HOST}
    (run / own.NOTE).write_text(json.dumps(note), encoding="utf-8-sig")
    return run


def whole(run, seconds, *, seed=3, parts=3):
    rows = list(check.ordinary(seed, seconds))
    size = len(rows) // parts + 1
    for i in range(parts):
        data.pcap(run / f"kayit_{i + 1:05}.pcap", rows[i * size : (i + 1) * size])
    return rows


def as_measured(rows):
    """The count ``own_three`` makes from the summary, with real, different scores."""
    zero = rows[0]["start"]
    usable, _ = day.method.judge([r | {"start": r["start"] - zero} for r in rows])
    scored = day.method.minute([t for t, _ in usable], [float(i % 7) for i in range(len(usable))])
    return len(three.valid(scored))


def test_a_finished_recording_is_counted_as_the_measurement_counts_it(home, monkeypatch):
    monkeypatch.setattr(three, "VALID_HALVES", 2)
    run = run_folder(home)
    rows = whole(run, 2 * 1800 + 600)
    said = []
    have = day.watch(run, lambda: False, said.append, lambda _: None)
    assert have == as_measured(own.windows(iter(rows), HOST)) == 2
    assert [s for s in said if "yarım saat: " in s] == ["1. yarım saat: geçerli",
                                                       "2. yarım saat: geçerli"]  # fmt: skip
    assert sum("Yeterli süre doldu" in s for s in said) == 1
    text = " ".join(said)
    for word in (HOST, "203.0.113", "puan", "eşik", "işaret"):
        assert word not in text


def test_a_file_still_being_written_is_read_to_its_last_byte_and_the_next_one_follows(home):
    """A writer that stops in the middle of a packet, at every place a packet can be cut."""
    run, spare = run_folder(home), home / "spare"
    spare.mkdir()
    rows = whole(spare, 400, parts=2)
    alive = threading.Event()
    alive.set()

    def write():
        for path in sorted(spare.iterdir()):
            raw = path.read_bytes()
            with (run / path.name).open("wb", buffering=0) as out:
                for at in range(0, len(raw), 1999):
                    out.write(raw[at : at + 1999])
                    if at % 7 == 0:
                        time.sleep(0.001)
        alive.clear()

    writer = threading.Thread(target=write)
    writer.start()
    got = list(day.follow(run, alive.is_set, lambda: time.sleep(0.002)))
    writer.join()
    assert got == list(own.packets(own.files(run)))
    assert len(got) == len(rows)


def test_a_recording_closed_in_the_middle_of_a_packet_ends_the_same_way(home):
    run = run_folder(home)
    whole(run, 300, parts=1)
    path = own.files(run)[0]
    path.write_bytes(path.read_bytes()[:-5])
    assert list(day.follow(run, lambda: False, lambda: None)) == list(own.packets([path]))


def test_time_without_usable_traffic_is_not_counted_and_is_told(home):
    run = run_folder(home)
    rows = [r for r in check.ordinary(3, 2 * 1800 + 60) if not 300 < r[0] - check.START < 1500]
    data.pcap(run / "kayit_00001.pcap", rows)
    said = []
    have = day.watch(run, lambda: False, said.append, lambda _: None)
    assert have == as_measured(own.windows(iter(rows), HOST)) == 1
    assert any("hiç paket gelmedi" in s for s in said)
    assert any(s.startswith("1. yarım saat: geçersiz") for s in said)
    assert any(s.startswith("9 yarım saat eksik") for s in said)


def test_a_clock_set_back_is_told_and_does_not_stop_the_other_parts(home, monkeypatch):
    run = run_folder(home)
    rows = list(check.ordinary(3, 300))
    data.pcap(run / "kayit_00001.pcap", rows)
    data.pcap(run / "kayit_00002.pcap", rows[: len(rows) // 2])  # goes back by five minutes
    said = []
    assert day.watch(run, lambda: False, said.append, lambda _: None) == 0
    assert any("geri alınan saat" in s for s in said)
    whole(run_folder(home, "20261228-150000"), 300)
    monkeypatch.setattr(own, "SETTLED", 0)
    out = own.prepare_all()
    assert (len(out["prepared"]), len(out["unusable"])) == (1, 1)


def test_parts_of_the_same_day_add_up_from_the_summary_or_from_the_recording(home, monkeypatch):
    first = run_folder(home, "20261228-090000")
    whole(first, 1800 + 60)
    run_folder(home, "20261227-090000")  # another day never counts
    later = run_folder(home, "20261228-150000")
    whole(later, 1800 + 60, seed=4)
    assert day.earlier(later) == 1
    monkeypatch.setattr(own, "SETTLED", 0)
    own.prepare_all()
    for path in own.files(first):
        path.unlink()  # only the summary is left
    assert day.earlier(later) == 1
    said = []
    assert day.watch(later, lambda: False, said.append, lambda _: None) == 2
    assert said[0].startswith("Bugünkü önceki kayıttan: 1")


@pytest.mark.parametrize(
    ("usable", "missing", "end"),
    [
        (range(0, 610, 10), 2, 2 * 1800),  # this half hour can still be one of them
        (range(400, 610, 10), 2, 3 * 1800),  # too much of it is lost already
        (range(0, 1610, 10), 1, 2 * 1800),  # it is valid already, so another one is needed
        (range(0, 610, 10), 0, 600),
    ],
)
def test_the_earliest_end_is_a_promise_that_can_be_kept(usable, missing, end):
    meter = day.Meter()
    meter.zero, meter.usable, meter.last = 0, list(usable), max(usable)
    assert meter.last + meter.left(missing) == end


def candidate(home, monkeypatch, *, end=30 * 86_400.0):
    monkeypatch.setattr(three, "frozen", lambda: (
        {"deleteAfter": end, "lastTrainingDay": 100}, None))  # fmt: skip
    monkeypatch.setattr(three, "new_day", lambda *_: ([], 0))
    (home / "kept" / "candidate").mkdir(parents=True)


def test_ready_names_every_obstacle(home, monkeypatch):
    assert "bekleyen model yok" in day.ready(0, 101, False)[1][0]
    candidate(home, monkeypatch)
    good, bad = day.ready(0, 101, False)
    assert (len(good), bad) == (2, [])
    assert "yeni bir gün değil" in day.ready(0, 100, False)[1][0]
    assert "dumpcap çalışıyor" in day.ready(0, 101, True)[1][0]
    end = 30 * 86_400
    assert day.ready(end - day.LONGEST - day.AFTERWARDS, 101, False)[1] == []
    assert "yetişmez" in day.ready(end - day.LONGEST - day.AFTERWARDS + 1, 101, False)[1][0]
    assert "süresi" in day.ready(end, 101, False)[1][0]
    monkeypatch.setattr(three, "new_day", lambda *_: ([], three.VALID_HALVES))
    assert "zaten hazır" in day.ready(0, 101, False)[1][0]
    (home / "kept" / "candidate" / "result.json").write_text("{}")
    assert "bir kez sınandı" in day.ready(0, 101, False)[1][0]


def test_the_counter_never_asks_for_a_score_and_writes_nothing(home, monkeypatch):
    def no(*_):
        raise AssertionError("the waiting model is not for this window")

    monkeypatch.setattr(three, "frozen", no)
    monkeypatch.setattr(three, "evaluate", no)
    run = run_folder(home)
    whole(run, 300)
    before = {p: p.stat().st_mtime_ns for p in home.rglob("*")}
    day.watch(run, lambda: False, lambda _: None, lambda _: None)
    assert {p: p.stat().st_mtime_ns for p in home.rglob("*")} == before


def recorder():
    return (day.method.first.ROOT / "scripts" / "kendi_kaydim.ps1").read_text("utf-8-sig")


def test_the_recorder_checks_and_rehearses_before_it_asks():
    text = recorder()
    asks = text.index("Read-Host")
    for limit in ("-lt 6GB", "$memory -lt 0.5 -or $promised -lt 0.3", "own_day rehearse",
                  "Win32_Battery", "*Tailscale*"):  # fmt: skip
        assert text.index(limit) < text.index("if ($Check)") < asks
    assert "if ($LASTEXITCODE -ne 0) { Stop-WithReason" in text


def test_the_buffer_outlasts_what_the_rehearsal_allows():
    """The settings that are rehearsed are the ones that record."""
    text = recorder()
    assert f"'-B', '{day.BUFFER}'" in text
    assert day.HIGH == 0x80
    assert "$recorder.PriorityClass = 'High'" in text
    held = day.BUFFER * 2**20 / (day.RATE * 200)  # 128 bytes of a packet and its bookkeeping
    assert held > 5 * day.BEHIND
    assert "'dumpcap.txt'" in text
    assert own.LOG == "dumpcap.txt"


@pytest.mark.parametrize("missing", [0, 144])
def test_the_rehearsal_counts_what_was_really_written(tmp_path, missing):
    """A stand-in for dumpcap; the project's guard keeps the real one out of the tests."""
    stub = tmp_path / "stub.py"
    stub.write_text(
        "import sys\n"
        "assert sys.argv[1:3] == ['-i', '-']\n"
        "raw = sys.stdin.buffer.read()\n"
        f"open(sys.argv[-1], 'wb').write(raw[:len(raw) - {missing}])\n"
    )
    behind, sent, written = day.rehearse(tmp_path, 1, [sys.executable, str(stub)])
    assert (sent, written) == (day.RATE, day.RATE - missing // 144)
    assert behind >= 0


@pytest.mark.parametrize(
    ("runs", "good", "used"),
    [
        ([(0.4, 9, 9)], True, 1),
        ([(6.0, 9, 9), (0.4, 9, 9)], True, 2),  # one standstill
        ([(6.0, 9, 9), (6.0, 9, 9)], False, 2),
        ([(0.4, 9, 8), (0.4, 9, 9)], False, 1),  # a missing packet gets no second chance
    ],
)
def test_a_slow_computer_is_refused_and_one_standstill_is_not(monkeypatch, runs, good, used):
    left, said = iter(runs), []
    monkeypatch.setattr(day, "rehearse", lambda _: next(left))
    assert day.keeps_up(said.append) is good
    assert len(said) == used


def test_a_part_that_misses_packets_is_told_and_not_counted(home):
    said = "Packets received/dropped on interface 'x': {}/{} (pcap:{}/dumpcap:0)"
    first = run_folder(home, "20261228-090000")
    whole(first, 1800 + 60)
    (first / own.LOG).write_text(said.format(100, 9, 9))
    second = run_folder(home, "20261228-150000")
    whole(second, 1800 + 60, seed=4)
    (second / own.LOG).write_text(said.format(100_000, 3, 3))
    assert day.earlier(second) == 0
    lines = []
    assert day.watch(second, lambda: False, lines.append, lambda _: None) == 1
    assert "Kaçan paket: 3 / 100003" in lines
    assert day.watch(first, lambda: False, lines.append, lambda _: None) == 0
    assert "sayılmaz" in lines[-1]
    assert not day.grows(second)  # it has ended, whatever dumpcap is running now


def test_summary_rows_give_the_same_count_as_the_measurement(home):
    rows = windows(700, 5)
    meter = day.Meter()
    for row in rows:
        meter.add(row)
    assert meter.valid() == as_measured(rows)


def test_a_finished_recording_is_not_followed_again(home, monkeypatch):
    run = run_folder(home)
    assert not day.grows(None)
    assert not day.grows(run)  # no packet yet
    whole(run, 60)
    assert day.grows(run)
    now = time.time()
    monkeypatch.setattr(day.time, "time", lambda: now + own.HALF_HOUR + 120)
    assert not day.grows(run)


def test_the_status_fits_a_narrow_window(home):
    run = run_folder(home)
    whole(run, 1800 + 300)
    shown = []
    day.watch(run, lambda: False, lambda _: None, shown.append)
    assert shown
    assert all("en erken" in s and len(s) <= 79 for s in shown)


def test_the_later_candidate_is_the_one_that_waits(home, monkeypatch):
    """Its new day must lie after the last day anybody looked at, not only after its training."""
    candidate(home, monkeypatch)
    assert day.waiting() is three
    folder = home / "kept" / "candidate-2"
    folder.mkdir()
    (folder / "about.json").write_text("{}")
    assert day.waiting() is second
    monkeypatch.setattr(
        second,
        "frozen",
        lambda: ({"deleteAfter": 30 * 86_400.0, "lastTrainingDay": 100, "lastSeenDay": 101}, None),
    )
    assert "yeni bir gün değil" in day.ready(0, 101, False)[1][0]
    assert day.ready(0, 102, False)[1] == []
    (folder / "result.json").write_text("{}")
    assert day.waiting() is three
