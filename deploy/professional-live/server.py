"""Loopback API profile for the original Next.js SOC on Windows."""

from collections import deque
from datetime import UTC, datetime, timedelta
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import hmac
import contextlib
import functools
import json
import os
from pathlib import Path
import secrets
import select
import socket
import subprocess
import tempfile
import threading
import time
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

import capture as capture_module
from capture import Capture, CaptureError
from live_alerts import AlertEngine
from live_measurement import LAB_PURPOSES, ConsentError, ConsentStore, ValidationStore, adapter_tag
from live_ids import DETECTORS as IDS_DETECTORS, GATES as IDS_GATES, hmac_mask, matrix as ids_matrix, run_replay
from attack_lab import AttackLab, AttackLabError
import lab_preregistration
import lab_timing
from lab_reference import ReferenceLog
from lab_run_archive import RunArchive
from model_lab import ROOT, ModelError, inputs, ml_evaluations, ml_model_detail, ml_models, registry, validate_fixture
import ai_lesson
import ai_research
import ai_shadow
import ai_replay_run
import ai_trial_run
import device_kinds
import device_memory
import network_inventory
import network_watch
from model_runtime import ModelRuntime, RuntimeFailure
from pcap_features import FEATURES as PCAP_FEATURES, SCHEMA as PCAP_SCHEMA
from showcase import NOT_DISTRIBUTED, case_file as showcase_case_file, catalog as showcase_catalog
from soc_api import RESPONSES
from live_measurement import IDS_WINDOWS, DDOS
from runtime_contracts import measurement_v3, research_model_v1
from model_lab import PINS
from soc_contract import build_soc_event, resolve_detection_conflicts
from soc_engine import LocalSocStore, USERNAME_RE
from account_store import AccountStore
from tablet_link import LinkError, TabletLink
import capture_pipeline
import capture_service
import secure_profile
import threat_coverage
import release_version
import resource_state
import demo_studio
import ids_engines
import live_network
from windows_budget import MIB, HOST_RESERVE, COMMIT_RESERVE, keep_running, snapshot

APP_DIR = Path(__file__).resolve().parent  # installed app/ or deploy/professional-live/

WEB_PORT = 47631
API_PORT = 47632
WEB_HOST = f"127.0.0.1:{WEB_PORT}"
API_HOST = f"127.0.0.1:{API_PORT}"
WEB_ORIGIN = f"http://{WEB_HOST}"
COOKIE = "__Host-agnobet_session"
SESSION_SECONDS = 3600
EVIDENCE_LIMIT = 64 * 1024
LIVE = "/windows/live"
MODELS = "/windows/models"
REPLAY = "/windows/replay"
DEMO = "/demo"
SHOW_RECORDED_RUNS = False
IDS = "/windows/ids"
INVENTORY = "/network/inventory"
DEVICES = "/network/devices"
# What a tablet may not change: accounts, tablets, its own sign-in, and whether AgNobet runs.
TRIALS = "/ml/trials"
PLAYBACK = "/ml/replay"
LESSON = "/ml/lesson"  # MASTER-15: only for an administrator at the computer, reading included
ON_THE_PC = ("/admin/users", "/admin/tablet", "/auth/login", "/auth/logout", "/windows/shutdown",
             TRIALS + "/run", TRIALS + "/cancel", PLAYBACK + "/start",
             PLAYBACK + "/control", "/ml/shadow/research/start", LESSON,
             DEVICES + "/settings", DEVICES + "/forget")
IDS_REPLAY_CASES = ("portscan", "dos", "ddos")


def replay_input_present(case):
    """The replay input exists in this installation (the CIC-IDS2017 excerpts are not distributed, Phase 4J-R)."""
    path = ROOT / "showcase" / showcase_case_file(case)
    return path.is_file() and not path.is_symlink()
IDS_REPLAY_PACKETS = 50_000
CICIDS_EVALUATION = "cicids2017-evaluation.json"


def cicids_summary(root):
    path = root / CICIDS_EVALUATION
    if not path.is_file():
        return None
    with path.open("rb") as file:
        raw = file.read(131_073)
    if len(raw) > 131_072:
        raise ValueError("CICIDS2017 evaluation exceeds the size limit")
    report = json.loads(raw)
    if report["source"] != "CICIDS2017" or report["schema"] != PCAP_SCHEMA or tuple(report["features"]) != PCAP_FEATURES:
        raise ValueError("CICIDS2017 feature schema mismatch")
    test = report["Wednesday_to_Friday"]
    metrics = test.get("test_unique_unambiguous")
    return {"schema": PCAP_SCHEMA, "source": "offline_cicids2017_evaluation",
            "quality": test["status"], "macroF1": metrics["macro_f1"] if metrics else None,
            "attackRecall": metrics["classes"]["attack"]["recall"] if metrics else None}


# Network write failures that mean the client went away. They are not service errors.
CLIENT_GONE = (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)


class ClientDisconnected(Exception):
    """The client closed the connection while a response was being written.

    Deliberately not an OSError, so request handlers that turn OSError into a 503 do not try to
    write a second response to the closed socket.
    """


class LabServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 16
    allow_reuse_address = False

    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        # A client that disconnects mid-response is normal; anything else keeps the default report.
        import sys
        exc = sys.exc_info()[1]
        if isinstance(exc, ClientDisconnected) or isinstance(exc, CLIENT_GONE):
            self.client_disconnects = getattr(self, "client_disconnects", 0) + 1
            return
        super().handle_error(request, client_address)

    def __init__(self, profile):
        # Fail-closed: a new profile root that cannot get the secure DACL stops the server before any file is
        # written; an existing profile is assessed read-only and never modified (Phase 4G-R).
        self.profile_security = secure_profile.ensure_profile(profile)
        super().__init__(("127.0.0.1", API_PORT), Handler)
        self.profile = profile
        self.cicids = cicids_summary(ROOT)
        self.capture = Capture(flow_features=self.cicids is not None)
        # Network fingerprints are keyed per profile; the key never leaves the profile (Phase 4K).
        self.capture.network_key = live_network.load_key(profile / "live-network.key")
        self.live_owner = None  # session token of the administrator who started the current capture
        # Physical live opt-in (default off, persisted with an HMAC under the profile key) and the network
        # authorization the running physical session was started with (one authorization, one session).
        self.physical_setting = live_network.PhysicalLiveSetting(profile / "physical-live-setting.json",
                                                                 self.capture.network_key)
        self.live_authorization = None
        self.claimed_authorization = None
        self.last_replay = None
        self.lock = threading.RLock()
        self.clients = threading.BoundedSemaphore(16)
        # MASTER-18: fed by the launcher, told to the pages.
        self.resources = resource_state.Governor()
        self.resource_step = resource_state.NORMAL  # the last step that the launcher acted on
        self.model_runtime = ModelRuntime()
        self.shadow = self.capture.shadow = ai_shadow.ShadowAnalysis(self.reserve)
        # MASTER-14C: a permission with an end for one unaccepted model. Closed at every start.
        release = release_version.runtime_version(APP_DIR, APP_DIR.parents[1])
        self.research = ai_research.Research(profile.parent / "research-live", self.shadow, release=release)
        # MASTER-15: a lesson demonstration on the running session, for one sign-in. Every start
        # closes it.
        self.lesson = ai_lesson.Lesson(
            source=self.capture.lesson_source, tap=self.lesson_tap, reserve=self.reserve,
            room=self.room_for, other=self.shadow.enabled, loss=self.capture.loss_of)
        # MASTER-13: a model on a stored recording, for one sign-in; it knows no object here.
        for_trials, for_replays = ai_replay_run.beside(
            self.reserve, lambda: self.trials, lambda: self.replays)
        self.trials = ai_trial_run.TrialRuntime(for_trials)
        self.replays = ai_replay_run.ReplayRuntime(for_replays)
        # MASTER-07: device inventory. Its own thread makes the snapshots; both optional sources
        # are off on every start and end with the sign-in that opened them.
        # MASTER-12: what an administrator lets it remember about devices, off until turned on.
        self.memory = device_memory.DeviceMemory(
            profile / "device-memory.json", live_network.load_key(profile / "device-memory.key"))
        # MASTER-12B: how this computer is connected; read only while somebody looks or monitors.
        self.network_watch = network_watch.NetworkWatch()
        self.inventory = network_inventory.Inventory(
            lambda: device_kinds.observed(self.capture), self.inventory_permit,
            marker=self.memory.mark,
            gateways=self.network_watch.gateways,
            makers=device_kinds.Makers(), printers=device_kinds.printers)
        self.inventory_error: str | None = None
        self.inference_slot = threading.Lock()
        self.stop_requested = threading.Event()
        self.sessions = {}
        # Accounts persist in the owner-only profile as scrypt hashes; `credentials` holds only the passwords
        # generated in this start (first run), which the launcher prints once.
        self.accounts = AccountStore(profile / "accounts.json")
        self.credentials = self.accounts.bootstrap({role: self.user(role) for role in ("admin", "analyst")})
        self.users = self.accounts.users
        self.bad_logins = deque(maxlen=5)
        self.evidence_path = profile / "model-evidence.json"
        self.evaluation = json.loads((ROOT / "evaluation.json").read_bytes()) if (ROOT / "evaluation.json").is_file() else {}
        # The screens show this profile's own data only; the recorded reference runs stay out (owner decision,
        # 2026-12-14: no demo data on the screens).
        self.soc = LocalSocStore(profile, ROOT, self.users, recorded=SHOW_RECORDED_RUNS)
        self.soc.zeek_installed = ids_engines.zeek_installed
        # Older audit entries kept the adapter GUID; mask them with the same profile-keyed tag new entries use.
        with contextlib.suppress(OSError):
            self.soc.mask_audit_interfaces(lambda interface: adapter_tag(self.capture.network_key, interface))
        # The owner's tablet over their own Tailscale network. Nothing listens until one is added.
        self.tablet_tokens = {}  # tablet id -> token of its own sign-in; never leaves this process
        self.tablet = TabletLink(profile, WEB_PORT, WEB_ORIGIN, session=self.tablet_session,
                                 ended=self.end_tablet_sessions,
                                 audit=lambda action, **details: self.soc.record_audit(
                                     actor_type="system", actor_id=None, action=action,
                                     outcome="success", details=details))
        self.ids = AlertEngine(profile / "live-alerts.json", on_alert=self.soc.ingest_live_alert,
                               on_merge=self.soc.refresh_live_alert)
        self.capture.ids_sink = self.ids.ingest
        self.consents = ConsentStore(profile / "capture-consents.json", key=self.capture.network_key)
        # Raw-PCAP-to-disk consents are a separate store, redeemed only by the admin spool start (Phase 4C).
        self.spool_consents = capture_pipeline.SpoolConsentStore(profile / "pcap-spool-consents.json")
        self.profile_dir = profile
        # One capture, its optional spool and the lab_live path. Construction recovers an unfinished session from
        # disk and starts nothing: no dumpcap, no engine, no WSL.
        self.spool = capture_service.SpoolService(profile, self.capture, self.consents, self.spool_consents, self.soc,
                                                  reserve=self.reserve)
        # Demo Studio: a presentation view over the same SOC, engines and spool; it adds no engine of its own.
        self.demo = demo_studio.DemoStudio(profile, self.soc, self.spool, reserve=self.reserve,
                                           engines_health=self.engines_status, adapters=lambda: self.capture.adapters)
        self.spool_stop = threading.Event()
        self.spool_tick_error = None
        self.spool_worker = threading.Thread(target=self.spool_loop, daemon=True)
        self.validation = ValidationStore(profile / "validation")
        # Attack Test Lab: one consented isolated-lab session per scenario; the same capture, detectors and alerts.
        # DETECT-02A.2: runs stay bound to the starting admin session, each run seals an independent reference
        # record and one immutable evaluation record (no packets, no raw signals).
        self.attack_lab = AttackLab(profile / "attack-lab.json", start_capture=self.start_attack_capture,
                                    stop_capture=self.stop_attack_capture,
                                    capture_state=lambda: self.capture.status()["state"],
                                    session_signals=self.attack_session_signals,
                                    owner_alive=self.attack_owner_alive,
                                    capture_reason=lambda: self.capture.status().get("reason"),
                                    reference_log=ReferenceLog(profile / "attack-lab-reference.jsonl"),
                                    archive=RunArchive(profile / "attack-lab-runs"),
                                    preregistration=lab_preregistration.current())
        # Live Network Studio (Phase 4K): views over the same capture, alerts and engine health; it starts nothing.
        self.authorizations = live_network.NetworkAuthorizationStore(profile / "network-authorizations.json",
                                                                     key=self.capture.network_key)
        self.studio = live_network.LiveNetworkStudio(
            capture=self.capture, alerts=self.ids, engines_health=ids_engines.health,
            npcap_gate=lambda: self.spool.npcap_gate(), authorizations=self.authorizations, ids_matrix=ids_matrix,
            accepted=self.physical_setting.enabled)
        self.network_checked = -1e18        # monotonic time of the last running-capture network probe
        self.live_guard_stop = threading.Event()
        self.guard_worker = threading.Thread(target=self.live_guard_loop, daemon=True)
        self.guard_error: str | None = None
        # Its own thread: the guard's network check takes seconds and must not delay the sensor reading.
        self.quality_error: str | None = None
        self.quality_worker = threading.Thread(target=self.quality_loop, daemon=True)
        self.inventory_worker = threading.Thread(target=self.inventory_loop, daemon=True)
        self.capture.session_sink = self.finish_session
        self.ids_slot = threading.Lock()
        self.ids_cancel = threading.Event()
        self.last_ids_replay = None
        key_path = profile / "live-ids-replay.key"
        try:
            with key_path.open("xb") as stream:
                stream.write(secrets.token_bytes(32))
        except FileExistsError:
            pass
        self.replay_mask = hmac_mask(key_path.read_bytes())
        try:
            self.spool_worker.start()
            self.guard_worker.start()
            self.quality_worker.start()
            self.inventory_worker.start()
            self.tablet.begin()
        except RuntimeError:
            self.server_close()
            raise

    def spool_loop(self):
        while not self.spool_stop.wait(5):
            try:
                self.spool.tick()
                self.spool_tick_error = None
            except Exception as exc:  # noqa: BLE001 - reported in the spool health view, never silent
                self.spool_tick_error = type(exc).__name__

    def verify_start(self, adapter):
        """Re-check the gates on the freshly discovered adapter (the network may have changed since the decision)."""
        npcap = self.spool.npcap_gate()
        if adapter.get("lab"):
            decision = live_network.lab_decision(adapter, npcap=npcap)
            error = "lab_capture_blocked"
        else:
            decision = live_network.physical_decision(adapter, authorization=self.authorizations.startable(adapter["id"]),
                                                      npcap=npcap, accepted=self.physical_setting.enabled())
            error = "physical_live_blocked"
            if not capture_module.is_elevated():
                raise CaptureError("administrator_required")
        if not decision["allowed"]:
            raise CaptureError(error)
        if not adapter.get("lab"):
            # One authorization, one session: claimed (and persisted) right before dumpcap starts.
            claimed = self.authorizations.claim(adapter["id"])
            if claimed is None:
                raise CaptureError(error)
            self.claimed_authorization = claimed["id"]

    def start_attack_capture(self, scenario, user, token):
        """Start the isolated lab capture for one Attack Test Lab scenario (same gates, consent and audit as a lab start)."""
        interface = capture_module.LAB_ADAPTER_ID
        self.capture.refresh()
        decision = self.studio.decision(interface)
        if not decision["allowed"]:
            raise AttackLabError("lab_capture_blocked")
        code, payload = self.consents.create({"interface": interface, "purpose": capture_module.LAB_ATTACK_PURPOSE,
                                              "durationMinutes": 5, "condition": None, "noRawPcap": True,
                                              "scope": f"Attack Test Lab · {scenario} · isolated loopback lab"},
                                             user, self.capture.adapters)
        if code != 201:
            raise AttackLabError(payload.get("error", "consent_failed"))
        consent = self.consents.redeem(payload["token"], interface)
        try:
            self.reserve(96)
            self.capture.start(interface, consent=consent, verify=self.verify_start)
        except BaseException:
            self.consents.release(consent["id"], consent["sessionId"])
            raise
        with self.lock:
            self.live_owner = token
            self.network_checked = -1e18
        self.studio.record("session_started", source=self.capture.capture_source(), purpose=consent["purpose"])
        self.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="capture.start", outcome="success",
                              details={"purpose": consent["purpose"], "scenario": scenario, "consentId": consent["id"],
                                       "grantedSeconds": consent["grantedSeconds"]})

    def attack_end_reason(self):
        """Why the Attack Lab ends its capture, from what the run itself recorded.

        ``attack_lab_done`` (the only code before 2.0.0-rc.1) stays for an end whose reason is not certain."""
        lab = self.attack_lab
        with lab.lock:
            current, cancel, batch, log = dict(lab.current or {}), dict(lab.cancel_info or {}), lab.batch, lab.reference_log
        with self.lock:
            owner = self.live_owner
        # The application's own stop is named like every other capture it ends.
        requested = {"application_shutdown": "server_shutdown"}.get(cancel.get("reason"), cancel.get("reason"))
        if current.get("phase") == "evaluating":
            if not cancel:
                return "attack_lab_completed"
            # A stop can arrive after the traffic ended. The sealed reference record says which came first.
            try:
                record = json.loads(log.path.read_text(encoding="utf-8").splitlines()[-1])
                if (record["runGroup"], record["scenarioId"]) == (batch, f"attack_lab/{current['scenario']}"):
                    return {"completed": "attack_lab_completed", "cancelled": requested}.get(
                        record["completion"], "attack_lab_done")
            except (AttributeError, OSError, ValueError, LookupError, TypeError):
                pass
            return "attack_lab_done"
        if owner is not None and not self.attack_owner_alive(owner):
            return "session_ended"
        return requested or "attack_lab_failed"

    def stop_attack_capture(self):
        was = self.capture.status()["state"]
        self.capture.stop(self.attack_end_reason())
        deadline = time.monotonic() + 15
        while self.capture.status()["state"] in ("starting", "running", "stopping") and time.monotonic() < deadline:
            time.sleep(0.1)
        if was in ("starting", "running"):
            # The capture keeps the reason that stopped it first; the timeline must not name another one.
            self.studio.record("session_stopped", reason=self.capture.status()["reason"])
        with self.lock:
            self.live_owner = None

    def attack_owner_alive(self, token):
        """True while the administrator session that started the Attack Lab run is still signed in."""
        with self.lock:
            entry = self.sessions.get(token)
            return entry is not None and entry[0] > time.monotonic()

    def attack_session_signals(self):
        """The finished lab session's live IDS signals, whether each detector alerts live, and the packet count."""
        with self.capture.lock:
            pipeline, packets = self.capture.ids, self.capture.packets
        signals = list(pipeline.signals) if pipeline is not None else []
        alerts = {s["detector"]: int(bool(IDS_DETECTORS.get(s["detector"], {}).get("liveAlert"))) for s in signals}
        return signals, alerts, packets

    def quality_loop(self):
        while not self.live_guard_stop.wait(1):
            try:
                self.capture.quality_tick()        # a failed reading is counted there; nothing while no capture runs
            except Exception as exc:  # noqa: BLE001 - as in the guard: never leave a capture unsupervised
                self.quality_error = type(exc).__name__
                self.capture.stop("guard_unavailable")

    def inventory_loop(self):
        while not self.live_guard_stop.wait(1):
            self.inventory_step()

    def inventory_step(self):
        """One snapshot. A fault costs the inventory its snapshot, never the capture."""
        try:
            self.network_watch.tick(self.capture.state in network_inventory.ACTIVE)
            self.inventory.signed_out(self.signed_in)
            self.inventory.tick()
            sight = self.inventory.sightings()
            if sight:
                sight["link"] = self.network_watch.link(self.capture.selected)
            self.memory.observe(self.admin_of(sight["owner"]) if sight else None, sight)
            for ended in self.inventory.take_ended():
                self.soc.record_audit(actor_type="system", actor_id=None, action="inventory.ended",
                                      outcome="success", details=ended)
            self.inventory_error = None
        except Exception as exc:  # as in the guard; the last snapshot then expires by itself
            self.inventory_error = type(exc).__name__

    def admin_of(self, token):
        """The account behind a sign-in, while it is an administrator's."""
        with self.lock:
            entry = self.sessions.get(token)
            alive = entry is not None and entry[0] > time.monotonic()
            user = entry[1]["user"] if alive else None
            return user["id"] if user and user["role"] == "admin" else None

    def inventory_permit(self):
        """Why the adapter's neighbour cache may not be read now, or None. The same facts that keep
        a physical capture running; the inventory's own switch comes on top of them."""
        status = self.capture.state
        if status not in network_inventory.ACTIVE or self.capture.lab:
            return "no_authorized_session"
        if not self.physical_setting.enabled():
            return "physical_live_not_accepted"
        auth_id = self.live_authorization
        state = self.authorizations.status(auth_id) if auth_id else "expired"
        return None if state == "active" else "authorization_" + state

    def live_guard_loop(self):
        while not self.live_guard_stop.wait(1):
            self.shadow.signed_out(self.signed_in)
            self.trials.signed_out(self.signed_in)
            self.replays.signed_out(self.signed_in)
            self.lesson_guard()
            self.research_guard()
            try:
                self.live_guard()
                self.guard_error = None
            except Exception as exc:
                # A guard failure must never leave a running acquisition unsupervised.
                self.guard_error = type(exc).__name__
                self.capture.stop("guard_unavailable")

    def research_guard(self):
        """Ends a research permission whose time is over. Its faults stay its own."""
        try:
            for why in self.research.ended():
                self.soc.record_audit(actor_type="system", actor_id=None, outcome="success",
                                      action="ml.research_ended", details={"reason": why})
        except Exception as exc:  # the monitoring's own guard has to go on
            self.shadow.close_research("time_ended")
            self.research_error = type(exc).__name__

    def lesson_tap(self, listener):
        self.capture.lesson_tap = listener

    def room_for(self, mib):
        """Whether the application's own memory limit is still at least this far away."""
        try:
            current = snapshot(self.profile)
        except (OSError, ValueError):
            return False
        need = mib * MIB
        return current.ram >= HOST_RESERVE + need and current.commit >= COMMIT_RESERVE + need

    def lesson_guard(self):
        """Ends a lesson demonstration that has lost what it stands on. Its faults stay its own."""
        try:
            self.lesson.signed_out(self.signed_in)
            for why, fault in self.lesson.ended():
                self.soc.record_audit(actor_type="system", actor_id=None, outcome="success",
                                      action="ml.lesson_ended", details={"reason": why} | ({"fault": fault} if fault else {}))
        except Exception as exc:  # the monitoring's own guard has to go on
            self.lesson.stop("processor_failed")
            self.lesson_error = type(exc).__name__

    def signed_in(self, token):
        with self.lock:
            entry = self.sessions.get(token)
            return entry is not None and entry[0] > time.monotonic()

    def owns_capture(self, tokens):
        """Whether the running capture ends with these sign-ins: it lives as long as the one that
        started it, and an unknown owner counts as theirs. The PC and a tablet are signed in side by
        side; one of them signing out or expiring must not stop what the other started."""
        with self.lock:
            return self.live_owner is None or self.live_owner in tokens

    def tablet_session(self, device):
        """The token of a paired tablet's own sign-in, opened when needed. It works as the
        administrator who added the tablet, ends an hour after the last request, and is marked so
        that some actions stay on the PC."""
        now = time.monotonic()
        expiry = (datetime.now(UTC) + timedelta(seconds=SESSION_SECONDS)).isoformat()
        with self.lock:
            token = self.tablet_tokens.get(device["id"])
            entry = self.sessions.get(token)
            if entry is not None and entry[0] > now:
                entry[1].update(idle_expires_at=expiry, absolute_expires_at=expiry)
                self.sessions[token] = now + SESSION_SECONDS, entry[1]
                return token
            user = next((u for u in self.users.values() if u["id"] == device["userId"]), None)
            if user is None or user["role"] != "admin" or not user.get("is_active", True):
                return None
            token = secrets.token_urlsafe(32)
            self.tablet_tokens[device["id"]] = token
            # The same for every sign-in of this tablet: a page that is still open there goes on
            # working after AgNobet was restarted. The link checks the Origin as well.
            csrf = hmac.new(device["tokenSha256"].encode(), b"agnobet.tablet.csrf", hashlib.sha256)
            self.sessions[token] = now + SESSION_SECONDS, {
                "user": user, "csrf_token": csrf.hexdigest(), "idle_expires_at": expiry,
                "absolute_expires_at": expiry, "device": "tablet"}
        self.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                              action="auth.tablet_session", outcome="success",
                              details={"tablet": device["id"]})
        return token

    def end_tablet_sessions(self, ids):
        with self.lock:
            tokens = {self.tablet_tokens.pop(i) for i in ids if i in self.tablet_tokens}
            for token in tokens:
                self.sessions.pop(token, None)
            ends = bool(tokens) and self.live_owner in tokens
        if ends:
            self.capture.stop("session_ended")

    def rule_times(self, session):
        """The times at which any of the eight rules raised an alert in a capture session."""
        with self.ids.lock:
            kept = [(a["detector"], a["createdAt"], a["lastSeen"]) for a in self.ids.alerts
                    if a["evidence"].get("captureSession") == session]
        out = []
        for detector, created, seen in kept:
            spoke, last = (datetime.fromisoformat(t).timestamp() for t in (created, seen))
            out.append({"detector": detector, "from": min(spoke, last), "to": last})
        return sorted(out, key=lambda p: p["from"])

    def shadow_status(self):
        """AI-03: the shadow store beside a count of V1's own scan windows, and (MASTER-14C) beside
        the times at which any rule raised an alert in the same session. Changes none of them."""
        def v1(session):
            ids = self.capture.ids
            if ids is None or ids.evidence.get("captureSession") != session:
                return None
            windows = set()
            for signal in list(ids.signals):
                if signal["detector"] == ai_shadow.SCAN_DETECTOR:
                    window = signal["window"]
                    begin = int(datetime.fromisoformat(window["start"]).timestamp()) // 10 * 10
                    windows.update(range(begin, begin + max(10, int(window["seconds"])), 10))
            return windows
        return self.shadow.status(v1, self.rule_times) | {"research": self.research.state()}

    def live_guard(self):
        """A capture lives only as long as the administrator session that started it (logout, expiry, revocation).

        A physical capture additionally lives only while its network authorization is active and its adapter is still
        up on the authorized Private network (Wi-Fi may roam to another network under a running dumpcap)."""
        status = self.capture.status()
        state = status["state"]
        with self.lock:
            owner = self.live_owner
            if state not in ("starting", "running"):
                self.live_owner = None
                self.live_authorization = None
                self.network_checked = -1e18
                return None
            alive = True
            if owner is not None:
                entry = self.sessions.get(owner)
                alive = entry is not None and entry[0] > time.monotonic()
        reason = None if alive else "session_ended"
        if reason is None and status.get("captureSource") == "live":
            try:
                reason = self.physical_guard(status.get("selected"))
            except Exception:  # noqa: BLE001 - a guard that cannot decide stops the capture (fail closed)
                reason = "network_changed"
        if reason is None:
            return None
        self.capture.stop(reason)
        self.studio.record("session_stopped", reason=reason)
        self.soc.record_audit(actor_type="system", actor_id=None, action="capture.stop", outcome="success",
                              details={"reason": reason})
        with self.lock:
            self.live_owner = None
        return reason

    def physical_guard(self, interface):
        """Stop reason for a running physical capture, or None.

        Every tick: the product switch and the session's own authorization (expired / revoked). Every
        NETWORK_RECHECK_S: Npcap, elevation and the adapter's network (read-only). The session is bound to the
        authorization it claimed at start; a newer authorization does not extend it."""
        auth_id = self.live_authorization
        if not self.physical_setting.enabled():
            return "physical_live_not_accepted"
        state = self.authorizations.status(auth_id) if auth_id else "expired"
        if state != "active":
            return "authorization_revoked" if state == "revoked" else "authorization_expired"
        now = time.monotonic()
        if now - self.network_checked < live_network.NETWORK_RECHECK_S:
            return None
        self.network_checked = now
        if self.spool.npcap_gate().get("state") != "PASS":
            return "npcap_unavailable"
        if not capture_module.is_elevated():
            return "administrator_required"
        network = self.capture.current_network(interface)
        # Re-read the authorization after the (slow) probe: it may have been revoked meanwhile.
        state = self.authorizations.status(auth_id)
        if state != "active":
            return "authorization_revoked" if state == "revoked" else "authorization_expired"
        return live_network.running_physical_check({"networkFingerprint": self.authorizations.fingerprint(auth_id)},
                                                   network)

    def server_close(self) -> None:
        self.stop_requested.set()
        # A running lab stops first and gets time to seal its cancelled record; nothing new starts.
        self.attack_lab.stop("application_shutdown")
        self.attack_lab.join(8)
        self.tablet.close()
        self.live_guard_stop.set()
        self.spool_stop.set()
        self.capture.stop("server_shutdown")
        self.lesson.close()
        self.shadow.close()
        self.trials.close()
        self.replays.close()
        self.inventory.close()
        for worker in (self.guard_worker, self.quality_worker, self.spool_worker,
                       self.inventory_worker):
            if worker.is_alive() and worker is not threading.current_thread():
                worker.join(timeout=5)
        self.memory.close()
        try:
            self.model_runtime.close()
        finally:
            try:
                self.spool.shutdown()
            finally:
                super().server_close()

    @staticmethod
    def user(role):
        now = datetime.now(UTC).isoformat()
        return {"id": str(uuid4()), "username": role, "display_name": "Windows SOC / " + role,
                "role": role, "is_active": True, "created_at": now, "password_changed_at": now,
                "last_login_at": None}

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(18)
        return connection, address

    def process_request(self, request, address):
        if not self.clients.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.clients.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.clients.release()

    def reserve(self, memory):
        if self.resources.refuses(memory):
            raise ValueError("resource_pressure")
        current = snapshot(self.profile)
        keep_running(current)
        if current.ram < HOST_RESERVE + memory * MIB or current.commit < COMMIT_RESERVE + memory * MIB:
            raise ValueError("resource_pressure")

    def shed(self):
        """The critical step: everything experimental ends in order and gives its memory back.
        Monitoring, the eight rules, the alerts and the records go on. Returns what was running."""
        ended = []
        for name, running, end in (
            ("lesson", self.lesson.session is not None,
             lambda: self.lesson.stop("resource_pressure")),
            ("research", self.shadow.grant is not None,
             lambda: self.shadow.close_research("resource_pressure")),
            ("shadow", self.shadow.enabled() and self.shadow.grant is None,
             lambda: self.shadow.switch({"enabled": False}, None)),
            ("trial", any(t.state == ai_trial_run.RUNNING for t in list(self.trials.trials.values())), self.trials.shed),
            ("replay", self.replays.running() is not None, self.replays.shed),
            ("model", self.model_runtime.process is not None, self.model_runtime.release),
        ):  # fmt: skip
            if not running:
                continue
            try:
                end()
                ended.append(name)
            except Exception as exc:  # one that fails must not keep the others from ending
                ended.append(f"{name}:{type(exc).__name__}")
        with contextlib.suppress(OSError):
            self.soc.record_audit(actor_type="system", actor_id=None, outcome="success",
                                  action="resources.critical",
                                  details={"reason": self.resources.reason, "ended": ended})
        return ended

    def runtime_quality(self) -> dict[str, object]:
        """Read the last capture quality sample without updating the monitor."""
        return self.capture.quality_snapshot()

    def live_status(self):
        return self.capture.status() | {"cicidsEvaluation": self.cicids}

    def finish_session(self, consent, ledger, reason, packets):
        """Close a consented capture session; benign measurement ledgers are stored without addresses."""
        self.consents.finish(consent["id"], consent["sessionId"], reason, packets)
        details = {"consentId": consent["id"], "purpose": consent["purpose"], "reason": reason, "packets": packets}
        if ledger is not None:
            report = ledger.report(consent, stop_reason=reason, packets=packets)
            self.validation.save(report)
            details |= {"reportId": report["id"], "ddosWarmupWindows": report["ddosWarmupWindows"]}
        self.soc.record_audit(actor_type="system", actor_id=None, action="capture.session_end",
                              outcome="success", details=details)

    def validation_status(self):
        return {"reports": self.validation.listing(), "aggregate": self.validation.aggregate()}

    def readiness(self):
        """Real readiness of this loopback profile.

        The Windows profile has no PostgreSQL or Redis: its store is the local JSON profile
        (`soc-state.json`, `audit-log.json`). A design restriction (live Suricata/Zeek blocked,
        no replay catalogue in a source checkout) is reported as `mode: restricted` with a
        200; a real fault (profile unwritable, persisted state unreadable) is a 503.
        """
        store_ok = (self.profile.is_dir() and os.access(self.profile, os.R_OK | os.W_OK)
                    and not self.soc.state_load_error and not self.soc.audit_load_error)
        restrictions = [name + "_blocked" for name in ("suricata_live_engine", "zeek_live_engine")
                        if IDS_DETECTORS[name]["gate"] == "blocked"]
        restrictions.append("production_ids_blocked")
        try:
            replay_catalog = showcase_catalog()
            if replay_catalog is None:
                restrictions.append("offline_replay_catalog_unavailable")
            elif replay_catalog["notDistributed"]:
                restrictions.append("offline_replay_excerpts_not_distributed")
        except (ValueError, OSError):
            restrictions.append("offline_replay_catalog_invalid")
        if self.cicids is None:
            restrictions.append("flow_features_unavailable")
        if not self.physical_setting.enabled():
            restrictions.append("physical_live_not_accepted")
        body = {"status": "ready" if store_ok else "not_ready", "mode": "restricted",
                "version": release_version.runtime_version(APP_DIR, APP_DIR.parents[1]),
                "checks": {"database": {"status": "up" if store_ok else "down", "kind": "local_json_store"},
                           "redis": {"status": "not_used", "kind": "not_used"}},
                "restrictions": restrictions, "resources": self.resources.public()}
        # Npcap preflight (read-only, Phase 4F): a missing or non-reviewed install is a visible warning. It blocks
        # only the isolated lab capture (SpoolService.decision); offline analysis and Demo Studio stay available.
        npcap = self.spool.npcap_gate()
        body["checks"]["npcap"] = {"status": "up" if npcap["state"] == "PASS" else "degraded",
                                   "kind": "npcap_preflight"}
        warnings = []
        if npcap["state"] != "PASS":
            warnings += list(npcap["reasons"]) + ["lab_capture_blocked_by_npcap"]
        if self.profile_security.get("state") not in ("secure", "not_windows"):
            # An older profile keeps working, but whatever its parent folder grants applies to it as well.
            warnings.append("profile_acl_not_hardened")
        if warnings:
            body["warnings"] = warnings
        return (200 if store_ok else 503), body

    def ids_status(self):
        capture = self.capture.status()
        with self.lock:
            last = self.last_ids_replay
        return {
            "gates": list(IDS_GATES), "detectors": ids_matrix(), "engine": self.ids.summary(),
            "liveCapture": {"state": capture["state"], "pipeline": capture.get("liveIds")},
            "lastReplay": last, "replayCases": list(IDS_REPLAY_CASES),
            "replayAvailable": {case: replay_input_present(case) for case in IDS_REPLAY_CASES},
            "engines": {"suricata": IDS_DETECTORS["suricata_live_engine"]["gate"],
                        "zeek": IDS_DETECTORS["zeek_live_engine"]["gate"]},
        }

    def engines_status(self):
        """Real readiness of both offline engines (read-only probes) and each sensor's last run."""
        with self.soc.lock:
            sensors = [{"sensor_id": s["id"], "name": s["name"], "kind": s["kind"],
                        "engine_version": s.get("engine_version"), "observation_count": s["observation_count"],
                        "last_run": s.get("last_run"),
                        "source_health": self.soc.source_health(s["id"])}
                       for s in self.soc.sensors_by_id.values() if s.get("mode") == "offline_pcap"]
        return ids_engines.health() | {"sensors": sorted(sensors, key=lambda x: x["name"])}

    def engines_analyze(self, case):
        """Both engines on the verified lab fixture, published as one offline run (never a live source)."""
        if case not in ids_engines.OFFLINE_CASES:
            raise ModelError("invalid_input")
        runs = self.soc.engine_runs_dir
        runs.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.profile) as tmp:
            pcap = ids_engines.fixture_pcap(Path(tmp))
            result = ids_engines.analyze_offline(pcap, runs, origin="lab_simulation", classification="lab_fixture",
                                                 display_name=ids_engines.FIXTURE_NAME, state_dir=self.profile)
        loaded = self.soc.add_run(result["run_dir"])
        return {"run_id": result["run_id"], "duplicate": result["duplicate"] or loaded["duplicate"],
                "engines": result["engines"], "added_events": loaded["added_events"],
                "origin": "lab_simulation", "liveCounted": False}

    def ids_replay(self, case):
        from hashlib import sha256
        from io import BytesIO

        data = showcase_catalog()
        if data is None or case not in IDS_REPLAY_CASES or case not in data["cases"]:
            raise ModelError("invalid_input")
        info = data["cases"][case]
        if not replay_input_present(case):
            raise ModelError(NOT_DISTRIBUTED)
        with (ROOT / "showcase" / f"{case}.pcap").open("rb") as stream:
            raw = stream.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise ModelError("replay_budget")
        digest = sha256(raw).hexdigest()
        if digest != info["sha256"]:
            raise ModelError("replay_capture_integrity")
        if not self.ids_slot.acquire(blocking=False):
            raise ModelError("model_busy")
        try:
            self.reserve(64)
            replay_id = str(uuid4())
            started = time.perf_counter()
            now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            self.soc.register_replay_run(replay_id, name=f"{case}.pcap", sha256=digest, analyzed_at=now)
            outcomes = []
            pipe = run_replay(BytesIO(raw), mask=self.replay_mask, cancel=self.ids_cancel,
                              evidence={"inputSha256": digest, "replayId": replay_id, "case": case},
                              budget_packets=IDS_REPLAY_PACKETS, sink=lambda s: outcomes.append(self.ids.ingest(s)))
            decisions = {}
            for row in outcomes:
                decisions[row["decision"]] = decisions.get(row["decision"], 0) + 1
            result = {
                "source": "offline_replay", "case": case, "id": replay_id, "time": now,
                "input": {"sha256": digest, "packets": info.get("packets"), "captureMd5": info.get("captureMd5")},
                "pipeline": pipe.status(), "signals": pipe.signal_count, "decisions": decisions,
                "alertIds": sorted({r["alertId"] for r in outcomes if r["decision"] == "alerted"}),
                "incidentIds": sorted({r["incidentId"] for r in outcomes if r.get("incidentId")}),
                "liveCounted": False,
                "elapsedMs": round((time.perf_counter() - started) * 1000, 2),
            }
            with self.lock:
                self.last_ids_replay = result
            return result
        except InterruptedError as exc:
            raise ModelError("replay_cancelled") from exc
        except OverflowError as exc:
            raise ModelError("replay_budget") from exc
        finally:
            self.ids_slot.release()

    def evidence(self):
        if self.evidence_path.exists():
            with self.evidence_path.open("rb") as payload:
                raw = payload.read(EVIDENCE_LIMIT + 1)
            if len(raw) > EVIDENCE_LIMIT:
                raise ValueError("evidence_limit")
            rows = json.loads(raw)
            if not isinstance(rows, list) or len(rows) > 32:
                raise ValueError("evidence_invalid")
            return rows
        return []

    @staticmethod
    def attach_soc_event(row):
        validation = row.get("validation") or {}
        event = build_soc_event(
            event_id=row["id"],
            timestamp=row["time"],
            detection_source="demo",
            detector_name=row["model"],
            model_version=row.get("version", "unknown"),
            attack_type="unknown" if row.get("prediction") == "attack" else "benign",
            score=row.get("probability"),
            threshold=row.get("threshold"),
            calibration_status="isotonic_calibrated",
            traffic_summary={"sample": row.get("sample"), "schema": row.get("schema"),
                             "cacheHit": row.get("cacheHit", False)},
            evidence_ref={"id": row["id"], "modelSha256": row.get("modelSha256"),
                          "artifactSha256": row.get("artifactSha256"),
                          "fixtureSha256": validation.get("fixtureSha256")},
            data_quality={"syntheticFixture": True, "validationPassed": validation.get("passed")},
            masked_endpoints=[],
        )
        return row | {"socEvent": event}

    def infer(self, body):
        inputs(body)
        if not self.inference_slot.acquire(blocking=False):
            raise ModelError("model_busy")
        try:
            result = self.model_runtime.run(body, self.reserve)
            result["validation"] = validate_fixture(result)
            with self.lock:
                rows = [result, *self.evidence()[:31]]
                temporary = None
                try:
                    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=self.profile, delete=False) as stream:
                        temporary = stream.name
                        json.dump(rows, stream, allow_nan=False)
                        stream.flush()
                        os.fsync(stream.fileno())
                    os.replace(temporary, self.evidence_path)
                finally:
                    if temporary and os.path.exists(temporary):
                        os.unlink(temporary)
            return self.attach_soc_event(result)
        except (OSError, ValueError) as exc:
            if isinstance(exc, (ModelError, RuntimeFailure)):
                raise
            raise RuntimeFailure("model_evidence_write_failed", "evidence") from exc
        finally:
            self.inference_slot.release()


