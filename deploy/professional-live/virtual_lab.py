"""Isolated virtual PortScan lab on the Windows loopback stack (127.77.0.0/24).

Two lab endpoints live on the loopback pseudo-interface: a scanner (127.77.0.10) and a target
(127.77.0.20). Loopback packets are delivered inside the TCP/IP stack and never reach a network adapter;
Npcap's loopback adapter lets AğNöbet capture them for real. Nothing here can address any other host:

- every socket binds to the lab scanner address and connects only to the lab target address;
- `verify_isolation` refuses to run unless Windows routes the lab subnet to the loopback pseudo-interface
  without a gateway, forwarding is off there and no adapter carries a lab address;
- the probe is TCP connect only, at most 100 ports, 25 connection attempts per second (each attempt is
  at most four packets, so at most 100 packets per second) and 60 seconds.
"""

import ipaddress
import json
import select
import socket
import subprocess
import threading
import time
from collections import deque

from capture import LAB_NETWORK, LAB_SCANNER, LAB_TARGET, OPTIONS, POWERSHELL

MAX_PORTS = 100
MAX_SECONDS = 60
MAX_CONNECTS_PER_SECOND = 25       # <= 4 packets per attempt -> <= 100 packets per second
CONNECT_WAIT = 0.2
OPEN_PORTS = (18022, 18080, 18443, 20080)
MAX_IN_FLIGHT = 8                  # paced probe: sockets awaiting an answer at once (25/s x 0.2 s = 5)
PACED_MAX_CONNECTS_PER_SECOND = 20 # paced probe attempts/s (<= 4 packets each -> <= 80 packets/s)
PPS_STOP = 95                      # measured packets per RATE_WINDOW that stop a paced probe (hard cap 100/s)
RATE_WINDOW = 1.0
MAX_SILENCE = 1.0                  # attempts started but the capture counter did not move -> rate unknown
MAX_LATENCY = 1.0                  # calibration: one lab connection must reach the counter within this


class LabSafetyError(RuntimeError):
    pass


def lab_address(value):
    ip = ipaddress.ip_address(str(value))
    if ip not in LAB_NETWORK or not ip.is_loopback:
        raise LabSafetyError("address_outside_lab")
    return ip


def _require_target(host):
    if lab_address(host) != LAB_TARGET:
        raise LabSafetyError("target_not_lab_target")
    return str(LAB_TARGET)


ROUTE_PROBE = r"""
$ErrorActionPreference = 'Stop'
$route = Find-NetRoute -RemoteIPAddress '%s' | Where-Object { $_.DestinationPrefix } | Select-Object -Last 1
$iface = Get-NetIPInterface -InterfaceIndex $route.InterfaceIndex -AddressFamily IPv4
$lab = @(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -like '127.77.*' -and $_.InterfaceIndex -ne 1 })
@{ alias = $route.InterfaceAlias; index = [int]$route.InterfaceIndex; prefix = $route.DestinationPrefix;
   nextHop = $route.NextHop; forwarding = [string]$iface.Forwarding; labAddressesOnAdapters = $lab.Count } |
    ConvertTo-Json -Compress
"""


def verify_isolation(run=subprocess.check_output):
    """Evidence that both lab endpoints are reachable only through the loopback pseudo-interface."""
    checks = {}
    for ip in (LAB_SCANNER, LAB_TARGET):
        raw = run([str(POWERSHELL), "-NoProfile", "-NonInteractive", "-Command", ROUTE_PROBE % ip],
                  stderr=subprocess.DEVNULL, timeout=20, **OPTIONS)
        route = json.loads(raw.decode("utf-8", errors="replace"))
        ok = (str(route.get("alias", "")).startswith("Loopback Pseudo-Interface") and route.get("index") == 1
              and route.get("nextHop") == "0.0.0.0" and route.get("forwarding") == "Disabled"
              and route.get("labAddressesOnAdapters") == 0
              and ipaddress.ip_network(route.get("prefix", "0.0.0.0/0")).supernet_of(LAB_NETWORK))
        checks[str(ip)] = route | {"isolated": ok}
    passed = all(c["isolated"] for c in checks.values())
    return {"passed": passed, "routes": checks}


