"""Phase 4C final integration: one consented lab capture, its optional raw-PCAP spool and the lab_live SOC path.

What this module wires (the parts already existed, unconnected):

    admin start (CSRF, single-use tokens, request id) ─► every gate checked BEFORE a token is spent
        ─► CapturePipeline.attach (raw consent, lab only, encryption, RAM, disk)  ─► ChunkWriter
        ─► Capture.start(lab consent, spool=writer): ONE dumpcap ─► PortScan in RAM + spool tap
    tick (server thread) ─► seal ─► engines only while ARMED ─► lab_live run ─► SOC (second switch)

Rules:

* Nothing starts on its own. The server constructs this service, recovers an unfinished session from disk (no
  process is started) and leaves engines unarmed. Engines are armed only by an administrator's successful start
  and disarmed when that session is drained and finalized, stopped by shutdown, or recovered after a restart.
* A spool session starts only when the whole publish chain would accept its output: the lab_live publish decision
  (both switches, isolated lab session, encryption PASS, isolation and source-test attestations) is evaluated first.
  Raw packets are therefore never written for a result that could not be published.
* Physical adapters are refused here and in CapturePipeline (lab_only) and in the engines (origin "live").
* Tokens are verified by hash, are single-use and time-limited; a request id cannot be replayed.
* The audit log never receives a token.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from collections import OrderedDict
from pathlib import Path

import capture_pipeline as cp
import disk_encryption as de
import ids_engines as ie
import npcap_preflight
import soc_engine
from capture import LAB_ADAPTER_ID, CaptureError
from live_measurement import ConsentError, adapter_tag

ISOLATION_FILE = "lab-isolation-attestation.json"
SOURCE_TESTS_FILE = "lab-source-tests-attestation.json"
ATTESTATION_TTL_S = 24 * 3600
CAPTURE_MEMORY_MIB = 96           # same reserve as the existing capture start
ENGINE_MEMORY_MIB = 512           # one engine at a time (Suricata 512 MiB, Zeek 512 MiB), checked before each pass
MAX_REQUEST_IDS = 256
START_KEYS = {"interface", "consent", "spoolConsent", "requestId"}


def read_attestation(path: Path, keys, *, clock=time.time) -> dict | None:
    """Facts written by the acceptance step (not by this server). Expired, oversized or malformed files count as
    missing; only the named keys survive."""
    try:
        raw = Path(path).read_bytes()
        if len(raw) > 16_384:
            return None
        data = json.loads(raw)
    except (OSError, ValueError):
        return None
    accepted, expires = data.get("accepted_at"), data.get("expires_at")
    now = clock()
    if (not isinstance(accepted, (int, float)) or not isinstance(expires, (int, float))
            or expires - accepted > ATTESTATION_TTL_S or not accepted <= now < expires):
        return None
    return {k: data.get(k) for k in keys}


class SpoolService:
    def __init__(self, profile: Path, capture, lab_consents, spool_consents, soc, *, reserve, clock=time.time,
                 analyze=ie.analyze_offline, encryption_gate=None, disk_free=None, engine_health=ie.health,
                 npcap_gate=npcap_preflight.check):
        self.profile, self.capture, self.soc, self.clock = Path(profile), capture, soc, clock
        self.lab_consents, self.spool_consents = lab_consents, spool_consents
        self.reserve, self.analyze_fn, self.engine_health = reserve, analyze, engine_health
        self.npcap_gate = npcap_gate  # read-only registry/SCM observation; no adapter is opened (Phase 4F)
        self.lock = threading.RLock()
        self.armed = False
        self.session = None
        self.request_ids = OrderedDict()
        self.runs_dir = self.profile / "lab_live_runs"
        self.pipeline = cp.CapturePipeline(
            self.profile / "pcap-spool", self.runs_dir, self.profile / "pcap-spool-ledger.jsonl",
            analyze=self._analyze, sink=self._publish, budget=lambda: reserve(ENGINE_MEMORY_MIB),
            disk_free=disk_free, clock=clock, audit=self._system_audit,
            classification=soc_engine.LAB_LIVE_CLASSIFICATION, complete=None, lab_only=True,
            encryption_gate=encryption_gate)
        # Recovery reads the disk only; no producer or engine is started and the session stays unarmed.
        self.recovered = self.pipeline.recover()
        if self.recovered:
            self._system_audit("capture.spool_recovered_unarmed", {"sessionId": self.recovered[0]})

    # -------------------------------------------------- audit
    def _system_audit(self, action, details):
        self.soc.record_audit(actor_type="system", actor_id=None, action=action, outcome="success", details=details)

    def _audit(self, user, action, outcome, details=None, target=None):
        self.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action=action, outcome=outcome,
                              target_type="spool_consent" if target else None, target_id=target, details=details)

    # -------------------------------------------------- gates
    def encryption(self, *, probe: bool) -> dict:
        """``probe=True`` asks Windows now (start, each analysis pass). Status views read the attestation only."""
        root = self.pipeline.root
        if probe:
            return self.pipeline.encryption_gate(root)
        return de.raw_pcap_gate(root, root.parent / de.ATTESTATION_FILE, clock=self.clock,
                                probe=lambda volume: {"state": "BLOCKED", "reasons": ["status_view_not_probed"]})

    def decision(self, *, probe: bool) -> dict:
        # While either switch is off the answer is already "no": Windows is not asked (no manage-bde process).
        probe = probe and ie.LAB_LIVE_PUBLISH_ENABLED is True and soc_engine.LAB_LIVE_RUNS_ENABLED is True
        session = {"origin": "lab_live", "adapterKind": "lab", "interface": LAB_ADAPTER_ID}
        dec = ie.lab_live_publish_decision(
            session=session, encryption=self.encryption(probe=probe),
            isolation=read_attestation(self.profile / ISOLATION_FILE, ie.LAB_ISOLATION_FACTS, clock=self.clock),
            source_tests=read_attestation(self.profile / SOURCE_TESTS_FILE, ("source_separation", "permissions"),
                                          clock=self.clock))
        if not soc_engine.LAB_LIVE_RUNS_ENABLED:
            dec = {"allowed": False, "reasons": [*dec["reasons"], "lab_live_runs_disabled"]}
        # Npcap must be the reviewed admin-only, loopback, non-WinPcap 1.89 install (Phase 4F). Fail-closed: a
        # configuration that cannot be read counts as not verified.
        npcap = self.npcap_gate()
        if npcap.get("state") != "PASS":
            dec = {"allowed": False, "reasons": [*dec["reasons"], "npcap_not_verified",
                                                 *[r for r in npcap.get("reasons", []) if r not in dec["reasons"]]]}
        return dec

    # -------------------------------------------------- consents
    def grant(self, body, user):
        code, payload = self.spool_consents.create(body, user, self.capture.adapters)
        if code == 201:
            self._audit(user, "capture.spool_consent", "success", target=payload["id"],
                        details={k: payload[k] for k in ("adapterKind", "durationMinutes", "quotaMiB",
                                                         "retentionHours", "snaplen", "expiresAt")}
                        | {"interfaceTag": adapter_tag(self.capture.network_key, payload["interface"])})
        else:
            self._audit(user, "capture.spool_consent", "denied", details={"error": payload.get("error")})
        return code, payload

    def revoke(self, consent_id, user):
        if not self.spool_consents.revoke(consent_id):
            return 404, {"error": "not_found"}
        self._audit(user, "capture.spool_consent_revoke", "success", target=consent_id)
        with self.lock:
            if self.session and self.session["spoolConsentId"] == consent_id:
                self._stop("spool_consent_revoked")
        return 200, {"id": consent_id, "state": "revoked"}

    # -------------------------------------------------- lifecycle
    def start(self, body, user):
        if (not isinstance(body, dict) or set(body) != START_KEYS
                or not all(isinstance(body[k], str) for k in START_KEYS)):
            return 422, {"error": "invalid_input"}
        try:
            request_id = str(uuid.UUID(body["requestId"], version=4))
        except ValueError:
            return 422, {"error": "invalid_input"}
        with self.lock:
            if request_id in self.request_ids:
                self._audit(user, "capture.spool_start", "denied", {"error": "request_replayed"})
                return 409, {"error": "request_replayed"}
            self.request_ids[request_id] = self.clock()
            while len(self.request_ids) > MAX_REQUEST_IDS:
                self.request_ids.popitem(last=False)
            state = self.capture.status()["state"]
            if state in ("starting", "running", "stopping") or self.pipeline.state in ("capturing", "stopping"):
                return self._refuse(user, 409, "capture_busy")
            if self.pipeline.dirs is not None and self.pipeline.state != "finalized":
                return self._refuse(user, 409, "spool_session_not_finalized")
            adapter = next((a for a in self.capture.adapters if a["id"] == body["interface"] and a.get("ready")), None)
            if adapter is None:
                return self._refuse(user, 409, "interface_not_allowed")
            if not adapter.get("lab") or adapter["id"] != LAB_ADAPTER_ID:
                return self._refuse(user, 409, "physical_capture_not_accepted")
            # Every gate first: a refused start spends no token and writes no byte.
            dec = self.decision(probe=True)
            if not dec["allowed"]:
                return self._refuse(user, 409, "lab_live_publish_blocked", reasons=dec["reasons"])
            try:
                self.reserve(CAPTURE_MEMORY_MIB + ENGINE_MEMORY_MIB)
            except (ValueError, OSError):
                return self._refuse(user, 503, "resource_pressure")
            try:
                lab = self.lab_consents.redeem(body["consent"], adapter["id"])
            except ConsentError as exc:
                return self._refuse(user, 422 if str(exc) == "capture_consent_required" else 409, str(exc))
            writer = None
            try:
                spool = self.spool_consents.redeem(body["spoolConsent"], adapter["id"])
                writer = self.pipeline.attach(spool, adapter)
                self.capture.start(adapter["id"], consent=lab, spool=writer)
            except (cp.PipelineError, CaptureError, ValueError, OSError) as exc:
                self.lab_consents.release(lab["id"], lab["sessionId"])
                if writer is not None:
                    self.pipeline.stop("start_failed")
                    self.pipeline.finalize(analyse=False)
                code = exc.args[0] if isinstance(exc, (cp.PipelineError, CaptureError)) and exc.args else "start_failed"
                return self._refuse(user, 409, str(code))
            self.armed = True
            self.session = {"sessionId": spool["sessionId"], "spoolConsentId": spool["id"], "labConsentId": lab["id"],
                            "interface": adapter["id"], "origin": "lab_live", "startedBy": user["id"],
                            "requestId": request_id}
            self._audit(user, "capture.spool_start", "success",
                        {"sessionId": spool["sessionId"], "spoolConsentId": spool["id"], "labConsentId": lab["id"],
                         "interface": adapter["id"], "decision": dec})
            return 200, self.health()

    def _refuse(self, user, code, error, reasons=None):
        details = {"error": error} | ({"reasons": reasons} if reasons else {})
        self._audit(user, "capture.spool_start", "denied", details)
        return code, details

    def stop(self, user, reason="admin_stopped"):
        with self.lock:
            if self.pipeline.state not in ("capturing", "stopping"):
                return 409, {"error": "no_spool_session"}
            self._stop(reason)
            self._audit(user, "capture.spool_stop_request", "success", {"reason": reason})
            return 200, self.health()

    def _stop(self, reason):
        """Safe stop: the capture first (its worker closes the newest chunk), then the spool is sealed. Engines stay
        armed so the queue drains; ``tick`` finalizes once nothing is left."""
        raw = (self.capture.status() or {}).get("rawSpool")
        if raw is not None:
            self.capture.stop(reason)
        self.pipeline.stop(reason)

    def tick(self):
        with self.lock:
            if self.pipeline.dirs is None or self.pipeline.state == "finalized":
                return
            self.pipeline.tick(analyse=self.armed)
            queue = self.pipeline.status()["queue"]
            if self.armed and self.pipeline.state == "stopped" and not (
                    queue.get("incoming") or queue.get("sealed") or queue.get("work")):
                result = self.pipeline.finalize(analyse=True)
                self.armed = False
                self._system_audit("capture.spool_finalize", {"sessionId": self.pipeline.session_id, **result})

    def finalize(self, body, user):
        """Close an unarmed (recovered or stopped) session. With ``discardUnanalysed`` the chunks no engine will
        read are securely deleted now instead of waiting for their retention."""
        if not isinstance(body, dict) or set(body) - {"discardUnanalysed"} or not isinstance(
                body.get("discardUnanalysed", False), bool):
            return 422, {"error": "invalid_input"}
        with self.lock:
            if self.pipeline.dirs is None or self.pipeline.state == "finalized":
                return 409, {"error": "no_spool_session"}
            if self.armed or self.pipeline.state in ("capturing", "stopping"):
                return 409, {"error": "spool_session_active"}
            discarded = []
            if body.get("discardUnanalysed"):
                for name in ("incoming", "sealed", "retained", "quarantine"):
                    d = self.pipeline.dirs[name]
                    for p in sorted(d.iterdir()) if d.exists() else ():
                        if p.is_file() and p.suffix == ".pcap" and not cp.is_reparse(p):
                            sha = cp._sha256(p)
                            cp.secure_delete(p)
                            self.pipeline.ledger.append({"event": "deletion", "reason": "admin_discard_unanalysed",
                                                         "sha256": sha, "session_id": self.pipeline.session_id,
                                                         "at": cp._now(self.clock)})
                            discarded.append(p.name)
            result = self.pipeline.finalize(analyse=False)
            self._audit(user, "capture.spool_finalize", "success", {"discarded": len(discarded), **result})
            return 200, {"discarded": discarded} | result

    def shutdown(self) -> None:
        """Server shutdown: stop and seal, never analyse; what remains is recovered (unarmed) on next start."""
        with self.lock:
            if self.pipeline.dirs is None or self.pipeline.state == "finalized":
                return
            try:
                if self.pipeline.state in ("capturing", "stopping"):
                    self._stop("server_shutdown")
                self.pipeline.finalize(analyse=False)
            except cp.PipelineError as exc:
                self._system_audit("capture.spool_shutdown_incomplete", {"error": str(exc)})
            self.armed = False

    # -------------------------------------------------- publishing
    def _analyze(self, work, runs_dir, *, origin, classification, display_name=None):
        if origin != "lab_live":
            raise cp.PipelineError("origin_not_lab_live")  # physical live never reaches the engines
        dec = self.decision(probe=True)
        if not dec["allowed"]:
            raise cp.PipelineError("lab_live_publish_blocked", ",".join(dec["reasons"]))
        return self.analyze_fn(work, runs_dir, origin=origin, classification=classification,
                               display_name=display_name, lab_live_decision=dec, state_dir=self.profile)

    def _publish(self, run_dir):
        try:
            res = self.soc.add_run(Path(run_dir), allow_lab_live=True)
        except (ValueError, KeyError, OSError) as exc:
            self.soc.lab_live_withheld.append({"run": Path(run_dir).name, "reason": str(exc)[:200]})
            self._system_audit("capture.spool_publish_refused", {"run": Path(run_dir).name, "reason": str(exc)[:200]})
            return
        self._system_audit("capture.spool_published", {"runId": res["run_id"], "addedEvents": res["added_events"],
                                                       "addedIncidents": res.get("added_incidents", 0),
                                                       "duplicate": res["duplicate"]})

    # -------------------------------------------------- status
    def health(self) -> dict:
        with self.lock:
            cap = self.capture.status()
            return {
                "armed": self.armed, "autoStart": False, "session": self.session,
                "recoveredUnarmed": self.recovered if not self.armed else [],
                "pipeline": self.pipeline.status(),
                "capture": {"state": cap.get("state"), "rawSpool": cap.get("rawSpool"),
                            "captureScope": cap.get("captureScope")},
                "ledger": cp.ledger_summary(self.profile / "pcap-spool-ledger.jsonl"),
                "encryption": self.encryption(probe=False),
                "npcap": self.npcap_gate(),
                "publish": {"decision": self.decision(probe=False),
                            "engineSwitch": ie.LAB_LIVE_PUBLISH_ENABLED, "socSwitch": soc_engine.LAB_LIVE_RUNS_ENABLED,
                            "withheldRuns": len(self.soc.lab_live_withheld), "physicalLive": "refused"},
            }

    def engines(self) -> dict:
        return self.engine_health()


__all__ = ["SpoolService", "read_attestation"]
