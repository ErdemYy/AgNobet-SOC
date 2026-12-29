"""MASTER-14. A new day's recording: may it begin, and how much of it is valid so far.

    python -m research.ai.own_day ready     is there still something to test, and time to do it
    python -m research.ai.own_day rehearse  can the recorder keep up on this computer just now
    python -m research.ai.own_day watch     valid half hours of the recording that is running

None of them starts, stops or changes a recording. ``rehearse`` gives the real dumpcap invented
packets through a pipe, at the busiest rate of the first two days; it opens no network card and
removes what it wrote. ``watch`` writes nothing. It reads the
growing files the way ``prepare`` later does and shows counted time only. It never loads the
waiting model: no score or mark can be seen here, because a result seen too early could decide
when to stop. What makes a half hour valid is ``own_three.valid``, the rule of the measurement.
"""
# ruff: noqa: RUF001 - what is shown is Turkish

import ctypes
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from datetime import date
from ipaddress import ip_address
from itertools import chain
from pathlib import Path
from typing import IO, Any

from research.ai import deviation2 as method
from research.ai import deviation_data as data
from research.ai import own_second as second
from research.ai import own_three as three
from research.ai import own_training as own
from research.ai import sensor
from research.ai.features import Record

LONGEST = 6 * 3600  # seconds after which the recorder stops by itself
AFTERWARDS = 2 * 3600  # left before the model goes, to summarise the recording and measure once
FULL_WINDOWS = own.HALF_HOUR // 10
SILENT, QUIET = 60, 300  # seconds without a packet, and without a usable window, that are told
PATIENCE = 15 * 60  # seconds to wait for a recording to begin
# The recorder's own settings (``scripts/kendi_kaydim.ps1`` holds the same): packets wait in the
# kernel while dumpcap stands still. Npcap takes the memory only when it is needed.
BUFFER, HIGH = 64, 0x80  # MiB, and the priority class of dumpcap alone
RATE = 12_000  # packets in the busiest second of the first two days: 12,064
REHEARSAL, BEHIND = 10, 5.0  # seconds; the buffer holds about 27 at that rate
type Say = Callable[[str], None]


# ------------------------------------------------------------------------------- may it begin
def clock(at: float) -> str:
    return time.strftime("%d.%m.%Y %H.%M", time.localtime(at))


def recorder_runs() -> bool:
    """By name only; whose recording it is does not matter: two at once must not be."""
    told = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq dumpcap.exe", "/NH"],  # noqa: S607 - Windows' own
        capture_output=True, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )  # fmt: skip
    return b"dumpcap.exe" in told.stdout


def waiting() -> Any:
    """The candidate that still waits for its one test: MASTER-14D's, else the one before it."""
    here = second.folder()
    asked = (here / "about.json").is_file() and not (here / "result.json").is_file()
    return second if asked else three


def ready(now: float, today: int, running: bool) -> tuple[list[str], list[str]]:
    """What is fine and what stands in the way. Looks only: nothing expires and nothing is read
    but the candidate and the summaries."""
    good: list[str] = []
    one = waiting()
    try:
        about, table = one.frozen()
    except SystemExit:
        return good, ["Sınanacak bekleyen model yok ya da dosyası değişmiş."]
    if (one.folder() / "result.json").is_file():
        return good, ["Bekleyen model zaten bir kez sınandı. Yeni kayıt bu sonucu değiştirmez."]
    bad = []
    end = about["deleteAfter"]
    if now >= end:
        return good, [f"Bekleyen modelin süresi {clock(end)} tarihinde doldu."]
    if now + LONGEST + AFTERWARDS > end:
        bad.append(f"Model {clock(end)} tarihinde silinecek; 6 saatlik kayıt ve sınama yetişmez.")
    else:
        good.append(f"Bekleyen model sağlam. {clock(end)} tarihine kadar sınanabilir.")
    last = about.get("lastSeenDay", about["lastTrainingDay"])
    if today <= last:
        bad.append("Bugün model için yeni bir gün değil; başka bir gün kayıt alın.")
    else:
        good.append("Bugün modelin görmediği yeni bir gün.")
    have = three.new_day(table, last)[1]
    if have >= three.VALID_HALVES:
        bad.append("Yeterli kayıt zaten hazır. Yeni kayıt değil, sınama gerekiyor.")
    if running:
        bad.append("Şu anda dumpcap çalışıyor. AğNöbet canlı izlemesini, Wireshark'ı kapatın.")
    return good, bad


