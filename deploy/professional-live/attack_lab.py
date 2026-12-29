"""Attack Test Lab: real attack-shaped traffic on the isolated loopback lab, captured and judged by the live detectors.

Every scenario runs in its own consented lab session on the Npcap loopback adapter (purpose virtual_lab_attack):
the lab capture starts, the scenario sends real packets between lab addresses, the capture stops, and the report
compares the detectors that were expected with the ones that fired. A normal-traffic scenario is the negative
control for false positives.

Nothing here can address another host:
- every address goes through `lab_address` (127.77.0.0/24 and loopback, or LabSafetyError);
- `verify_isolation` must prove, from the Windows routing table, that the lab subnet goes only to the loopback
  pseudo-interface (no gateway, no forwarding, no adapter carrying a lab address) before any packet is sent;
- every generator is paced, packet- and time-bounded and stops at once when the run is cancelled.
"""
import ipaddress
import json
import secrets
import select
import socket
import string
import struct
import subprocess
import sys
import threading
import time
from collections import Counter, deque
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import lab_preregistration
import lab_timing
from capture import LAB_NETWORK, LAB_SCANNER, LAB_TARGET, OPTIONS, SNAPLEN
from lab_reference import ReferenceLogError
from lab_run_archive import ArchiveError, signals_digest
from virtual_lab import LabSafetyError, lab_address, verify_isolation

SCANNER, TARGET = str(LAB_SCANNER), str(LAB_TARGET)
BOTNET = tuple(f"127.77.0.{i}" for i in range(100, 140))     # 40 lab "bot" sources for the distributed flood
MAX_RUN_SECONDS = 120
# The UDP-flood detector's floor is 5,000 packets/s. The generator shares the server process (and its GIL) with the
# capture pipeline, so it aims well above the floor; the report records the rate actually reached.
UDP_FLOOD_RATE = 8000
# Child process for the UDP flood: standard library only, lab range checked again, paced, time-bounded.
FLOOD_CHILD = r"""
import ipaddress, json, socket, sys, time
src, dst, port, rate, seconds = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
lab = ipaddress.ip_network("127.77.0.0/24")
if not (ipaddress.ip_address(src) in lab and ipaddress.ip_address(dst) in lab and 0 < rate <= 10000 and 0 < seconds <= 25):
    sys.exit(2)
socks = []
for _ in range(25):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((src, 0))
    if ipaddress.ip_address(s.getsockname()[0]) not in lab:
        sys.exit(3)
    socks.append(s)
payload, sent, start = bytes(64), 0, time.monotonic()
while (elapsed := time.monotonic() - start) < seconds:
    due = int(elapsed * rate)
    while sent < due:
        try:
            socks[sent % 25].sendto(payload, (dst, port))
        except OSError:
            pass
        sent += 1
    time.sleep(0.001)
print(json.dumps({"udpPackets": sent, "floodSeconds": round(time.monotonic() - start, 1)}))
"""
MAX_HISTORY = 50
LAB_DOMAIN = "agnobet-lab.test"                              # reserved .test TLD: never resolvable on the Internet

# id -> expected detectors and the human description. `expected` empty = negative control (no detection wanted).
SCENARIOS = {
    "normal": {"expected": [], "seconds": 25,
               "tr": ("Normal trafik (yanlış alarm kontrolü)", "Web istekleri, birkaç DNS sorgusu ve küçük bir dosya; hiçbir alarm beklenmez."),
               "en": ("Normal traffic (false-positive control)", "Web requests, a few DNS queries and a small file; no alert is expected.")},
    "portscan": {"expected": ["portscan_behavior"], "seconds": 8,
                 "tr": ("Port tarama", "Tek kaynaktan hedefin 150 portuna saniyede 50 bağlantı denemesi."),
                 "en": ("Port scan", "One source tries 150 ports of the target at 50 connections per second.")},
    "ssh_bruteforce": {"expected": ["auth_abuse_rate"], "seconds": 20,
                       "tr": ("SSH parola deneme", "Tek kaynaktan SSH (22) portuna 30 ayrı oturum açma denemesi."),
                       "en": ("SSH password guessing", "One source opens 30 separate SSH (22) login attempts.")},
    "dns_tunnel": {"expected": ["dns_anomaly"], "seconds": 15,
                   "tr": ("DNS tünelleme / DGA", "Tek alan adı altında 40 uzun rastgele etiketli sorgu; lab DNS NXDOMAIN döner."),
                   "en": ("DNS tunnelling / DGA", "40 long random labels under one domain; the lab DNS answers NXDOMAIN.")},
    "beacon": {"expected": ["beacon_periodicity"], "seconds": 90,
               "tr": ("Beacon (C2 periyodik bağlantı)", "Hedef her 10,5 sn'de bir aynı sunucuya bağlanır (9 kez, ~90 sn)."),
               "en": ("Beacon (periodic C2)", "The target connects to one server every 10.5 s (9 times, ~90 s).")},
    "exfil_upload": {"expected": ["outbound_volume"], "seconds": 15,
                     "tr": ("Veri sızdırma (büyük yükleme)", "Hedef tek bir dış sunucuya 24 MiB yükler; yanıt çok küçüktür."),
                     "en": ("Data exfiltration (large upload)", "The target uploads 24 MiB to one outside server; replies are tiny.")},
    "syn_flood": {"expected": ["single_source_flood"], "seconds": 18,
                  "tr": ("SYN flood (tek kaynak DoS)", "Tek kaynaktan saniyede 300 yeni TCP bağlantı denemesi, 15 sn."),
                  "en": ("SYN flood (single-source DoS)", "One source starts 300 new TCP connections per second for 15 s.")},
    "udp_flood": {"expected": ["udp_icmp_flood"], "seconds": 60,
                  "tr": ("UDP flood", "30 sn ısınmadan sonra saniyede ~8.000 istenmemiş UDP paketi, 22 sn."),
                  "en": ("UDP flood", "After a 30 s warm-up, ~8,000 unsolicited UDP packets per second for 22 s.")},
    "ddos": {"expected": ["distributed_flood"], "seconds": 18,
             "tr": ("Dağıtık DDoS", "40 farklı lab kaynağından aynı hedefe UDP ve SYN seli, 15 sn."),
             "en": ("Distributed DDoS", "UDP and SYN flood from 40 different lab sources to one target for 15 s.")},
}


