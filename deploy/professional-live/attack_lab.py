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
from datetime import UTC, datetime
from pathlib import Path

from capture import LAB_NETWORK, LAB_SCANNER, LAB_TARGET, OPTIONS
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
def run_normal(stop):
    stats = Counter()
    with Listener(TARGET, 8080, reply=b"HTTP/1.0 200 OK\r\nContent-Length: 2\r\n\r\nok"), DnsResponder(), \
            Listener(SCANNER, 8443, drain=True) as sink:
        started = time.monotonic()
        for i in range(20):
            if not _pace(stop, started, i, 1.0):
                break
            stats["webRequests"] += _connect_once(SCANNER, TARGET, 8080, b"GET / HTTP/1.0\r\nHost: lab\r\n\r\n")
            if i % 2 == 0:
                q = _sock(socket.SOCK_DGRAM, SCANNER)
                try:
                    q.sendto(dns_query(f"www.{LAB_DOMAIN}"), _dest(TARGET, 53))
                    stats["dnsQueries"] += 1
                finally:
                    q.close()
        up = _sock(socket.SOCK_STREAM, TARGET)
        try:
            up.settimeout(2)
            up.connect(_dest(SCANNER, 8443))
            up.sendall(b"n" * 200_000)
            stats["uploadBytes"] = 200_000
        except OSError:
            pass
        finally:
            up.close()
        time.sleep(0.5)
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


class AttackLab:
    """One lab run at a time; keeps the last result per scenario and a short history."""

    def __init__(self, path, *, start_capture, stop_capture, capture_state, session_signals, verify=verify_isolation):
        self.path = Path(path)
        self.start_capture, self.stop_capture = start_capture, stop_capture
        self.capture_state, self.session_signals, self.verify = capture_state, session_signals, verify
        self.lock, self.cancel = threading.Lock(), threading.Event()
        self.current, self.queue, self.thread = None, [], None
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
        return {"running": current, "queue": queue, "scenarios": scenarios, "summary": summary,
                "history": self.history[:10], "isolation": "loopback 127.77.0.0/24 · Npcap loopback adapter",
                "limits": {"maxRunSeconds": MAX_RUN_SECONDS, "maxUdpPacketsPerSecond": UDP_FLOOD_RATE}}

    def start(self, scenarios, user, token):
        scenarios = list(scenarios)
        if not scenarios or any(s not in SCENARIOS for s in scenarios) or len(scenarios) > len(SCENARIOS):
            raise AttackLabError("invalid_scenario")
        with self.lock:
            if self.thread is not None and self.thread.is_alive():
                raise AttackLabError("attack_lab_busy")
            if self.capture_state() in ("starting", "running", "stopping"):
                raise AttackLabError("capture_busy")
            self.cancel.clear()
            self.queue = scenarios[1:]
            self.current = {"scenario": scenarios[0], "phase": "queued", "startedAt": None}
            self.thread = threading.Thread(target=self._run_all, args=(scenarios, user, token), daemon=True)
            self.thread.start()

    def stop(self):
        self.cancel.set()
        with self.lock:
            self.queue = []

    def _phase(self, scenario, phase, **extra):
        with self.lock:
            self.current = {"scenario": scenario, "phase": phase, **extra}

    def _run_all(self, scenarios, user, token):
        try:
            for i, scenario in enumerate(scenarios):
                if self.cancel.is_set():
                    break
                with self.lock:
                    self.queue = scenarios[i + 1:]
                result = self._run_one(scenario, user, token)
                with self.lock:
                    self.results[scenario] = result
                    self.history.insert(0, {k: result[k] for k in ("scenario", "verdict", "startedAt", "durationSeconds")})
                    del self.history[MAX_HISTORY:]
                    try:
                        self._save()
                    except OSError:
                        pass
        finally:
            with self.lock:
                self.current, self.queue = None, []

    def _run_one(self, scenario, user, token):
        started_epoch = time.time()
        base = {"scenario": scenario, "startedAt": _iso(started_epoch), "durationSeconds": 0, "isolation": None,
                "generator": {}, "error": None}
        self._phase(scenario, "isolation", startedAt=base["startedAt"])
        try:
            isolation = self.verify()
        except Exception as exc:  # noqa: BLE001 - an isolation check that cannot run refuses the run
            isolation = {"passed": False, "error": type(exc).__name__}
        base["isolation"] = bool(isolation.get("passed"))
        if not base["isolation"]:
            return base | evaluate(scenario, [], {}, started_epoch, 0) | {"verdict": "error", "error": "lab_not_isolated"}
        try:
            self._phase(scenario, "starting_capture", startedAt=base["startedAt"])
            self.start_capture(scenario, user, token)
            deadline = time.monotonic() + 15
            while self.capture_state() != "running":
                if time.monotonic() > deadline or self.capture_state() in ("failed", "stopped"):
                    raise AttackLabError("lab_capture_not_running")
                time.sleep(0.1)
            time.sleep(1.0)
            attack_epoch = time.time()
            self._phase(scenario, "attacking", startedAt=base["startedAt"], attackStartedAt=_iso(attack_epoch),
                        expectedSeconds=SCENARIOS[scenario]["seconds"])
            stop = threading.Event()
            watchdog = threading.Timer(MAX_RUN_SECONDS, stop.set)
            watchdog.start()
            canceller = threading.Thread(target=lambda: (self.cancel.wait(MAX_RUN_SECONDS + 5), stop.set()), daemon=True)
            canceller.start()
            try:
                base["generator"] = GENERATORS[scenario](stop)
            finally:
                watchdog.cancel()
            time.sleep(1.5)            # let the last packets reach the capture
            self._phase(scenario, "evaluating", startedAt=base["startedAt"])
            self.stop_capture()
            signals, alerts, packets = self.session_signals()
            result = evaluate(scenario, signals, alerts, attack_epoch, packets)
            if self.cancel.is_set():
                result["verdict"], base["error"] = "cancelled", "cancelled"
        except (AttackLabError, LabSafetyError, OSError, ValueError) as exc:
            try:
                self.stop_capture()
            except Exception:  # noqa: BLE001
                pass
            code = str(exc) if isinstance(exc, (AttackLabError, LabSafetyError)) else type(exc).__name__
            result = evaluate(scenario, [], {}, started_epoch, 0) | {"verdict": "error"}
            base["error"] = code
        base["durationSeconds"] = round(time.time() - started_epoch, 1)
        return base | result