def dumpcap() -> Path:
    return Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Wireshark/dumpcap.exe"


def rehearse(folder: Path, seconds: float = REHEARSAL,
             program: Sequence[str] = ()) -> tuple[float, int, int]:  # fmt: skip
    """How far dumpcap falls behind, in seconds, and how many packets were sent and written."""
    pcap, step, frame = folder / "prova.pcap", 0.02, bytes(range(128))
    command = [
        *(program or [str(dumpcap())]),
        "-i",
        "-",
        "-q",
        "-F",
        "pcap",
        "-s",
        "128",
        "-w",
        str(pcap),
    ]
    each, behind, turn = int(RATE * step), 0.0, 0
    with subprocess.Popen(  # noqa: S603 - fixed program and arguments
        command, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0,
        creationflags=HIGH if sys.platform == "win32" else 0,
    ) as recorder:  # fmt: skip
        assert recorder.stdin is not None  # noqa: S101 - it was asked for above
        recorder.stdin.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 128, 1))
        begin = time.perf_counter()
        while (due := turn * step) < seconds:
            time.sleep(max(0.0, due - (time.perf_counter() - begin)))
            head = struct.pack("<IIII", int(due), int(due % 1 * 1e6), 128, 1500)
            recorder.stdin.write((head + frame) * each)
            behind = max(behind, time.perf_counter() - begin - due)
            turn += 1
        recorder.stdin.close()
        recorder.wait(60)
    return behind, turn * each, (pcap.stat().st_size - 24) // 144


def keeps_up(say: Say, tries: int = 2) -> bool:
    """One standstill is what the buffer is for, so a late rehearsal is repeated once. A computer
    that is late again is too slow now, and a packet that is missing once is enough."""
    for _ in range(tries):
        with tempfile.TemporaryDirectory(prefix="agnobet-prova-") as folder:
            behind, sent, written = rehearse(Path(folder))
        good = written == sent and behind <= BEHIND
        say(
            f"  [{'tamam' if good else 'engel'}] Prova: {written} / {sent} paket yazıldı, "
            f"en çok {behind:.1f} sn geride kaldı (sınır {BEHIND:.0f} sn)."
        )
        if good or written != sent:
            return good
    return False


# --------------------------------------------------------------------------- what is valid so far
class Growing(io.RawIOBase):
    """A file somebody else is still writing: a read waits until ``over`` says it is finished."""

    def __init__(self, path: Path, over: Callable[[], bool], wait: Callable[[], None]) -> None:
        sensor.refuse_evaluation_data(path)
        self.file = path.open("rb", buffering=0)
        self.over, self.wait = over, wait

    def readable(self) -> bool:
        return True

    def readinto(self, target: Any) -> int:
        while True:
            over = self.over()  # asked first: what is written after the answer is still read
            count: int = self.file.readinto(target)
            if count or over:
                return count
            self.wait()

    def close(self) -> None:
        self.file.close()
        super().close()


def follow(run: Path, alive: Callable[[], bool], wait: Callable[[], None]) -> Iterator[Record]:
    """Every packet of a recording once, up to its end, however long that takes."""

    def later(name: str) -> bool:
        return any(p.name > name for p in run.glob("kayit*.pcap"))

    def parts() -> Iterator[Iterator[Record]]:
        name = ""
        while True:
            running = alive()
            path = next((p for p in own.files(run) if p.name > name), None)
            if path is not None:
                name = path.name
                yield one(path)
            elif running:
                wait()
            else:
                return

    def one(path: Path) -> Iterator[Record]:
        whole: IO[bytes] = io.BufferedReader(
            Growing(path, lambda: later(path.name) or not alive(), wait)
        )
        with whole:
            yield from own.read(whole)

    yield from data.ordered(chain.from_iterable(parts()), Counter())