class LabTarget:
    """Listeners on the lab target only; every accepted connection gets a short reply and is closed."""

    def __init__(self, ports=OPEN_PORTS):
        self.ports = tuple(ports)
        self.sockets, self.accepted, self.stop_event = [], 0, threading.Event()
        self.thread = None

    def __enter__(self):
        for port in self.ports:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind((str(LAB_TARGET), port))
            s.listen(16)
            s.setblocking(False)
            self.sockets.append(s)
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        return self

    def _serve(self):
        while not self.stop_event.is_set():
            ready, _, _ = select.select(self.sockets, [], [], 0.2)
            for s in ready:
                try:
                    conn, peer = s.accept()
                except OSError:
                    continue
                with conn:
                    if ipaddress.ip_address(peer[0]) in LAB_NETWORK:
                        conn.settimeout(0.5)
                        try:
                            data = conn.recv(256)
                            if data:
                                conn.sendall(b"agnobet-lab-ok\n")
                        except OSError:
                            pass
                    self.accepted += 1

    def __exit__(self, *exc):
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join(2)
        for s in self.sockets:
            s.close()


def _attempt(port, payload=None):
    """One TCP connect attempt from the lab scanner to the lab target; returns 'open' or 'closed'."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((str(LAB_SCANNER), 0))
        s.setblocking(False)
        s.connect_ex((str(LAB_TARGET), port))
        _, writable, _ = select.select([], [s], [], CONNECT_WAIT)
        if writable and s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0:
            if payload:
                s.setblocking(True)
                s.settimeout(0.5)
                try:
                    s.sendall(payload)
                    s.recv(64)
                except OSError:
                    pass
            return "open"
        return "closed"
    finally:
        s.close()


def tcp_connect_probe(target, ports, *, per_second=MAX_CONNECTS_PER_SECOND, max_seconds=MAX_SECONDS, clock=time.monotonic):
    """Bounded TCP connect probe of the lab target. Refuses anything outside the lab limits."""
    target = _require_target(target)
    ports = list(dict.fromkeys(int(p) for p in ports))
    if not 1 <= len(ports) <= MAX_PORTS or any(not 1 <= p <= 65535 for p in ports):
        raise LabSafetyError("port_limit")
    if not 0 < per_second <= MAX_CONNECTS_PER_SECOND or not 0 < max_seconds <= MAX_SECONDS:
        raise LabSafetyError("rate_limit")
    interval, started, results = 1.0 / per_second, clock(), {}
    for i, port in enumerate(ports):
        due = started + i * interval
        while (now := clock()) < due:
            time.sleep(min(0.01, due - now))
        if clock() - started > max_seconds:
            break
        results[port] = _attempt(port)
    elapsed = clock() - started
    return {"target": target, "source": str(LAB_SCANNER), "attempted": len(results), "elapsedSeconds": round(elapsed, 3),
            "open": sorted(p for p, r in results.items() if r == "open"),
            "maxConnectsPerSecond": per_second, "packetBudgetPerSecond": per_second * 4}


def _lab_socket():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((str(LAB_SCANNER), 0))
        if ipaddress.ip_address(s.getsockname()[0]) != LAB_SCANNER:
            raise LabSafetyError("scanner_bind_failed")
        s.setblocking(False)
    except BaseException:
        s.close()
        raise
    return s


class PacketRateGuard:
    """Stops a lab probe on the packet rate the lab capture actually measured.

    `read()` returns the lab capture's cumulative packet counter (Capture.packets: every packet dumpcap
    delivered from \\Device\\NPF_Loopback under the lab-only filter). The guard keeps (time, counter) samples
    and trips - permanently - when:

    - `pps_limit`: more than `limit` packets were counted inside any `window` s span (limit <= 95: the hard
      lab cap is 100/s, the 5 packet margin covers the sampling granularity);
    - `measurement_error` / `measurement_invalid` / `counter_regressed`: the counter cannot be read, is not
      a non-negative int, or goes backwards (a restarted or foreign capture);
    - `measurement_silent`: attempts were started but the counter did not move for `max_silence` s, i.e. the
      capture is not seeing the probe and the rate is unknown.

    A probe refuses to start unless `calibrate()` first proved that one known lab connection moves the counter
    within `max_latency` s (`measurement_unverified` otherwise). Limits can only be tightened.
    """

    def __init__(self, read, *, clock=time.monotonic, sleep=time.sleep, limit=PPS_STOP, window=RATE_WINDOW,
                 max_silence=MAX_SILENCE, max_latency=MAX_LATENCY):
        if not 0 < limit <= PPS_STOP or not RATE_WINDOW <= window <= 2 * RATE_WINDOW:
            raise LabSafetyError("rate_guard_limit")
        if not 0 < max_silence <= MAX_SILENCE or not 0 < max_latency <= MAX_LATENCY:
            raise LabSafetyError("rate_guard_limit")
        self.read, self.clock, self.sleep = read, clock, sleep
        self.limit, self.window, self.max_silence, self.max_latency = limit, window, max_silence, max_latency
        self.samples = deque()
        self.reason, self.calibrated, self.latency = None, False, None
        self.peak, self.unseen_since, self.checks = 0, None, 0

    def trip(self, reason):
        if self.reason is None:
            self.reason = reason
        return False

    def sample(self):
        if self.reason is not None:
            return False
        try:
            value = self.read()
        except Exception:  # any failure to measure stops the probe
            return self.trip("measurement_error")
        now = self.clock()
        if type(value) is not int or value < 0:
            return self.trip("measurement_invalid")
        if self.samples:
            last_t, last_v = self.samples[-1]
            if value < last_v:
                return self.trip("counter_regressed")
            if now < last_t:
                return self.trip("measurement_invalid")
            if value > last_v:
                self.unseen_since = None
        self.samples.append((now, value))
        while len(self.samples) > 1 and self.samples[1][0] <= now - self.window:
            self.samples.popleft()
        base_t, base_v = self.samples[0]
        # Packets counted since the newest sample at least `window` s old (or since the first sample): an
        # upper bound of what arrived in the last `window` s, never an average over a longer span.
        counted = value - base_v
        self.peak = max(self.peak, counted)
        if counted > self.limit:
            return self.trip("pps_limit")
        return True

    def calibrate(self, trigger):
        """Prove the counter follows lab traffic: run one known lab connection and wait for the counter."""
        if not self.sample():
            return False
        before, started = self.samples[-1][1], self.clock()
        trigger()
        while self.clock() - started <= self.max_latency:
            if not self.sample():
                return False
            if self.samples[-1][1] > before:
                self.latency = round(self.clock() - started, 3)
                self.calibrated = True
                return True
            self.sleep(0.01)
        return self.trip("measurement_unverified")

    def attempted(self):
        if self.unseen_since is None:
            self.unseen_since = self.clock()

    def check(self):
        self.checks += 1
        if not self.sample():
            return False
        if self.unseen_since is not None and self.clock() - self.unseen_since > self.max_silence:
            return self.trip("measurement_silent")
        return True

    def summary(self):
        return {"limitPacketsPerWindow": self.limit, "windowSeconds": self.window, "peakPacketsPerWindow": self.peak,
                "calibrated": self.calibrated, "calibrationLatencySeconds": self.latency,
                "stopReason": self.reason, "checks": self.checks}


def paced_connect_probe(target, ports, *, guard, per_second=PACED_MAX_CONNECTS_PER_SECOND, max_seconds=MAX_SECONDS,
                        max_in_flight=MAX_IN_FLIGHT, wait=CONNECT_WAIT, clock=time.monotonic, sleep=time.sleep,
                        make_socket=_lab_socket, poll=select.select):
    """Bounded TCP connect probe that does not wait for one port before trying the next.

    The serial probe blocks up to CONNECT_WAIT on every closed port (~5 ports/s), so 100 ports never fit one
    10 s detector window. Here attempts are started on a fixed schedule (one every 1/per_second s, never
    faster, never catching up after a delay) and each socket is closed when answered or after `wait`, with at
    most `max_in_flight` sockets open. Limits: <= 100 ports, <= 20 attempts/s, <= 60 s, lab target only,
    sockets bound to the lab scanner.

    A calibrated PacketRateGuard is mandatory. It is consulted before every attempt and on every loop
    iteration; the moment it trips, no further attempt is started and every open socket is closed.
    """
    target = _require_target(target)
    ports = list(dict.fromkeys(int(p) for p in ports))
    if not 1 <= len(ports) <= MAX_PORTS or any(not 1 <= p <= 65535 for p in ports):
        raise LabSafetyError("port_limit")
    if not 0 < per_second <= PACED_MAX_CONNECTS_PER_SECOND or not 0 < max_seconds <= MAX_SECONDS:
        raise LabSafetyError("rate_limit")
    if not 1 <= max_in_flight <= MAX_IN_FLIGHT or not 0 < wait <= CONNECT_WAIT:
        raise LabSafetyError("concurrency_limit")
    if not isinstance(guard, PacketRateGuard):
        raise LabSafetyError("rate_guard_required")
    if not guard.calibrated or guard.reason is not None or not guard.check():
        raise LabSafetyError("measurement_unverified")
    interval, started = 1.0 / per_second, clock()
    pending, inflight, results, starts, peak = list(ports), {}, {}, [], 0
    next_due, stopped = started, None

    def close(s, port, outcome):
        inflight.pop(s, None)
        results[port] = outcome
        s.close()

    while pending or inflight:
        now = clock()
        if now - started > max_seconds:
            stopped = "max_seconds"
            break
        if not guard.check():
            stopped = guard.reason
            break
        if inflight:
            socks = list(inflight)
            _, writable, failed = poll([], socks, socks, 0)
            for s in set(writable) | set(failed):
                port = inflight[s][0]
                ok = s in writable and s not in failed and s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0
                close(s, port, "open" if ok else "closed")
            now = clock()
            for s, (port, deadline) in list(inflight.items()):
                if now >= deadline:
                    close(s, port, "closed")
        now = clock()
        if pending and now >= next_due and len(inflight) < max_in_flight:
            if not guard.check():          # re-checked right before the packet-producing call
                stopped = guard.reason
                break
            port = pending.pop(0)
            s = make_socket()
            s.connect_ex((target, port))
            guard.attempted()
            inflight[s] = (port, now + wait)
            starts.append(round(now - started, 4))
            peak = max(peak, len(inflight))
            next_due = now + interval
            continue
        targets = [next_due] if pending and len(inflight) < max_in_flight else []
        targets += [deadline for _, deadline in inflight.values()]
        sleep(max(0.001, min(0.005, min(targets) - clock())) if targets else 0.005)
    for s, (port, _) in list(inflight.items()):
        close(s, port, "unanswered")
    elapsed = clock() - started
    return {"target": target, "source": str(LAB_SCANNER), "attempted": len(starts), "elapsedSeconds": round(elapsed, 3),
            "open": sorted(p for p, r in results.items() if r == "open"), "attemptOffsets": starts,
            "notAttempted": len(pending), "stopped": stopped, "rateGuard": guard.summary(),
            "maxConnectsPerSecond": per_second, "maxInFlightObserved": peak, "packetBudgetPerSecond": per_second * 4}


def service_connections(target, port, count, *, spacing, payload=b"GET / HTTP/1.0\r\n\r\n"):
    """Normal connections to one lab service (negative controls)."""
    target = _require_target(target)
    if not 1 <= count <= 30 or spacing < 0.5:
        raise LabSafetyError("rate_limit")
    out = []
    for i in range(count):
        out.append(_attempt(port, payload))
        if i + 1 < count:
            time.sleep(spacing)
    return {"target": target, "port": port, "connections": count, "results": out}


def slow_ports(target, ports, *, spacing):
    """A few distinct ports, slowly (negative control)."""
    target = _require_target(target)
    if not 1 <= len(ports) <= 10 or spacing < 1.0:
        raise LabSafetyError("rate_limit")
    out = {}
    for i, port in enumerate(ports):
        out[port] = _attempt(port)
        if i + 1 < len(ports):
            time.sleep(spacing)
    return {"target": target, "ports": list(ports), "results": out}