def survives_low_memory(answer):
    """One request that gets no memory is refused; the server and every other request go on."""
    @functools.wraps(answer)
    def guarded(self):
        self.answering = False
        try:
            return answer(self)
        except MemoryError:
            self.server.resources.alarm()
            self.close_connection = True
        if not self.answering:
            return self.error(503, "resource_pressure")
        return None
    return guarded


class Handler(BaseHTTPRequestHandler):
    server_version = "AgnobetLocalSOC"
    sys_version = ""

    def log_message(self, *_):
        pass

    def reply(self, code, data=None, cookie=None):
        if getattr(self, "client_gone", False):
            raise ClientDisconnected()
        payload = json.dumps(data, allow_nan=False, ensure_ascii=False).encode() if data is not None else b""
        try:
            self._write_reply(code, payload, cookie)
        except CLIENT_GONE as exc:
            self.client_gone = True
            self.close_connection = True
            raise ClientDisconnected() from exc

    def _write_reply(self, code, payload, cookie):
        self.answering = True
        self.send_response(code)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie is not None:
            age = SESSION_SECONDS if cookie else 0
            self.send_header("Set-Cookie", f"{COOKIE}={cookie}; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age={age}")
        if code == 429:
            self.send_header("Retry-After", "60")
        self.end_headers()
        self.wfile.write(payload)

    def error(self, code, name):
        self.reply(code, {"error": name})

    def route(self):
        # A kept connection serves the PC and the tablet in turn.
        self.server.soc.request.device = None
        if self.headers.get_all("Host") not in ([API_HOST], [WEB_HOST]):
            self.error(403, "local_only")
            return None
        path = urlsplit(self.path).path
        if path == "/health/ready":
            return path
        if not path.startswith("/api/v1/"):
            self.error(404, "not_found")
            return None
        return path.removeprefix("/api/v1")

    def session(self):
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except CookieError:
            return None, None
        value = jar.get(COOKIE)
        if value is None:
            return None, None
        with self.server.lock:
            token = value.value
            entry = self.server.sessions.get(token)
            if entry is None:
                return token, None
            expires, session = entry
            if expires <= time.monotonic():
                del self.server.sessions[token]
                return token, None
            self.server.soc.request.device = session.get("device")
            return token, session

    def refused_on_tablet(self, path, session):
        """True after refusing what stays on the PC, whatever else a tablet may do."""
        if "device" not in session or not path.startswith(ON_THE_PC):
            return False
        user = session["user"]
        self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                     action="access.computer_only", outcome="denied",
                                     details={"path": path})
        self.error(403, "computer_only")
        return True

    def query_params(self):
        parsed = parse_qs(urlsplit(self.path).query, keep_blank_values=False)
        single = {k: v[0] for k, v in parsed.items() if v}
        return single, parsed

    def body(self, limit=8192):
        if self.headers.get_all("Transfer-Encoding"):
            raise ValueError("invalid_input")
        fields = self.headers.get_all("Content-Length") or []
        if len(fields) > 1:
            raise ValueError("invalid_input")
        length = int(fields[0]) if fields else 0
        if length == 0:
            return {}
        ct_values = self.headers.get_all("Content-Type") or []
        ct_ok = len(ct_values) == 1 and ct_values[0].split(";", 1)[0].strip().lower() == "application/json"
        if not 0 < length <= limit or not ct_ok:
            raise ValueError("invalid_input")
        return json.loads(self.rfile.read(length))

    def demo_result(self, user, target, work):
        try:
            result = work()
        except demo_studio.DemoError as exc:
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="demo.analyze",
                                         outcome="failure", details={"target": target, "error": exc.code})
            return self.error(exc.status, exc.code)
        except (ValueError, OSError) as exc:
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="demo.analyze",
                                         outcome="failure", details={"target": target, "error": type(exc).__name__})
            return self.error(422, "analysis_failed")
        self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="demo.analyze",
                                     outcome="success", target_type="run", target_id=result["run"]["runId"],
                                     details={"target": target, "sha256": result["sha256"],
                                              "origin": result["run"]["origin"],
                                              "publishedToSoc": result["publishedToSoc"]})
        return self.reply(200, result)

    def demo_upload(self):
        """PCAP/PCAPNG upload for Demo Studio: admin, CSRF, raw body with an exact length, held in memory and
        checked by demo_studio before any byte reaches the disk."""
        with self.server.lock:
            _, session = self.session()
            if session is None:
                return self.error(401, "session_expired")
            csrf = self.headers.get("X-CSRF-Token", "").encode()
            if not secrets.compare_digest(csrf, session["csrf_token"].encode()):
                return self.error(403, "csrf_failed")
            user = session["user"]
        if user["role"] != "admin":
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="demo.analyze",
                                         outcome="denied", details={"path": DEMO + "/pcap"})
            return self.error(403, "forbidden")
        lengths = self.headers.get_all("Content-Length") or []
        types = self.headers.get_all("Content-Type") or []
        if (self.headers.get_all("Transfer-Encoding") or len(lengths) != 1 or not lengths[0].isdigit()
                or len(types) != 1 or types[0].split(";")[0].strip().lower()
                not in ("application/vnd.tcpdump.pcap", "application/octet-stream")):
            return self.error(422, "invalid_input")
        length = int(lengths[0])
        if not 24 <= length <= demo_studio.MAX_UPLOAD_BYTES:
            self.close_connection = True
            return self.error(413, "pcap_size")
        name = unquote(self.headers.get("X-Upload-Name", ""))
        data = self.rfile.read(length)
        if len(data) != length:
            return self.error(422, "invalid_input")
        return self.demo_result(user, "upload", lambda: self.server.demo.analyze_upload(data, name))

    def login(self, body):
        # From a tablet it would replace the sign-in on the PC; no password is guessed there.
        _, current = self.session()
        if current is not None and self.refused_on_tablet("/auth/login", current):
            return None
        if not isinstance(body, dict) or set(body) != {"username", "password"}:
            return self.error(422, "invalid_input")
        username, password = body["username"], body["password"]
        if not isinstance(username, str) or not isinstance(password, str):
            return self.error(422, "invalid_input")
        with self.server.lock:
            now = time.monotonic()
            attempts = self.server.bad_logins
            while attempts and now - attempts[0] > 60:
                attempts.popleft()
            if len(attempts) >= attempts.maxlen:
                self.server.soc.record_audit(actor_type="anonymous", actor_id=username, action="auth.login",
                                             outcome="denied", details={"reason": "rate_limited"})
                return self.error(429, "rate_limited")
            user_obj = self.server.users.get(username)
            if (not self.server.accounts.verify(username, password) or user_obj is None
                    or not user_obj.get("is_active", True)):
                attempts.append(now)
                self.server.soc.record_audit(actor_type="anonymous", actor_id=username, action="auth.login",
                                             outcome="failure", details={"reason": "invalid_credentials"})
                return self.error(401, "invalid_credentials")
            expiry = (datetime.now(UTC) + timedelta(seconds=SESSION_SECONDS)).isoformat()
            first = user_obj.get("last_login_at") is None
            user_obj["last_login_at"] = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            with contextlib.suppress(OSError):
                self.server.accounts.save()
            previous = [key for key, (_, value) in self.server.sessions.items()
                        if value["user"]["username"] == username and "device" not in value]
            for key in previous:
                del self.server.sessions[key]
            if previous and user_obj["role"] == "admin" and self.server.owns_capture(previous):
                self.server.capture.stop("session_ended")
            session = {"user": user_obj, "csrf_token": secrets.token_urlsafe(32),
                       "idle_expires_at": expiry, "absolute_expires_at": expiry}
            token = secrets.token_urlsafe(32)
            self.server.sessions[token] = now + SESSION_SECONDS, session
        self.server.soc.record_audit(actor_type=user_obj["role"], actor_id=user_obj["id"], action="auth.login",
                                     outcome="success", details={"username": username})
        # Only this reply says so (UI-03): the interface may offer its introduction once.
        # It grants nothing.
        self.reply(200, session | {"first_login": first}, token)

    @survives_low_memory
    def do_GET(self):
        path = self.route()
        if path is None:
            return
        if path == "/health/ready":
            return self.reply(*self.server.readiness())
        token, session = self.session()
        if session is None:
            return self.error(401, "session_expired")
        user = session["user"]
        if path.startswith("/live/"):
            return self.live_get(path, token, user)
        if path.startswith("/admin/") and user["role"] != "admin":
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="access.admin",
                                         outcome="denied", details={"path": path})
            return self.error(403, "forbidden")
        if path == "/auth/session":
            return self.reply(200, session)
        params, multi = self.query_params()
        soc = self.server.soc
        try:
            if path == LIVE:
                return self.reply(200, self.server.live_status())
            if path == LIVE + "/consents":
                if user["role"] != "admin":
                    return self.error(403, "forbidden")
                return self.reply(200, {"items": self.server.consents.list()})
            if path == LIVE + "/attack-lab":
                return self.reply(200, self.server.attack_lab.status())
            if path == "/windows/measurement/v3":
                if user["role"] not in ("admin", "analyst"):
                    return self.error(403, "forbidden")
                detector = params.get("detector")
                if detector not in {*IDS_WINDOWS, DDOS} or len(multi["detector"]) != 1:
                    return self.error(400, "invalid_detector")
                if "report" in params:
                    report = self.server.validation.get(params["report"])
                else:
                    report = max(self.server.validation.reports(), key=lambda r: r["endedAt"], default=None)
                if not report:
                    return self.error(404, "no_measurement")
                if report.get("schema") != "agnobet-benign-ledger-v3":
                    return self.error(409, "requires_v3")
                try:
                    projection = measurement_v3(report, detector)
                except (KeyError, TypeError, AttributeError, ValueError):
                    return self.error(503, "invalid_measurement")
                return self.reply(200, projection)
            if path == "/windows/research/v1":
                if user["role"] not in ("admin", "analyst"):
                    return self.error(403, "forbidden")
                models = []
                for name in PINS:
                    detail = ml_model_detail(name)
                    models.append(research_model_v1(detail) | {"id": name,
                        "testPrAuc": detail["summary"]["pr_auc"] if detail else None})
                return self.reply(200, {"schema": "agnobet-research-v1", "models": models,
                                        "llmAnalyst": "unavailable"})
            if path == "/windows/validation":
                if user["role"] not in ("admin", "analyst"):
                    return self.error(403, "forbidden")
                return self.reply(200, self.server.validation_status())
            if path.startswith("/windows/validation/"):
                if user["role"] not in ("admin", "analyst"):
                    return self.error(403, "forbidden")
                report_id = unquote(path.removeprefix("/windows/validation/"))
                report = self.server.validation.public_report(report_id)
                return self.reply(200, report) if report else self.error(404, "not_found")
            if path == IDS:
                return self.reply(200, self.server.ids_status())
            if path == IDS + "/engines":
                return self.reply(200, self.server.engines_status())
            if path == IDS + "/unified":
                return self.reply(200, self.server.soc.unified_summary())
            if path == IDS + "/spool":
                return self.reply(200, capture_pipeline.spool_status(self.server.profile_dir,
                                                                     self.server.spool_consents,
                                                                     self.server.spool.pipeline))
            if path == DEMO + "/catalog":
                return self.reply(200, self.server.demo.catalog())
            if path == DEMO + "/health":
                return self.reply(200, self.server.demo.health())
            if path == DEMO + "/recorded":
                recorded = self.server.demo.recorded_fn()
                return self.reply(200, recorded) if recorded else self.error(404, "recorded_results_unverified")
            if path == IDS + "/spool/health":
                return self.reply(200, self.server.spool.health() | {"tickError": self.server.spool_tick_error})
            if path == IDS + "/spool/consents":
                if user["role"] != "admin":
                    return self.error(403, "forbidden")
                return self.reply(200, {"items": self.server.spool_consents.list()})
            if path == IDS + "/alerts":
                source = params.get("source", "")
                status = params.get("status", "")
                if source not in ("", "live", "lab_live", "offline_replay") or status not in ("", "new", "acknowledged", "false_positive", "closed"):
                    return self.error(422, "invalid_input")
                try:
                    limit = int(params.get("limit") or 100)
                except ValueError:
                    return self.error(422, "invalid_input")
                page = self.server.ids.list(source=source, status=status, limit=limit)
                # DETECT-02A.2: when this page left the server (latency contract, transport stage). Additive.
                return self.reply(200, page | {"timing": lab_timing.stamp("alert_served")})
            if path.startswith(IDS + "/alerts/"):
                alert = self.server.ids.get(unquote(path.removeprefix(IDS + "/alerts/")))
                return self.reply(200, alert) if alert else self.error(404, "not_found")
            if path == REPLAY:
                data = showcase_catalog()
                if data is None:
                    # A source checkout carries no showcase excerpts (see stage_showcase.py).
                    return self.error(404, "showcase_unavailable")
                with self.server.lock:
                    return self.reply(200, data | {"evidence": self.server.last_replay})
            if path == MODELS:
                catalog = registry()
                catalog["worker"] = self.server.model_runtime.status()
                for model in catalog["models"]:
                    evaluation = self.server.evaluation.get(model["id"], {})
                    if evaluation.get("artifact_sha256") == model.get("artifact") and evaluation:
                        model["recomputed"] = evaluation
                return self.reply(200, catalog)
            if path == MODELS + "/runtime":
                return self.reply(200, self.server.model_runtime.status())
            if path == MODELS + "/evidence":
                items = [self.server.attach_soc_event(row) for row in self.server.evidence()]
                resolved = resolve_detection_conflicts([row["socEvent"] for row in items])
                for row, event in zip(items, resolved, strict=True):
                    row["socEvent"] = event
                return self.reply(200, {"items": items})
            # Telemetry
            if path == "/telemetry/health":
                return self.reply(200, soc.telemetry_health())
            if path == "/telemetry/summary":
                return self.reply(200, soc.telemetry_summary())
            if path == "/telemetry/events":
                return self.reply(200, soc.telemetry_events(params))
            if path.startswith("/telemetry/events/"):
                ev_id = unquote(path.removeprefix("/telemetry/events/"))
                detail = soc.telemetry_event_detail(ev_id)
                return self.reply(200, detail) if detail else self.error(404, "not_found")
            # Detections
            if path == "/detections/signals":
                return self.reply(200, soc.detections_signals(params))
            if path.startswith("/detections/signals/"):
                sig_id = unquote(path.removeprefix("/detections/signals/"))
                detail = soc.detection_signal_detail(sig_id)
                return self.reply(200, detail) if detail else self.error(404, "not_found")
            if path == "/detections/summary":
                return self.reply(200, soc.detections_summary())
            if path == "/detections/detectors":
                return self.reply(200, soc.detections_catalog(admin=user["role"] == "admin"))
            if path == "/detections/coverage":
                return self.reply(200, threat_coverage.coverage())
            # Incidents
            if path == "/incidents":
                return self.reply(200, soc.incidents_list(params, multi.get("status", []), user))
            if path == "/incidents/summary":
                return self.reply(200, soc.incidents_summary(user))
            if path == "/incidents/assignees":
                return self.reply(200, soc.incidents_assignees())
            if path.startswith("/incidents/"):
                rest = path.removeprefix("/incidents/").split("/")
                inc_id = unquote(rest[0])
                if len(rest) == 1:
                    detail = soc.incident_detail(inc_id, user)
                    return self.reply(200, detail) if detail else self.error(404, "not_found")
                if len(rest) == 2 and rest[1] == "timeline":
                    tl = soc.incident_timeline(inc_id)
                    return self.reply(200, tl) if tl else self.error(404, "not_found")
                if len(rest) == 2 and rest[1] == "evidence":
                    ev = soc.incident_evidence(inc_id)
                    return self.reply(200, ev) if ev else self.error(404, "not_found")
                return self.error(404, "not_found")
            # Orbital visualization
            if path == "/visualization/observations":
                return self.reply(200, soc.visualization_observations(params))
            # Sensors
            if path == "/sensors":
                return self.reply(200, soc.sensors_list(user))
            if path.startswith("/sensors/"):
                sid = unquote(path.removeprefix("/sensors/"))
                sensor = soc.sensor_get(sid, user)
                return self.reply(200, sensor) if sensor else self.error(404, "not_found")
            # ML registry: the verified LightGBM research models (same reports as the AI Model Lab)
            if path == "/ml/models":
                return self.reply(200, ml_models())
            if path.startswith("/ml/models/") and path.count("/") == 3:
                detail = ml_model_detail(unquote(path.removeprefix("/ml/models/")))
                return self.reply(200, detail) if detail else self.error(404, "not_found")
            if path == "/ml/evaluations":
                return self.reply(200, ml_evaluations(params.get("model_id") or None))
            # ML health
            if path == "/ml/health":
                try:
                    n_models = len(ml_models()["items"])
                except Exception:
                    n_models = 0
                return self.reply(200, soc.ml_health(n_models))
            if path == "/ml/shadow":
                return self.reply(200, self.server.shadow_status())
            if path == LESSON:
                if self.refused_on_tablet(path, session):
                    return None
                if user["role"] != "admin":
                    return self.error(403, "forbidden")
                return self.reply(200, self.server.lesson.view(token, self.server.rule_times))
            if path == TRIALS:
                return self.reply(200, self.server.trials.view(token))
            if path == PLAYBACK:
                return self.reply(*self.server.replays.view(
                    token, params.get("replay", ""), params.get("after", "0")))
            if path == INVENTORY:
                if user["role"] not in ("admin", "analyst"):
                    return self.error(403, "forbidden")
                if not self.server.studio.rate.allow(hashlib.sha256(token.encode()).hexdigest()):
                    return self.error(429, "rate_limited")
                view = self.server.inventory.view(
                    user["role"], self.server.capture.inventory_session, self.server.signed_in)
                watched = self.server.capture.selected if view["session"] else None
                return self.reply(200, view | {
                    "environment": self.server.network_watch.view(user["role"], watched)})
            if path == DEVICES:
                if user["role"] != "admin":
                    return self.error(403, "forbidden")
                if not self.server.studio.rate.allow(hashlib.sha256(token.encode()).hexdigest()):
                    return self.error(429, "rate_limited")
                return self.reply(200, self.server.memory.view(user["id"]))
            if path == "/admin/tablet":
                return self.reply(200, self.server.tablet.status())
            # Admin users & audit
            if path == "/admin/users":
                with self.server.lock:
                    return self.reply(200, {"items": list(self.server.users.values())})
            if path.startswith("/admin/users/") and path.endswith("/sessions"):
                uid = unquote(path.removeprefix("/admin/users/").removesuffix("/sessions"))
                with self.server.lock:
                    count = sum(1 for _, s in self.server.sessions.values() if s["user"]["id"] == uid)
                return self.reply(200, {"active_sessions": count})
            if path == "/admin/audit":
                return self.reply(200, soc.audit_list(params))
            if path in RESPONSES:
                return self.reply(200, RESPONSES[path])
            if path.startswith("/intelligence/"):
                return self.error(404, "not_in_this_edition")
        except (ValueError, OSError):
            return self.error(503, "local_evidence_unavailable")
        self.error(404, "not_found")

    def live_get(self, path, token, user):
        """agnobet.live.v1 read views (any signed-in role; detail is role-based) and the SSE stream."""
        if user["role"] not in ("admin", "analyst"):
            return self.error(403, "forbidden")
        studio = self.server.studio
        key = hashlib.sha256(token.encode()).hexdigest()
        if not studio.rate.allow(key):
            return self.error(429, "rate_limited")
        views = parse_qs(urlsplit(self.path).query, keep_blank_values=True).get("view")
        if views is not None and (views != ["runtime-v2"] or path not in ("/live/stream", "/live/snapshot")):
            return self.error(400, "unsupported_view")
        if path == "/live/stream":
            return self.live_stream(token, key, user, runtime=bool(views))
        if path == "/live/authorizations":
            if user["role"] != "admin":
                return self.error(403, "forbidden")
            return self.reply(200, {"contract": live_network.CONTRACT, "items": self.server.authorizations.list()})
        if path == "/live/settings/physical":
            if user["role"] != "admin":
                return self.error(403, "forbidden")
            return self.reply(200, {"contract": live_network.CONTRACT} | self.server.physical_setting.public())
        if path == "/live/snapshot" or path in live_network.LiveNetworkStudio.VIEWS:
            try:
                view = studio.snapshot(user["role"], runtime=True) if views else studio.view(path, user["role"])
                return self.reply(200, view)
            except (ValueError, OSError):
                return self.error(503, "local_evidence_unavailable")
        return self.error(404, "not_found")

    def live_stream(self, token, key, user, *, runtime=False):
        """Server-sent events: one snapshot per second for at most STREAM_MAX_SECONDS. The session is checked before
        every event, so a logout, expiry or revocation ends the stream; connection counts are capped."""
        studio = self.server.studio
        if not studio.streams.acquire(key):
            return self.error(429, "stream_limit")
        try:
            self.answering = True
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store, no-transform")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            self.wfile.write(b"retry: 2000\n\n")
            self.wfile.flush()
            deadline = time.monotonic() + live_network.STREAM_MAX_SECONDS
            while time.monotonic() < deadline and not self.server.stop_requested.is_set():
                view = studio.snapshot(user["role"], runtime=True) if runtime else studio.snapshot(user["role"])
                data = json.dumps(view, allow_nan=False, ensure_ascii=False)
                # Re-check after slow engine calls, immediately before delivery.
                with self.server.lock:
                    entry = self.server.sessions.get(token)
                    alive = entry is not None and entry[0] > time.monotonic() and entry[1]["user"] == user
                if not alive:
                    self.wfile.write(b"event: end\ndata: {\"reason\": \"session_ended\"}\n\n")
                    break
                self.wfile.write(b"event: snapshot\ndata: " + data.encode() + b"\n\n")
                self.wfile.flush()
                calm = 1 if self.server.resources.state == resource_state.NORMAL else 3
                if self.peer_closed(live_network.STREAM_INTERVAL_S * calm):
                    # The client left (page change, tab closed): free the stream slot now, not after the next
                    # failed write (Phase 4K: transient 429 stream_limit on fast navigation).
                    self.client_gone = True
                    break
            else:
                self.wfile.write(b"event: end\ndata: {\"reason\": \"stream_lifetime\"}\n\n")
            self.wfile.flush()
        except CLIENT_GONE:
            self.client_gone = True
        finally:
            studio.streams.release(key)
        return None

    def peer_closed(self, seconds):
        """Wait up to `seconds`; True as soon as the client has closed its side of the connection. An SSE client
        never sends after the request, so a readable socket means EOF (or reset). Stray bytes are ignored."""
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            try:
                ready, _, _ = select.select([self.connection], [], [], left)
                if not ready:
                    return False
                if self.connection.recv(1, socket.MSG_PEEK) == b"":
                    return True
            except (OSError, ValueError):
                return True
            time.sleep(min(left, 0.05))  # bytes pending without EOF: do not spin
        return False

    def _require_csrf_session(self):
        if self.headers.get_all("Origin") != [WEB_ORIGIN]:
            self.error(403, "csrf_origin")
            return None, None
        with self.server.lock:
            token, session = self.session()
            if session is None:
                self.error(401, "session_expired")
                return None, None
            csrf = self.headers.get("X-CSRF-Token", "").encode()
            if not secrets.compare_digest(csrf, session["csrf_token"].encode()):
                self.error(403, "csrf_failed")
                return None, None
            return token, session

    @survives_low_memory
    def do_PATCH(self):
        path = self.route()
        if path is None:
            return
        _, session = self._require_csrf_session()
        if session is None or self.refused_on_tablet(path, session):
            return
        user = session["user"]
        if user["role"] != "admin":
            return self.error(403, "forbidden")
        try:
            body = self.body()
        except (ValueError, OSError):
            return self.error(422, "invalid_input")
        if path.startswith("/admin/sensors/"):
            sid = unquote(path.removeprefix("/admin/sensors/"))
            code, payload = self.server.soc.sensor_patch(sid, body, user)
            return self.reply(code, payload)
        if path.startswith("/admin/users/"):
            uid = unquote(path.removeprefix("/admin/users/"))
            return self.admin_patch_user(uid, body, user)
        self.error(404, "not_found")

    def admin_create_user(self, body, actor):
        if not isinstance(body, dict):
            return self.error(422, "invalid_input")
        username = str(body.get("username") or "").strip().lower()
        display_name = str(body.get("display_name") or "").strip()
        role = body.get("role")
        password = body.get("password")
        if (not USERNAME_RE.match(username) or not 1 <= len(display_name) <= 128
                or role not in ("admin", "analyst") or not isinstance(password, str)
                or not 12 <= len(password) <= 128 or username in password.lower()):
            return self.error(422, "invalid_input")
        with self.server.lock:
            if username in self.server.users:
                return self.error(409, "user_exists")
            now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            new_user = {
                "id": str(uuid4()), "username": username, "display_name": display_name,
                "role": role, "is_active": True, "created_at": now,
                "password_changed_at": now, "last_login_at": None,
            }
            self.server.accounts.add(new_user, password)
            self.server.soc.users_by_name[username] = new_user
            self.server.soc.users_by_id[new_user["id"]] = new_user
        self.server.soc.record_audit(actor_type=actor["role"], actor_id=actor["id"], action="user.create",
                                     outcome="success", target_type="user", target_id=new_user["id"],
                                     details={"username": username, "role": role})
        return self.reply(201, new_user)

    def revoke_sessions(self, uid):
        """End every session of one account; the caller holds the server lock. Returns how many
        ended. Its tablets are forgotten too: they would sign in again by themselves."""
        tokens = [key for key, (_, value) in self.server.sessions.items() if value["user"]["id"] == uid]
        for key in tokens:
            del self.server.sessions[key]
        self.server.tablet.remove(uid)
        return len(tokens)

    def admin_patch_user(self, uid, body, actor):
        """Change a user. Everything is checked before anything is changed (same rules as the main API)."""
        if not isinstance(body, dict):
            return self.error(422, "invalid_input")
        changes = {}
        if "display_name" in body:
            changes["display_name"] = str(body["display_name"] or "").strip()
            if not 1 <= len(changes["display_name"]) <= 128:
                return self.error(422, "invalid_input")
        if "role" in body:
            if body["role"] not in ("admin", "analyst"):
                return self.error(422, "invalid_input")
            changes["role"] = body["role"]
        if "is_active" in body:
            if not isinstance(body["is_active"], bool):
                return self.error(422, "invalid_input")
            changes["is_active"] = body["is_active"]
        with self.server.lock:
            target = next((u for u in self.server.users.values() if u["id"] == uid), None)
            if not target:
                return self.error(404, "not_found")
            before = dict(target)
            after = before | changes
            admins = [u for u in self.server.users.values() if u["role"] == "admin" and u["is_active"]]
            if admins == [target] and not (after["role"] == "admin" and after["is_active"]):
                refused = True
            else:
                refused = False
                target.update(changes)
                try:
                    self.server.accounts.save()
                except OSError:
                    target.update(before)
                    return self.error(503, "local_evidence_unavailable")
                # A session carries the privileges it was opened with: a changed role ends it.
                if after["role"] != before["role"] or (before["is_active"] and not after["is_active"]):
                    self.revoke_sessions(uid)
        self.server.soc.record_audit(actor_type=actor["role"], actor_id=actor["id"], action="user.update",
                                     outcome="denied" if refused else "success", target_type="user", target_id=uid,
                                     details={"reason": "last_admin"} if refused else
                                     {"is_active": after["is_active"], "role": after["role"]})
        return self.error(409, "last_admin") if refused else self.reply(200, after)

    @survives_low_memory
    def do_POST(self):
        path = self.route()
        if path is None:
            return
        if self.headers.get_all("Origin") != [WEB_ORIGIN]:
            return self.error(403, "csrf_origin")
        if path == DEMO + "/pcap":
            return self.demo_upload()
        try:
            # A client list of 256 devices is the only larger body; it is checked field by field.
            body = self.body(network_inventory.MAX_LIST_BYTES) \
                if path == INVENTORY + "/client-list" else self.body()
        except (ValueError, OSError):
            return self.error(422, "invalid_input")
        if path == "/auth/login":
            return self.login(body)
        with self.server.lock:
            token, session = self.session()
            if session is None:
                return self.error(401, "session_expired")
            csrf = self.headers.get("X-CSRF-Token", "").encode()
            if not secrets.compare_digest(csrf, session["csrf_token"].encode()):
                return self.error(403, "csrf_failed")
            if self.refused_on_tablet(path, session):
                return None
            user = session["user"]
            if path == "/auth/logout":
                del self.server.sessions[token]
                self.server.shadow.signed_out(self.server.signed_in)
                self.server.trials.signed_out(self.server.signed_in)
                self.server.replays.signed_out(self.server.signed_in)
                self.server.lesson.signed_out(self.server.signed_in)
                self.server.inventory.signed_out(self.server.signed_in)
                if user["role"] == "admin":
                    if self.server.spool.pipeline.state == "capturing":
                        self.server.spool.stop(user, "session_ended")
                    if self.server.owns_capture([token]):
                        self.server.capture.stop("session_ended")
                self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="auth.logout", outcome="success")
                return self.reply(204, cookie="")
        # Live alert workflow (analyst + admin)
        if path.startswith(IDS + "/alerts/") and path.endswith("/status"):
            alert_id = unquote(path.removeprefix(IDS + "/alerts/").removesuffix("/status"))
            code, payload = self.server.ids.transition(alert_id, body, user)
            if code == 200:
                self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="alert.status",
                                             outcome="success", target_type="alert", target_id=alert_id,
                                             details={"status": payload["status"], "source": payload["source"]})
            return self.reply(code, payload)
        if path.startswith(DEMO + "/recordings/") and path.endswith("/analyze"):
            if user["role"] != "admin":
                self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="demo.analyze",
                                             outcome="denied", details={"path": path})
                return self.error(403, "forbidden")
            if body != {}:
                return self.error(422, "invalid_input")
            rec_id = unquote(path.removeprefix(DEMO + "/recordings/").removesuffix("/analyze"))
            return self.demo_result(user, rec_id, lambda: self.server.demo.analyze_recording(rec_id))
        if path == IDS + "/engines/analyze":
            if user["role"] != "admin":
                return self.error(403, "forbidden")
            if not isinstance(body, dict) or set(body) != {"case"} or body["case"] not in ids_engines.OFFLINE_CASES:
                return self.error(422, "invalid_input")
            try:
                result = self.server.engines_analyze(body["case"])
            except ids_engines.ns.NativeSuricataError as exc:
                self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="ids.engines.analyze",
                                             outcome="failure", details={"case": body["case"], "error": exc.code})
                return self.error(409 if exc.code == "engine_busy" else 503, exc.code)
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="ids.engines.analyze",
                                         outcome="success", target_type="run", target_id=result["run_id"],
                                         details={"case": body["case"], "duplicate": result["duplicate"],
                                                  "engines": result["engines"]})
            return self.reply(200, result)
        if path == IDS + "/replay":
            if user["role"] != "admin":
                return self.error(403, "forbidden")
            if not isinstance(body, dict) or set(body) != {"case"} or body["case"] not in IDS_REPLAY_CASES:
                return self.error(422, "invalid_input")
            try:
                result = self.server.ids_replay(body["case"])
            except ModelError as exc:
                return self.error(409 if str(exc) in ("model_busy", NOT_DISTRIBUTED) else 422, str(exc))
            except (OSError, ValueError):
                return self.error(503, "resource_pressure")
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="ids.replay",
                                         outcome="success", details={"case": body["case"], "decisions": result["decisions"]})
            return self.reply(200, result)
        # Incident case mutations (analyst + admin)
        if path.startswith("/incidents/"):
            rest = path.removeprefix("/incidents/").split("/")
            if len(rest) == 2:
                inc_id, action = unquote(rest[0]), rest[1]
                soc = self.server.soc
                if action == "assign":
                    code, payload = soc.incident_assign(inc_id, body, user)
                    return self.reply(code, payload)
                if action == "transition":
                    code, payload = soc.incident_transition(inc_id, body, user)
                    return self.reply(code, payload)
                if action == "disposition":
                    code, payload = soc.incident_disposition(inc_id, body, user)
                    return self.reply(code, payload)
                if action == "severity":
                    code, payload = soc.incident_severity(inc_id, body, user)
                    return self.reply(code, payload)
                if action == "notes":
                    code, payload = soc.incident_add_note(inc_id, body, user)
                    return self.reply(code, payload)
            return self.error(404, "not_found")
        # Admin sensor & user mutations
        if path.startswith("/admin/"):
            if user["role"] != "admin":
                return self.error(403, "forbidden")
            if path == "/admin/sensors":
                code, payload = self.server.soc.sensor_create(body, user)
                return self.reply(code, payload)
            if path.startswith("/admin/tablet/"):
                return self.tablet_action(path.removeprefix("/admin/tablet/"), body, user)
            if path == "/admin/users":
                return self.admin_create_user(body, user)
            if path.startswith("/admin/users/") and path.endswith("/password"):
                uid = unquote(path.removeprefix("/admin/users/").removesuffix("/password"))
                pwd = body.get("password") if isinstance(body, dict) else None
                with self.server.lock:
                    target = next((u for u in self.server.users.values() if u["id"] == uid), None)
                    if not target:
                        return self.error(404, "not_found")
                    if not isinstance(pwd, str) or not 12 <= len(pwd) <= 128 or target["username"] in pwd.lower():
                        return self.error(422, "invalid_input")
                    target["password_changed_at"] = datetime.now(UTC).isoformat().replace("+00:00", "Z")
                    self.server.accounts.set_password(target["username"], pwd)
                    self.revoke_sessions(uid)      # an old sign-in must not outlive the old password
                self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="user.password_reset",
                                             outcome="success", target_type="user", target_id=uid)
                return self.reply(204)
            if path.startswith("/admin/users/") and path.endswith("/sessions/revoke"):
                uid = unquote(path.removeprefix("/admin/users/").removesuffix("/sessions/revoke"))
                with self.server.lock:
                    revoked = self.revoke_sessions(uid)
                self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="user.sessions_revoke",
                                             outcome="success", target_type="user", target_id=uid, details={"revoked": revoked})
                return self.reply(200, {"revoked": revoked})
            return self.error(404, "not_found")
        if path == "/ml/shadow/switch":
            # AI-03: opens or closes the shadow path for this sign-in. It activates no model and
            # starts no capture.
            on = isinstance(body, dict) and body.get("enabled") is True
            wanted = "enable" if on else "disable"
            code, payload = (403, {"error": "forbidden"}) if user["role"] != "admin" \
                else self.server.shadow.switch(body, token)
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                         action="ml.shadow_" + wanted,
                                         outcome="success" if code == 200 else "denied",
                                         details={"error": payload["error"]} if code != 200 else {})
            return self.reply(code, payload)
        if path in ("/ml/shadow/research/start", "/ml/shadow/research/stop"):
            # MASTER-14C: accepts no model and starts no capture; see ai_research.
            begin = path.endswith("start")
            if user["role"] != "admin":
                code, payload = 403, {"error": "forbidden"}
            else:
                code, payload = self.server.research.start(body, token) if begin \
                    else self.server.research.stop()
            asked = body if begin and isinstance(body, dict) else {}
            said = {k: asked.get(k) for k in ("purpose", "minutes")}
            details = {k: v for k, v in said.items() if isinstance(v, (str, int))}
            if code != 200:
                details = {k: v for k, v in payload.items() if k in ("error", "reason")}
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                         action="ml.research_" + ("start" if begin else "stop"),
                                         outcome="success" if code == 200 else "denied",
                                         details=details)
            return self.reply(code, payload)
        if path in (LESSON + "/start", LESSON + "/stop"):
            return self.lesson_action(path.endswith("/start"), body, user, token)
        if path in (INVENTORY + "/switch", INVENTORY + "/client-list"):
            return self.inventory_action(path, body, user, token)
        if path.startswith(DEVICES + "/"):
            return self.device_action(path.removeprefix(DEVICES + "/"), body, user)
        if path in (TRIALS + "/run", TRIALS + "/cancel"):
            return self.trial_action(path, body, user, token)
        if path in (PLAYBACK + "/start", PLAYBACK + "/control"):
            return self.playback_action(path, body, user, token)
        # Windows capture & shutdown (admin only)
        if path not in (MODELS + "/infer", REPLAY):
            if user["role"] != "admin":
                if path.startswith(IDS + "/spool"):
                    self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="capture.spool",
                                                 outcome="denied", details={"path": path})
                return self.error(403, "forbidden")
            return self.capture_action(path, body, user, token)
        try:
            if path == REPLAY:
                data = showcase_catalog()
                if (data is None or not isinstance(body, dict) or set(body) != {"case"}
                        or not isinstance(body["case"], str) or body["case"] not in data["cases"]):
                    return self.error(422, "invalid_input")
                if not replay_input_present(body["case"]):
                    return self.error(409, NOT_DISTRIBUTED)
                result = self.server.model_runtime.run({"replay": body["case"]}, self.server.reserve)
                with self.server.lock:
                    self.server.last_replay = result
                self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="replay.run",
                                             outcome="success", details={"case": body["case"]})
                return self.reply(200, result)
            self.reply(200, self.server.infer(body))
        except ModelError as exc:
            self.error(409 if str(exc) in ("model_busy", NOT_DISTRIBUTED) else 422, str(exc))
        except RuntimeFailure as exc:
            self.reply(503, {"error": str(exc), "stage": exc.stage})

    def trial_action(self, path, body, user, token):
        """MASTER-13: starts or stops this sign-in's own model trial on a stored recording. Both
        roles may, as with the other research examples; it changes nothing outside the trial."""
        if user["role"] not in ("admin", "analyst"):
            return self.error(403, "forbidden")
        starts = path.endswith("/run")
        trials = self.server.trials
        code, payload = trials.start(body, token) if starts else trials.cancel(token)
        done = code in (200, 202)
        kept = {k: payload[k] for k in ("model", "recording") if k in payload}
        details = kept if done else payload
        self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                     action="ml.trial_" + ("run" if starts else "cancel"),
                                     outcome="success" if done else "denied", details=details)
        return self.reply(code, payload)

    def lesson_action(self, begin, body, user, token):
        """MASTER-15: opens or ends the lesson demonstration. It starts and stops no monitoring; the
        audit keeps the minutes, the models and codes, never a score."""
        if user["role"] != "admin":
            code, payload = 403, {"error": "forbidden"}
        elif begin:
            code, payload = self.server.lesson.start(body, token)
        else:
            code, payload = self.server.lesson.stop()
        if code != 200:
            details = {k: payload[k] for k in ("error", "reason") if k in payload}
        else:
            details = {"minutes": body["minutes"], "models": payload["models"]} if begin else {}
        self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                     action="ml.lesson_" + ("start" if begin else "stop"),
                                     outcome="success" if code == 200 else "denied", details=details)
        return self.reply(code, payload)

    def playback_action(self, path, body, user, token):
        """MASTER-14D: starts or steers this sign-in's own playback of a stored recording. The
        roles are those of a model trial; it changes nothing outside the playback."""
        if user["role"] not in ("admin", "analyst"):
            return self.error(403, "forbidden")
        starts, replays = path.endswith("/start"), self.server.replays
        code, payload = replays.start(body, token) if starts else replays.control(body, token)
        done = code in (200, 202)
        what = "start" if starts else body["do"] if code != 422 else "control"
        self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="ml.replay_" + what,
                                     outcome="success" if done else "denied",
                                     details={k: payload[k] for k in ("recording", "error")
                                              if k in payload})
        return self.reply(code, payload)

    def inventory_action(self, path, body, user, token):
        """MASTER-07: opens or closes the optional sources, or takes one exported client list. It
        starts no capture and reads nothing itself. The audit keeps source names, counts, codes."""
        inventory = self.server.inventory
        listing = path.endswith("/client-list")
        on = isinstance(body, dict) and body.get("enabled") is True
        action = "inventory." + ("client_list" if listing else "enable" if on else "disable")
        if user["role"] != "admin":
            code, payload = 403, {"error": "forbidden"}
        else:
            code, payload = (inventory.import_clients if listing else inventory.switch)(body, token)
        details = {"error": payload["error"]} if code != 200 else \
            {"accepted": payload["accepted"]} if listing else {"sources": payload["sources"]}
        self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action=action,
                                     outcome="success" if code == 200 else "denied",
                                     details=details)
        return self.reply(code, payload)

    def device_action(self, action, body, user):
        """MASTER-12: what an administrator writes about devices of their own memory. The audit
        keeps the action and a count, never a name or a note."""
        memory = self.server.memory
        work = {"settings": memory.settings, "describe": memory.describe,
                "review": memory.review, "forget": memory.forget,
                "network": memory.network}.get(action)
        if work is None:
            return self.error(404, "not_found")
        if user["role"] != "admin":
            code, payload = 403, {"error": "forbidden"}
        else:
            code, payload = work(user["id"], body)
        details = {"error": payload["error"]} if code != 200 else \
            {k: payload[k] for k in ("remember", "notify", "reviewed", "forgotten") if k in payload}
        self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                     action="devices." + action,
                                     outcome="success" if code == 200 else "denied",
                                     details=details)
        return self.reply(code, payload)

    def live_authorization(self, path, body, user):
        store = self.server.authorizations
        if path == "/live/authorizations":
            adapter = self.server.studio.adapter(body.get("interface")) if isinstance(body, dict) else None
            code, payload = store.create(body, user, adapter)
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="live.network_authorization",
                                         outcome="success" if code == 201 else "denied",
                                         target_type="network_authorization" if code == 201 else None,
                                         target_id=payload.get("id"),
                                         details={k: payload[k] for k in ("scopeKind", "durationMinutes",
                                                                           "networkCategory", "expiresAt")}
                                         | {"interfaceTag": adapter_tag(self.server.capture.network_key, payload["interface"])}
                                         if code == 201 else {"error": payload.get("error")})
            return self.reply(code, payload)
        if path.startswith("/live/authorizations/") and path.endswith("/revoke") and body == {}:
            auth_id = unquote(path.removeprefix("/live/authorizations/").removesuffix("/revoke"))
            code, payload = store.revoke(auth_id)
            if code == 200:
                self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                             action="live.network_authorization_revoke", outcome="success",
                                             target_type="network_authorization", target_id=auth_id)
                selected = self.server.capture.status()
                if selected.get("captureSource") == "live" and selected.get("selected") == payload.get("interface"):
                    self.server.capture.stop("authorization_revoked")
                    self.server.studio.record("session_stopped", reason="authorization_revoked")
            return self.reply(code, payload)
        return self.error(404, "not_found")

    def tablet_action(self, action, body, user):
        """The administrator on the PC adds a tablet, takes the code back or removes every tablet."""
        tablet = self.server.tablet
        if action not in ("add", "cancel", "remove"):
            return self.error(404, "not_found")
        if body != {}:
            return self.error(422, "invalid_input")
        error = None
        try:
            if action == "add":
                payload = tablet.add(user["id"])
            elif action == "cancel":
                payload = tablet.cancel()
            else:
                tablet.remove()
                payload = tablet.status()
        except LinkError as exc:
            error = exc.code
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            error = "tablet_link_unavailable"
        self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                     action="tablet." + action,
                                     outcome="denied" if error else "success",
                                     details={"error": error} if error else {})
        return self.error(409, error) if error else self.reply(200, payload)

    def physical_setting_change(self, body, user):
        """Administrator opt-in / opt-out of physical live monitoring. Audited; turning it off stops a running
        physical session at once. Enabling starts nothing."""
        code, payload = self.server.physical_setting.change(body, user)
        enabled = isinstance(body, dict) and body.get("enabled") is True
        self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                     action="live.physical_setting_" + ("enable" if enabled else "disable"),
                                     outcome="success" if code == 200 else "denied",
                                     details={"error": payload.get("error")} if code != 200 else {})
        if code == 200 and not payload["enabled"]:
            status = self.server.capture.status()
            if status.get("captureSource") == "live" and status["state"] in ("starting", "running"):
                self.server.capture.stop("physical_live_not_accepted")
                self.server.studio.record("session_stopped", reason="physical_live_not_accepted")
        return self.reply(code, payload)

    def capture_action(self, path, body, user=None, token=None):
        capture = self.server.capture
        spool = self.server.spool
        if path.startswith("/live/authorizations"):
            return self.live_authorization(path, body, user)
        if path == "/live/settings/physical":
            return self.physical_setting_change(body, user)
        # Contract aliases (agnobet.live.v1) for the same gated start / stop.
        path = {"/live/session/start": LIVE + "/start", "/live/session/stop": LIVE + "/stop",
                "/live/adapters/refresh": LIVE + "/adapters"}.get(path, path)
        if path.startswith(IDS + "/spool/"):
            if path == IDS + "/spool/consents":
                return self.reply(*spool.grant(body, user))
            if path.startswith(IDS + "/spool/consents/") and path.endswith("/revoke") and body == {}:
                return self.reply(*spool.revoke(unquote(path.removeprefix(IDS + "/spool/consents/")
                                                         .removesuffix("/revoke")), user))
            if path == IDS + "/spool/start":
                return self.reply(*spool.start(body, user))
            if path == IDS + "/spool/stop" and body == {}:
                return self.reply(*spool.stop(user))
            if path == IDS + "/spool/finalize":
                return self.reply(*spool.finalize(body, user))
            return self.error(404, "not_found")
        if path == LIVE + "/attack-lab/run":
            scenarios = body.get("scenarios") if isinstance(body, dict) and set(body) == {"scenarios"} else None
            if not isinstance(scenarios, list) or not all(isinstance(x, str) for x in scenarios):
                return self.error(422, "invalid_input")
            try:
                self.server.attack_lab.start(scenarios, user, token)
            except AttackLabError as exc:
                return self.error(409 if str(exc) != "invalid_scenario" else 422, str(exc))
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="attack_lab.run",
                                         outcome="success", details={"scenarios": scenarios})
            return self.reply(202, self.server.attack_lab.status())
        if path == LIVE + "/attack-lab/stop" and body == {}:
            self.server.attack_lab.stop()
            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="attack_lab.stop",
                                         outcome="success")
            return self.reply(200, self.server.attack_lab.status())
        try:
            if path == LIVE + "/consents":
                # A physical consent needs an active network authorization for that adapter and its current network.
                if isinstance(body, dict) and body.get("purpose") not in LAB_PURPOSES:
                    adapter = self.server.studio.adapter(body.get("interface"))
                    if adapter is not None and not adapter.get("lab"):
                        auth = self.server.authorizations.startable(adapter["id"])
                        decision = live_network.physical_decision(adapter, authorization=auth,
                                                                  npcap={"state": "PASS"}, accepted=True)
                        if not decision["allowed"]:
                            self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"],
                                                         action="capture.consent", outcome="denied",
                                                         details={"reasons": decision["reasons"]})
                            return self.reply(409, {"error": "network_authorization_required",
                                                    "reasons": decision["reasons"]})
                code, payload = self.server.consents.create(body, user, capture.adapters)
                if code == 201:
                    # The token is never written to the audit log.
                    self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="capture.consent",
                                                 outcome="success", target_type="consent", target_id=payload["id"],
                                                 details={k: payload[k] for k in ("purpose", "durationMinutes",
                                                                                   "condition", "maxSessions", "expiresAt")}
                                                 | {"interfaceTag": payload["interfaceTag"]})
                return self.reply(code, payload)
            if path.startswith(LIVE + "/consents/") and path.endswith("/revoke") and body == {}:
                consent_id = unquote(path.removeprefix(LIVE + "/consents/").removesuffix("/revoke"))
                code, payload = self.server.consents.revoke(consent_id)
                if code == 200:
                    self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="capture.consent_revoke",
                                                 outcome="success", target_type="consent", target_id=consent_id)
                    selected = capture.status().get("session") or {}
                    if selected.get("consentId") == consent_id:
                        capture.stop("consent_revoked")
                return self.reply(code, payload)
            if path == LIVE + "/start":
                # Phase 4K: every gate of the chosen adapter is evaluated before a consent token is spent.
                interface = body.get("interface") if isinstance(body, dict) else None
                decision = self.server.studio.decision(interface) if isinstance(interface, str) else None
                if decision is not None and self.server.studio.adapter(interface) is not None and not decision["allowed"]:
                    error = "physical_live_blocked" if decision["kind"] == "physical" else "lab_capture_blocked"
                    self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="capture.start",
                                                 outcome="denied", details={
                                                     "interfaceTag": adapter_tag(self.server.capture.network_key, interface),
                                                     "error": error,
                                                                            "reasons": decision["reasons"]})
                    return self.reply(409, {"error": error, "reasons": decision["reasons"]})
                consent = None
                if isinstance(body, dict) and set(body) == {"interface", "consent"}:
                    try:
                        consent = self.server.consents.redeem(body["consent"], body["interface"])
                    except ConsentError as exc:
                        return self.error(409 if str(exc) != "capture_consent_required" else 422, str(exc))
                elif not isinstance(body, dict) or set(body) != {"interface", "authorized"} or body["authorized"] is not True:
                    return self.error(422, "capture_consent_required")
                elif decision is not None and decision.get("kind") == "physical":
                    # A checkbox is not a capture consent: a physical start always redeems a single-use consent.
                    return self.error(422, "capture_consent_required")
                self.server.claimed_authorization = None
                try:
                    self.server.reserve(96)
                    capture.start(body["interface"], consent=consent, verify=self.server.verify_start)
                except BaseException:
                    if consent is not None:
                        self.server.consents.release(consent["id"], consent["sessionId"])
                    if self.server.claimed_authorization is not None:
                        self.server.authorizations.unclaim(self.server.claimed_authorization)
                        self.server.claimed_authorization = None
                    raise
                with self.server.lock:
                    self.server.live_owner = token
                    self.server.live_authorization = self.server.claimed_authorization
                    self.server.network_checked = -1e18
                self.server.studio.record("session_started", source=capture.capture_source(),
                                          purpose=consent["purpose"] if consent else None)
                if user:
                    details = {"interfaceTag": adapter_tag(self.server.capture.network_key, body["interface"])}
                    if consent is not None:
                        details |= {"consentId": consent["id"], "purpose": consent["purpose"],
                                    "grantedSeconds": consent["grantedSeconds"]}
                    self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="capture.start",
                                                 outcome="success", details=details)
            elif path == LIVE + "/stop" and body == {}:
                was = capture.status()["state"]
                capture.stop()
                if was in ("starting", "running"):
                    self.server.studio.record("session_stopped", reason="user_stopped")
                if user:
                    self.server.soc.record_audit(actor_type=user["role"], actor_id=user["id"], action="capture.stop", outcome="success")
            elif path == LIVE + "/adapters" and body == {}:
                capture.refresh()
            elif path == "/windows/shutdown" and body == {}:
                self.server.attack_lab.stop("application_shutdown")
                self.server.ids_cancel.set()
                self.server.stop_requested.set()
                return self.reply(204)
            else:
                return self.error(404, "not_found")
        except CaptureError as exc:
            return self.error(409, str(exc))
        except (OSError, ValueError):
            return self.error(503, "resource_pressure")
        self.reply(200, self.server.live_status())