# ------------------------------------------------------------------ safe sockets
def _sock(kind, src):
    s = socket.socket(socket.AF_INET, kind)
    try:
        s.bind((str(lab_address(src)), 0))
        if ipaddress.ip_address(s.getsockname()[0]) not in LAB_NETWORK:
            raise LabSafetyError("bind_outside_lab")
    except BaseException:
        s.close()
        raise
    return s


def _dest(host, port):
    return str(lab_address(host)), int(port)


class Listener:
    """TCP listener on one lab address; answers lab peers with `reply` (or drains them) and closes."""

    def __init__(self, host, port, *, reply=b"", drain=False):
        self.addr, self.reply, self.drain = _dest(host, port), reply, drain
        self.sock, self.stop, self.thread, self.accepted, self.received = None, threading.Event(), None, 0, 0

    def __enter__(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind(self.addr)
            s.listen(64)
            s.setblocking(False)
        except OSError:
            s.close()
            return self      # port in use: the scenario still runs, the connection attempts stay visible
        self.sock = s
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        return self

    def _serve(self):
        while not self.stop.is_set():
            ready, _, _ = select.select([self.sock], [], [], 0.1)
            if not ready:
                continue
            try:
                conn, peer = self.sock.accept()
            except OSError:
                continue
            threading.Thread(target=self._handle, args=(conn, peer), daemon=True).start()

    def _handle(self, conn, peer):
        with conn:
            if ipaddress.ip_address(peer[0]) not in LAB_NETWORK:
                return
            self.accepted += 1
            conn.settimeout(2)
            try:
                if self.reply:
                    conn.sendall(self.reply)
                while self.drain and not self.stop.is_set():
                    data = conn.recv(1 << 16)
                    if not data:
                        break
                    self.received += len(data)
                if not self.drain:
                    conn.recv(256)
            except OSError:
                pass

    def __exit__(self, *exc):
        self.stop.set()
        if self.thread is not None:
            self.thread.join(2)
        if self.sock is not None:
            self.sock.close()


class DnsResponder:
    """Lab DNS on TARGET:53. Long labels (tunnel/DGA-shaped) get NXDOMAIN; other lab names get an A record."""

    def __init__(self):
        self.sock, self.stop, self.thread, self.answered = None, threading.Event(), None, 0

    def __enter__(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind(_dest(TARGET, 53))
            s.settimeout(0.1)
        except OSError:
            s.close()
            return self
        self.sock = s
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        return self

    def _serve(self):
        while not self.stop.is_set():
            try:
                data, peer = self.sock.recvfrom(512)
            except (TimeoutError, OSError):
                continue
            if ipaddress.ip_address(peer[0]) not in LAB_NETWORK or len(data) < 17:
                continue
            end = data.index(b"\x00", 12) + 5 if b"\x00" in data[12:] else len(data)
            question = data[12:end]
            first = question[1:1 + question[0]] if question else b""
            nx = len(first) >= 24
            flags = 0x8183 if nx else 0x8180
            header = data[:2] + struct.pack("!HHHHH", flags, 1, 0 if nx else 1, 0, 0)
            answer = b"" if nx else b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 60, 4) + LAB_TARGET.packed
            try:
                self.sock.sendto(header + question + answer, peer)
                self.answered += 1
            except OSError:
                pass

    def __exit__(self, *exc):
        self.stop.set()
        if self.thread is not None:
            self.thread.join(2)
        if self.sock is not None:
            self.sock.close()


def dns_query(name):
    labels = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"
    return struct.pack("!HHHHHH", secrets.randbelow(65536), 0x0100, 1, 0, 0, 0) + labels + struct.pack("!HH", 1, 1)


# ------------------------------------------------------------------ cancellation
class RunStop(threading.Event):
    """Stop signal of one run, plus a ledger of the operations a generator starts through it.

    ``operation(kind)`` and ``set()`` share one lock, so once the stop is set no new operation can begin. An
    operation already on its way when the stop arrives cannot be undone; ``report()`` lists it apart from the
    ones finished before the stop and from any that began after it. The sorting uses the recorded clock
    readings, not the gate, so a start after the stop would show up instead of being assumed away.
    """

    def __init__(self):
        super().__init__()
        self._gate, self.at, self.ops = threading.Lock(), None, []

    def set(self):
        with self._gate:
            if self.at is None:
                self.at = lab_timing.monotonic()
            super().set()

    @contextmanager
    def operation(self, kind):
        """Yields True when the operation may run, False when the run is already stopped."""
        with self._gate:
            op = None if self.is_set() else [kind, lab_timing.monotonic(), None]
            if op is not None:
                self.ops.append(op)
        try:
            yield op is not None
        finally:
            if op is not None:
                op[2] = lab_timing.monotonic()

    def report(self):
        groups = {"completedBeforeStop": Counter(), "inFlightAtStop": Counter(), "startedAfterStop": Counter()}
        for kind, began, ended in self.ops:
            name = ("completedBeforeStop" if self.at is None or (ended is not None and ended <= self.at)
                    else "startedAfterStop" if began > self.at else "inFlightAtStop")
            groups[name][kind] += 1
        return {name: dict(sorted(count.items())) for name, count in groups.items()}


# ------------------------------------------------------------------ pacing helpers
def _pace(stop, started, index, rate):
    """Sleep until attempt `index` is due at `rate` per second; False when the run was cancelled."""
    due = started + index / rate
    while (now := time.monotonic()) < due:
        if stop.wait(min(0.01, due - now)):
            return False
    return not stop.is_set()


def _connect_once(src, host, port, payload=b"", *, wait=1.0):
    s = _sock(socket.SOCK_STREAM, src)
    try:
        s.settimeout(wait)
        s.connect(_dest(host, port))
        if payload:
            s.sendall(payload)
            try:
                s.recv(256)
            except OSError:
                pass
        return True
    except OSError:
        return False
    finally:
        s.close()


class Burst:
    """Non-blocking connection attempts; each socket is closed after `hold` seconds (SYN already on the wire)."""

    def __init__(self, hold=0.4, limit=400):
        self.pending, self.hold, self.limit, self.started = deque(), hold, limit, 0

    def fire(self, src, host, port):
        while len(self.pending) >= self.limit:
            self.pending.popleft()[1].close()
        s = _sock(socket.SOCK_STREAM, src)
        s.setblocking(False)
        s.connect_ex(_dest(host, port))
        self.pending.append((time.monotonic(), s))
        self.started += 1
        self.reap()

    def reap(self, everything=False):
        now = time.monotonic()
        while self.pending and (everything or now - self.pending[0][0] > self.hold):
            self.pending.popleft()[1].close()


def _random_label(n=32):
    alphabet = string.ascii_lowercase + "234567"
    return "".join(secrets.choice(alphabet) for _ in range(n))


# ------------------------------------------------------------------ scenarios (each returns its own counters)
NORMAL_UPLOAD_BYTES = 200_000


def _upload(stop, stats, total, chunk=1 << 16):
    """Small file from the target to the scanner; a stop is honoured between chunks."""
    up, data = _sock(socket.SOCK_STREAM, TARGET), b"n" * chunk
    try:
        up.settimeout(2)
        up.connect(_dest(SCANNER, 8443))
        while stats["uploadBytes"] < total and not stop.is_set():
            part = data[:total - stats["uploadBytes"]]
            up.sendall(part)
            stats["uploadBytes"] += len(part)
    except OSError:
        pass
    finally:
        up.close()


def run_normal(stop):
    stats = Counter()
    with Listener(TARGET, 8080, reply=b"HTTP/1.0 200 OK\r\nContent-Length: 2\r\n\r\nok"), DnsResponder(), \
            Listener(SCANNER, 8443, drain=True) as sink:
        started = time.monotonic()
        for i in range(20):
            if not _pace(stop, started, i, 1.0):
                break
            with stop.operation("webRequest") as go:
                if go:
                    stats["webRequests"] += _connect_once(SCANNER, TARGET, 8080, b"GET / HTTP/1.0\r\nHost: lab\r\n\r\n")
            if i % 2 == 0:
                with stop.operation("dnsQuery") as go:
                    if go:
                        q = _sock(socket.SOCK_DGRAM, SCANNER)
                        try:
                            q.sendto(dns_query(f"www.{LAB_DOMAIN}"), _dest(TARGET, 53))
                            stats["dnsQueries"] += 1
                        finally:
                            q.close()
        # The file transfer is a new operation: a stopped run must not begin it (Phase 1 finding).
        with stop.operation("fileTransfer") as go:
            if go:
                _upload(stop, stats, NORMAL_UPLOAD_BYTES)
        stop.wait(0.5)
        stats["sinkBytes"] = sink.received
    return dict(stats)


def run_portscan(stop):
    burst, started, ports = Burst(hold=0.3), time.monotonic(), range(1000, 1150)
    for i, port in enumerate(ports):
        if not _pace(stop, started, i, 50):
            break
        burst.fire(SCANNER, TARGET, port)
    time.sleep(0.4)
    burst.reap(everything=True)
    return {"portsProbed": burst.started}


def run_ssh_bruteforce(stop):
    attempts = 0
    with Listener(TARGET, 22, reply=b"SSH-2.0-AgNobetLab\r\n"):
        started = time.monotonic()
        for i in range(30):
            if not _pace(stop, started, i, 2.0):
                break
            _connect_once(SCANNER, TARGET, 22, b"SSH-2.0-lab-client\r\n", wait=0.4)
            attempts += 1
    return {"loginAttempts": attempts}


def run_dns_tunnel(stop):
    sent = 0
    with DnsResponder() as dns:
        q = _sock(socket.SOCK_DGRAM, SCANNER)
        q.settimeout(0.05)
        try:
            started = time.monotonic()
            for i in range(40):
                if not _pace(stop, started, i, 4.0):
                    break
                q.sendto(dns_query(f"{_random_label()}.exfil.{LAB_DOMAIN}"), _dest(TARGET, 53))
                sent += 1
                try:
                    q.recvfrom(512)
                except OSError:
                    pass
        finally:
            q.close()
        time.sleep(0.3)
        return {"queries": sent, "nxdomainAnswers": dns.answered}


def run_beacon(stop):
    beats = 0
    with Listener(SCANNER, 8443, reply=b"ok"):
        started = time.monotonic()
        for i in range(9):
            if not _pace(stop, started, i, 1 / 10.5):
                break
            _connect_once(TARGET, SCANNER, 8443, b"beacon", wait=1.0)
            beats += 1
    return {"connections": beats, "intervalSeconds": 10.5}


def run_exfil_upload(stop):
    chunk, total, rate = b"\xa5" * (1 << 16), 24 << 20, 2 << 20     # 24 MiB at 2 MiB/s
    sent = 0
    with Listener(SCANNER, 443, drain=True) as sink:
        up = _sock(socket.SOCK_STREAM, TARGET)
        try:
            up.settimeout(5)
            up.connect(_dest(SCANNER, 443))
            started = time.monotonic()
            while sent < total and _pace(stop, started, sent, rate):
                up.sendall(chunk)
                sent += len(chunk)
        except OSError:
            pass
        finally:
            up.close()
        time.sleep(0.5)
        return {"uploadedBytes": sent, "sinkBytes": sink.received}


def run_syn_flood(stop):
    burst, started, n = Burst(hold=0.4), time.monotonic(), 300 * 15
    for i in range(n):
        if not _pace(stop, started, i, 300):
            break
        burst.fire(SCANNER, TARGET, 80)
    time.sleep(0.5)
    burst.reap(everything=True)
    return {"connectionAttempts": burst.started, "perSecond": 300}


def run_udp_flood(stop, warmup=31.0):
    stats = Counter()
    # Warm-up: the UDP detector judges only after 30 s of conversation history. A few normal requests meanwhile.
    with Listener(TARGET, 8080, reply=b"HTTP/1.0 200 OK\r\n\r\n"):
        started = time.monotonic()
        for i in range(6):
            if not _pace(stop, started, i, 0.2):
                break
            stats["warmupRequests"] += _connect_once(SCANNER, TARGET, 8080, b"GET / HTTP/1.0\r\n\r\n")
        while time.monotonic() - started < warmup:
            if stop.wait(0.2):
                return dict(stats)
    # The flood itself runs in a separate short-lived Python process: in this process the sender would share the GIL
    # with the capture pipeline and stall below the detector's floor. The child re-checks the lab range itself.
    args = [sys.executable, "-I", "-c", FLOOD_CHILD, SCANNER, TARGET, "9", str(UDP_FLOOD_RATE), "22"]
    for value in (SCANNER, TARGET):
        lab_address(value)
    child = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **OPTIONS)
    try:
        deadline = time.monotonic() + 30
        while child.poll() is None:
            if stop.wait(0.2) or time.monotonic() > deadline:
                child.kill()
                break
        out = child.communicate(timeout=5)[0]
        try:
            stats.update(json.loads(out.decode("ascii", errors="replace").strip().splitlines()[-1]))
        except (ValueError, IndexError):
            stats["childExit"] = child.returncode
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    if stats.get("floodSeconds"):
        stats["achievedPerSecond"] = round(stats["udpPackets"] / stats["floodSeconds"])
    stats["targetPerSecond"] = UDP_FLOOD_RATE
    return dict(stats)


