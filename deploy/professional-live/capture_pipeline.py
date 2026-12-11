"""Single consented capture pipeline: dumpcap ring chunks -> sealed PCAP -> Suricata + Zeek -> SOC (Phase 4B).

Flow::

    raw-PCAP consent (separate, explicit) -> dumpcap ring buffer into ``incoming/``
    -> seal: rotated (closed) file, pcap record walk, SHA-256, read-only, marker + ledger
    -> claim: atomic move into the private ``work/`` dir, hash re-check (no TOCTOU with the producer)
    -> ids_engines.analyze_offline (Suricata + Zeek, 512 MiB each) -> engine hash cross-check
    -> sink (SOC store: normalisation, correlation, API, evidence chain)
    -> secure delete of the raw chunk; metadata only stays in the ledger

The existing metadata-only, in-memory capture (``capture.py``, ``noRawPcap: true``) is unchanged. Writing raw packets
to disk needs its own consent (``raw_pcap_spool``) with an explicit acknowledgement, a byte quota, a retention period
and a snaplen. Without it ``CapturePipeline.start`` refuses. Phase 4B exercises the pipeline with fake producers and
the recorded lab fixture only: no adapter is opened and no packet is captured.

Rules this module enforces:

* a chunk that is still being written (the newest ring file while the producer runs) is never read;
* a hash, size or record-framing mismatch quarantines the chunk; it is never analysed;
* the quota stops the producer (dumpcap's own ``-a files:N`` is a second ceiling); the ring buffer never overwrites,
  and no unanalysed chunk is deleted to make room;
* a chunk is deleted only after it is analysed, or when its retention expires, and every deletion is a ledger entry;
* a chunk already analysed (same SHA-256) is not analysed again, so a resubmission adds no signal or incident;
* live origins stay refused by the offline engine contract until a live acceptance extends it (Phase 4C).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import stat
import struct
import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import disk_encryption as de
import ids_engines as ie

PURPOSE = "raw_pcap_spool"
ACKNOWLEDGEMENT = "raw-pcap-to-disk"
MAX_MINUTES = 60
MIN_QUOTA_MIB, MAX_QUOTA_MIB = 64, 2048
MAX_RETENTION_HOURS = 72
MIN_SNAPLEN, MAX_SNAPLEN = 128, 1600
CHUNK_SECONDS = 60
CHUNK_MAX_BYTES = 16 * 1024 * 1024
DISK_FLOOR = 2 * 1024**3          # free space kept on the spool volume on top of the quota
MAX_ATTEMPTS = 3
MAX_SCOPE = 200
RING_RE = re.compile(r"^agnobet_(\d{5})_(\d{14})\.pcap$")
CHUNK_RE = re.compile(r"^chunk-(\d{6})\.pcap$")
PCAP_MAGIC = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">", b"\x4d\x3c\xb2\xa1": "<", b"\xa1\xb2\x3c\x4d": ">"}
MAX_RECORD = 262_144
REPARSE = 0x400                   # FILE_ATTRIBUTE_REPARSE_POINT (symlink, junction, mount point)
DIRS = ("incoming", "sealed", "work", "retained", "quarantine")


class PipelineError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


def _now(clock=time.time) -> str:
    return datetime.fromtimestamp(clock(), UTC).isoformat().replace("+00:00", "Z")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def is_reparse(path: Path) -> bool:
    st = os.lstat(path)
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE)


def regular_file(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and not is_reparse(path)


def _atomic_json(path: Path, payload) -> None:
    tmp = path.with_name(path.name + f".{secrets.token_hex(4)}.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def secure_delete(path: Path) -> None:
    """Overwrite a regular file with zeros, fsync, unlink, and verify it is gone.

    Overwriting is best effort: SSD wear levelling and NTFS may keep old blocks, so volume encryption (BitLocker)
    remains the real protection for deleted spool data.
    """
    if not regular_file(path):
        raise PipelineError("unsafe_path", path.name)
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    size = path.stat().st_size
    with path.open("r+b", buffering=0) as fh:
        zero = bytes(1 << 20)
        left = size
        while left > 0:
            n = min(left, len(zero))
            fh.write(zero[:n])
            left -= n
        fh.flush()
        os.fsync(fh.fileno())
    path.unlink()
    if os.path.lexists(path):
        raise PipelineError("delete_failed", path.name)


def pcap_scan(path: Path) -> dict:
    """Walk the classic pcap record envelope. Returns packets, the last complete offset and any partial tail."""
    size = path.stat().st_size
    with path.open("rb") as fh:
        head = fh.read(24)
        if len(head) < 24 or head[:4] not in PCAP_MAGIC:
            return {"ok": False, "reason": "not_pcap"}
        endian = PCAP_MAGIC[head[:4]]
        offset, packets = 24, 0
        while offset < size:
            rec = fh.read(16)
            if len(rec) < 16:
                break
            incl = struct.unpack(endian + "IIII", rec)[2]
            if incl > MAX_RECORD:
                return {"ok": False, "reason": "record_too_large"}
            if offset + 16 + incl > size:
                break
            fh.seek(incl, os.SEEK_CUR)
            offset += 16 + incl
            packets += 1
    return {"ok": True, "packets": packets, "end": offset, "tail": size - offset}


# ------------------------------------------------------------------ consent (separate from noRawPcap consents)


class SpoolConsentStore:
    """Raw-PCAP-to-disk consents. Admin only, one session each, bound to one adapter, token shown once."""

    def __init__(self, path: Path, clock=time.time):
        self.path, self.clock, self.lock = Path(path), clock, threading.Lock()
        self.items: list[dict] = []
        if self.path.is_file():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self.items = [c for c in data if isinstance(c, dict) and "tokenSha256" in c][:50]
            except (OSError, ValueError):
                self.items = []

    def _public(self, c: dict) -> dict:
        now = self.clock()
        state = ("revoked" if c["revoked"] else "used" if c["sessionsUsed"] >= 1
                 else "expired" if now >= c["expiresAtEpoch"] else "active")
        return {k: v for k, v in c.items() if k not in ("tokenSha256", "expiresAtEpoch")} | {"state": state}

    def list(self) -> list[dict]:
        with self.lock:
            return [self._public(c) for c in self.items]

    def create(self, body, user, adapters):
        keys = {"interface", "durationMinutes", "scope", "rawPcapToDisk", "quotaMiB", "retentionHours", "snaplen",
                "acknowledgement"}
        if user.get("role") != "admin":
            return 403, {"error": "forbidden"}
        if not isinstance(body, dict) or set(body) != keys:
            return 422, {"error": "invalid_input"}
        if body["rawPcapToDisk"] is not True or body["acknowledgement"] != ACKNOWLEDGEMENT:
            return 422, {"error": "raw_pcap_acknowledgement_required"}

        def whole(v, lo, hi):
            return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi

        if not whole(body["durationMinutes"], 1, MAX_MINUTES):
            return 422, {"error": "invalid_duration"}
        if not whole(body["quotaMiB"], MIN_QUOTA_MIB, MAX_QUOTA_MIB):
            return 422, {"error": "invalid_quota"}
        if not whole(body["retentionHours"], 1, MAX_RETENTION_HOURS):
            return 422, {"error": "invalid_retention"}
        if not whole(body["snaplen"], MIN_SNAPLEN, MAX_SNAPLEN):
            return 422, {"error": "invalid_snaplen"}
        scope = body["scope"]
        if not isinstance(scope, str) or not 1 <= len(scope.strip()) <= MAX_SCOPE:
            return 422, {"error": "invalid_scope"}
        adapter = next((a for a in adapters if a["id"] == body["interface"] and a["ready"]), None)
        if adapter is None:
            return 409, {"error": "interface_not_allowed"}
        now = self.clock()
        token = secrets.token_urlsafe(32)
        consent = {
            "id": str(uuid4()), "sessionId": str(uuid4()), "purpose": PURPOSE,
            "tokenSha256": hashlib.sha256(token.encode()).hexdigest(), "interface": adapter["id"],
            "adapterKind": "lab" if adapter.get("lab") else "physical", "scope": scope.strip(),
            "rawPcapToDisk": True, "durationMinutes": body["durationMinutes"], "quotaMiB": body["quotaMiB"],
            "retentionHours": body["retentionHours"], "snaplen": body["snaplen"], "sessionsUsed": 0, "revoked": False,
            "createdAt": _now(self.clock), "createdBy": user["id"],
            "expiresAt": datetime.fromtimestamp(now + body["durationMinutes"] * 60, UTC).isoformat(),
            "expiresAtEpoch": now + body["durationMinutes"] * 60,
        }
        with self.lock:
            self.items.insert(0, consent)
            del self.items[50:]
            _atomic_json(self.path, self.items)
        return 201, self._public(consent) | {"token": token}

    def redeem(self, token, interface) -> dict:
        if not isinstance(token, str) or not 20 <= len(token) <= 200:
            raise PipelineError("raw_pcap_consent_required")
        digest = hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            c = next((c for c in self.items if hmac.compare_digest(c["tokenSha256"], digest)), None)
            if c is None:
                raise PipelineError("raw_pcap_consent_required")
            if c["revoked"] or c["sessionsUsed"] >= 1 or self.clock() >= c["expiresAtEpoch"]:
                raise PipelineError("raw_pcap_consent_inactive")
            if c["interface"] != interface:
                raise PipelineError("consent_interface_mismatch")
            c["sessionsUsed"] = 1
            _atomic_json(self.path, self.items)
            return dict(c)

    def revoke(self, consent_id: str) -> bool:
        with self.lock:
            c = next((c for c in self.items if c["id"] == consent_id), None)
            if c is None:
                return False
            c["revoked"] = True
            _atomic_json(self.path, self.items)
            return True


# ------------------------------------------------------------------ policy and producer


@dataclass(frozen=True)
class SpoolPolicy:
    quota_bytes: int
    retention_s: int
    snaplen: int
    seconds: int
    chunk_seconds: int = CHUNK_SECONDS
    chunk_max_bytes: int = CHUNK_MAX_BYTES

    @classmethod
    def from_consent(cls, c: dict) -> SpoolPolicy:
        return cls(quota_bytes=int(c["quotaMiB"]) * 1024**2, retention_s=int(c["retentionHours"]) * 3600,
                   snaplen=int(c["snaplen"]), seconds=int(c["durationMinutes"]) * 60)

    @property
    def max_files(self) -> int:
        return max(1, self.quota_bytes // self.chunk_max_bytes)

    def public(self) -> dict:
        return {"quota_bytes": self.quota_bytes, "retention_s": self.retention_s, "snaplen": self.snaplen,
                "chunk_seconds": self.chunk_seconds, "chunk_max_bytes": self.chunk_max_bytes,
                "max_files": self.max_files}


def producer_args(adapter: dict, incoming: Path, policy: SpoolPolicy) -> list[str]:
    """dumpcap ring buffer writing closed files into ``incoming``. Device, link type and BPF come from the
    validated metadata capture (``capture.capture_args``); no ring overwrite (no ``-b files:``)."""
    import capture

    base = capture.capture_args(adapter, min(policy.seconds, capture.MAX_CONSENTED_SECONDS))
    pick = {flag: base[base.index(flag) + 1] for flag in ("-i", "-y", "-f")}
    return [base[0], "-i", pick["-i"], "-p", "-y", pick["-y"], "-B", "2", "-s", str(policy.snaplen),
            "-f", pick["-f"], "-b", f"duration:{policy.chunk_seconds}",
            "-b", f"filesize:{policy.chunk_max_bytes // 1024}", "-a", f"duration:{policy.seconds}",
            "-a", f"files:{policy.max_files}", "-q", "-P", "-w", str(incoming / "agnobet.pcap")]


class Producer:
    def __init__(self, args: list[str], popen=subprocess.Popen):
        self.args, self.popen, self.proc = args, popen, None

    def start(self):
        flags = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
        self.proc = self.popen(self.args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, shell=False, **flags)

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self, timeout: float = 5.0):
        if not self.running():
            return
        self.proc.terminate()
        try:
            self.proc.wait(timeout)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout)


class ChunkWriter:
    """The spool consumer of the single consented capture (``capture.Capture`` owns the only dumpcap).

    It receives the raw pcap global header once and then whole raw records, and writes them as ring files
    ``agnobet_NNNNN_<utc>.pcap`` into ``incoming``. A file is closed before the next one opens, so only the
    newest file is ever open (the pipeline never seals it while the writer runs). Whole records only: no torn
    tail. It stops on its own at the byte quota and on any write error; neither stops the capture itself.
    It counts records it stored, never packets: packet counters belong to the capture.
    """

    def __init__(self, incoming: Path, policy: SpoolPolicy, interface: str, *, clock=time.time, on_error=None):
        self.incoming, self.policy, self.interface, self.clock = Path(incoming), policy, interface, clock
        self.snaplen, self.on_error = policy.snaplen, on_error
        self.state, self.error, self.records, self.total, self.index = "waiting", None, 0, 0, 0
        self.fh = self.hdr = self.opened_at = None
        self.size = 0
        self.lock = threading.Lock()

    def running(self) -> bool:
        return self.state in ("waiting", "writing")

    def header(self, raw: bytes) -> None:
        with self.lock:
            if len(raw) != 24 or raw[:4] not in PCAP_MAGIC:
                self._fail("pcap_header")
                return
            self.hdr, self.state = bytes(raw), "writing"

    def record(self, raw: bytes) -> None:
        with self.lock:
            if self.state != "writing":
                return
            try:
                if self.total + len(raw) + 24 > self.policy.quota_bytes:
                    self._close()
                    self.state = "quota_exhausted"
                    return
                now = self.clock()
                if (self.fh is None or self.size + len(raw) > self.policy.chunk_max_bytes
                        or now - self.opened_at >= self.policy.chunk_seconds):
                    self._rotate(now)
                self.fh.write(raw)
                self.size += len(raw)
                self.total += len(raw)
                self.records += 1
            except OSError as exc:
                self._fail(type(exc).__name__)

    def _rotate(self, now: float) -> None:
        self._close()
        self.index += 1
        stamp = time.strftime("%Y%m%d%H%M%S", time.gmtime(now))
        path = self.incoming / f"agnobet_{self.index:05d}_{stamp}.pcap"
        self.fh = path.open("xb")  # never reuse or follow an existing name
        self.fh.write(self.hdr)
        self.size, self.opened_at = 24, now
        self.total += 24

    def _close(self) -> None:
        if self.fh is not None:
            fh, self.fh = self.fh, None
            fh.close()

    def _fail(self, code: str) -> None:
        try:
            self._close()
        except OSError:
            pass
        self.state, self.error = "failed", code
        if self.on_error is not None:
            self.on_error(code)

    def stop(self, timeout: float = 0) -> None:
        with self.lock:
            try:
                self._close()
            except OSError as exc:
                self.state, self.error = "failed", type(exc).__name__
            if self.state in ("waiting", "writing"):
                self.state = "stopped"

    def public(self) -> dict:
        return {"state": self.state, "error": self.error, "records": self.records, "bytes": self.total,
                "files": self.index}


# ------------------------------------------------------------------ ledger (metadata only, never packet bytes)


class Ledger:
    FIELDS = {"event", "seq", "sha256", "bytes", "packets", "status", "run_id", "engines", "error_code", "reason",
              "attempt", "truncated_tail_bytes", "at", "session_id", "duplicate_of", "engine"}

    def __init__(self, path: Path):
        self.path, self.lock = Path(path), threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, entry: dict) -> None:
        unknown = set(entry) - self.FIELDS
        if unknown:
            raise ValueError(f"ledger fields not allowed: {sorted(unknown)}")
        with self.lock, self.path.open("a+b") as fh:
            fh.seek(0, os.SEEK_END)
            if fh.tell():
                fh.seek(-1, os.SEEK_END)
                if fh.read(1) != b"\n":  # a torn line from a crash must not swallow this entry
                    fh.write(b"\n")
            fh.write((json.dumps(entry, sort_keys=True) + "\n").encode("utf-8"))
            fh.flush()
            os.fsync(fh.fileno())

    def entries(self) -> list[dict]:
        if not self.path.is_file():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue  # a torn last line after a crash is ignored, never trusted
        return out

    def terminal(self) -> dict[str, dict]:
        """SHA-256 -> the analysis that settled it (analysed or partial)."""
        return {e["sha256"]: e for e in self.entries()
                if e["event"] == "analysis" and e.get("status") in ("analysed", "partial")}


def ledger_summary(path: Path) -> dict:
    """Counters and the last processed chunk for the SOC API. Reads metadata only."""
    entries = Ledger(path).entries()
    last = next((e for e in reversed(entries) if e["event"] == "analysis"), None)
    count = lambda ev, st=None: sum(1 for e in entries if e["event"] == ev and (st is None or e.get("status") == st))  # noqa: E731
    sealed = count("sealed")
    completed = {(e.get("session_id"), e.get("seq")) for e in entries
                 if e["event"] == "analysis" and e.get("engine") == "zeek" and e.get("status") == "analysed"}
    partial_open = sum(1 for e in entries if e["event"] == "analysis" and e.get("status") == "partial"
                       and (e.get("session_id"), e.get("seq")) not in completed)
    settled = {(e.get("session_id"), e["seq"]) for e in entries
               if e["event"] in ("analysis", "quarantined") and e.get("seq") is not None}
    return {
        "sealed": sealed, "analysed": sum(1 for e in entries if e["event"] == "analysis"
                                          and e.get("status") == "analysed" and e.get("engine") is None),
        "partial": partial_open, "zeek_completed": len(completed),
        "duplicates": count("analysis", "duplicate"), "failed": count("analysis", "failed"),
        "attempt_failures": count("analysis_attempt_failed"), "quarantined": count("quarantined"),
        "deleted": count("deleted"), "pending": max(0, sealed - len(settled)),
        "last_chunk": None if last is None else {k: last.get(k) for k in
                                                 ("seq", "sha256", "status", "run_id", "engines", "error_code", "at")},
    }


# ------------------------------------------------------------------ pipeline


class CapturePipeline:
    def __init__(self, root: Path, runs_dir: Path, ledger_path: Path, *, analyze=ie.analyze_offline, sink=None,
                 budget=None, disk_free=None, clock=time.time, audit=None, origin: str | None = None,
                 classification: str = "authorized_capture", complete=None, zeek_ready=None,
                 lab_only: bool = True, encryption_gate=None, own_producer: bool = False):
        self.root, self.runs_dir = Path(root), Path(runs_dir)
        self.ledger = Ledger(ledger_path)
        self.analyze, self.sink, self.budget, self.clock = analyze, sink, budget, clock
        self.audit = audit or (lambda action, details: None)
        self.disk_free = disk_free or (lambda p: shutil.disk_usage(p).free)
        self.origin_override, self.classification = origin, classification
        # Zeek completion of partial chunks is off unless the caller wires it (it may start WSL).
        self.complete, self.lab_only = complete, lab_only
        # Single capture: by default the pipeline only attaches to the consented capture (attach); its own
        # dumpcap (start) exists for isolated tests and stays refused otherwise.
        self.own_producer = own_producer
        # Raw PCAP reaches the disk only on a verified encrypted volume (disk_encryption.py); no bypass.
        self.encryption_gate = encryption_gate or (lambda root: de.raw_pcap_gate(
            root, Path(root).parent / de.ATTESTATION_FILE))
        self.zeek_ready = zeek_ready or (lambda: False)
        self.state, self.stop_reason, self.analysis_paused = "idle", None, False
        self.session_id = self.dirs = self.policy = self.producer = self.origin = None
        self.next_seq, self.attempts, self.lock = 1, {}, threading.RLock()

    # -------------------------------------------------- lifecycle
    def start(self, consent: dict | None, adapter: dict, *, popen=subprocess.Popen, args_builder=producer_args):
        """Standalone producer (own dumpcap). Refused unless own_producer=True: use attach() instead."""
        with self.lock:
            if not self.own_producer:
                raise PipelineError("single_capture_required")
            policy = self._open_session(consent, adapter)
            self.producer = Producer(args_builder(adapter, self.dirs["incoming"], policy), popen)
            self.producer.start()
            self._started(consent, policy)

    def attach(self, consent: dict | None, adapter: dict) -> ChunkWriter:
        """Spool consumer for the single consented capture. Returns the writer ``Capture.start(spool=...)``
        feeds; every gate (raw consent, lab only, encryption, budget, disk) is checked here first."""
        with self.lock:
            policy = self._open_session(consent, adapter)

            def failed(code, _sid=self.session_id):
                self.audit("capture.spool_writer_failed", {"sessionId": _sid, "error": code})

            self.producer = ChunkWriter(self.dirs["incoming"], policy, adapter["id"], clock=self.clock,
                                        on_error=failed)
            self._started(consent, policy)
            return self.producer

    def _started(self, consent, policy):
        self.state, self.stop_reason, self.analysis_paused = "capturing", None, False
        self.audit("capture.spool_start", {"sessionId": self.session_id, "consentId": consent["id"],
                                           **policy.public()})

    def _open_session(self, consent: dict | None, adapter: dict) -> SpoolPolicy:
        with self.lock:
            if self.state in ("capturing", "stopping"):
                raise PipelineError("capture_busy")
            if not consent or consent.get("purpose") != PURPOSE or consent.get("rawPcapToDisk") is not True:
                raise PipelineError("raw_pcap_consent_required")
            if consent.get("interface") != adapter.get("id"):
                raise PipelineError("consent_interface_mismatch")
            if self.lab_only and not (adapter.get("lab") and consent.get("adapterKind") == "lab"):
                # Until live acceptance, raw PCAP is spooled only from the isolated Npcap loopback lab.
                raise PipelineError("physical_capture_not_accepted")
            policy = SpoolPolicy.from_consent(consent)
            self._check_budget()
            enc = self.encryption_gate(self.root)
            if enc.get("state") != "PASS":
                self.audit("capture.spool_encryption_blocked",
                           {"reasons": enc.get("reasons"), "volume": enc.get("volume")})
                raise PipelineError("disk_encryption_not_verified", ",".join(enc.get("reasons") or ["unknown"]))
            self.root.mkdir(parents=True, exist_ok=True)
            if is_reparse(self.root):
                raise PipelineError("unsafe_path", "spool root")
            if self.disk_free(self.root) < policy.quota_bytes + DISK_FLOOR:
                raise PipelineError("disk_reserve")
            session = self.root / consent["sessionId"]
            session.mkdir()  # never reuse a directory someone else prepared
            self.dirs = {name: session / name for name in DIRS}
            for d in self.dirs.values():
                d.mkdir()
            self.session_id, self.policy, self.next_seq, self.attempts = consent["sessionId"], policy, 1, {}
            self.origin = self.origin_override or ("lab_live" if consent.get("adapterKind") == "lab" else "live")
            _atomic_json(session / "session.json", {"session_id": self.session_id, "consent_id": consent["id"],
                                                     "origin": self.origin, "policy": policy.public(),
                                                     "seconds": policy.seconds})
            return policy

    def recover(self) -> list[str]:
        """After a restart: adopt one unfinished session (no producer is restarted). Files left in ``incoming``
        are sealed as closed (the producer is gone); sealed chunks are re-verified and analysed by ``tick``."""
        if not self.root.is_dir() or is_reparse(self.root):
            return []
        for session in sorted(self.root.iterdir()):
            meta_path = session / "session.json"
            if is_reparse(session) or not session.is_dir() or not regular_file(meta_path):
                continue
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            pol = meta["policy"]
            self.session_id, self.origin = meta["session_id"], self.origin_override or meta["origin"]
            self.policy = SpoolPolicy(quota_bytes=pol["quota_bytes"], retention_s=pol["retention_s"],
                                      snaplen=pol["snaplen"], seconds=meta["seconds"])
            self.dirs = {name: session / name for name in DIRS}
            for d in self.dirs.values():
                if d.exists() and is_reparse(d):
                    raise PipelineError("unsafe_path", d.name)
                d.mkdir(exist_ok=True)
            seqs = [e["seq"] for e in self.ledger.entries()
                    if e.get("session_id") == self.session_id and isinstance(e.get("seq"), int)]
            self.next_seq, self.producer, self.attempts = max(seqs, default=0) + 1, None, {}
            self.state, self.stop_reason = "stopped", "recovered_after_restart"
            for p in list(self.dirs["work"].iterdir()):  # interrupted mid-analysis: back to the queue, re-verified
                os.replace(p, self.dirs["sealed"] / p.name)
            self.audit("capture.spool_recover", {"sessionId": self.session_id})
            return [self.session_id]  # one session at a time; finalize() before recovering the next
        return []

    def _check_budget(self):
        if self.budget is not None:
            try:
                self.budget()
            except Exception as exc:  # noqa: BLE001 - any budget refusal is a resource stop
                raise PipelineError("resource_pressure", str(exc)) from None

    def stop(self, reason: str):
        with self.lock:
            if self.producer is not None:
                self.producer.stop()
            if self.state == "capturing":
                self.stop_reason = reason
                self.audit("capture.spool_stop", {"sessionId": self.session_id, "reason": reason})
            self.state = "stopped"
            if self.dirs is not None:
                self._seal(producer_running=False)

    def tick(self, analyse: bool = True):
        """One guard + seal + analyse + retention pass. ``analyse=False`` seals and sweeps only: no engine runs
        (the server keeps engines unarmed until an administrator starts a consented spool session)."""
        with self.lock:
            if self.dirs is None:
                return
            running = self.producer is not None and self.producer.running()
            if self.state == "capturing" and not running:
                self.state, self.stop_reason = "stopped", self.stop_reason or "producer_exited"
            try:
                self._check_budget()
                self.analysis_paused = False
            except PipelineError:
                self.analysis_paused = True
                if self.state == "capturing":
                    self.stop("resource_pressure")
            if self.state == "capturing":
                if self.disk_bytes() >= self.policy.quota_bytes:
                    self.stop("quota_exhausted")
                elif self.disk_free(self.root) < DISK_FLOOR:
                    self.stop("disk_reserve")
            self._seal(producer_running=self.state == "capturing" and self.producer.running())
            if analyse and not self.analysis_paused:
                self._process()
                self._complete_partials()
            self._retention_sweep()

    def finalize(self, analyse: bool = True) -> dict:
        """Stop, drain the queue and remove transient directories. Retained/quarantined chunks stay until their
        retention expires; they are listed, never silently removed."""
        with self.lock:
            if self.dirs is None:
                return {"clean": True, "remaining": []}
            self.stop(self.stop_reason or "finalized")
            if analyse and not self.analysis_paused:
                self._process()
                self._complete_partials()
            self._retention_sweep()
            for name in ("incoming", "sealed", "work"):
                d = self.dirs[name]
                leftovers = [p.name for p in d.iterdir()] if d.exists() else []
                if leftovers and name != "sealed":
                    raise PipelineError("cleanup_incomplete", f"{name}: {leftovers}")
                if not leftovers and d.exists():
                    d.rmdir()
            remaining = sorted(p.relative_to(self.root).as_posix() for d in ("sealed", "retained", "quarantine")
                               for p in (self.dirs[d].iterdir() if self.dirs[d].exists() else ())
                               if CHUNK_RE.match(p.name) or p.suffix == ".pcap")
            for name in ("retained", "quarantine"):
                d = self.dirs[name]
                if d.exists() and not any(d.iterdir()):
                    d.rmdir()
            session = self.root / self.session_id
            if not remaining and regular_file(session / "session.json"):
                (session / "session.json").unlink()
            if session.exists() and not any(session.iterdir()):
                session.rmdir()
            self.state = "finalized"
            return {"clean": not remaining, "remaining": remaining}

    def disk_bytes(self) -> int:
        if self.dirs is None:
            return 0
        return sum(p.stat().st_size for d in self.dirs.values() if d.exists() for p in d.iterdir() if p.is_file())

    # -------------------------------------------------- sealing
    def _quarantine(self, path: Path, reason: str, seq=None, sha=None):
        target = self.dirs["quarantine"] / f"q-{secrets.token_hex(6)}.pcap"
        if regular_file(path):
            os.replace(path, target)
        elif os.path.lexists(path):
            os.unlink(path)  # a link is removed, never followed; its target is untouched
        marker = path.with_name(path.name + ".done")
        if regular_file(marker):
            marker.unlink()
        self.ledger.append({"event": "quarantined", "seq": seq, "sha256": sha, "reason": reason,
                            "session_id": self.session_id, "at": _now(self.clock)})
        self.audit("capture.spool_quarantine", {"sessionId": self.session_id, "seq": seq, "reason": reason})

    def _seal(self, producer_running: bool):
        incoming = self.dirs["incoming"]
        ring, other = [], []
        for p in incoming.iterdir():
            m = RING_RE.match(p.name)
            (ring if m and regular_file(p) else other).append((int(m.group(1)) if m else 0, p))
        for _, p in other:
            self._quarantine(p, "unexpected_file")
        ring.sort()
        closed = ring[:-1] if producer_running else ring
        for _, path in closed:
            scan = pcap_scan(path)
            if not scan["ok"]:
                self._quarantine(path, scan["reason"])
                continue
            truncated = 0
            if scan["tail"]:
                if producer_running:  # a rotated file must end on a record boundary
                    self._quarantine(path, "truncated_record")
                    continue
                with path.open("r+b") as fh:  # producer gone: drop the partial last record only
                    fh.truncate(scan["end"])
                truncated = scan["tail"]
            if scan["packets"] == 0:  # header only: nothing to analyse; recorded, then removed
                self.ledger.append({"event": "deleted", "reason": "empty_chunk", "bytes": scan["end"],
                                    "session_id": self.session_id, "at": _now(self.clock)})
                secure_delete(path)
                continue
            seq = self.next_seq
            self.next_seq += 1
            target = self.dirs["sealed"] / f"chunk-{seq:06d}.pcap"
            os.replace(path, target)
            os.chmod(target, stat.S_IREAD)
            sha, size = _sha256(target), target.stat().st_size
            _atomic_json(target.with_name(target.name + ".done"), {"sha256": sha, "bytes": size, "seq": seq})
            self.ledger.append({"event": "sealed", "seq": seq, "sha256": sha, "bytes": size,
                                "packets": scan["packets"], "truncated_tail_bytes": truncated,
                                "session_id": self.session_id, "at": _now(self.clock)})

    # -------------------------------------------------- analysis
    def _claim(self, chunk: Path):
        marker = chunk.with_name(chunk.name + ".done")
        seq = int(CHUNK_RE.match(chunk.name).group(1))
        if not regular_file(chunk) or not regular_file(marker):
            self._quarantine(chunk, "not_regular_file", seq)
            return None
        work = self.dirs["work"] / chunk.name
        os.replace(chunk, work)
        try:
            meta = json.loads(marker.read_text(encoding="utf-8"))
            want = (str(meta["sha256"]), int(meta["bytes"]), int(meta["seq"]))
        except (OSError, ValueError, KeyError, TypeError):
            marker.unlink(missing_ok=True)
            self._quarantine(work, "marker_invalid", seq)
            return None
        marker.unlink()
        if want[2] != seq or work.stat().st_size != want[1] or _sha256(work) != want[0]:
            self._quarantine(work, "integrity_mismatch", seq, want[0])
            return None
        return seq, work, want[0], want[1]

    def _process(self):
        for chunk in sorted(p for p in self.dirs["sealed"].iterdir() if CHUNK_RE.match(p.name)):
            claimed = self._claim(chunk)
            if claimed is None:
                continue
            seq, work, sha, size = claimed
            entry = {"event": "analysis", "seq": seq, "sha256": sha, "bytes": size, "session_id": self.session_id}
            prior = self.ledger.terminal().get(sha)
            if prior is not None:
                self.ledger.append(entry | {"status": "duplicate", "run_id": prior.get("run_id"),
                                            "duplicate_of": prior.get("seq"), "at": _now(self.clock)})
                self._delete(work, seq, sha, "duplicate")
                continue
            try:
                res = self.analyze(work, self.runs_dir, origin=self.origin, classification=self.classification,
                                   display_name=work.name)
            except Exception as exc:  # noqa: BLE001 - a failure keeps the chunk and its metadata
                self._failed(work, seq, sha, entry, exc)
                continue
            run_dir = Path(res["run_dir"])
            manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            engine_sha = (manifest.get("pcap") or {}).get("sha256")
            if engine_sha != sha:  # the engines must have read exactly the sealed bytes
                self._quarantine(work, "engine_hash_mismatch", seq, sha)
                continue
            engines = res.get("engines") or {}
            zeek_ok = engines.get("zeek", {}).get("status") == "succeeded"
            status = "duplicate" if res.get("duplicate") else "analysed" if zeek_ok else "partial"
            self.ledger.append(entry | {"status": status, "run_id": res["run_id"], "engines": engines,
                                        "at": _now(self.clock)})
            if self.sink is not None and not res.get("duplicate"):
                self.sink(run_dir)
            if status == "partial":  # Suricata published; the raw chunk is kept (bounded) for a later Zeek pass
                os.replace(work, self.dirs["retained"] / work.name)
                failed = {k: v for k, v in engines.items() if v.get("status") != "succeeded"}
                self.audit("capture.spool_engine_partial", {
                    "sessionId": self.session_id, "seq": seq,
                    "failed": {k: {"status": v.get("status"), "error": v.get("error_code")}
                               for k, v in failed.items()}})
            else:
                self._delete(work, seq, sha, "analysed" if status == "analysed" else "duplicate")

    def _complete_partials(self):
        """Add Zeek to the Suricata-only run of each retained partial chunk. Suricata never runs again, a
        Zeek attempt is made only while Zeek is ready, at most MAX_ATTEMPTS times per chunk, and a chunk that
        is not completed stays retained until its retention expires."""
        if self.complete is None:
            return
        d = self.dirs["retained"]
        chunks = sorted(p for p in d.iterdir() if CHUNK_RE.match(p.name)) if d.exists() else []
        if not chunks:
            return
        entries = self.ledger.entries()
        last = {}
        for e in entries:
            if e["event"] == "analysis" and e.get("session_id") == self.session_id:
                last[e["seq"]] = e
        for path in chunks:
            seq = int(CHUNK_RE.match(path.name).group(1))
            entry = last.get(seq)
            if entry is None or entry.get("status") != "partial" or not regular_file(path):
                continue  # failed or unknown chunks are not retried here; retention handles them
            sha = entry["sha256"]
            tries = sum(1 for e in entries if e["event"] == "analysis_attempt_failed" and e.get("engine") == "zeek"
                        and e.get("sha256") == sha and e.get("session_id") == self.session_id)
            if tries >= MAX_ATTEMPTS or not self.zeek_ready():
                continue
            if path.stat().st_size != entry["bytes"] or _sha256(path) != sha:
                self._quarantine(path, "integrity_mismatch", seq, sha)
                continue
            run_dir = ie.run_dir_for(self.runs_dir, entry["run_id"])
            if run_dir is None:
                continue
            base = {"event": "analysis", "seq": seq, "sha256": sha, "bytes": entry["bytes"],
                    "session_id": self.session_id, "engine": "zeek"}
            try:
                res = self.complete(path, run_dir)
            except Exception as exc:  # noqa: BLE001 - the Suricata result stays published; the chunk stays retained
                code = getattr(exc, "code", None) or type(exc).__name__
                self.ledger.append({"event": "analysis_attempt_failed", "seq": seq, "sha256": sha, "engine": "zeek",
                                    "attempt": tries + 1, "error_code": code, "session_id": self.session_id,
                                    "at": _now(self.clock)})
                self.audit("capture.spool_zeek_retry_failed", {"sessionId": self.session_id, "seq": seq,
                                                               "attempt": tries + 1, "error": code})
                if tries + 1 >= MAX_ATTEMPTS:
                    self.audit("capture.spool_zeek_retry_exhausted",
                               {"sessionId": self.session_id, "seq": seq, "error": code})
                continue
            self.ledger.append(base | {"status": "analysed", "run_id": res["run_id"], "engines": res.get("engines"),
                                       "at": _now(self.clock)})
            if self.sink is not None and not res.get("duplicate"):
                self.sink(Path(res["run_dir"]))
            self._delete(path, seq, sha, "analysed")

    def _failed(self, work: Path, seq: int, sha: str, entry: dict, exc: Exception):
        code = getattr(exc, "code", None) or ("live_origin_not_accepted" if isinstance(exc, ValueError)
                                              else type(exc).__name__)
        n = self.attempts.get(sha, 0) + 1
        self.attempts[sha] = n
        self.ledger.append({"event": "analysis_attempt_failed", "seq": seq, "sha256": sha, "attempt": n,
                            "error_code": code, "session_id": self.session_id, "at": _now(self.clock)})
        if n < MAX_ATTEMPTS and code not in ("live_origin_not_accepted",):
            target = self.dirs["sealed"] / work.name
            os.replace(work, target)
            _atomic_json(target.with_name(target.name + ".done"), {"sha256": sha, "bytes": entry["bytes"], "seq": seq})
            return
        self.ledger.append(entry | {"status": "failed", "error_code": code, "attempt": n, "at": _now(self.clock)})
        os.replace(work, self.dirs["retained"] / work.name)
        self.audit("capture.spool_analysis_failed", {"sessionId": self.session_id, "seq": seq, "error": code})

    def _delete(self, path: Path, seq, sha, reason: str):
        secure_delete(path)
        self.ledger.append({"event": "deleted", "seq": seq, "sha256": sha, "reason": reason,
                            "session_id": self.session_id, "at": _now(self.clock)})

    def _retention_sweep(self):
        now = self.clock()
        for name in ("retained", "quarantine"):
            d = self.dirs[name]
            if not d.exists():
                continue
            for p in list(d.iterdir()):
                if not regular_file(p):
                    continue
                if now - p.stat().st_mtime >= self.policy.retention_s:
                    m = CHUNK_RE.match(p.name)
                    reason = f"retention_expired_{'unanalysed' if name == 'quarantine' else 'retained'}"
                    self._delete(p, int(m.group(1)) if m else None, None, reason)
                    self.audit("capture.spool_retention_delete", {"sessionId": self.session_id, "file": p.name,
                                                                  "reason": reason})

    # -------------------------------------------------- status
    def status(self) -> dict:
        with self.lock:
            counts = {name: (sum(1 for p in d.iterdir() if p.suffix == ".pcap") if d.exists() else 0)
                      for name, d in (self.dirs or {}).items()}
            return {"state": self.state, "stop_reason": self.stop_reason, "analysis_paused": self.analysis_paused,
                    "session_id": self.session_id, "policy": self.policy.public() if self.policy else None,
                    "queue": counts, "bytes_on_disk": self.disk_bytes(), "origin": self.origin}


def spool_status(profile: Path, consents: SpoolConsentStore | None, pipeline: CapturePipeline | None = None) -> dict:
    """What the SOC shows. Only the admin spool start (capture_service, Phase 4C) attaches a spool; the producer
    state is reported, not faked."""
    granted = [c for c in (consents.list() if consents else []) if c["state"] == "active"]
    return {
        "raw_pcap_consent": {"granted": bool(granted), "active": len(granted)},
        "producer": pipeline.status() if pipeline else {"state": "not_started", "stop_reason": None},
        "ledger": ledger_summary(profile / "pcap-spool-ledger.jsonl"),
        "policy_limits": {"max_minutes": MAX_MINUTES, "max_quota_mib": MAX_QUOTA_MIB,
                          "max_retention_hours": MAX_RETENTION_HOURS, "snaplen": [MIN_SNAPLEN, MAX_SNAPLEN],
                          "chunk_seconds": CHUNK_SECONDS, "chunk_max_mib": CHUNK_MAX_BYTES // 1024**2,
                          "disk_floor_gib": DISK_FLOOR // 1024**3},
        "privacy": {"raw_pcap_persistent": False, "ledger_has_packet_bytes": False,
                    "delete_after_analysis": True, "metadata_capture_default": "memory_only_no_raw_pcap"},
        "live_capture": "requires_separate_consent",
        "live_publish": "blocked_until_live_acceptance",
    }


__all__ = ["CapturePipeline", "Ledger", "PipelineError", "Producer", "SpoolConsentStore", "SpoolPolicy",
           "ledger_summary", "pcap_scan", "producer_args", "secure_delete", "spool_status"]