class Meter:
    """Counts the valid time of one recording as ``own_three`` counts it from the summary."""

    def __init__(self) -> None:
        self.zero: int | None = None
        self.last = 0  # the newest window, in seconds of the recording
        self.usable: list[int] = []

    def add(self, row: dict[str, Any]) -> None:
        if self.zero is None:
            self.zero = row["start"]
        self.last = row["start"] - self.zero
        if method.judge([row])[0]:
            self.usable.append(self.last)

    def halves(self) -> dict[int, list[float]]:
        out: dict[int, list[float]] = {}
        for t, s in method.minute(self.usable, [0.0] * len(self.usable)):
            out.setdefault(t // own.HALF_HOUR, []).append(s)
        return out

    def valid(self) -> int:
        """The score does not matter for this count, so none is made: every one is zero here."""
        return len(three.valid(method.minute(self.usable, [0.0] * len(self.usable))))

    def left(self, missing: int) -> int:
        """Seconds until ``missing`` more half hours can be valid at the earliest."""
        if missing <= 0:
            return 0
        now, seen = self.last // own.HALF_HOUR, self.halves()
        have, gone = len(seen.get(now, ())), self.last % own.HALF_HOUR // 10 + 1
        open_ = have < three.FULL <= have + FULL_WINDOWS - gone
        return (now + missing + (0 if open_ else 1)) * own.HALF_HOUR - self.last


def earlier(run: Path) -> int:
    """Valid half hours of the same day's other recordings, from the summary if there is one."""
    count = 0
    for other in own.runs():
        if other.name[:8] != run.name[:8] or other.name >= run.name or not own.whole(other):
            continue
        meter, done = Meter(), other / own.DONE
        name = json.loads(done.read_text("utf-8"))["id"] if done.is_file() else ""
        if name and (own.store() / name).is_dir():
            rows: Any = own.load(name, "windows")
        else:
            rows = own.closing(own.packets(own.files(other)), host(other))
        for row in rows:
            meter.add(row)
        count += meter.valid()
    return count


def host(run: Path) -> str:
    return str(ip_address(json.loads((run / own.NOTE).read_text("utf-8-sig"))["address"]))


def span(seconds: float) -> str:
    return f"{int(seconds) // 3600} sa {int(seconds) % 3600 // 60:02} dk"


def watch(run: Path, alive: Callable[[], bool], line: Say, status: Say,
          nap: Callable[[], None] = lambda: time.sleep(1)) -> int:  # fmt: skip
    """Follows one recording to its end; ``line`` stays on the screen, ``status`` is replaced."""
    before, meter = earlier(run), Meter()
    if before:
        line(f"Bugünkü önceki kayıttan: {before} geçerli yarım saat.")
    told = reached = 0
    shown, packet = 0.0, time.time()

    def show(more: str = "") -> None:
        nonlocal shown
        if time.time() - shown < 1:
            return
        shown = time.time()
        have, now = before + meter.valid(), meter.last // own.HALF_HOUR
        part = len(meter.halves().get(now, ()))
        text = (
            f"Geçerli {have}/{three.VALID_HALVES} yarım saat | şu anki {part}/{three.FULL} | "
            f"{span(meter.last)}"
        )
        missing = three.VALID_HALVES - have
        if meter.zero is not None and missing > 0:
            end = meter.zero + meter.last + meter.left(missing)
            text += f" | en erken {time.strftime('%H.%M', time.localtime(end))}"
        status(text + more)

    def wait() -> None:
        idle = time.time() - packet
        show(f" | {int(idle)} sn'dir paket yok" if idle > SILENT else "")
        nap()

    def seen() -> Iterator[Record]:
        nonlocal packet
        for record in follow(run, alive, wait):
            packet = record[0]
            yield record

    def halves(until: int) -> None:
        nonlocal told, reached
        full = meter.halves()
        while told < until:
            count = len(full.get(told, ()))
            line(f"{told + 1}. yarım saat: " + ("geçerli" if count >= three.FULL else
                 f"geçersiz, ölçülen dilim {count} / {three.FULL}"))  # fmt: skip
            told += 1
        if not reached and before + meter.valid() >= three.VALID_HALVES:
            reached = 1
            line("Yeterli süre doldu. Kayıt penceresinde Ctrl+C ile bitirebilirsiniz.")

    quiet = 0
    try:
        for row in own.closing(seen(), host(run)):
            gap = row["start"] - meter.zero - meter.last if meter.zero is not None else 0
            if gap > SILENT:
                line(f"{gap // 60} dk {gap % 60} sn hiç paket gelmedi (uyku ya da kopan bağlantı).")
            meter.add(row)
            lost = meter.last - (meter.usable[-1] if meter.usable else 0)
            if lost >= QUIET > quiet:
                line("5 dakikadır ölçülebilir trafik yok. VPN açıldı ya da ağ değişti mi?")
            quiet = lost
            halves(meter.last // own.HALF_HOUR)
            show()
    except ValueError:  # damage, or a clock set back by more than a second: ``prepare`` refuses too
        line("Bu kayıt okunamıyor (bozuk dosya ya da geri alınan saat); ölçümde sayılmaz.")
        line("Kayıt penceresinde Ctrl+C yapıp yeni bir kayıt başlatın.")
        return before
    final = meter.last // own.HALF_HOUR
    if len(meter.halves().get(final, ())) >= three.FULL:
        halves(final + 1)
    counts = own.loss(run)
    if counts is not None:
        line(f"Kaçan paket: {counts[1]} / {sum(counts)}")
    if not own.whole(run):
        line("Kaçan paket çok ya da sayısı yazılmamış; bu parça ölçümde sayılmaz.")
        return before
    have = before + meter.valid()
    line(f"Kayıt bitti: {have} / {three.VALID_HALVES} geçerli yarım saat, {span(meter.last)}.")
    line(
        "Yeterli. Artık kayıt özetlenip sınama yapılabilir."
        if have >= three.VALID_HALVES
        else f"{three.VALID_HALVES - have} yarım saat eksik. Bugün yeni bir parça ekleyebilirsiniz."
    )
    return have


# --------------------------------------------------------------------------------- on the screen
def newest() -> Path | None:
    return max(own.runs(), default=None)


def grows(run: Path | None) -> bool:
    """The recorder begins a new file every half hour. An older one is a finished recording, even
    when a dumpcap of AğNöbet or Wireshark is running; it is not read again for nothing."""
    if run and own.loss(run):
        return False  # its recorder has said its last words
    made = [p.stat().st_birthtime for p in own.files(run)] if run else []
    return bool(made) and time.time() - max(made) < own.HALF_HOUR + 60


def main(arguments: Sequence[str]) -> int:
    if list(arguments) not in (["ready"], ["rehearse"], ["watch"]):
        raise SystemExit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    if arguments[0] == "ready":
        good, bad = ready(time.time(), date.today().toordinal(), recorder_runs())
        for text in good:
            print(f"  [tamam] {text}")
        for text in bad:
            print(f"  [engel] {text}")
        return 1 if bad else 0
    if arguments[0] == "rehearse":
        return 0 if keeps_up(print) else 1

    if sys.platform == "win32":  # the recorder and your own work come first
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    width = max(40, shutil.get_terminal_size().columns - 1)

    def line(text: str) -> None:
        print("\r" + " " * width + "\r" + time.strftime("%H.%M  ") + text, flush=True)

    def status(text: str) -> None:
        print("\r" + text[:width].ljust(width), end="", flush=True)

    asked, answer = 0.0, True

    def alive() -> bool:
        nonlocal asked, answer
        if time.time() - asked > 15:
            asked, answer = time.time(), recorder_runs()
        return answer

    print("AğNöbet - geçerli ölçüm süresi\n")
    print("  Bu pencere yalnız süre sayar; puan veya uyarı göstermez, dosya yazmaz.")
    print("  Kapatırsanız kayıt sürer. Kaydı diğer pencerede Ctrl+C bitirir.\n")
    old, began = newest(), time.time()
    if not (recorder_runs() and grows(old)):
        while (run := newest()) == old or run is None or not own.files(run):
            if time.time() - began > PATIENCE:
                line("Kayıt başlamadı. Bu pencereyi kapatabilirsiniz.")
                return 1
            status("Kaydın başlaması bekleniyor. Diğer pencerede E yazıp Enter'a basın.")
            time.sleep(1)
        old = run
    if old is None:
        line("Kayıt klasörü bulunamadı.")
        return 1
    line("Kayıt bulundu, izleniyor.")
    watch(old, alive, line, status)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