def run_ddos(stop):
    udp = [_sock(socket.SOCK_DGRAM, src) for src in BOTNET]
    burst, stats = Burst(hold=0.4, limit=200), Counter()
    try:
        started, seconds, udp_rate, syn_every = time.monotonic(), 15, 1600, 8     # 1,600 UDP/s + 200 SYN/s
        i, dest = 0, _dest(TARGET, 80)
        while i < udp_rate * seconds and not stop.is_set():
            due = started + i / udp_rate
            if (now := time.monotonic()) < due:
                time.sleep(min(0.005, due - now))
                continue
            src = i % len(BOTNET)
            try:
                udp[src].sendto(b"\x00" * 48, dest)
                stats["udpPackets"] += 1
            except OSError:
                stats["sendErrors"] += 1
            if i % syn_every == 0:
                burst.fire(BOTNET[(i // syn_every) % len(BOTNET)], TARGET, 80)
            i += 1
        stats["synAttempts"] = burst.started
    finally:
        burst.reap(everything=True)
        for s in udp:
            s.close()
    stats["sources"] = len(BOTNET)
    return dict(stats)


GENERATORS = {"normal": run_normal, "portscan": run_portscan, "ssh_bruteforce": run_ssh_bruteforce,
              "dns_tunnel": run_dns_tunnel, "beacon": run_beacon, "exfil_upload": run_exfil_upload,
              "syn_flood": run_syn_flood, "udp_flood": run_udp_flood, "ddos": run_ddos}
assert set(GENERATORS) == set(SCENARIOS)


# ------------------------------------------------------------------ evaluation
def evaluate(scenario, signals, alerts, started_epoch, packets):
    """Expected vs detected for one run. `signals` are the lab session's live IDS signals."""
    expected = SCENARIOS[scenario]["expected"]
    seen = {}
    for s in signals:
        name = s["detector"]
        end = datetime.fromisoformat(s["window"]["end"]).timestamp() if s.get("window", {}).get("end") else None
        item = seen.setdefault(name, {"detector": name, "rules": [], "signals": 0, "severity": s["severity"],
                                      "firstWindowEnd": s.get("window", {}).get("end"),
                                      "detectedAfterSeconds": None, "metrics": s.get("metrics", {}),
                                      "alerts": alerts.get(name, 0)})
        item["signals"] += 1
        if s["rule"] not in item["rules"]:
            item["rules"].append(s["rule"])
        if end is not None:
            after = round(max(0.0, end - started_epoch), 1)
            if item["detectedAfterSeconds"] is None or after < item["detectedAfterSeconds"]:
                item["detectedAfterSeconds"] = after
    detected = [seen[d] for d in expected if d in seen]
    missed = [d for d in expected if d not in seen]
    unexpected = [v for k, v in seen.items() if k not in expected]
    verdict = "pass" if not missed and not unexpected else "fail"
    if expected and not missed and unexpected:
        verdict = "pass_with_extra"
    return {"expected": expected, "detected": detected, "missed": missed, "unexpected": unexpected,
            "verdict": verdict, "capturedPackets": packets}


def _iso(epoch):
    return datetime.fromtimestamp(epoch, UTC).isoformat()


class AttackLabError(RuntimeError):
    pass


class _Cancelled(Exception):
    """The run was stopped before its generator started."""


class AttackLab:
    """One lab run at a time; keeps the last result per scenario and a short history.

    DETECT-02A.2 (all optional, so existing callers keep working):
    - ``owner_alive(token)``: the run is bound to the administrator session that started it. When that
      session ends (logout, expiry, a new login of the same account) the live guard stops any capture it
      owns; the lab then stops the queue with ``owner_session_ended`` instead of starting captures that
      the guard would stop at once (the 2026-12-15 ``lab_capture_not_running`` series).
    - ``capture_reason()``: the capture's stop reason, recorded when the capture ends before the run.
    - ``reference_log``: independent reference label log, sealed before any sensor output is read.
    - ``archive``: one immutable evaluation record per run; its disk budget gates ``start``.

    PHASE1-FIX:
    - ``preregistration``: a digest, or the ``lab_preregistration.current()`` mapping (digest, id, status,
      sealed). A lab that keeps records refuses to start without a valid digest, so no run can be recorded
      unregistered; the same digest and identity go into the reference and the archive record.
    - ``stop(reason)`` reaches the running generator directly and is checked before the capture and before
      the generator start. A run stopped before its generator is recorded as cancelled with no traffic.
    """

    def __init__(self, path, *, start_capture, stop_capture, capture_state, session_signals, verify=verify_isolation,
                 owner_alive=None, capture_reason=None, reference_log=None, archive=None, preregistration=None):
        self.path = Path(path)
        self.start_capture, self.stop_capture = start_capture, stop_capture
        self.capture_state, self.session_signals, self.verify = capture_state, session_signals, verify
        self.owner_alive, self.capture_reason = owner_alive, capture_reason
        self.reference_log, self.archive = reference_log, archive
        if isinstance(preregistration, dict):
            self.preregistration = preregistration.get("sha256")
            self.preregistration_info = {k: preregistration.get(k) for k in ("id", "status", "sealed")}
        else:
            self.preregistration, self.preregistration_info = preregistration, None
        self.run_stop, self.cancel_info = None, None
        self.lock, self.cancel = threading.Lock(), threading.Event()
        self.current, self.queue, self.thread = None, [], None
        self.batch = None
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            self.results, self.history = dict(saved.get("results", {})), list(saved.get("history", []))
        except (OSError, ValueError, AttributeError):
            self.results, self.history = {}, []

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"results": self.results, "history": self.history[:MAX_HISTORY]}), encoding="utf-8")
        tmp.replace(self.path)

    def status(self):
        with self.lock:
            current = dict(self.current) if self.current else None
            queue = list(self.queue)
            results = {k: dict(v) for k, v in self.results.items()}
        scenarios = [{"id": sid, "expected": spec["expected"], "seconds": spec["seconds"],
                      "title": {"tr": spec["tr"][0], "en": spec["en"][0]},
                      "description": {"tr": spec["tr"][1], "en": spec["en"][1]},
                      "last": results.get(sid)} for sid, spec in SCENARIOS.items()]
        ran = [r for r in results.values()]
        attacks = [r for r in ran if r["expected"]]
        normal = results.get("normal")
        summary = {"scenarios": len(SCENARIOS), "run": len(ran),
                   "attacksDetected": sum(1 for r in attacks if not r["missed"]), "attacksRun": len(attacks),
                   "falsePositives": (len(normal["unexpected"]) if normal else None),
                   "extraDetections": sum(len(r["unexpected"]) for r in attacks)}
        out = {"running": current, "queue": queue, "scenarios": scenarios, "summary": summary,
               "history": self.history[:10], "isolation": "loopback 127.77.0.0/24 · Npcap loopback adapter",
               "limits": {"maxRunSeconds": MAX_RUN_SECONDS, "maxUdpPacketsPerSecond": UDP_FLOOD_RATE}}
        if self.preregistration_info is not None:
            out["preregistration"] = {"sha256": self.preregistration} | self.preregistration_info
        if self.archive is not None:
            try:
                out["archive"] = self.archive.budget()
            except OSError:
                out["archive"] = {"ok": False, "reasons": ["archive_unreadable"]}
        return out

    def start(self, scenarios, user, token):
        scenarios = list(scenarios)
        if not scenarios or any(s not in SCENARIOS for s in scenarios) or len(scenarios) > len(SCENARIOS):
            raise AttackLabError("invalid_scenario")
        if ((self.archive is not None or self.reference_log is not None)
                and not lab_preregistration.valid_digest(self.preregistration)):
            raise AttackLabError("preregistration_unavailable")
        if self.archive is not None and not self.archive.budget()["ok"]:
            raise AttackLabError("lab_budget_exceeded")
        if self.reference_log is not None and self.reference_log.error:
            raise AttackLabError("reference_log_unavailable")
        with self.lock:
            if self.thread is not None and self.thread.is_alive():
                raise AttackLabError("attack_lab_busy")
            if self.capture_state() in ("starting", "running", "stopping"):
                raise AttackLabError("capture_busy")
            self.cancel.clear()
            self.run_stop, self.cancel_info = None, None
            stamp = datetime.now(UTC)
            self.batch = f"attack-lab/{stamp:%Y-%m-%d}/{secrets.token_hex(4)}"
            self.queue = scenarios[1:]
            self.current = {"scenario": scenarios[0], "phase": "queued", "startedAt": None}
            self.thread = threading.Thread(target=self._run_all, args=(scenarios, user, token), daemon=True)
            self.thread.start()

    def stop(self, reason="user_stopped"):
        with self.lock:
            if self.current is not None and self.cancel_info is None:
                self.cancel_info = {"reason": reason, "requestedUtc": _iso_z(time.time()),
                                    "phase": self.current.get("phase")}
            self.cancel.set()
            self.queue = []
            if self.run_stop is not None:
                self.run_stop.set()

    def join(self, timeout):
        """Wait for a stopped run to write its record (application shutdown)."""
        thread = self.thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout)

    def _phase(self, scenario, phase, **extra):
        with self.lock:
            self.current = {"scenario": scenario, "phase": phase, **extra}

    def _owner_gone(self, token):
        return self.owner_alive is not None and not self.owner_alive(token)

    def _run_all(self, scenarios, user, token):
        try:
            for i, scenario in enumerate(scenarios):
                if self.cancel.is_set():
                    break
                with self.lock:
                    self.queue = [] if self.cancel.is_set() else scenarios[i + 1:]
                result = self._run_one(scenario, user, token)
                with self.lock:
                    self.results[scenario] = result
                    self.history.insert(0, {k: result[k] for k in ("scenario", "verdict", "startedAt", "durationSeconds")})
                    del self.history[MAX_HISTORY:]
                    try:
                        self._save()
                    except OSError:
                        pass
                if result.get("error") in ("owner_session_ended", "reference_log_unavailable") or result.get("archiveError"):
                    break               # the rest of the queue would fail the same way: stop, do not start captures
        finally:
            with self.lock:
                self.current, self.queue = None, []

    def _reference(self, scenario, completion, started, ended, generator_started):
        """Seal the generator-side record. ``started``/``ended`` are (epoch, monotonic) or None."""
        if self.reference_log is None:
            return None
        rec = self.reference_log.append(
            run_group=self.batch or "attack-lab/unbatched/00000000", scenario=scenario,
            started_utc=_iso_z(started[0]), ended_utc=_iso_z(ended[0]) if ended else None,
            started_mono=round(started[1], 7), ended_mono=round(ended[1], 7) if ended else None,
            completion=completion, coverage="both_directions", snaplen=SNAPLEN,
            counters={"plannedSeconds": SCENARIOS[scenario]["seconds"], "generatorStarted": int(generator_started)},
            preregistration=self.preregistration or "0" * 64, preregistration_info=self.preregistration_info, process_session=lab_timing.PROCESS_SESSION,
            clock_domain=lab_timing.CLOCK_DOMAIN, clock_source=lab_timing.CLOCK_SOURCE)
        return {"seq": rec["seq"], "hash": rec["hash"], "runGroup": rec["runGroup"],
                "processSession": rec.get("processSession")}

    def _run_one(self, scenario, user, token):
        started_epoch, started_mono = time.time(), lab_timing.monotonic()
        base = {"scenario": scenario, "startedAt": _iso(started_epoch), "durationSeconds": 0, "isolation": None,
                "generator": {}, "error": None, "runId": secrets.token_hex(16), "batchId": self.batch,
                "captureStopReason": None, "reference": None, "archive": None,
                "processSession": lab_timing.PROCESS_SESSION, "cancellation": None}
        ref_state = {"completion": "failed_precheck", "started": (started_epoch, started_mono), "ended": None,
                     "generator": False}
        signals = []
        self._phase(scenario, "isolation", startedAt=base["startedAt"])
        if self._owner_gone(token):
            result = evaluate(scenario, [], {}, started_epoch, 0) | {"verdict": "error"}
            base["error"] = "owner_session_ended"
            return self._finish(scenario, base, result, ref_state, signals, started_epoch)
        try:
            isolation = self.verify()
        except Exception as exc:  # noqa: BLE001 - an isolation check that cannot run refuses the run
            isolation = {"passed": False, "error": type(exc).__name__}
        base["isolation"] = bool(isolation.get("passed"))
        if not base["isolation"]:
            result = evaluate(scenario, [], {}, started_epoch, 0) | {"verdict": "error", "error": "lab_not_isolated"}
            base["error"] = "lab_not_isolated"
            return self._finish(scenario, base, result, ref_state, signals, started_epoch)
        try:
            self._check_cancel()
            self._phase(scenario, "starting_capture", startedAt=base["startedAt"])
            self.start_capture(scenario, user, token)
            deadline = time.monotonic() + 15
            while self.capture_state() != "running":
                self._check_cancel()
                if self._owner_gone(token):
                    raise AttackLabError("owner_session_ended")
                if time.monotonic() > deadline or self.capture_state() in ("failed", "stopped"):
                    raise AttackLabError("lab_capture_not_running")
                time.sleep(0.1)
            time.sleep(1.0)
            if self.capture_state() != "running":
                raise AttackLabError("owner_session_ended" if self._owner_gone(token) else "lab_capture_not_running")
            stop = RunStop()
            with self.lock:
                self.run_stop = stop
            self._check_cancel()       # after publishing `stop`: a later stop() reaches the generator itself
            attack_epoch, attack_mono = time.time(), lab_timing.monotonic()
            ref_state.update(completion="aborted", started=(attack_epoch, attack_mono), generator=True)
            self._phase(scenario, "attacking", startedAt=base["startedAt"], attackStartedAt=_iso(attack_epoch),
                        expectedSeconds=SCENARIOS[scenario]["seconds"])
            watchdog = threading.Timer(MAX_RUN_SECONDS, stop.set)
            watchdog.start()
            finished, owner_lost = threading.Event(), threading.Event()

            def watch_owner():         # the live guard ends the capture; the traffic must end with it
                while not finished.wait(0.2):
                    if self._owner_gone(token):
                        owner_lost.set()
                        stop.set()
                        return

            threading.Thread(target=watch_owner, daemon=True).start()
            try:
                base["generator"] = GENERATORS[scenario](stop)
            finally:
                watchdog.cancel()
                finished.set()
                ref_state["ended"] = (time.time(), lab_timing.monotonic())
                with self.lock:
                    self.run_stop = None
            # Decided once: a stop that arrives after the traffic ended does not turn this run into a cancelled one.
            cancelled = self.cancel.is_set() and stop.is_set()
            ref_state["completion"] = "aborted" if owner_lost.is_set() else "cancelled" if cancelled else "completed"
            if cancelled:
                base["cancellation"] = self._cancellation(True, stop.report() if stop.ops else None)
            # The reference record is sealed here, before the sensor's output is read.
            base["reference"] = self._reference(scenario, ref_state["completion"], ref_state["started"],
                                                ref_state["ended"], True)
            ref_state = None
            if owner_lost.is_set():
                raise AttackLabError("owner_session_ended")
            time.sleep(1.5)            # let the last packets reach the capture
            self._phase(scenario, "evaluating", startedAt=base["startedAt"])
            self.stop_capture()
            signals, alerts, packets = self.session_signals()
            result = evaluate(scenario, signals, alerts, attack_epoch, packets)
            if cancelled:
                result["verdict"], base["error"] = "cancelled", "cancelled"
        except _Cancelled:             # stopped before the generator: no lab traffic was sent
            try:
                self.stop_capture()
            except Exception:  # noqa: BLE001
                pass
            ref_state["completion"] = "cancelled"
            result = evaluate(scenario, [], {}, started_epoch, 0) | {"verdict": "cancelled"}
            base["error"], base["cancellation"] = "cancelled", self._cancellation(False, None)
        except (AttackLabError, LabSafetyError, OSError, ValueError, ReferenceLogError) as exc:
            try:
                self.stop_capture()
            except Exception:  # noqa: BLE001
                pass
            code = str(exc) if isinstance(exc, (AttackLabError, LabSafetyError)) else type(exc).__name__
            if isinstance(exc, ReferenceLogError):
                code = "reference_log_unavailable"
            if code == "lab_capture_not_running" and self.capture_reason is not None:
                try:
                    base["captureStopReason"] = self.capture_reason()
                except Exception:  # noqa: BLE001 - diagnostic only
                    base["captureStopReason"] = None
            result = evaluate(scenario, [], {}, started_epoch, 0) | {"verdict": "error"}
            base["error"] = code
        return self._finish(scenario, base, result, ref_state, signals, started_epoch)

    def _check_cancel(self):
        if self.cancel.is_set():
            raise _Cancelled

    def _cancellation(self, generator_started, operations):
        """What the stop met. ``operations`` is None when the generator keeps no operation ledger."""
        with self.lock:
            info = dict(self.cancel_info or {"reason": "unknown", "requestedUtc": None, "phase": None})
        return info | {"generatorStarted": generator_started, "operations": operations}

    def _finish(self, scenario, base, result, ref_state, signals, started_epoch):
        base["durationSeconds"] = round(time.time() - started_epoch, 1)
        if ref_state is not None and self.reference_log is not None:
            try:          # a run that never completed is still written, so failures stay visible
                base["reference"] = self._reference(scenario, ref_state["completion"], ref_state["started"],
                                                    ref_state["ended"], ref_state["generator"])
            except (ReferenceLogError, OSError):
                base["reference"] = None
        out = base | result
        if self.archive is not None:
            status = ("cancelled" if out["verdict"] == "cancelled" or out["error"] == "cancelled"
                      else "failed" if out["verdict"] == "error" else "completed")
            record = {"runId": out["runId"], "batchId": out["batchId"], "processSession": out["processSession"],
                      "scenario": scenario, "scenarioVersion": 1,
                      "status": status, "error": out["error"], "captureStopReason": out["captureStopReason"],
                      "preregistrationSha256": self.preregistration,
                      **({"preregistration": self.preregistration_info} if self.preregistration_info else {}),
                      **({"cancellation": out["cancellation"]} if out["cancellation"] else {}), "reference": out["reference"],
                      "isolation": out["isolation"], "startedAt": out["startedAt"],
                      "durationSeconds": out["durationSeconds"],
                      "observation": {"expected": out["expected"], "missed": out["missed"], "verdict": out["verdict"],
                                      "detected": [_brief(d) for d in out["detected"]],
                                      "unexpected": [_brief(d) for d in out["unexpected"]]},
                      "evidence": {"signals": len(signals), "signalsSha256": signals_digest(signals),
                                   "capturedPackets": out["capturedPackets"], "generator": out["generator"]}}
            try:
                out["archive"] = self.archive.write(record)["hash"]
            except (ArchiveError, OSError):
                out["archive"] = None
                out["archiveError"] = "archive_unavailable"
        return out


def _brief(d):
    return {"detector": d["detector"], "rules": list(d["rules"]), "signals": d["signals"],
            "firstWindowEnd": d["firstWindowEnd"]}


def _iso_z(epoch):
    return datetime.fromtimestamp(epoch, UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
