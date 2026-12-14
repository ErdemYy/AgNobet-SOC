"""Demo Studio: the presentation surface over the real AğNöbet pipeline (no separate demo engine).

What it serves:

* a scenario library whose status is derived from what the SOC holds right now and from hash-verified recordings;
  nothing is "ready" because a list says so;
* offline PCAP analysis through the existing ``ids_engines.analyze_offline`` (Suricata 8.0.8 native, Zeek 9.0.2 in
  WSL when its gates pass), for a catalogued recording or an uploaded PCAP/PCAPNG;
* a health view (engines, memory, recordings, recorded results, isolated live lab conditions);
* hash-pinned recorded results, always labelled ``recorded``, for when engines or memory are not available.

Rules kept from the earlier phases:

* an offline analysis is never ``live``: catalogued recordings keep their own origin (synthetic lab fixtures are
  ``lab_simulation``), uploads are ``pcap_replay``;
* PCAP bytes are data only: magic and record structure are checked in memory, the stored copy has a fixed name and
  lives in a temporary directory that is removed after the engines ran;
* an unknown PCAP may carry private traffic, so it is written to disk only when the disk-encryption gate passes;
  catalogued recordings (pinned SHA-256, synthetic or public dataset excerpts) do not need it;
* a recording whose bytes the SOC already holds is re-analysed into a separate ``demo_runs`` directory and compared
  with the recorded result; it is not loaded into the SOC a second time;
* the live lab is only described here; starting it goes through the Phase 4C admin spool API and its tokens.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

import ids_engines as ie
import soc_engine

MAX_UPLOAD_BYTES = 64 * 1024 * 1024
ENGINE_MEMORY_MIB = 512
RECORDED_FILE = Path(__file__).resolve().parent / "demo" / "recorded-results.json"
RECORDED_SHA256 = "a3b030832fb4f8173deb37cad2c0f7c7123ff1fb3a929f653a6c1d00eea76727"
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._()\-]{0,94}\.(pcap|pcapng|cap)$")
PCAP_MAGIC = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">", b"\x4d\x3c\xb2\xa1": "<", b"\xa1\xb2\x3c\x4d": ">"}
LINKTYPES = {0: "null", 1: "ethernet", 101: "raw", 113: "linux_sll", 228: "ipv4", 229: "ipv6", 276: "linux_sll2"}
REPO = soc_engine.REPO_ROOT
APP = soc_engine.SOURCE_DIR
# Checked against the publisher's page on 2026-12-12: a citation is required; no redistribution terms are stated.
CIC_LICENSE = ("UNB CIC: citation of the CIC-IDS2017 dataset and Sharafaldin, Lashkari, Ghorbani, ICISSP 2018 required; "
               "the publisher states no redistribution terms (https://www.unb.ca/cic/datasets/ids-2017.html)")

# Recordings that already exist in this project. Nothing here is invented: each has a pinned SHA-256 and the
# places it can be found (source checkout, packaged runtime, showcase build).
RECORDINGS = (
    {"id": "lab-fixture", "file": "agnobet-lab-fixture.pcap", "sha256": ie.FIXTURE_SHA256, "size": 3136,
     "packets": 36, "origin": "lab_simulation", "classification": "lab_fixture", "synthetic": True,
     "source": "agnobet_ingest.fixture (deterministic generator in this repository)", "license": "project_own",
     "engines": ["suricata", "zeek"],
     "paths": ("fixtures/agnobet-lab-fixture.pcap", "@repo/data/fixtures/agnobet-lab-fixture.pcap",
               "@repo/data/runs/596049a42fd34173b3c3377437254190/input/capture.pcap")},
    {"id": "detection-scenarios", "file": "agnobet-detection-scenarios.pcap",
     "sha256": "30fd99cb5954f08422041f44e372a852fb66c9eda243a432e78a2060a2439ed5", "size": 27669512,
     "packets": 35551, "origin": "lab_simulation", "classification": "lab_fixture", "synthetic": True,
     "source": "agnobet_detector.scenario.write_scenarios (deterministic generator in this repository)",
     "license": "project_own", "engines": ["suricata", "zeek"],
     "paths": ("fixtures/agnobet-detection-scenarios.pcap", "@repo/data/fixtures/agnobet-detection-scenarios.pcap",
               "@repo/data/e2e-test/runs/ed147e2d03dc43b58c31e93847e42f47/input/capture.pcap")},
    {"id": "cicids2017-portscan", "file": "portscan.pcap",
     "sha256": "6c529ee4a0e8994ae81399dfb512fc0cab955f12fd5fae77e7c4201cf26c3e84", "size": 146412, "packets": 2028,
     "origin": "pcap_replay", "classification": "public_dataset", "synthetic": False,
     "source": "CIC-IDS2017 (UNB CIC), 2017-07-07 PortScan excerpt", "license": CIC_LICENSE,
     "engines": ["live_ids_replay"], "paths": ("showcase/portscan.pcap",)},
    {"id": "cicids2017-dos", "file": "dos.pcap",
     "sha256": "8fa08805822298763fb07480c454f75cb08f65715cdd89ece6a5a441c7f3acf4", "size": 27574, "packets": 335,
     "origin": "pcap_replay", "classification": "public_dataset", "synthetic": False,
     "source": "CIC-IDS2017 (UNB CIC), 2017-07-05 DoS excerpt", "license": CIC_LICENSE,
     "engines": ["live_ids_replay"], "paths": ("showcase/dos.pcap",)},
    {"id": "cicids2017-ddos", "file": "ddos.pcap",
     "sha256": "c9890ffa24ffe7e19416d174db556947e86eb69ad957011de0ae589534e7d974", "size": 1224534,
     "packets": 17033, "origin": "pcap_replay", "classification": "public_dataset", "synthetic": False,
     "source": "CIC-IDS2017 (UNB CIC), 2017-07-07 DDoS excerpt", "license": CIC_LICENSE,
     "engines": ["live_ids_replay"], "paths": ("showcase/ddos.pcap",)},
)
# Distribution (Phase 4J-R). "packaged": the project's own synthetic recordings, required by Demo Studio and shipped
# in the Windows package. "not_distributed": CIC-IDS2017 excerpts, kept in the catalogue (hash, source, research
# history) but never redistributed: optional, present only where the user placed a permitted copy themselves.
DISTRIBUTION = {"lab-fixture": "packaged", "detection-scenarios": "packaged", "cicids2017-portscan": "not_distributed",
                "cicids2017-dos": "not_distributed", "cicids2017-ddos": "not_distributed"}
for _rec in RECORDINGS:
    _rec["distribution"] = DISTRIBUTION[_rec["id"]]
    _rec["required"] = _rec["distribution"] == "packaged"
BY_SHA = {r["sha256"]: r for r in RECORDINGS}

# kind: "signals" (all rules must be present in the SOC), "normal", "soc", "shadow", "live".
SCENARIOS = (
    {"id": "01", "key": "portscan", "kind": "signals", "rules": ["port_scan.vertical_port_scan"],
     "recording": "detection-scenarios", "engine": "zeek+behaviour", "category": "reconnaissance",
     "links": ["/detections", "/incidents"]},
    {"id": "02", "key": "horizontal_portscan", "kind": "signals", "rules": ["port_scan.horizontal_port_scan"],
     "recording": "detection-scenarios", "engine": "zeek+behaviour", "category": "reconnaissance",
     "links": ["/detections"]},
    {"id": "03", "key": "dns", "kind": "signals",
     "rules": ["dns_tunneling.dns_long_label_tunneling", "dga.dns_high_entropy_nxdomain"],
     "recording": "detection-scenarios", "engine": "zeek+behaviour", "category": "command_and_control",
     "links": ["/detections"]},
    {"id": "04", "key": "ssh", "kind": "signals", "rules": ["ssh_bruteforce.ssh_connection_burst"],
     "recording": "detection-scenarios", "engine": "zeek+behaviour", "category": "credential_access",
     "links": ["/detections"]},
    {"id": "05", "key": "suricata_signature", "kind": "signals", "rules": ["ids_signature.suricata_sid_9000001"],
     "recording": "lab-fixture", "engine": "suricata", "category": "signature", "links": ["/detections"]},
    {"id": "06", "key": "beaconing", "kind": "signals", "rules": ["beaconing.periodic_http_beacon"],
     "recording": "detection-scenarios", "engine": "zeek+behaviour", "category": "command_and_control",
     "links": ["/detections"], "liveShadow": True},
    {"id": "07", "key": "udp_icmp_flood", "kind": "shadow", "rules": [], "recording": None,
     "engine": "live_ids_shadow", "category": "impact",
     "evidence": "docs/evidence/threat-detection-phase5b/udp-icmp-shadow-eval.json"},
    {"id": "08", "key": "normal", "kind": "normal", "rules": [], "recording": "lab-fixture",
     "engine": "suricata+zeek+behaviour", "category": "baseline", "links": ["/telemetry"],
     "evidence": "docs/evidence/threat-detection-phase5b/udp-icmp-shadow-eval.json"},
    {"id": "09", "key": "soc_case", "kind": "soc", "rules": [], "recording": None, "engine": "soc",
     "category": "response", "links": ["/incidents", "/admin/audit"]},
    {"id": "10", "key": "live_portscan", "kind": "live", "rules": [], "recording": None,
     "engine": "dumpcap+suricata+zeek", "category": "reconnaissance", "links": ["/live"]},
)


class DemoError(Exception):
    def __init__(self, code, status=422):
        super().__init__(code)
        self.code, self.status = code, status


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _candidates(rec, roots=None):
    roots = roots or {"app": APP, "repo": REPO}
    for rel in rec["paths"]:
        yield roots["repo"] / rel[6:] if rel.startswith("@repo/") else roots["app"] / rel


def locate(rec, roots=None) -> tuple[Path | None, str]:
    """The first copy whose size and SHA-256 match the pin; otherwise why none did."""
    reason = "recording_missing"
    for path in _candidates(rec, roots):
        try:
            if not path.is_file() or path.is_symlink():
                continue
            if path.stat().st_size != rec["size"]:
                reason = "recording_size_mismatch"
                continue
            if _sha256_file(path) != rec["sha256"]:
                reason = "recording_hash_mismatch"
                continue
            return path, "verified"
        except OSError:
            reason = "recording_unreadable"
    return None, reason


def inspect_pcap(data: bytes) -> dict:
    """Structure check of a classic PCAP or PCAPNG held in memory. Anything else (executables, archives, text,
    truncated or oversized records) is refused before a byte reaches the disk."""
    if not 24 <= len(data) <= MAX_UPLOAD_BYTES:
        raise DemoError("pcap_size")
    magic = data[:4]
    if magic in PCAP_MAGIC:
        e = PCAP_MAGIC[magic]
        major, minor, _, _, snaplen, link = struct.unpack(e + "HHiIII", data[4:24])
        if (major, minor) != (2, 4) or not 0 < snaplen <= 262144 or (link & 0xFFFF) not in LINKTYPES:
            raise DemoError("pcap_header_invalid")
        off, packets = 24, 0
        while off < len(data):
            if off + 16 > len(data):
                raise DemoError("pcap_truncated")
            _, _, caplen, origlen = struct.unpack(e + "IIII", data[off:off + 16])
            if caplen > snaplen or caplen > origlen or off + 16 + caplen > len(data):
                raise DemoError("pcap_record_invalid")
            off += 16 + caplen
            packets += 1
        return {"format": "pcap", "linktype": LINKTYPES[link & 0xFFFF], "packets": packets}
    if magic == b"\x0a\x0d\x0d\x0a" and len(data) >= 28:
        bom = data[8:12]
        e = "<" if bom == b"\x4d\x3c\x2b\x1a" else ">" if bom == b"\x1a\x2b\x3c\x4d" else None
        if e is None:
            raise DemoError("pcap_header_invalid")
        off, packets, interfaces = 0, 0, 0
        while off < len(data):
            if off + 12 > len(data):
                raise DemoError("pcap_truncated")
            btype, blen = struct.unpack(e + "II", data[off:off + 8])
            if blen < 12 or blen % 4 or off + blen > len(data) or \
                    struct.unpack(e + "I", data[off + blen - 4:off + blen])[0] != blen:
                raise DemoError("pcap_record_invalid")
            if btype == 1:
                interfaces += 1
                if (struct.unpack(e + "H", data[off + 8:off + 10])[0]) not in LINKTYPES:
                    raise DemoError("pcap_header_invalid")
            elif btype in (2, 3, 6):
                packets += 1
            off += blen
        if interfaces == 0:
            raise DemoError("pcap_header_invalid")
        return {"format": "pcapng", "linktype": "pcapng", "packets": packets}
    raise DemoError("pcap_magic")


def safe_name(name) -> str:
    if not isinstance(name, str) or "/" in name or "\\" in name or ".." in name or not NAME.fullmatch(name.strip()):
        raise DemoError("pcap_name")
    return name.strip()


def recorded_results(path: Path = RECORDED_FILE, pin: str | None = None) -> dict | None:
    """The recorded (earlier, real) analysis results; refused when the file does not match its pin."""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return None
    if hashlib.sha256(raw).hexdigest() != (pin or RECORDED_SHA256):
        return None
    data = json.loads(raw)
    return data | {"label": "recorded", "integrity": "verified"}


def run_summary(run_dir: Path) -> dict:
    manifest = json.loads((Path(run_dir) / "manifest.json").read_bytes())
    _, events = soc_engine._parse_run_events(Path(run_dir), allow_lab_live=False)
    return {"runId": manifest["run_id"], "origin": manifest.get("origin"),
            "classification": manifest.get("classification"), "pcapSha256": manifest["pcap"]["sha256"],
            "engines": {name: {"version": e.get("version"), "status": e.get("status"),
                               "logFiles": e.get("log_files") or {}}
                        for name, e in manifest.get("engines", {}).items()},
            "eventKinds": dict(Counter(e["kind"] for e in events)), "events": len(events)}


def build_recorded(soc, out: Path = RECORDED_FILE) -> str:
    """Freeze what the packaged runs produced (engine logs, events, signals, incidents) into the recorded file.
    Run by the developer, never by the server; returns the SHA-256 to pin."""
    runs = {}
    for run in soc.runs.values():
        rec = BY_SHA.get(run["pcap_sha256"])
        if rec is None:
            continue
        run_dir = next(d for d in soc_engine._discover_run_dirs(soc.profile, (soc.engine_runs_dir,))
                       if json.loads((d / "manifest.json").read_bytes())["run_id"] == run["id"])
        summary = run_summary(run_dir)
        summary["manifestSha256"] = _sha256_file(run_dir / "manifest.json")
        summary["signals"] = sorted(
            ({"detector": s["detector"], "rule": s["rule"], "severity": s["severity"],
              "mitre": s.get("mitre_techniques") or [], "detectedAt": s["detected_at"],
              "evidence": s["evidence_count"]}
             for s in soc.signals if run["id"] in s["run_ids"]), key=lambda s: (s["detector"], s["rule"]))
        runs[rec["id"]] = summary
    incidents = sorted(({"severity": i["severity"], "rules": sorted(i["rules"]), "signals": i["signal_count"],
                         "mitre": i.get("mitre_techniques") or [], "detectors": sorted(i.get("detectors") or []),
                         "titleEn": i["title_en"], "titleTr": i["title_tr"]} for i in soc.incidents_by_id.values()),
                       key=lambda i: (i["severity"], i["detectors"], i["titleEn"]))
    udp = json.loads((REPO / "docs/evidence/threat-detection-phase5b/udp-icmp-shadow-eval.json").read_bytes())
    data = {"schema": "agnobet-demo-recorded-v1", "recordedAt": time.strftime("%Y-%m-%d", time.gmtime()),
            "note": "Earlier real engine analyses of the catalogued recordings. Shown as recorded, never as new.",
            "runs": runs, "incidents": incidents,
            "udpIcmpShadow": {"total": udp["cse_cic_ids2018_windows"]["total"],
                              "source": "docs/evidence/threat-detection-phase5b/udp-icmp-shadow-eval.json"}}
    raw = (json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


class DemoStudio:
    def __init__(self, profile: Path, soc, spool, *, reserve, engines_health, encryption_gate=None,
                 analyze=ie.analyze_offline, roots=None, recorded=recorded_results, adapters=lambda: []):
        self.profile, self.soc, self.spool = Path(profile), soc, spool
        self.reserve, self.engines_health, self.analyze_fn = reserve, engines_health, analyze
        self.encryption_gate = encryption_gate or (lambda: spool.encryption(probe=True))
        self.roots, self.recorded_fn, self.adapters = roots, recorded, adapters
        self.lock = threading.Lock()
        self.demo_runs = self.profile / "demo_runs"

    # ------------------------------------------------------------------ catalogue
    def _rules_present(self):
        present = {}
        for s in self.soc.signals:
            present.setdefault(f"{s['detector']}.{s['rule']}", []).append(s)
        return present

    def recordings(self) -> list[dict]:
        out = []
        for rec in RECORDINGS:
            path, state = locate(rec, self.roots)
            out.append({k: rec[k] for k in ("id", "file", "sha256", "size", "packets", "origin", "classification",
                                             "synthetic", "source", "license", "engines", "distribution",
                                             "required")}
                       | {"available": path is not None, "integrity": state,
                          "inSoc": any(r["pcap_sha256"] == rec["sha256"] for r in self.soc.runs.values())})
        return out

    def scenarios(self, recordings=None, live=None) -> list[dict]:
        recordings = {r["id"]: r for r in (recordings or self.recordings())}
        present = self._rules_present()
        live = live or self.live_lab()
        out = []
        for sc in SCENARIOS:
            rec = recordings.get(sc["recording"]) if sc["recording"] else None
            signals = [s for rule in sc["rules"] for s in present.get(rule, [])]
            reasons, verified = [], {}
            if sc["kind"] == "signals":
                missing = [r for r in sc["rules"] if r not in present]
                reasons += [f"signal_missing:{r}" for r in missing]
                verified = {"signals": len(signals), "severity": sorted({s["severity"] for s in signals}),
                            "origin": sorted({s["origin"] for s in signals}),
                            "detectedAt": min((s["detected_at"] for s in signals), default=None)}
                status = "blocked" if missing else "ready"
                # Its lab recording is here but has not been analysed in this profile yet: one click runs it.
                if missing and rec is not None and rec["available"] and not rec["inSoc"]:
                    status, reasons = "not_run", ["analysis_not_run"]
                # Analysed, but Zeek (which the behavioural rules need) could not start for lack of free memory:
                # say that, rather than a bare "blocked". The memory gate itself is never bypassed.
                elif missing and rec is not None and rec["inSoc"]:
                    runs = [r for r in self.soc.runs.values() if r["pcap_sha256"] == rec["sha256"]]
                    if runs and all(r.get("zeek_error_code") == "insufficient_memory" for r in runs):
                        status, reasons = "needs_memory", ["zeek_insufficient_memory"]
                if sc.get("liveShadow") and status == "ready":
                    status, reasons = "limited", [*reasons, "live_detector_shadow_only"]
            elif sc["kind"] == "normal":
                fixture = [r for r in self.soc.runs.values() if r["pcap_sha256"] == ie.FIXTURE_SHA256]
                ids = {r["id"] for r in fixture}
                fired = [s for s in self.soc.signals if set(s["run_ids"]) & ids]
                behavioural = [s for s in fired if s["detector"] != "ids_signature"]
                events = [e for e in self.soc.events if e["run_id"] in ids]
                verified = {"events": len(events), "kinds": dict(Counter(e["kind"] for e in events)),
                            "behaviouralSignals": len(behavioural),
                            "signatureCanary": len(fired) - len(behavioural)}
                if not fixture:
                    status, reasons = ("not_run", ["analysis_not_run"]) if rec is not None and rec["available"] \
                        else ("blocked", ["baseline_run_missing"])
                elif behavioural:
                    status, reasons = "blocked", ["baseline_not_negative"]
                else:
                    status = "ready"
            elif sc["kind"] == "soc":
                incidents = list(self.soc.incidents_by_id.values())
                verified = {"incidents": len(incidents), "signals": len(self.soc.signals),
                            "events": len(self.soc.events),
                            "status": dict(Counter(i["status"] for i in incidents))}
                status = "ready" if incidents else "not_run"
                reasons = [] if incidents else ["no_incidents"]
            elif sc["kind"] == "shadow":
                evidence = REPO / sc["evidence"]
                status = "limited" if evidence.is_file() else "blocked"
                reasons = ["shadow_mode_only", "no_pcap_in_kit"] if evidence.is_file() else ["evidence_missing"]
                if evidence.is_file():
                    verified = json.loads(evidence.read_bytes())["cse_cic_ids2018_windows"]["total"]
            else:  # live
                status = "ready" if live["startEnabled"] else "blocked"
                reasons = [c["id"] for c in live["conditions"] if not c["ok"]]
            if rec is not None and not rec["available"] and status == "ready":
                status, reasons = "limited", [*reasons, rec["integrity"]]  # already "recording_<state>"
            mitre = sorted({t for s in signals for t in (s.get("mitre_techniques") or [])})
            out.append({"id": sc["id"], "key": sc["key"], "kind": sc["kind"], "category": sc["category"],
                        "engine": sc["engine"], "rules": sc["rules"], "recording": sc["recording"],
                        "source": rec["origin"] if rec else ("lab_live" if sc["kind"] == "live" else "soc"),
                        "status": status, "reasons": reasons, "verified": verified, "mitre": mitre,
                        "links": sc.get("links", [])})
        return out

    def catalog(self) -> dict:
        recordings = self.recordings()
        live = self.live_lab()
        return {"scenarios": self.scenarios(recordings, live), "recordings": recordings,
                "internetRequired": False, "maxUploadBytes": MAX_UPLOAD_BYTES}

    # ------------------------------------------------------------------ health
    def live_lab(self) -> dict:
        h = self.spool.health()
        reasons = set(h["publish"]["decision"]["reasons"])
        enc = h["encryption"]
        try:
            self.reserve(96 + ENGINE_MEMORY_MIB)
            ram = True
        except (ValueError, OSError):
            ram = False
        lab = next((a for a in self.adapters() if a.get("lab")), None)
        engines = self.engines_health().get("engines", {})
        conditions = [
            {"id": "bitlocker_protection_on", "ok": enc.get("state") == "PASS", "detail": enc.get("reasons", [])},
            {"id": "disk_encryption_accepted", "ok": "disk_encryption_not_verified" not in reasons},
            {"id": "isolation_attestation", "ok": "lab_isolation_not_verified" not in reasons},
            {"id": "source_separation_attestation", "ok": "source_and_permission_tests_not_passed" not in reasons},
            {"id": "memory", "ok": ram},
            {"id": "npcap_lab_interface", "ok": bool(lab and lab.get("ready")), "detail": "lab_adapter_discovered"
             if lab else "adapters_not_discovered"},
            {"id": "switch_engine_publish", "ok": h["publish"]["engineSwitch"] is True},
            {"id": "switch_soc_runs", "ok": h["publish"]["socSwitch"] is True},
            {"id": "engines_ready", "ok": all(engines.get(n, {}).get("state") == "ready" for n in ("suricata", "zeek")),
             "detail": {n: engines.get(n, {}).get("state") for n in ("suricata", "zeek")}},
        ]
        return {"conditions": conditions, "startEnabled": all(c["ok"] for c in conditions),
                "requiresAdmin": True, "requiresExplicitConsent": True, "armed": h["armed"],
                "pipelineState": h["pipeline"].get("state"), "physicalLive": "refused"}

    def health(self) -> dict:
        engines = self.engines_health()
        try:
            self.reserve(ENGINE_MEMORY_MIB)
            memory = "ok"
        except (ValueError, OSError):
            memory = "resource_pressure"
        recorded = self.recorded_fn()
        recordings = self.recordings()
        live = self.live_lab()
        checks = [
            {"id": "suricata", "ok": engines.get("engines", {}).get("suricata", {}).get("state") == "ready",
             "detail": engines.get("engines", {}).get("suricata", {}).get("reason")},
            {"id": "zeek", "ok": engines.get("engines", {}).get("zeek", {}).get("state") == "ready",
             "detail": engines.get("engines", {}).get("zeek", {}).get("reason")},
            {"id": "memory", "ok": memory == "ok", "detail": memory},
            # Only the two packaged project recordings decide health; the CIC-IDS2017 excerpts are optional and
            # their absence is the expected state of a package (not distributed), never a failure.
            {"id": "recordings", "ok": all(r["available"] for r in recordings if r["required"]),
             "detail": [r["id"] for r in recordings if r["required"] and not r["available"]]},
            {"id": "external_recordings", "ok": True, "optional": True,
             "detail": {"available": [r["id"] for r in recordings if not r["required"] and r["available"]],
                        "notDistributed": [r["id"] for r in recordings if not r["required"] and not r["available"]]}},
            {"id": "recorded_results", "ok": recorded is not None,
             "detail": "verified" if recorded else "recorded_results_unverified"},
            {"id": "soc", "ok": len(self.soc.incidents_by_id) > 0, "detail": len(self.soc.incidents_by_id)},
            {"id": "internet", "ok": True, "detail": "not_required"},
        ]
        return {"checks": checks, "engines": engines, "liveLab": live,
                "fallbackAvailable": recorded is not None,
                "analysisAvailable": checks[0]["ok"] and memory == "ok"}

    # ------------------------------------------------------------------ analysis
    def analyze_recording(self, rec_id: str) -> dict:
        rec = next((r for r in RECORDINGS if r["id"] == rec_id), None)
        if rec is None:
            raise DemoError("not_found", 404)
        if "suricata" not in rec["engines"]:
            raise DemoError("recording_not_for_offline_engines", 409)
        path, state = locate(rec, self.roots)
        if path is None:
            raise DemoError(state, 409)
        return self._analyze(path, rec["file"], rec)

    def analyze_upload(self, data: bytes, name) -> dict:
        display = safe_name(name)
        info = inspect_pcap(data)
        sha = hashlib.sha256(data).hexdigest()
        rec = BY_SHA.get(sha)
        if rec is None:
            gate = self.encryption_gate()
            if gate.get("state") != "PASS":
                raise DemoError("disk_encryption_not_verified", 409)
        self._admit(len(data))
        self.profile.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.profile, prefix="demo-pcap-") as tmp:
            target = Path(tmp) / ("upload.pcapng" if info["format"] == "pcapng" else "upload.pcap")
            target.write_bytes(data)
            result = self._analyze(target, display, rec, admitted=True)
        return result | {"inspection": info}

    def _admit(self, size=0):
        try:
            self.reserve(ENGINE_MEMORY_MIB + size // (1024 * 1024))
        except (ValueError, OSError):
            raise DemoError("resource_pressure", 503) from None

    def _analyze(self, path: Path, display: str, rec, admitted=False) -> dict:
        if not admitted:
            self._admit()
        if not self.lock.acquire(blocking=False):
            raise DemoError("engine_busy", 409)
        try:
            sha = _sha256_file(path)
            in_soc = any(r["pcap_sha256"] == sha for r in self.soc.runs.values())
            origin = rec["origin"] if rec else "pcap_replay"
            classification = rec["classification"] if rec else "user_pcap"
            runs_dir = self.demo_runs if in_soc else self.soc.engine_runs_dir
            started = time.perf_counter()
            try:
                result = self.analyze_fn(path, runs_dir, origin=origin, classification=classification,
                                         display_name=display, state_dir=self.profile)
            except ie.ns.NativeSuricataError as exc:
                raise DemoError(exc.code, 409 if exc.code == "engine_busy" else 503) from None
            summary = run_summary(result["run_dir"])
            published = None
            if not in_soc:
                published = self.soc.add_run(Path(result["run_dir"]))
            signals = [{"id": s["id"], "detector": s["detector"], "rule": s["rule"], "severity": s["severity"],
                        "mitre": s.get("mitre_techniques") or []}
                       for s in self.soc.signals if summary["runId"] in s["run_ids"]]
            compared = None
            recorded = self.recorded_fn()
            if rec and recorded and rec["id"] in recorded.get("runs", {}):
                was = recorded["runs"][rec["id"]]
                compared = {"recordedRunId": was["runId"], "eventKindsMatch": was["eventKinds"] == summary["eventKinds"],
                            "suricataLogsMatch": was["engines"].get("suricata", {}).get("logFiles")
                            == summary["engines"].get("suricata", {}).get("logFiles"),
                            "recordedSignals": len(was["signals"])}
            return {"run": summary, "duplicate": bool(result.get("duplicate")), "sha256": sha,
                    "displayName": display, "recording": rec["id"] if rec else None,
                    "publishedToSoc": published is not None,
                    "socReason": None if published is not None else "bytes_already_in_soc",
                    "addedEvents": published["added_events"] if published else 0, "signals": signals,
                    "comparison": compared, "elapsedMs": round((time.perf_counter() - started) * 1000),
                    "liveCounted": False, "label": "analysed_now"}
        finally:
            self.lock.release()


__all__ = ["DemoStudio", "DemoError", "RECORDINGS", "SCENARIOS", "inspect_pcap", "locate", "recorded_results",
           "safe_name", "build_recorded"]
