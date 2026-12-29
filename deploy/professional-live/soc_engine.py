"""Self-contained, persistent local SOC engine for Windows standalone AgNobet.

Ingests verified offline Suricata 8.0.8 and Zeek 9.0.1 outputs, runs behavioral
and signature detectors, correlates signals into scored incidents, serves Orbital
graph observations, manages sensor inventory and analyst case workflows, and
records a persistent audit trail — with zero external DB/Docker dependency.

Live IDS engines remain explicitly BLOCKED when host/guest quota gates are
unverified; every offline record carries honest provenance (`lab_simulation`,
`is_synthetic: true`) and SHA-256 record digests.
"""

from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import statistics
import tempfile
import threading
from uuid import NAMESPACE_URL, uuid4, uuid5

try:  # source tree and Docker image
    from agnobet_ingest import zeek_source
except ImportError:  # the Windows package ships the same file next to this one (build.py)
    import zeek_source

SOURCE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SOURCE_DIR.parents[1]
# Pinned engine configuration: next to the runtime in the Windows package, under the repository otherwise.
SENSORS_ROOT = SOURCE_DIR / "sensors" if (SOURCE_DIR / "sensors").is_dir() else REPO_ROOT / "sensors"

SEVERITY_ORDER = ("info", "low", "medium", "high", "critical")
STATUSES = ("new", "triaged", "investigating", "resolved", "closed")
OPEN_STATUSES = ("new", "triaged", "investigating")
DISPOSITIONS = ("true_positive", "false_positive", "benign_authorized", "inconclusive")
TRANSITIONS = {
    "new": ["triaged", "investigating"],
    "triaged": ["investigating", "resolved"],
    "investigating": ["resolved"],
    "resolved": ["closed", "investigating"],
    "closed": ["investigating"],
}

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{1,63}$")
VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")
HOST_RE = re.compile(
    r"^(?=.{1,253}$)[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$"
)
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")

SENSOR_SURICATA_ID = str(uuid5(NAMESPACE_URL, "agnobet:sensor:offline-suricata-8.0.8"))
SENSOR_ZEEK_ID = str(uuid5(NAMESPACE_URL, "agnobet:sensor:offline-zeek-9.0.1"))
# Faz 3C/4A: the real Zeek 9.0.2 engine (WSL2 sandbox) is a separate, versioned sensor. The 9.0.1 sensor keeps
# its identity for the recorded 14 Nov 2026 container runs; a record is never moved from one to the other.
SENSOR_ZEEK_902_ID = str(uuid5(NAMESPACE_URL, "agnobet:sensor:offline-zeek-9.0.2"))
BUILTIN_SENSOR_IDS = (SENSOR_SURICATA_ID, SENSOR_ZEEK_ID, SENSOR_ZEEK_902_ID)
LIVE_ORIGINS = ("live", "lab_live", "offline_replay")
# Origins a packaged offline Suricata/Zeek evidence run may carry (agnobet_ingest Classification).
EVIDENCE_ORIGINS = ("lab_simulation", "pcap_replay")
SIGNAL_ORIGIN_KEYS = ("derived", "lab_simulation", "live", "lab_live", "offline_replay")
# Phase 4C final integration: engine runs of the isolated Npcap loopback lab (origin "lab_live") reach the SOC only
# through this second, independent switch (the first is ids_engines.LAB_LIVE_PUBLISH_ENABLED). Both stay False until
# the person approves the live lab acceptance. Physical "live" engine runs are refused whatever the switches say.
LAB_LIVE_RUNS_ENABLED = False
LAB_LIVE_ENGINE_VERSIONS = {"suricata": "8.0.8", "zeek": "9.0.2"}
LAB_LIVE_CLASSIFICATION = "isolated_lab_capture"


def lab_live_run_problems(manifest: dict) -> list[str]:
    """Why a lab_live engine run may not be published; empty when every check passes."""
    problems = []
    if not LAB_LIVE_RUNS_ENABLED:
        problems.append("lab_live_runs_disabled")
    if manifest.get("origin") != "lab_live":
        problems.append("not_lab_live")
    if manifest.get("classification") != LAB_LIVE_CLASSIFICATION:
        problems.append("classification_mismatch")
    gate = manifest.get("lab_live_publish") or {}
    if (gate.get("decision") or {}).get("allowed") is not True:
        problems.append("publish_decision_missing")
    sha = (manifest.get("pcap") or {}).get("sha256")
    if not (isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha)) or gate.get("chunk_sha256") != sha:
        problems.append("evidence_hash_mismatch")
    engines = manifest.get("engines") or {}
    suri, zeek = engines.get("suricata") or {}, engines.get("zeek") or {}
    if suri.get("status") != "succeeded" or suri.get("version") != LAB_LIVE_ENGINE_VERSIONS["suricata"]:
        problems.append("suricata_version_not_pinned")
    if zeek.get("status") == "succeeded" and zeek.get("version") != LAB_LIVE_ENGINE_VERSIONS["zeek"]:
        problems.append("zeek_version_not_pinned")
    return problems
LIVE_INCIDENT_RULE = "live_alert_escalation"
LIVE_INCIDENT_MIN_SEVERITY = "medium"
LIVE_EVIDENCE_SENSOR = "agnobet-live-ids"


def _det_uuid(key: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"agnobet:{key}"))


def _iso_from_ts(ts_val) -> str:
    if isinstance(ts_val, (int, float)):
        return datetime.fromtimestamp(float(ts_val), UTC).isoformat().replace("+00:00", "Z")
    text = str(ts_val or "").strip()
    if not text:
        return datetime.now(UTC).isoformat().replace("+00:00", "Z")
    if text.endswith("+0000"):
        text = text[:-5] + "+00:00"
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")
    except ValueError:
        return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _addr_class(ip_str: str, is_synthetic: bool) -> str:
    if is_synthetic:
        return "laboratory"
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return "reserved"
    if addr.is_private:
        return "private"
    if addr.is_reserved or addr.is_loopback or addr.is_link_local or addr.is_multicast:
        return "reserved"
    return "public_unknown"


def _shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


# Faz 5A: offline behavioural rule parameters, aligned with the monorepo reference detectors
# (apps/detector/src/agnobet_detector/config.py). Every value is a documented default there, not a value
# fitted to the laboratory fixture.
# Horizontal scan: one source, one TCP port, many hosts, mostly unanswered. Fixed before evaluation.
HSCAN_MIN_HOSTS = 20
HSCAN_WINDOW_SECONDS = 300
HSCAN_MIN_FAILED_RATIO = 0.6
HSCAN_FAILED_STATES = ("REJ", "S0", "RSTO", "RSTOS0", "RSTR", "SH")
BEACON_MIN_CONNECTIONS = 8
BEACON_MIN_MEDIAN_SECONDS = 10.0
BEACON_JITTER_TOLERANCE = 0.2
BEACON_MIN_REGULAR_FRACTION = 0.8
BEACON_MAX_CV = 0.15
SSH_WINDOW_SECONDS = 300
SSH_MIN_FAILED_ATTEMPTS = 10
SSH_MIN_BURST_SESSIONS = 20
DNS_TUNNEL_MIN_QUERY_LENGTH = 45
DNS_TUNNEL_MIN_QUERIES = 10
DNS_TUNNEL_MIN_UNIQUE_RATIO = 0.8
DGA_MIN_NXDOMAIN_NAMES = 10
DGA_MIN_MEAN_ENTROPY = 3.0
OUTBOUND_MIN_BYTES = 10 * 1024 * 1024
OUTBOUND_MIN_UPLOAD_RATIO = 10.0
# Site-internal space. RFC 5737/3849 documentation ranges count as external peers here, unlike ipaddress.is_private.
INTERNAL_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "169.254.0.0/16", "fc00::/7", "fe80::/10"))
# Signals keep the id namespace they were first published under, so persisted case state stays attached when a
# detector label is corrected (Suricata alerts were previously filed under "beaconing").
SIGNAL_ID_NAMESPACE = {"ids_signature": "beaconing"}


def _is_internal(ip_str) -> bool:
    try:
        addr = ipaddress.ip_address(str(ip_str))
    except ValueError:
        return False
    return any(addr in net for net in INTERNAL_NETWORKS if net.version == addr.version)


def _is_group_address(ip: str | None) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except (TypeError, ValueError):
        return True
    return a.is_multicast or a.is_unspecified or str(a) == "255.255.255.255" or (a.version == 4 and str(a).endswith(".255"))


def _epoch(stamp: str) -> float:
    return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()


def _periodicity(times: list[float]) -> dict:
    """Regularity of connection start times (reference beaconing algorithm).

    An interval is regular when it lies within ``BEACON_JITTER_TOLERANCE`` of the median interval. Bursts (median
    below ``BEACON_MIN_MEDIAN_SECONDS``) are not beacons. Returns the measured values and whether all required
    conditions hold."""
    times = sorted(times)
    gaps = [b - a for a, b in zip(times, times[1:])]
    if not gaps:
        return {"connections": len(times), "median": 0.0, "regular_fraction": 0.0, "cv": None, "met": False}
    median = statistics.median(gaps)
    regular = [g for g in gaps if abs(g - median) <= BEACON_JITTER_TOLERANCE * median]
    fraction = len(regular) / len(gaps)
    mean = statistics.fmean(regular) if regular else 0.0
    cv = (statistics.pstdev(regular) / mean) if regular and mean > 0 else None
    met = (len(times) >= BEACON_MIN_CONNECTIONS and median >= BEACON_MIN_MEDIAN_SECONDS
           and fraction >= BEACON_MIN_REGULAR_FRACTION and cv is not None and cv <= BEACON_MAX_CV)
    return {"connections": len(times), "median": round(median, 3), "regular_fraction": round(fraction, 3),
            "cv": None if cv is None else round(cv, 4), "met": met}


def _max_in_window(times: list[float], seconds: float) -> int:
    """Largest number of samples inside any sliding window of ``seconds``."""
    times = sorted(times)
    best, lo = 0, 0
    for hi, t in enumerate(times):
        while t - times[lo] > seconds:
            lo += 1
        best = max(best, hi - lo + 1)
    return best


def _atomic_write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
            tmp = f.name
            json.dump(payload, f, allow_nan=False, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)


def _discover_run_dirs(root: Path, extra: tuple[Path, ...] = (), *, bundled: bool = True) -> list[Path]:
    candidates = [
        root / "ids_runs",
        *extra,
        REPO_ROOT / "data" / "e2e-test" / "runs" / "ed147e2d03dc43b58c31e93847e42f47",
        REPO_ROOT / "data" / "runs" / "596049a42fd34173b3c3377437254190",
    ] if bundled else list(extra)
    found = []
    seen_runs = set()
    for path in candidates:
        if path.is_dir():
            if (path / "manifest.json").is_file():
                m = json.loads((path / "manifest.json").read_bytes())
                rid = m.get("run_id")
                if rid and rid not in seen_runs:
                    seen_runs.add(rid)
                    found.append(path)
            else:
                for sub in sorted(path.iterdir()):
                    if sub.is_dir() and (sub / "manifest.json").is_file():
                        m = json.loads((sub / "manifest.json").read_bytes())
                        rid = m.get("run_id")
                        if rid and rid not in seen_runs:
                            seen_runs.add(rid)
                            found.append(sub)
    return found


def _parse_run_events(run_dir: Path, *, allow_lab_live: bool = False):
    manifest = json.loads((run_dir / "manifest.json").read_bytes())
    run_id = manifest["run_id"]
    origin = manifest.get("origin", "lab_simulation")
    if origin == "lab_live" and allow_lab_live:
        problems = lab_live_run_problems(manifest)
        if problems:
            raise ValueError(f"lab_live run {run_dir.name} refused: {','.join(problems)}")
    elif origin not in EVIDENCE_ORIGINS:
        # Packaged Suricata/Zeek evidence is offline by construction; a live label here would
        # count recorded packets as live traffic, so the bundle is refused instead.
        raise ValueError(f"evidence run {run_dir.name}: origin {origin!r} is not an offline origin")
    is_synthetic = origin == "lab_simulation"
    pcap = manifest.get("pcap") or {}
    engines = manifest.get("engines") or {}
    # Recorded runs predate per-engine version fields; an engine that did not run gets no invented version.
    suri_ver = (engines.get("suricata") or {}).get("version") or (
        "8.0.8" if (engines.get("suricata") or {}).get("status", "succeeded") == "succeeded" else None)
    zeek_ver = (engines.get("zeek") or {}).get("version") or (
        "9.0.1" if (engines.get("zeek") or {}).get("status", "succeeded") == "succeeded" else None)
    zeek_meta = engines.get("zeek") or {}
    # Only a succeeded WSL run of the pinned 9.0.2 engine is attributed to the 9.0.2 sensor.
    zeek_sensor = (SENSOR_ZEEK_902_ID if zeek_ver == "9.0.2" and zeek_meta.get("platform") == "wsl2-linux"
                   else SENSOR_ZEEK_ID)
    ruleset = manifest.get("ruleset") or "agnobet-local-fixture-v1"
    analyzed_at = _iso_from_ts(manifest.get("analyzed_at"))
    started_at = _iso_from_ts(manifest.get("started_at"))
    persisted_at = analyzed_at

    events = []

    # 1. Suricata eve.json
    eve_path = run_dir / "suricata" / "eve.json"
    if eve_path.is_file():
        with eve_path.open("rb") as fh:
            for line_no, raw_line in enumerate(fh, 1):
                line = raw_line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                ev_type = str(rec.get("event_type") or "other")
                kind_map = {
                    "flow": "flow",
                    "dns": "dns",
                    "http": "http",
                    "tls": "tls",
                    "ssh": "ssh",
                    "alert": "ids_alert",
                }
                kind = kind_map.get(ev_type, "other")
                app_proto = rec.get("app_proto")
                if not app_proto and kind in ("dns", "http", "tls", "ssh"):
                    app_proto = kind
                transport = str(rec.get("proto") or "tcp").lower()
                src_ip = str(rec.get("src_ip") or "0.0.0.0")
                dst_ip = str(rec.get("dest_ip") or "0.0.0.0")
                src_port = rec.get("src_port")
                dst_port = rec.get("dest_port")
                alert = rec.get("alert") or {}
                attrs = {}
                if ev_type == "dns" and isinstance(rec.get("dns"), dict):
                    attrs["dns_query"] = rec["dns"].get("rrname")
                    attrs["dns_type"] = rec["dns"].get("type")
                elif ev_type == "http" and isinstance(rec.get("http"), dict):
                    attrs["http_host"] = rec["http"].get("hostname")
                    attrs["http_url"] = rec["http"].get("url")
                    attrs["http_method"] = rec["http"].get("http_method")
                    attrs["http_status"] = rec["http"].get("status")
                elif ev_type == "flow" and isinstance(rec.get("flow"), dict):
                    fl = rec["flow"]
                    attrs["bytes_toserver"] = fl.get("bytes_toserver", 0)
                    attrs["bytes_toclient"] = fl.get("bytes_toclient", 0)
                    attrs["pkts_toserver"] = fl.get("pkts_toserver", 0)
                    attrs["pkts_toclient"] = fl.get("pkts_toclient", 0)
                elif ev_type == "alert":
                    attrs["signature_id"] = alert.get("signature_id")
                    attrs["severity"] = alert.get("severity")
                    attrs["action"] = alert.get("action")
                elif ev_type == "anomaly" and isinstance(rec.get("anomaly"), dict):
                    attrs["anomaly_event"] = rec["anomaly"].get("event")
                    attrs["anomaly_layer"] = rec["anomaly"].get("layer")

                rec_sha = hashlib.sha256(line).hexdigest()
                ev_id = _det_uuid(f"event:{run_id}:suricata:eve.json:{line_no}")
                events.append({
                    "id": ev_id,
                    "observed_at": _iso_from_ts(rec.get("timestamp")),
                    "engine": "suricata",
                    "kind": kind,
                    "engine_event_type": ev_type,
                    "app_protocol": str(app_proto).lower() if app_proto and app_proto != "failed" else None,
                    "transport": transport,
                    "src_ip": src_ip,
                    "src_port": int(src_port) if isinstance(src_port, int) else None,
                    "dst_ip": dst_ip,
                    "dst_port": int(dst_port) if isinstance(dst_port, int) else None,
                    "run_id": run_id,
                    "origin": origin,
                    "is_synthetic": is_synthetic,
                    "alert_signature": alert.get("signature"),
                    "alert_category": alert.get("category"),
                    "schema_version": "1.0",
                    "community_id": rec.get("community_id"),
                    "attributes": {k: v for k, v in attrs.items() if v is not None},
                    "source": {
                        "engine": "suricata",
                        "engine_version": suri_ver,
                        "engine_event_type": ev_type,
                        "engine_record_id": str(rec.get("flow_id") or line_no),
                        "run_id": run_id,
                        "log_file": "suricata/eve.json",
                        "line_number": line_no,
                        "record_sha256": rec_sha,
                        "ruleset": ruleset,
                        "evidence_path": f"{run_id}/suricata/eve.json:{line_no}",
                    },
                    "provenance": {
                        "origin": origin,
                        "is_synthetic": is_synthetic,
                        "producer": "agnobet-offline-ingest",
                        "producer_version": "1.0",
                        "sensor_id": SENSOR_SURICATA_ID,
                        "ingested_at": analyzed_at,
                        "persisted_at": persisted_at,
                    },
                    "pcap_name": pcap.get("display_name"),
                    "pcap_sha256": pcap.get("sha256"),
                })

    # 2. Zeek JSON logs (conn.log, dns.log, http.log, ssh.log, ssl.log)
    zeek_dir = run_dir / "zeek"
    zeek_files = (
        ("conn.log", "flow", "conn", None),
        ("dns.log", "dns", "dns", "dns"),
        ("http.log", "http", "http", "http"),
        ("ssh.log", "ssh", "ssh", "ssh"),
        ("ssl.log", "tls", "ssl", "tls"),
    )
    for fname, kind, ev_type, default_app in zeek_files:
        pieces = zeek_source.parts(zeek_dir, ev_type)
        before, seen_before = 0, set()  # lines and records of earlier rotated pieces
        for fpath in pieces:
            try:
                raw_lines = fpath.read_bytes().splitlines()
            except OSError:
                # source_health reports it; line numbers of later pieces would not be reliable.
                break
            several = len(pieces) > 1
            digests = [hashlib.sha256(raw.strip()).digest() for raw in raw_lines] if several else []
            for piece_line, raw_line in enumerate(raw_lines, 1):
                # As in the file before it was rotated: ids stay the same.
                line_no = before + piece_line
                line = raw_line.strip()
                if not line or line.startswith(b"#"):
                    continue
                if seen_before and digests[piece_line - 1] in seen_before:
                    continue  # the same record, kept in two pieces
                rec = json.loads(line)
                src_ip = str(rec.get("id.orig_h") or "0.0.0.0")
                dst_ip = str(rec.get("id.resp_h") or "0.0.0.0")
                src_port = rec.get("id.orig_p")
                dst_port = rec.get("id.resp_p")
                transport = str(rec.get("proto") or "tcp").lower()
                app_proto = default_app or rec.get("service")
                attrs = {}
                if fname == "conn.log":
                    for k in ("conn_state", "history", "orig_bytes", "resp_bytes", "orig_pkts", "resp_pkts", "duration"):
                        if k in rec and rec[k] is not None:
                            attrs[k] = rec[k]
                elif fname == "dns.log":
                    for k in ("query", "qtype_name", "rcode_name"):
                        if k in rec and rec[k] is not None:
                            attrs[k] = rec[k]
                elif fname == "http.log":
                    for k in ("host", "uri", "method", "status_code", "user_agent"):
                        if k in rec and rec[k] is not None:
                            attrs[k] = rec[k]
                elif fname == "ssh.log":
                    for k in ("auth_success", "auth_attempts", "client", "server"):
                        if k in rec and rec[k] is not None:
                            attrs[k] = rec[k]

                rec_sha = hashlib.sha256(line).hexdigest()
                ev_id = _det_uuid(f"event:{run_id}:zeek:{fname}:{line_no}")
                events.append({
                    "id": ev_id,
                    "observed_at": _iso_from_ts(rec.get("ts")),
                    "engine": "zeek",
                    "kind": kind,
                    "engine_event_type": ev_type,
                    "app_protocol": str(app_proto).lower() if app_proto else None,
                    "transport": transport,
                    "src_ip": src_ip,
                    "src_port": int(src_port) if isinstance(src_port, int) else None,
                    "dst_ip": dst_ip,
                    "dst_port": int(dst_port) if isinstance(dst_port, int) else None,
                    "run_id": run_id,
                    "origin": origin,
                    "is_synthetic": is_synthetic,
                    "alert_signature": None,
                    "alert_category": None,
                    "schema_version": "1.0",
                    "community_id": rec.get("community_id"),
                    "attributes": attrs,
                    "source": {
                        "engine": "zeek",
                        "engine_version": zeek_ver,
                        "engine_event_type": ev_type,
                        "engine_record_id": str(rec.get("uid") or line_no),
                        "run_id": run_id,
                        "log_file": f"zeek/{fpath.name}",
                        "line_number": piece_line,
                        "record_sha256": rec_sha,
                        "ruleset": None,
                        "evidence_path": f"{run_id}/zeek/{fpath.name}:{piece_line}",
                    },
                    "provenance": {
                        "origin": origin,
                        "is_synthetic": is_synthetic,
                        "producer": "agnobet-offline-ingest",
                        "producer_version": "1.0",
                        "sensor_id": zeek_sensor,
                        "ingested_at": analyzed_at,
                        "persisted_at": persisted_at,
                    },
                    "pcap_name": pcap.get("display_name"),
                    "pcap_sha256": pcap.get("sha256"),
                })
            before += len(raw_lines)
            seen_before.update(digests)

    run_item = {
        "id": run_id,
        "status": manifest.get("status", "published"),
        "classification": manifest.get("classification", "lab_fixture"),
        "origin": origin,
        "pcap_name": pcap.get("display_name", "capture.pcap"),
        "pcap_sha256": pcap.get("sha256"),
        "pcap_size_bytes": pcap.get("size_bytes"),
        "pcap_format": pcap.get("format", "pcap"),
        "packet_count": pcap.get("packet_count"),
        "started_at": started_at,
        "analyzed_at": analyzed_at,
        "published_at": analyzed_at,
        "persisted_at": persisted_at,
        "suricata_version": suri_ver,
        "zeek_version": zeek_ver,
        "suricata_status": (engines.get("suricata") or {}).get("status", "succeeded"),
        "zeek_status": (engines.get("zeek") or {}).get("status", "succeeded"),
        "suricata_platform": (engines.get("suricata") or {}).get("platform") or "docker-recorded",
        "zeek_platform": zeek_meta.get("platform") or ("docker-recorded" if zeek_ver else None),
        "zeek_error_code": zeek_meta.get("error_code"),
        "zeek_sensor_id": zeek_sensor if zeek_ver else None,
        "ruleset": ruleset,
        "expected_events": len(events),
        "published_events": len(events),
        "persisted_events": len(events),
        "error_code": manifest.get("error_code"),
    }
    return run_item, events


def _run_detectors(events: list[dict]):
    """Run real behavioral & signature detectors on normalized offline IDS events."""
    signals = []
    detector_stats = {
        "port_scan": {"windows": 0, "emitted": 0},
        "ssh_bruteforce": {"windows": 0, "emitted": 0},
        "beaconing": {"windows": 0, "emitted": 0},
        "dns_tunneling": {"windows": 0, "emitted": 0},
        "dga": {"windows": 0, "emitted": 0},
        "outbound_transfer": {"windows": 0, "emitted": 0},
        "ids_signature": {"windows": 0, "emitted": 0},
    }

    def add_signal(
        *,
        key,
        detector,
        rule,
        title_en,
        title_tr,
        explanation_en,
        explanation_tr,
        severity,
        confidence,
        src_ip,
        dst_ip,
        dst_port,
        domain,
        entity_kind,
        ev_list,
        conditions,
        metrics,
        mitre,
        mitre_note=None,
    ):
        if not ev_list:
            return
        ev_sorted = sorted(ev_list, key=lambda e: e["observed_at"])
        first_at = ev_sorted[0]["observed_at"]
        last_at = ev_sorted[-1]["observed_at"]
        origin = ev_sorted[0]["origin"]
        is_synthetic = origin == "lab_simulation"
        run_ids = sorted({e["run_id"] for e in ev_sorted if e.get("run_id")})
        sensor_ids = sorted({e["provenance"]["sensor_id"] for e in ev_sorted if e["provenance"].get("sensor_id")})
        sig_id = _det_uuid(f"signal:{SIGNAL_ID_NAMESPACE.get(detector, detector)}:{key}")
        detector_stats[detector]["emitted"] += 1
        signals.append({
            "id": sig_id,
            "detector": detector,
            "detector_version": "1.0.0",
            "rule": rule,
            "title_en": title_en,
            "title_tr": title_tr,
            "severity": severity,
            "confidence": round(float(confidence), 3),
            "src_ip": src_ip,
            "dst_ip": dst_ip,
            "dst_port": dst_port,
            "domain": domain,
            "entity_kind": entity_kind,
            "window_start": first_at,
            "window_end": last_at,
            "detected_at": last_at,
            "evidence_count": len(ev_sorted),
            "mitre_techniques": [m["technique"] for m in mitre],
            "origin": origin,
            "is_synthetic": is_synthetic,
            "review_status": "unreviewed",
            "config_version": "local-soc-v1",
            "producer": "agnobet-local-detector",
            "producer_version": "1.0.0",
            "run_ids": run_ids,
            "sensor_ids": sensor_ids,
            "context": {
                "rule": rule,
                "config_version": "local-soc-v1",
                "conditions": conditions,
                "metrics": metrics,
                "title": {"en": title_en, "tr": title_tr},
                "explanation": {"en": explanation_en, "tr": explanation_tr},
                "mitre": mitre,
                "mitre_note": mitre_note or {
                    "en": "Behavioral hypothesis derived from verified offline IDS telemetry.",
                    "tr": "Doğrulanmış çevrimdışı IDS telemetrisinden türetilen davranışsal hipotez.",
                },
                "window": {
                    "start": first_at,
                    "end": last_at,
                    "first_observed_at": first_at,
                    "last_observed_at": last_at,
                },
            },
            "evidence_ids": [e["id"] for e in ev_sorted],
        })

    # 1. Port Scan (Zeek conn.log rejected/short probes across >= 15 distinct dst ports)
    by_pair = defaultdict(list)
    for e in events:
        if e["engine"] == "zeek" and e["kind"] == "flow" and e["dst_port"] is not None:
            by_pair[(e["src_ip"], e["dst_ip"])].append(e)
    for (src, dst), evs in sorted(by_pair.items()):
        detector_stats["port_scan"]["windows"] += 1
        ports = {e["dst_port"] for e in evs if e["dst_port"] is not None}
        rej = [e for e in evs if e["attributes"].get("conn_state") in ("REJ", "S0", "RSTO", "RSTOS0")]
        if len(ports) >= 15:
            add_signal(
                key=f"{src}->{dst}",
                detector="port_scan",
                rule="vertical_port_scan",
                title_en=f"Vertical TCP port scan from {src} against {dst} ({len(ports)} ports)",
                title_tr=f"{src} kaynağından {dst} hedefine dikey TCP port taraması ({len(ports)} port)",
                explanation_en=f"Source {src} probed {len(ports)} distinct destination ports on {dst} with {len(rej)} rejected/reset attempts.",
                explanation_tr=f"{src} kaynağı {dst} üzerinde {len(ports)} farklı hedef portu yokladı; {len(rej)} bağlantı reddedildi veya sıfırlandı.",
                severity="medium",
                confidence=0.88,
                src_ip=src,
                dst_ip=dst,
                dst_port=None,
                domain=None,
                entity_kind="ip_pair",
                ev_list=evs,
                conditions=[
                    {"id": "distinct_ports", "metric": "distinct_dst_ports", "operator": ">=", "threshold": 15, "observed": len(ports), "met": True, "required": True},
                    {"id": "rejected_flows", "metric": "rejected_or_reset_flows", "operator": ">=", "threshold": 10, "observed": len(rej), "met": len(rej) >= 10, "required": False},
                ],
                metrics={"distinct_dst_ports": len(ports), "total_flows": len(evs), "rejected_flows": len(rej)},
                mitre=[{"technique": "T1046", "rationale": {"en": "Sequential multi-port probing.", "tr": "Ardışık çoklu port taraması."}}],
            )

    # 1b. Horizontal scan (Zeek conn.log): one source probing the same TCP port on many hosts. Separate rule from
    #     the vertical scan above. Service discovery that is answered (completed sessions) is not a scan here.
    by_port = defaultdict(list)
    for e in events:
        if (e["engine"] == "zeek" and e["kind"] == "flow" and e["dst_port"] is not None
                and e.get("transport") == "tcp" and not _is_group_address(e["dst_ip"])):
            by_port[(e["src_ip"], e["dst_port"])].append(e)
    for (src, port), evs in sorted(by_port.items()):
        if len({e["dst_ip"] for e in evs}) < HSCAN_MIN_HOSTS:
            continue
        detector_stats["port_scan"]["windows"] += 1
        evs = sorted(evs, key=lambda e: e["observed_at"])
        times = [_epoch(e["observed_at"]) for e in evs]
        best, lo = (0, 0, 0), 0
        for hi in range(len(evs)):
            while times[hi] - times[lo] > HSCAN_WINDOW_SECONDS:
                lo += 1
            hosts = len({e["dst_ip"] for e in evs[lo:hi + 1]})
            if hosts > best[0]:
                best = (hosts, lo, hi)
        hosts, lo, hi = best
        window = evs[lo:hi + 1]
        failed = [e for e in window if e["attributes"].get("conn_state") in HSCAN_FAILED_STATES]
        ratio = len(failed) / len(window)
        conditions = [
            {"id": "distinct_hosts", "metric": "distinct_dst_hosts", "operator": ">=", "threshold": HSCAN_MIN_HOSTS,
             "observed": hosts, "met": hosts >= HSCAN_MIN_HOSTS, "required": True},
            {"id": "window", "metric": "window_seconds", "operator": "<=", "threshold": HSCAN_WINDOW_SECONDS,
             "observed": round(times[hi] - times[lo], 3), "met": True, "required": True},
            {"id": "failed_ratio", "metric": "unanswered_or_rejected_ratio", "operator": ">=", "threshold": HSCAN_MIN_FAILED_RATIO,
             "observed": round(ratio, 4), "met": ratio >= HSCAN_MIN_FAILED_RATIO, "required": True},
        ]
        if not all(c["met"] for c in conditions):
            continue
        add_signal(
            key=f"hscan:{src}:tcp/{port}",
            detector="port_scan",
            rule="horizontal_port_scan",
            title_en=f"Horizontal TCP scan from {src} on port {port} ({hosts} hosts)",
            title_tr=f"{src} kaynağından {port} numaralı portta yatay TCP taraması ({hosts} ana makine)",
            explanation_en=(f"Source {src} attempted TCP/{port} on {hosts} distinct hosts within "
                            f"{round(times[hi] - times[lo], 1)} s; {len(failed)} of {len(window)} attempts were unanswered or rejected. "
                            "Offline Zeek evidence; not a live capture result."),
            explanation_tr=(f"{src} kaynağı {round(times[hi] - times[lo], 1)} sn içinde {hosts} farklı ana makinede TCP/{port} denedi; "
                            f"{len(window)} denemeden {len(failed)} tanesi yanıtsız kaldı veya reddedildi. Çevrimdışı Zeek kanıtı; canlı yakalama sonucu değildir."),
            severity="medium",
            confidence=0.8,
            src_ip=src,
            dst_ip=None,
            dst_port=port,
            domain=None,
            entity_kind="ip_port",
            ev_list=window,
            conditions=conditions,
            metrics={"distinct_dst_hosts": hosts, "attempts": len(window), "unanswered_or_rejected": len(failed),
                     "window_seconds": round(times[hi] - times[lo], 3), "dst_port": port},
            mitre=[{"technique": "T1046", "rationale": {"en": "The same service probed across many hosts.",
                                                        "tr": "Aynı servis birçok ana makinede yoklandı."}}],
        )

    # 2. SSH authentication abuse (Zeek ssh.log). SSH is encrypted: a failed login is never assumed. Zeek infers
    #    auth_success from packet sizes; only that inference counts as a failure. Sessions whose outcome is not
    #    observable can raise at most a low-severity connection burst, and no ATT&CK technique is asserted for it.
    ssh_by_pair = defaultdict(list)
    for e in events:
        if e["kind"] == "ssh":
            ssh_by_pair[(e["src_ip"], e["dst_ip"])].append(e)
    for (src, dst), evs in sorted(ssh_by_pair.items()):
        detector_stats["ssh_bruteforce"]["windows"] += 1
        zeek_ssh = [e for e in evs if e["engine"] == "zeek"]
        failed = [e for e in zeek_ssh if e["attributes"].get("auth_success") is False]
        succeeded = [e for e in zeek_ssh if e["attributes"].get("auth_success") is True]
        failed_attempts = sum(max(1, int(e["attributes"].get("auth_attempts") or 0)) for e in failed)
        observable = len(failed) + len(succeeded)
        burst = _max_in_window([_epoch(e["observed_at"]) for e in zeek_ssh], SSH_WINDOW_SECONDS)
        metrics = {"zeek_ssh_sessions": len(zeek_ssh), "failed_auth": len(failed), "failed_attempts": failed_attempts,
                   "successful_auth": len(succeeded), "outcome_observable_sessions": observable,
                   "max_sessions_in_window": burst, "window_seconds": SSH_WINDOW_SECONDS, "total_ssh_events": len(evs)}
        if failed_attempts >= SSH_MIN_FAILED_ATTEMPTS:
            excess = min(1.0, (failed_attempts - SSH_MIN_FAILED_ATTEMPTS) / (3 * SSH_MIN_FAILED_ATTEMPTS))
            add_signal(
                key=f"{src}->{dst}",
                detector="ssh_bruteforce",
                rule="ssh_failed_authentication",
                title_en=f"Repeated failed SSH authentication from {src} to {dst} ({failed_attempts} inferred failures)",
                title_tr=f"{src} kaynağından {dst} hedefine tekrarlı başarısız SSH kimlik doğrulaması ({failed_attempts} çıkarımsal başarısızlık)",
                explanation_en=(f"Zeek inferred {failed_attempts} failed SSH authentication attempts in {len(failed)} sessions"
                                + (f"; {len(succeeded)} session(s) were inferred successful, so a guess may have worked." if succeeded else ".")),
                explanation_tr=(f"Zeek, {len(failed)} oturumda {failed_attempts} başarısız SSH kimlik doğrulama denemesi çıkardı"
                                + (f"; {len(succeeded)} oturum başarılı görünüyor, bir tahmin tutmuş olabilir." if succeeded else ".")),
                severity="high" if succeeded else "medium",
                confidence=0.55 + 0.4 * excess,
                src_ip=src,
                dst_ip=dst,
                dst_port=22,
                domain=None,
                entity_kind="ip_pair",
                ev_list=evs,
                conditions=[
                    {"id": "failed_attempts", "metric": "inferred_failed_attempts", "operator": ">=", "threshold": SSH_MIN_FAILED_ATTEMPTS, "observed": failed_attempts, "met": True, "required": True},
                ],
                metrics=metrics,
                mitre=[{"technique": "T1110", "rationale": {"en": "Repeated failed SSH logins inferred by Zeek.", "tr": "Zeek'in çıkardığı tekrarlı başarısız SSH girişleri."}}],
            )
        elif burst >= SSH_MIN_BURST_SESSIONS and observable * 2 < len(zeek_ssh):
            add_signal(
                key=f"{src}->{dst}",
                detector="ssh_bruteforce",
                rule="ssh_connection_burst",
                title_en=f"SSH connection burst from {src} to {dst} ({burst} sessions in {SSH_WINDOW_SECONDS} s)",
                title_tr=f"{src} kaynağından {dst} hedefine SSH bağlantı patlaması ({SSH_WINDOW_SECONDS} sn içinde {burst} oturum)",
                explanation_en=(f"{burst} SSH sessions within {SSH_WINDOW_SECONDS} s. The login outcome was not observable for "
                                f"{len(zeek_ssh) - observable} of {len(zeek_ssh)} sessions; this is a suspected attempt pattern, not a confirmed brute force."),
                explanation_tr=(f"{SSH_WINDOW_SECONDS} sn içinde {burst} SSH oturumu. {len(zeek_ssh)} oturumun {len(zeek_ssh) - observable} tanesinde "
                                "giriş sonucu gözlenemedi; bu doğrulanmış kaba kuvvet değil, şüpheli deneme örüntüsüdür."),
                severity="low",
                confidence=0.45,
                src_ip=src,
                dst_ip=dst,
                dst_port=22,
                domain=None,
                entity_kind="ip_pair",
                ev_list=evs,
                conditions=[
                    {"id": "burst_sessions", "metric": "max_sessions_in_window", "operator": ">=", "threshold": SSH_MIN_BURST_SESSIONS, "observed": burst, "met": True, "required": True},
                    {"id": "outcome_unobservable", "metric": "outcome_observable_sessions", "operator": "<", "threshold": len(zeek_ssh) / 2, "observed": observable, "met": True, "required": True},
                ],
                metrics=metrics,
                mitre=[],
                mitre_note={"en": "No technique is asserted: the login outcome was not observable, so brute force is not established.",
                            "tr": "Teknik öne sürülmedi: giriş sonucu gözlenemediği için kaba kuvvet kanıtlanmış değildir."},
            )

    # 3. HTTP beaconing: regular check-ins to one destination. Request count alone is not periodicity (a page load
    #    fetches many resources from one server), so the reference interval-regularity test is required.
    http_by_pair = defaultdict(list)
    for e in events:
        if e["kind"] == "http":
            http_by_pair[(e["src_ip"], e["dst_ip"])].append(e)
    for (src, dst), evs in sorted(http_by_pair.items()):
        detector_stats["beaconing"]["windows"] += 1
        zeek_http = [e for e in evs if e["engine"] == "zeek"]
        if len(zeek_http) < BEACON_MIN_CONNECTIONS:
            continue
        period = _periodicity([_epoch(e["observed_at"]) for e in zeek_http])
        if not period["met"]:
            continue
        host = next((e["attributes"].get("host") for e in zeek_http if e["attributes"].get("host")), None)
        tightness = 1.0 - period["cv"] / BEACON_MAX_CV
        regularity = (period["regular_fraction"] - BEACON_MIN_REGULAR_FRACTION) / (1.0 - BEACON_MIN_REGULAR_FRACTION)
        add_signal(
            key=f"{src}->{dst}",
            detector="beaconing",
            rule="periodic_http_beacon",
            title_en=f"Periodic HTTP check-ins from {src} to {dst} (every ~{period['median']:.0f} s, {len(zeek_http)} requests)",
            title_tr=f"{src} kaynağından {dst} hedefine periyodik HTTP bağlantısı (~{period['median']:.0f} sn'de bir, {len(zeek_http)} istek)",
            explanation_en=(f"{len(zeek_http)} HTTP requests to {dst} (host: {host or 'n/a'}) with median interval {period['median']} s, "
                            f"{period['regular_fraction']:.0%} regular intervals, CV {period['cv']}. Periodicity alone does not identify malware: "
                            "update checks and telemetry are periodic too."),
            explanation_tr=(f"{dst} hedefine {len(zeek_http)} HTTP isteği (alan: {host or 'yok'}); medyan aralık {period['median']} sn, "
                            f"düzenli aralık payı %{period['regular_fraction'] * 100:.0f}, CV {period['cv']}. Periyodiklik tek başına zararlı yazılım "
                            "göstermez: güncelleme ve telemetri istekleri de periyodiktir."),
            severity="low",
            confidence=0.4 + 0.5 * (0.4 * max(0.0, tightness) + 0.3 * max(0.0, regularity)),
            src_ip=src,
            dst_ip=dst,
            dst_port=zeek_http[0]["dst_port"] if zeek_http[0].get("dst_port") is not None else 80,
            domain=str(host) if host else None,
            entity_kind="ip_pair",
            ev_list=evs,
            conditions=[
                {"id": "beacon_count", "metric": "http_requests", "operator": ">=", "threshold": BEACON_MIN_CONNECTIONS, "observed": len(zeek_http), "met": True, "required": True},
                {"id": "median_interval", "metric": "median_interval_seconds", "operator": ">=", "threshold": BEACON_MIN_MEDIAN_SECONDS, "observed": period["median"], "met": True, "required": True},
                {"id": "regular_fraction", "metric": "regular_fraction", "operator": ">=", "threshold": BEACON_MIN_REGULAR_FRACTION, "observed": period["regular_fraction"], "met": True, "required": True},
                {"id": "interval_cv", "metric": "interval_cv", "operator": "<=", "threshold": BEACON_MAX_CV, "observed": period["cv"], "met": True, "required": True},
            ],
            metrics={"http_requests": len(zeek_http), "total_http_events": len(evs), "median_interval_seconds": period["median"],
                     "regular_fraction": period["regular_fraction"], "interval_cv": period["cv"]},
            mitre=[{"technique": "T1071.001", "rationale": {"en": "Regular HTTP check-ins, consistent with C2 polling.", "tr": "C2 yoklamasıyla tutarlı düzenli HTTP bağlantıları."}}],
        )

    # 4. DNS tunneling & 5. DGA (Zeek dns.log). Long names are grouped by parent domain: one tunnel writes many
    #    unique long subdomains under one parent; unrelated long CDN names spread over many parents.
    dns_by_src = defaultdict(list)
    for e in events:
        if e["engine"] == "zeek" and e["kind"] == "dns":
            dns_by_src[e["src_ip"]].append(e)
    for src, evs in sorted(dns_by_src.items()):
        detector_stats["dns_tunneling"]["windows"] += 1
        detector_stats["dga"]["windows"] += 1
        long_by_parent = defaultdict(list)
        for e in evs:
            q = str(e["attributes"].get("query") or "").lower().rstrip(".")
            if len(q) >= DNS_TUNNEL_MIN_QUERY_LENGTH and "." in q:
                long_by_parent[".".join(q.split(".")[-2:])].append(e)
        nx_names = {str(e["attributes"].get("query") or "").lower().rstrip(".") for e in evs
                    if str(e["attributes"].get("rcode_name") or "").upper() == "NXDOMAIN"}
        nx_names.discard("")
        nxdomains = [e for e in evs if str(e["attributes"].get("rcode_name") or "").upper() == "NXDOMAIN"]
        for parent, long_queries in sorted(long_by_parent.items()):
            unique = {str(e["attributes"].get("query") or "").lower() for e in long_queries}
            unique_ratio = round(len(unique) / len(long_queries), 4)
            if len(long_queries) < DNS_TUNNEL_MIN_QUERIES or unique_ratio < DNS_TUNNEL_MIN_UNIQUE_RATIO:
                continue
            add_signal(
                key=f"tunnel:{src}:{parent}",
                detector="dns_tunneling",
                rule="dns_long_label_tunneling",
                title_en=f"Suspected DNS tunneling from {src} toward {parent} ({len(long_queries)} long queries)",
                title_tr=f"{src} kaynağından {parent} alanına olası DNS tünelleme ({len(long_queries)} uzun sorgu)",
                explanation_en=f"{len(long_queries)} DNS queries of >= {DNS_TUNNEL_MIN_QUERY_LENGTH} characters under {parent} from {src}, {unique_ratio:.0%} of them unique.",
                explanation_tr=f"{src} kaynağından {parent} altında {DNS_TUNNEL_MIN_QUERY_LENGTH} karakter ve üzeri {len(long_queries)} DNS sorgusu; %{unique_ratio * 100:.0f} kadarı benzersiz.",
                severity="high",
                confidence=0.89,
                src_ip=src,
                dst_ip=long_queries[0]["dst_ip"],
                dst_port=53,
                domain=parent or None,
                entity_kind="domain",
                ev_list=long_queries,
                conditions=[
                    {"id": "long_dns", "metric": "long_dns_queries", "operator": ">=", "threshold": DNS_TUNNEL_MIN_QUERIES, "observed": len(long_queries), "met": True, "required": True},
                    {"id": "unique_ratio", "metric": "unique_long_query_ratio", "operator": ">=", "threshold": DNS_TUNNEL_MIN_UNIQUE_RATIO, "observed": unique_ratio, "met": True, "required": True},
                ],
                metrics={"long_dns_queries": len(long_queries), "unique_ratio": unique_ratio, "parent_domain": parent, "total_dns_queries": len(evs)},
                mitre=[{"technique": "T1071.004", "rationale": {"en": "Encoded data over DNS subdomains.", "tr": "DNS alt alan adları üzerinden kodlanmış veri aktarımı."}}],
            )
        # DGA: many distinct failing names whose leftmost labels look random. A burst of NXDOMAIN for readable names
        # (search-suffix expansion, a mistyped host) is not DGA-like and is not reported.
        first_labels = [n.split(".")[0] for n in nx_names]
        mean_entropy = round(sum(_shannon_entropy(lbl) for lbl in first_labels) / len(first_labels), 4) if first_labels else 0.0
        if len(nx_names) >= DGA_MIN_NXDOMAIN_NAMES and mean_entropy >= DGA_MIN_MEAN_ENTROPY:
            sample_q = str(nxdomains[0]["attributes"].get("query") or "")
            add_signal(
                key=f"dga:{src}",
                detector="dga",
                rule="dns_high_entropy_nxdomain",
                title_en=f"Suspected DGA domain lookups from {src} ({len(nx_names)} distinct high-entropy NXDOMAIN names)",
                title_tr=f"{src} kaynağında olası DGA alan adı sorguları ({len(nx_names)} farklı yüksek entropili NXDOMAIN adı)",
                explanation_en=f"{len(nx_names)} distinct names from {src} returned NXDOMAIN; mean leftmost-label entropy {mean_entropy}. DGA-like pattern, not a malware attribution.",
                explanation_tr=f"{src} kaynağında {len(nx_names)} farklı ad NXDOMAIN döndü; en soldaki etiketin ortalama entropisi {mean_entropy}. DGA benzeri örüntü; zararlı yazılım atfı değildir.",
                severity="medium",
                confidence=0.83,
                src_ip=src,
                dst_ip=nxdomains[0]["dst_ip"],
                dst_port=53,
                domain=sample_q or None,
                entity_kind="host",
                ev_list=nxdomains,
                conditions=[
                    {"id": "dga_queries", "metric": "distinct_nxdomain_names", "operator": ">=", "threshold": DGA_MIN_NXDOMAIN_NAMES, "observed": len(nx_names), "met": True, "required": True},
                    {"id": "label_entropy", "metric": "mean_label_entropy", "operator": ">=", "threshold": DGA_MIN_MEAN_ENTROPY, "observed": mean_entropy, "met": True, "required": True},
                ],
                metrics={"nxdomain_count": len(nxdomains), "distinct_nxdomain_names": len(nx_names), "mean_label_entropy": mean_entropy},
                mitre=[{"technique": "T1568.002", "rationale": {"en": "Algorithmically generated domain lookups.", "tr": "Algoritmik üretilmiş alan adı sorguları."}}],
            )

    # 6. Unusual outbound transfer (Zeek conn.log): an internal host sends a large, asymmetric volume to one external
    #    peer. Internal-to-internal copies and large downloads are not uploads.
    out_by_pair = defaultdict(list)
    outbound_sources = set()
    for e in events:
        if e["engine"] == "zeek" and e["kind"] == "flow" and _is_internal(e["src_ip"]) and not _is_internal(e["dst_ip"]):
            out_by_pair[(e["src_ip"], e["dst_ip"])].append(e)
    for (src, dst), evs in sorted(out_by_pair.items()):
        detector_stats["outbound_transfer"]["windows"] += 1
        total_out = sum(int(e["attributes"].get("orig_bytes") or 0) for e in evs)
        total_in = sum(int(e["attributes"].get("resp_bytes") or 0) for e in evs)
        ratio = round(total_out / max(total_in, 1), 2)
        if total_out < OUTBOUND_MIN_BYTES or ratio < OUTBOUND_MIN_UPLOAD_RATIO:
            continue
        heavy = [e for e in evs if int(e["attributes"].get("orig_bytes") or 0) > 0]
        # The first signal per source keeps the per-source id used before Faz 5A; further peers get their own id.
        out_key = f"outbound:{src}" if src not in outbound_sources else f"outbound:{src}:{dst}"
        outbound_sources.add(src)
        add_signal(
            key=out_key,
            detector="outbound_transfer",
            rule="high_volume_outbound_transfer",
            title_en=f"High-volume outbound transfer from {src} to {dst} ({round(total_out / 1_048_576, 2)} MiB)",
            title_tr=f"{src} kaynağından {dst} hedefine yüksek hacimli dışa veri aktarımı ({round(total_out / 1_048_576, 2)} MiB)",
            explanation_en=f"{total_out} bytes sent from {src} to external {dst} across {len(heavy)} flows, {ratio}x the reply volume. Volume anomaly, not an exfiltration verdict.",
            explanation_tr=f"{src} kaynağından dış {dst} hedefine {len(heavy)} akışta {total_out} bayt gönderildi (yanıt hacminin {ratio} katı). Hacim anomalisi; veri sızdırma hükmü değildir.",
            severity="medium",
            confidence=0.6,
            src_ip=src,
            dst_ip=dst,
            dst_port=heavy[0]["dst_port"],
            domain=None,
            entity_kind="host",
            ev_list=heavy,
            conditions=[
                {"id": "outbound_bytes", "metric": "total_orig_bytes", "operator": ">=", "threshold": OUTBOUND_MIN_BYTES, "observed": total_out, "met": True, "required": True},
                {"id": "upload_ratio", "metric": "orig_to_resp_ratio", "operator": ">=", "threshold": OUTBOUND_MIN_UPLOAD_RATIO, "observed": ratio, "met": True, "required": True},
            ],
            metrics={"total_orig_bytes": total_out, "total_resp_bytes": total_in, "upload_ratio": ratio, "flow_count": len(heavy)},
            mitre=[{"technique": "T1041", "rationale": {"en": "Large asymmetric upload to an external host.", "tr": "Dış hosta büyük ve asimetrik yükleme."}}],
        )

    # 7. Suricata IDS Signature Alerts (from eve.json event_type == "alert")
    # The same PCAP analysed twice (e.g. the recorded container run and a native Windows run) yields the same
    # packet-level alert twice. It is one detection: group by what the packet says, not by run, and keep the
    # earliest analysis as the signal's identity so a single-run signal id never changes.
    alert_groups = defaultdict(list)
    for e in events:
        if e["kind"] == "ids_alert":
            alert_groups[(e["origin"], e.get("pcap_sha256") or e["id"], e["attributes"].get("signature_id"), e["observed_at"],
                          e["src_ip"], e["src_port"], e["dst_ip"], e["dst_port"], e["transport"])].append(e)
    for group in alert_groups.values():
        group.sort(key=lambda e: (e["provenance"].get("ingested_at") or "", e["id"]))
        alert_ev = group[0]
        sig_text = alert_ev.get("alert_signature") or "Suricata IDS Alert"
        sid = alert_ev["attributes"].get("signature_id", 0)
        suricata_severity = int(alert_ev["attributes"].get("severity") or 3)
        detector_stats["ids_signature"]["windows"] += 1
        # Faz 5A: a signature match is its own detection stage. It used to be filed under "beaconing" with
        # T1071.001 for every SID, which let any alert complete a beacon correlation chain. The signal id keeps
        # its original namespace (SIGNAL_ID_NAMESPACE) so stored case state stays attached.
        add_signal(
            key=f"suricata-sid-{sid}-{alert_ev['id']}",
            detector="ids_signature",
            rule=f"suricata_sid_{sid}",
            title_en=f"Suricata IDS Signature [SID {sid}]: {sig_text}",
            title_tr=f"Suricata IDS İmzası [SID {sid}]: {sig_text}",
            explanation_en=f"Verified offline Suricata 8.0.8 rule match (SID {sid}, ruleset {alert_ev['source'].get('ruleset')}).",
            explanation_tr=f"Doğrulanmış çevrimdışı Suricata 8.0.8 kural eşleşmesi (SID {sid}, kural seti {alert_ev['source'].get('ruleset')}).",
            severity={1: "high", 2: "medium"}.get(suricata_severity, "low"),
            confidence=0.95,
            src_ip=alert_ev["src_ip"],
            dst_ip=alert_ev["dst_ip"],
            dst_port=alert_ev["dst_port"],
            domain=alert_ev["attributes"].get("http_host"),
            entity_kind="ip_pair",
            ev_list=group,
            conditions=[
                {"id": "suricata_sid", "metric": "signature_id", "operator": "==", "threshold": int(sid or 0), "observed": int(sid or 0), "met": True, "required": True},
            ],
            metrics={"signature_id": int(sid or 0), "suricata_severity": suricata_severity, "signature": sig_text,
                     "ruleset": str(alert_ev["source"].get("ruleset") or "unknown"),
                     "alert_action": str(alert_ev["attributes"].get("action") or "unknown"),
                     "engine_records": len(group)},
            # A technique is not inferred from a signature id; the rule text names what matched.
            mitre=[],
            mitre_note={"en": "Signature match. No ATT&CK technique is inferred from a rule id; the rule text names what matched.",
                        "tr": "İmza eşleşmesi. Kural kimliğinden ATT&CK tekniği çıkarılmaz; neyin eşleştiğini kural metni söyler."},
        )

    signals.sort(key=lambda s: (s["window_end"], s["id"]), reverse=True)
    return signals, detector_stats


def _flow_links(rows: list[dict]) -> list[dict]:
    """The same flow (Community ID within one run) seen by more than one engine. Records stay separate; this
    only links them."""
    groups = {}
    for r in rows:
        cid = r.get("community_id")
        if cid and r.get("kind") == "flow":
            g = groups.setdefault((r["run_id"], cid), {"run_id": r["run_id"], "community_id": cid,
                                                      "engines": set(), "observation_ids": []})
            g["engines"].add(r["engine"])
            g["observation_ids"].append(r["id"])
    return [g | {"engines": sorted(g["engines"])} for g in groups.values() if len(g["engines"]) > 1]


def _correlate_incidents(signals: list[dict]):
    """Correlate signals by anchor IP and attack chain rules into scored incidents."""
    by_actor = defaultdict(list)
    for sig in signals:
        by_actor[sig["src_ip"]].append(sig)

    incidents = []
    for actor_ip, sigs in sorted(by_actor.items()):
        sigs_ordered = sorted(sigs, key=lambda s: s["window_start"])
        det_set = {s["detector"] for s in sigs_ordered}
        rules = []
        if "port_scan" in det_set and "ssh_bruteforce" in det_set:
            rules.append("recon_to_ssh")
        if "ssh_bruteforce" in det_set and "beaconing" in det_set:
            rules.append("ssh_to_beacon")
        if "dns_tunneling" in det_set and "outbound_transfer" in det_set:
            rules.append("dns_tunnel_to_outbound")
        if "dga" in det_set and "beaconing" in det_set:
            rules.append("dga_to_beacon")
        if "port_scan" in det_set and (det_set & {"beaconing", "dns_tunneling", "dga"}):
            rules.append("recon_to_suspicious_comm")
        if "ids_signature" in det_set and len(det_set) > 1:
            rules.append("signature_with_behavior")
        if not rules:
            rules.append("repeated_activity")

        primary_rule = rules[0]
        max_sev_idx = max(SEVERITY_ORDER.index(s["severity"]) for s in sigs_ordered)
        base_points = [10, 20, 40, 65, 85][max_sev_idx]
        multi_stage_bonus = min(20, (len(det_set) - 1) * 12)
        evidence_total = sum(s["evidence_count"] for s in sigs_ordered)
        ev_bonus = min(15, int(math.log1p(evidence_total) * 3))
        raw_score = min(100, base_points + multi_stage_bonus + ev_bonus)
        score = int(raw_score)
        if score >= 85:
            computed_sev = "critical"
        elif score >= 65:
            computed_sev = "high"
        elif score >= 40:
            computed_sev = "medium"
        else:
            computed_sev = "low"

        first_at = sigs_ordered[0]["window_start"]
        last_at = max(s["window_end"] for s in sigs_ordered)
        origin = sigs_ordered[0]["origin"]
        is_synthetic = origin == "lab_simulation"
        inc_id = _det_uuid(f"incident:{actor_ip}:{primary_rule}")

        detectors_list = sorted(det_set)
        mitre_list = sorted({t for s in sigs_ordered for t in s["mitre_techniques"]})

        if len(detectors_list) > 1:
            title_en = f"Correlated multi-stage activity from {actor_ip} ({', '.join(detectors_list)})"
            title_tr = f"{actor_ip} kaynağından korele çok aşamalı aktivite ({', '.join(detectors_list)})"
            summary_en = f"Correlated {len(sigs_ordered)} detection signals across {len(detectors_list)} detectors anchored on {actor_ip} under rule {primary_rule}."
            summary_tr = f"{actor_ip} üzerinde {primary_rule} kuralıyla {len(detectors_list)} farklı dedektörden {len(sigs_ordered)} tespit sinyali ilişkilendirildi."
        else:
            title_en = sigs_ordered[0]["title_en"]
            title_tr = sigs_ordered[0]["title_tr"]
            summary_en = f"Incident opened from {len(sigs_ordered)} signal(s) on anchor {actor_ip} ({primary_rule})."
            summary_tr = f"{actor_ip} üzerinde {len(sigs_ordered)} sinyalden olay oluşturuldu ({primary_rule})."

        entities = [{"kind": "ip", "value": actor_ip, "role": "actor"}]
        seen_ent = {("ip", actor_ip)}
        for s in sigs_ordered:
            if s["dst_ip"] and ("ip", s["dst_ip"]) not in seen_ent:
                seen_ent.add(("ip", s["dst_ip"]))
                entities.append({"kind": "ip", "value": s["dst_ip"], "role": "target"})
            if s["domain"] and ("domain", s["domain"]) not in seen_ent:
                seen_ent.add(("domain", s["domain"]))
                entities.append({"kind": "domain", "value": s["domain"], "role": "domain"})

        member_signals = []
        for idx, s in enumerate(sigs_ordered):
            member_signals.append({
                "id": s["id"],
                "detector": s["detector"],
                "rule": s["rule"],
                "title_en": s["title_en"],
                "title_tr": s["title_tr"],
                "severity": s["severity"],
                "confidence": s["confidence"],
                "src_ip": s["src_ip"],
                "dst_ip": s["dst_ip"],
                "dst_port": s["dst_port"],
                "domain": s["domain"],
                "first_observed_at": s["window_start"],
                "last_observed_at": s["window_end"],
                "detected_at": s["detected_at"],
                "evidence_count": s["evidence_count"],
                "mitre_techniques": s["mitre_techniques"],
                "role": "seed" if idx == 0 else "member",
                "rule_id": primary_rule,
                "relation": None if idx == 0 else "same_actor_window",
                "partner_signal_id": None if idx == 0 else sigs_ordered[0]["id"],
                "duplicate_of": None,
                "independence": 1.0,
                "attached_at": last_at,
            })

        breakdown = {
            "model": "agnobet-heuristic-correlator-v1",
            "components": [
                {"id": "max_signal_severity", "points": base_points, "max": 85, "inputs": {"max_severity": SEVERITY_ORDER[max_sev_idx]}},
                {"id": "multi_stage_diversity", "points": multi_stage_bonus, "max": 20, "inputs": {"distinct_detectors": len(det_set)}},
                {"id": "evidence_volume", "points": ev_bonus, "max": 15, "inputs": {"evidence_events": evidence_total}},
            ],
            "raw": raw_score,
            "entity_factor": 1.0,
            "anchor_internal": True,
            "score": score,
            "severity": computed_sev,
            "bands": {"low": 20, "medium": 40, "high": 65, "critical": 85},
            "signals": [
                {"signal_id": s["id"], "role": "seed" if i == 0 else "member", "independence": 1.0, "counted": True}
                for i, s in enumerate(sigs_ordered)
            ],
            "basis": "heuristic",
        }

        timeline = [
            {
                "kind": "incident_created",
                "time": last_at,
                "time_basis": "processing",
                "end_time": None,
                "actor": None,
                "actor_type": "correlator",
                "signal_id": sigs_ordered[0]["id"],
                "from_status": None,
                "to_status": "new",
                "version": 1,
                "details": {"rule_id": primary_rule, "signal_count": len(sigs_ordered)},
                "note_id": None,
                "body": None,
            }
        ]
        for s in sigs_ordered:
            timeline.append({
                "kind": "signal_observed",
                "time": s["window_start"],
                "time_basis": "event",
                "end_time": s["window_end"],
                "actor": None,
                "actor_type": "detector",
                "signal_id": s["id"],
                "from_status": None,
                "to_status": None,
                "version": None,
                "details": {"detector": s["detector"], "severity": s["severity"], "evidence_count": s["evidence_count"]},
                "note_id": None,
                "body": None,
            })

        incidents.append({
            "id": inc_id,
            "title_en": title_en,
            "title_tr": title_tr,
            "summary_en": summary_en,
            "summary_tr": summary_tr,
            "status": "new",
            "severity": computed_sev,
            "computed_severity": computed_sev,
            "severity_override": None,
            "severity_overridden": False,
            "risk_score": score,
            "evidence_strength": min(100, int(round(sum(s["confidence"] for s in sigs_ordered) / len(sigs_ordered) * 100))),
            "score_basis": "heuristic",
            "rule_id": primary_rule,
            "rule_version": "1.0.0",
            "config_version": "local-soc-v1",
            "rules": rules,
            "detectors": detectors_list,
            "anchor_ip": actor_ip,
            "first_observed_at": first_at,
            "last_observed_at": last_at,
            "created_at": last_at,
            "updated_at": last_at,
            "assignee": None,
            "signal_count": len(sigs_ordered),
            "disposition": None,
            "disposition_by": None,
            "disposition_at": None,
            "closure_reason": None,
            "resolved_at": None,
            "closed_at": None,
            "mitre_techniques": mitre_list,
            "origin": origin,
            "is_synthetic": is_synthetic,
            "version": 1,
            "score_breakdown": breakdown,
            "entities": entities,
            "signals": member_signals,
            "duplicate_count": 0,
            "related_incident_id": None,
            "timeline": timeline,
            "notes": {},
        })

    incidents.sort(key=lambda i: (i["risk_score"], i["last_observed_at"]), reverse=True)
    return incidents


class LocalSocStore:
    """Thread-safe, profile-persisted SOC store backing all core SOC routes."""

    def __init__(self, profile: Path, root: Path, initial_users: dict, *, recorded: bool = True):
        """``recorded=False``: the screens show only this profile's own data (live alerts, lab and own engine
        runs); the recorded reference runs shipped with the package are not loaded."""
        self.profile = profile
        self.root = root
        self.lock = threading.RLock()
        self.request = threading.local()  # .device: set while a tablet's request is handled
        self.state_path = profile / "soc-state.json"
        self.audit_path = profile / "audit-log.json"
        self.preserved_corrupt_files = []
        self.users_by_name = dict(initial_users)
        self.users_by_id = {u["id"]: u for u in initial_users.values()}

        self.runs = {}
        self.events = []
        self.events_by_id = {}
        # Runs published by the real offline engines from this Windows profile (Faz 4A).
        self.engine_runs_dir = profile / "engine_runs"
        run_dirs = _discover_run_dirs(root, (self.engine_runs_dir,)) if recorded else _discover_run_dirs(
            self.profile / ".no-recorded-runs", (self.engine_runs_dir,), bundled=False)
        self.run_dirs = {}  # run id -> folder; never leaves this process
        # (sensor, run) -> the state of that run's connection log over time
        self.source_watches = {}
        self.source_readers = {}
        self.source_clock = lambda: datetime.now(UTC)
        self.zeek_installed = lambda: None  # the server knows; None: not known here
        for run_dir in run_dirs:
            run_item, run_events = _parse_run_events(run_dir)
            self.runs[run_item["id"]] = run_item
            self.run_dirs[run_item["id"]] = run_dir
            self.events.extend(run_events)
        # Isolated loopback lab engine runs live apart from offline runs; they are read only with the switch on,
        # and a run that fails a check is withheld (counted with its reason), never loaded half-way.
        self.lab_live_runs_dir = profile / "lab_live_runs"
        self.lab_live_withheld = []
        if self.lab_live_runs_dir.is_dir():
            for run_dir in sorted(p for p in self.lab_live_runs_dir.iterdir() if (p / "manifest.json").is_file()):
                if not LAB_LIVE_RUNS_ENABLED:
                    self.lab_live_withheld.append({"run": run_dir.name, "reason": "lab_live_runs_disabled"})
                    continue
                try:
                    run_item, run_events = _parse_run_events(run_dir, allow_lab_live=True)
                except (ValueError, KeyError, OSError) as exc:
                    self.lab_live_withheld.append({"run": run_dir.name, "reason": str(exc)[:200]})
                    continue
                self.runs[run_item["id"]] = run_item
                self.run_dirs[run_item["id"]] = run_dir
                self.events.extend(run_events)
        self.events.sort(key=lambda e: (e["observed_at"], e["id"]), reverse=True)
        self.events_by_id = {e["id"]: e for e in self.events}

        self.signals, self.detector_stats = _run_detectors(self.events)
        self.signals_by_id = {s["id"]: s for s in self.signals}

        base_incidents = _correlate_incidents(self.signals)
        self.incidents_by_id = {inc["id"]: inc for inc in base_incidents}
        self.recent_changes = []
        self.dynamic_signal_ids = []
        self.dynamic_incident_ids = []
        self.replay_runs = {}

        self.sensors_by_id = self._default_sensors()
        self.audit_entries = []
        self._load_persisted()
        self._refresh_builtin_sensors()

    def _default_sensors(self):
        now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        suri_events = [e for e in self.events if e["engine"] == "suricata"]
        zeek_events = [e for e in self.events if e["engine"] == "zeek"]
        suri_last = suri_events[0]["observed_at"] if suri_events else None
        zeek_last = zeek_events[0]["observed_at"] if zeek_events else None
        return {
            SENSOR_SURICATA_ID: {
                "id": SENSOR_SURICATA_ID,
                "name": "offline-suricata-8.0.8",
                "kind": "suricata",
                "mode": "offline_pcap",
                "status": "inactive",
                "status_reason": "offline_pcap_verified_live_engine_blocked",
                "enabled": True,
                "analyst_visible": True,
                "engine_version": "8.0.8",
                "config_version": "agnobet-local-fixture-v1",
                "description": "Verified offline Suricata 8.0.8 PCAP analysis sensor (native Windows engine; live capture needs separate consent).",
                "hostname": "local-windows-soc",
                "network_scope": "10.20.0.0/16",
                "registered_at": now,
                "updated_at": now,
                "last_activity_at": suri_last,
                "last_traffic_at": suri_last,
                "observation_count": len(suri_events),
                "capabilities": ["offline_pcap"],
                "connection_state": "not_measured",
                "last_authenticated_heartbeat_at": None,
                "active_window_minutes": 5,
            },
            SENSOR_ZEEK_ID: {
                "id": SENSOR_ZEEK_ID,
                "name": "offline-zeek-9.0.1",
                "kind": "zeek",
                "mode": "offline_pcap",
                "status": "inactive",
                "status_reason": "recorded_reference_engine",
                "enabled": True,
                "analyst_visible": True,
                "engine_version": "9.0.1",
                "config_version": "agnobet-zeek-v1",
                "description": "Recorded Zeek 9.0.1 container reference (14 Nov 2026). This engine is not installed here; its records keep this identity.",
                "hostname": "local-windows-soc",
                "network_scope": "10.30.0.0/16",
                "registered_at": now,
                "updated_at": now,
                "last_activity_at": zeek_last,
                "last_traffic_at": zeek_last,
                "observation_count": len(zeek_events),
                "capabilities": ["offline_pcap"],
                "connection_state": "not_measured",
                "last_authenticated_heartbeat_at": None,
                "active_window_minutes": 5,
            },
            SENSOR_ZEEK_902_ID: {
                "id": SENSOR_ZEEK_902_ID,
                "name": "offline-zeek-9.0.2",
                "kind": "zeek",
                "mode": "offline_pcap",
                "status": "registered",
                "status_reason": "registered_offline_pcap",
                "enabled": True,
                "analyst_visible": True,
                # Shown only from a verified, succeeded run (see _refresh_builtin_sensors).
                "engine_version": None,
                "config_version": "agnobet-zeek-wsl-v1",
                "description": "Zeek 9.0.2 offline engine in the dedicated agnobet-zeek-9.0.2 WSL2 sandbox (digest-pinned official image, no network, 512 MiB).",
                "hostname": "local-windows-soc",
                "network_scope": "10.20.0.0/16",
                "registered_at": now,
                "updated_at": now,
                "last_activity_at": None,
                "last_traffic_at": None,
                "observation_count": 0,
                "capabilities": ["offline_pcap"],
                "connection_state": "not_measured",
                "last_authenticated_heartbeat_at": None,
                "active_window_minutes": 5,
            },
        }

    def _refresh_builtin_sensors(self):
        """Counters, last activity and the shown engine version come from the loaded runs, never from the
        persisted profile (which only keeps administrator edits such as enabled/visibility)."""
        defaults = self._default_sensors()
        for sid in BUILTIN_SENSOR_IDS:
            current = self.sensors_by_id.get(sid)
            if current is None:
                self.sensors_by_id[sid] = defaults[sid]
                current = self.sensors_by_id[sid]
            for key in ("name", "kind", "mode", "description", "config_version", "capabilities"):
                current[key] = defaults[sid][key]
            if sid == SENSOR_ZEEK_ID and current.get("enabled", True):
                current["status"], current["status_reason"] = "inactive", "recorded_reference_engine"
            events = [e for e in self.events if e["provenance"]["sensor_id"] == sid]
            current["observation_count"] = len(events)
            current["last_activity_at"] = current["last_traffic_at"] = events[0]["observed_at"] if events else None
            engine = defaults[sid]["kind"]
            if sid == SENSOR_SURICATA_ID:
                mine = [r for r in self.runs.values() if r.get("suricata_version")]
            elif sid == SENSOR_ZEEK_ID:
                mine = [r for r in self.runs.values() if r.get("zeek_sensor_id") == SENSOR_ZEEK_ID]
            else:  # every run that tried the WSL engine, including refused or failed attempts
                mine = [r for r in self.runs.values() if r.get("zeek_platform") == "wsl2-linux"]
            runs = sorted(mine, key=lambda r: r.get("analyzed_at") or "", reverse=True)
            last = runs[0] if runs else None
            current["last_run"] = None if last is None else {
                "run_id": last["id"], "analyzed_at": last["analyzed_at"], "origin": last["origin"],
                "status": last[f"{engine}_status"], "version": last[f"{engine}_version"],
                "platform": last.get(f"{engine}_platform"),
                "error_code": last.get("zeek_error_code") if engine == "zeek" else None}
            if sid == SENSOR_ZEEK_902_ID:
                verified = next((r for r in runs if r.get("zeek_sensor_id") == sid and r["zeek_status"] == "succeeded"),
                                None)
                current["engine_version"] = verified["zeek_version"] if verified else None
                if current.get("enabled", True):
                    if last and last["zeek_status"] == "failed":
                        current["status"], current["status_reason"] = "error", "last_analysis_engine_failed"
                    elif events:
                        current["status"], current["status_reason"] = "inactive", "offline_pcap_verified_live_engine_blocked"
                    else:
                        current["status"], current["status_reason"] = "registered", "registered_offline_pcap"

    def source_health(self, sensor_id: str) -> dict | None:
        """Whether the connection log of this Zeek sensor's newest run can still be read (B18).

        Separate from the sensor's status and from alarms. Records of a log that comes back are
        loaded once: event ids depend on the run, the log and the line, so nothing already shown is
        added again."""
        with self.lock:
            sensor = self.sensors_by_id.get(sensor_id)
            kind = (sensor or {}).get("kind"), (sensor or {}).get("mode")
            if kind != ("zeek", "offline_pcap"):
                return None
            mine = [r for r in self.runs.values()
                    if r.get("zeek_sensor_id") == sensor_id and r.get("zeek_status") == "succeeded"
                    and r["id"] in self.run_dirs]
            run = max(mine, key=lambda r: r.get("analyzed_at") or "", default=None)
            enabled = bool(sensor.get("enabled", True))
            key = (sensor_id, run["id"] if run else None)
            watch = self.source_watches.get(key)
            if watch is None:
                watch = zeek_source.SourceWatch(lambda: self.source_clock())
                # The engine counted these lines when the run ended: the last read known before now.
                if run and zeek_source.written(self._recorded_lines(run["id"]), "conn"):
                    analyzed = run["analyzed_at"].replace("Z", "+00:00")
                    watch.last_ok_at = datetime.fromisoformat(analyzed)
                others = {k: w for k, w in self.source_watches.items() if k[0] != sensor_id}
                self.source_watches = others
                self.source_watches[key] = watch
                if run:
                    self.source_readers[run["id"]] = zeek_source.Reader(
                        self.run_dirs[run["id"]] / "zeek", self._recorded_lines(run["id"]))
            if run is None:
                installed = self.zeek_installed() if sensor_id == SENSOR_ZEEK_902_ID else None
                return watch.observe(None, installed=installed is not False, enabled=enabled)
            reading = self.source_readers[run["id"]].look()
            if enabled and reading.kind == "ok" and watch.state != "ok":
                shown = sum(1 for e in self.events
                            if e["run_id"] == run["id"]
                            and (e["engine"], e["kind"]) == ("zeek", "flow"))
                if shown < reading.records:
                    lab_live = run["origin"] == "lab_live"
                    self.add_run(self.run_dirs[run["id"]], allow_lab_live=lab_live)
            return watch.observe(reading, enabled=enabled)

    def _recorded_lines(self, run_id: str) -> dict:
        try:
            manifest = json.loads((self.run_dirs[run_id] / "manifest.json").read_bytes())
        except (OSError, ValueError):
            return {}
        return ((manifest.get("engines") or {}).get("zeek") or {}).get("log_files") or {}

    def _load_persisted(self):
        self.state_load_error = False
        self.retired_incident_patches = {}
        if self.state_path.is_file():
            try:
                saved = json.loads(self.state_path.read_bytes())
                dynamic = saved.get("dynamic") or {}
                for sig in dynamic.get("signals") or []:
                    if sig.get("origin") in LIVE_ORIGINS and sig.get("id") not in self.signals_by_id:
                        self.signals.insert(0, sig)
                        self.signals_by_id[sig["id"]] = sig
                        self.dynamic_signal_ids.append(sig["id"])
                for inc in dynamic.get("incidents") or []:
                    if inc.get("origin") in LIVE_ORIGINS and inc.get("id") not in self.incidents_by_id:
                        self.incidents_by_id[inc["id"]] = inc
                        self.dynamic_incident_ids.append(inc["id"])
                self.replay_runs = {k: v for k, v in (dynamic.get("runs") or {}).items() if isinstance(v, dict)}
                for inc_id, patch in (saved.get("incidents") or {}).items():
                    if inc_id in self.incidents_by_id:
                        self.incidents_by_id[inc_id].update(patch)
                    elif isinstance(patch, dict):
                        # A corrected rule may stop deriving an incident. Its analyst state (notes, timeline,
                        # disposition) is kept verbatim in the state file instead of being dropped on next save.
                        self.retired_incident_patches[inc_id] = patch
                for sid, sdata in (saved.get("sensors") or {}).items():
                    self.sensors_by_id[sid] = sdata
                self.recent_changes = list(saved.get("recent_changes") or [])[:25]
            except (OSError, ValueError, TypeError, AttributeError):
                # Keep serving the verified offline evidence, but readiness must report the fault.
                self.state_load_error = True
                self._preserve_unreadable(self.state_path)
        self.audit_load_error = False
        if self.audit_path.is_file():
            try:
                rows = json.loads(self.audit_path.read_bytes())
                if not isinstance(rows, list):
                    raise ValueError("audit log is not a list")
                self.audit_entries = rows[:500]
            except (OSError, ValueError):
                self.audit_load_error = True
                self._preserve_unreadable(self.audit_path)

    def _preserve_unreadable(self, path):
        """Copy an unreadable profile file aside before the next atomic write replaces it for good."""
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        target = path.with_name(f"{path.stem}.corrupt-{stamp}{path.suffix}")
        try:
            target.write_bytes(path.read_bytes())
            self.preserved_corrupt_files.append(target.name)
        except OSError:
            pass

    def _persist_state(self):
        inc_patches = {k: v for k, v in getattr(self, "retired_incident_patches", {}).items()
                       if k not in self.incidents_by_id}
        for inc_id, inc in self.incidents_by_id.items():
            inc_patches[inc_id] = {
                "status": inc["status"],
                "severity": inc["severity"],
                "severity_override": inc["severity_override"],
                "severity_overridden": inc["severity_overridden"],
                "assignee": inc["assignee"],
                "disposition": inc["disposition"],
                "disposition_by": inc["disposition_by"],
                "disposition_at": inc["disposition_at"],
                "closure_reason": inc["closure_reason"],
                "resolved_at": inc["resolved_at"],
                "closed_at": inc["closed_at"],
                "updated_at": inc["updated_at"],
                "version": inc["version"],
                "timeline": inc["timeline"],
                "notes": inc["notes"],
            }
        _atomic_write_json(self.state_path, {
            "incidents": inc_patches,
            "sensors": self.sensors_by_id,
            "recent_changes": self.recent_changes[:25],
            "dynamic": {
                "signals": [self.signals_by_id[i] for i in self.dynamic_signal_ids if i in self.signals_by_id],
                "incidents": [self.incidents_by_id[i] for i in self.dynamic_incident_ids if i in self.incidents_by_id],
                "runs": self.replay_runs,
            },
        })

    def mask_audit_interfaces(self, tag) -> int:
        """Replace the raw adapter id older entries kept in ``details.interface`` by ``tag(id)`` (``interfaceTag``),
        the form new entries use. Nothing else in an entry changes. Returns how many entries were masked."""
        with self.lock:
            masked = 0
            for entry in self.audit_entries:
                details = entry.get("details") if isinstance(entry, dict) else None
                if isinstance(details, dict) and isinstance(details.get("interface"), str):
                    details["interfaceTag"] = tag(details.pop("interface"))
                    masked += 1
            if masked:
                _atomic_write_json(self.audit_path, self.audit_entries)
            return masked

    def record_audit(self, *, actor_type, actor_id, action, outcome, target_type=None, target_id=None, details=None):
        device = getattr(self.request, "device", None)
        with self.lock:
            entry = {
                "id": str(uuid4()),
                "occurred_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                "actor_type": str(actor_type),
                "actor_id": str(actor_id),
                "action": str(action),
                "target_type": target_type,
                "target_id": target_id,
                "outcome": str(outcome),
                "request_id": str(uuid4()),
                "details": dict(details or {}) | ({"device": device} if device else {}),
            }
            self.audit_entries.insert(0, entry)
            self.audit_entries = self.audit_entries[:500]
            _atomic_write_json(self.audit_path, self.audit_entries)
            return entry

    # ------------------------------------------------------------------ Telemetry
    def telemetry_health(self):
        last_at = self.events[0]["provenance"]["persisted_at"] if self.events else None
        return {
            "state": "degraded" if self.events else "offline",
            "database": "local_verified_store",
            "stream": {
                "reachable": False,
                "length": 0,
                "lag": 0,
                "pending": 0,
                "consumers": 0,
                "dead_letter_length": 0,
            },
            "total_events": len(self.events),
            "last_persisted_at": last_at,
            "mode": "local_windows_offline_ids",
        }

    def telemetry_summary(self):
        by_engine = Counter(e["engine"] for e in self.events)
        by_kind = Counter(e["kind"] for e in self.events)
        by_proto = Counter(e["app_protocol"] for e in self.events if e.get("app_protocol"))
        runs = sorted(self.runs.values(), key=lambda r: r.get("analyzed_at") or "", reverse=True)
        return {
            "total_events": len(self.events),
            "synthetic_events": sum(1 for e in self.events if e["is_synthetic"]),
            "by_engine": dict(by_engine),
            "by_kind": dict(by_kind),
            "by_app_protocol": dict(by_proto),
            "first_observed_at": self.events[-1]["observed_at"] if self.events else None,
            "last_observed_at": self.events[0]["observed_at"] if self.events else None,
            "runs_total": len(runs),
            "last_run": runs[0] if runs else None,
        }

    def telemetry_events(self, params: dict):
        engine = params.get("engine", "")
        kind = params.get("kind", "")
        app_proto = params.get("app_protocol", "")
        since = params.get("since", "")
        until = params.get("until", "")
        limit = max(1, min(200, int(params.get("limit") or 50)))
        offset = max(0, int(params.get("cursor") or 0)) if str(params.get("cursor") or "").isdigit() else 0

        filtered = []
        for e in self.events:
            if engine and e["engine"] != engine:
                continue
            if kind and e["kind"] != kind:
                continue
            if app_proto and (e.get("app_protocol") or "") != app_proto:
                continue
            if since and e["observed_at"] < since:
                continue
            if until and e["observed_at"] > until:
                continue
            filtered.append(e)

        page = filtered[offset:offset + limit]
        next_cursor = str(offset + limit) if offset + limit < len(filtered) else None
        keys = ("id", "observed_at", "engine", "kind", "engine_event_type", "app_protocol", "transport",
                "src_ip", "src_port", "dst_ip", "dst_port", "run_id", "origin", "is_synthetic",
                "alert_signature", "alert_category")
        return {
            "items": [{k: e[k] for k in keys} for e in page],
            "next_cursor": next_cursor,
            "limit": limit,
        }

    def telemetry_event_detail(self, event_id: str):
        return self.events_by_id.get(event_id)

    # ------------------------------------------------------------------ Detections
    def _signal_item(self, s: dict) -> dict:
        keys = ("id", "detector", "detector_version", "rule", "title_en", "title_tr", "severity",
                "confidence", "src_ip", "dst_ip", "dst_port", "domain", "entity_kind",
                "window_start", "window_end", "detected_at", "evidence_count",
                "mitre_techniques", "origin", "is_synthetic", "review_status")
        return {k: s[k] for k in keys}

    def detections_signals(self, params: dict):
        detector = params.get("detector", "")
        event_id = params.get("event_id", "")
        severity = params.get("severity", "")
        origin = params.get("origin", "")
        src_ip = params.get("src_ip", "").strip()
        since = params.get("since", "")
        until = params.get("until", "")
        limit = max(1, min(100, int(params.get("limit") or 25)))
        offset = max(0, int(params.get("offset") or 0))

        filtered = []
        for s in self.signals:
            if detector and s["detector"] != detector:
                continue
            if event_id and event_id not in s["evidence_ids"]:
                continue
            if severity and s["severity"] != severity:
                continue
            if origin and s["origin"] != origin:
                continue
            if src_ip and s["src_ip"] != src_ip:
                continue
            if since and s["window_end"] < since:
                continue
            if until and s["window_start"] > until:
                continue
            filtered.append(s)

        page = filtered[offset:offset + limit]
        return {
            "items": [self._signal_item(s) for s in page],
            "total": len(filtered),
            "limit": limit,
            "offset": offset,
        }

    def detection_signal_detail(self, signal_id: str):
        s = self.signals_by_id.get(signal_id)
        if not s:
            return None
        ev_rows = [{k: v for k, v in row.items() if k != "sensor_id"} for row in s.get("evidence_rows", [])[:50]]
        for eid in s["evidence_ids"][:50]:
            e = self.events_by_id.get(eid)
            if e:
                ev_rows.append({
                    "id": e["id"],
                    "observed_at": e["observed_at"],
                    "engine": e["engine"],
                    "kind": e["kind"],
                    "engine_event_type": e["engine_event_type"],
                    "transport": e["transport"],
                    "src_ip": e["src_ip"],
                    "src_port": e["src_port"],
                    "dst_ip": e["dst_ip"],
                    "dst_port": e["dst_port"],
                    "app_protocol": e["app_protocol"],
                    "run_id": e["run_id"],
                    "log_file": e["source"]["log_file"],
                    "line_number": e["source"]["line_number"],
                    "record_sha256": e["source"]["record_sha256"],
                })
        return self._signal_item(s) | {
            "config_version": s["config_version"],
            "producer": s["producer"],
            "producer_version": s["producer_version"],
            "run_ids": s["run_ids"],
            "sensor_ids": s["sensor_ids"],
            "context": s["context"],
            "evidence": ev_rows,
            "evidence_listed": len(ev_rows),
            "evidence_unavailable": max(0, len(s["evidence_ids"]) + len(s.get("evidence_rows", [])) - len(ev_rows)),
        }

    def detections_summary(self):
        by_sev = dict.fromkeys(SEVERITY_ORDER, 0)
        by_det = Counter()
        by_origin = dict.fromkeys(SIGNAL_ORIGIN_KEYS, 0)
        for s in self.signals:
            by_sev[s["severity"]] = by_sev.get(s["severity"], 0) + 1
            by_det[s["detector"]] += 1
            by_origin[s["origin"]] = by_origin.get(s["origin"], 0) + 1
        return {
            "total": len(self.signals),
            "synthetic": sum(1 for s in self.signals if s["is_synthetic"]),
            "by_severity": by_sev,
            "by_detector": dict(by_det),
            "by_origin": by_origin,
            "recent_detectors": sorted(by_det.keys()),
            "range": {
                "first_window_start": min((s["window_start"] for s in self.signals), default=None),
                "last_window_end": max((s["window_end"] for s in self.signals), default=None),
                "last_detected_at": max((s["detected_at"] for s in self.signals), default=None),
            },
        }

    def detections_catalog(self, *, admin=False):
        """The rules this profile runs over recorded engine runs. They never see live traffic, so none is
        called "enabled"; the live detectors are a separate list (``live_ids.DETECTORS``)."""
        meta = {
            "port_scan": ("Port Scan", "Port Taraması", "Detects vertical multi-port and horizontal multi-host TCP probing.", "Dikey çoklu port ve yatay çoklu ana makine TCP taramasını tespit eder.", ["zeek.conn"], ["vertical_port_scan", "horizontal_port_scan"], ["T1046"]),
            "ssh_bruteforce": ("SSH Brute Force", "SSH Kaba Kuvvet", "Failed SSH logins inferred by Zeek; connection bursts with unobservable outcome are reported as low-severity suspicion only.", "Zeek'in çıkardığı başarısız SSH girişleri; sonucu gözlenemeyen bağlantı patlamaları yalnız düşük önemli şüphe olarak raporlanır.", ["zeek.ssh", "suricata.ssh"], ["ssh_failed_authentication", "ssh_connection_burst"], ["T1110"]),
            "beaconing": ("HTTP Beaconing", "HTTP İşaretçi", "Detects regular HTTP check-ins (interval regularity, not request count).", "Düzenli HTTP bağlantılarını tespit eder (istek sayısı değil, aralık düzenliliği).", ["zeek.http"], ["periodic_http_beacon"], ["T1071.001"]),
            "dns_tunneling": ("DNS Tunneling", "DNS Tünelleme", "Detects many unique long DNS queries under one parent domain.", "Tek üst alan altında çok sayıda benzersiz uzun DNS sorgusunu tespit eder.", ["zeek.dns"], ["dns_long_label_tunneling"], ["T1071.004"]),
            "dga": ("DGA Lookups", "DGA Alan Adı Sorguları", "Detects bursts of distinct high-entropy NXDOMAIN names.", "Farklı ve yüksek entropili NXDOMAIN adı patlamalarını tespit eder.", ["zeek.dns"], ["dns_high_entropy_nxdomain"], ["T1568.002"]),
            "outbound_transfer": ("Outbound Data Transfer", "Dışa Veri Aktarımı", "Detects large asymmetric uploads from an internal host to one external peer.", "İç bir hosttan tek dış uca büyük ve asimetrik yüklemeleri tespit eder.", ["zeek.conn"], ["high_volume_outbound_transfer"], ["T1041"]),
            "ids_signature": ("Suricata Signature", "Suricata İmzası", "Verified offline Suricata rule matches, kept as their own stage.", "Doğrulanmış çevrimdışı Suricata kural eşleşmeleri; ayrı bir aşama olarak tutulur.", ["suricata.alert"], ["suricata_sid_*"], []),
        }
        detectors = []
        for det_id, (n_en, n_tr, d_en, d_tr, tel, rules, techs) in meta.items():
            sigs = [s for s in self.signals if s["detector"] == det_id]
            st = self.detector_stats[det_id]
            detectors.append({
                "id": det_id,
                "version": "1.0.0",
                "name": {"en": n_en, "tr": n_tr},
                "description": {"en": d_en, "tr": d_tr},
                "telemetry": tel,
                "rules": rules,
                "techniques": techs,
                "status": "recorded_only" if st["windows"] else "not_deployed",
                "config_version": "local-soc-v1",
                "config": {"mode": "offline_verified_ids"} if admin else None,
                "windows_evaluated": st["windows"],
                "signals_emitted": st["emitted"],
                "late_observations": 0,
                "overflow": 0,
                "signals_visible": len(sigs),
                "last_signal_at": max((s["detected_at"] for s in sigs), default=None),
            })
        return {
            "scope": "recorded_runs",
            "detectors": detectors,
            "worker": {
                "state": "idle" if self.signals else "never_run",
                "last_checkpoint_at": max((s["detected_at"] for s in self.signals), default=None),
                "messages_committed": len(self.events),
            },
        }

    # ------------------------------------------------------------------ Incidents
    def _incident_item(self, inc: dict) -> dict:
        keys = ("id", "title_en", "title_tr", "status", "severity", "computed_severity",
                "severity_overridden", "risk_score", "evidence_strength", "score_basis",
                "rule_id", "rules", "detectors", "anchor_ip", "first_observed_at",
                "last_observed_at", "created_at", "updated_at", "assignee",
                "signal_count", "disposition", "mitre_techniques", "origin",
                "is_synthetic", "version")
        return {k: inc[k] for k in keys}

    def _allowed_actions(self, inc: dict, user: dict) -> dict:
        role = user["role"]
        uid = user["id"]
        assignee = inc.get("assignee")
        if role == "admin":
            assign_mode = "any"
        elif assignee is None:
            assign_mode = "claim"
        elif assignee["id"] == uid:
            assign_mode = "release"
        else:
            assign_mode = None
        return {
            "transitions": list(TRANSITIONS.get(inc["status"], [])),
            "resolve_requires_disposition": True,
            "assign": assign_mode,
            "disposition": True,
            "severity": True,
            "note": True,
        }

    def incidents_list(self, params: dict, multi_status: list[str], user: dict):
        with self.lock:
            severity = params.get("severity", "")
            assignee = params.get("assignee", "")
            origin = params.get("origin", "")
            rule = params.get("rule", "")
            detector = params.get("detector", "")
            signal_id = params.get("signal_id", "")
            since = params.get("since", "")
            until = params.get("until", "")
            sort_key = params.get("sort", "last_observed_at")
            limit = max(1, min(100, int(params.get("limit") or 25)))
            offset = max(0, int(params.get("offset") or 0))

            rows = []
            for inc in self.incidents_by_id.values():
                if multi_status and inc["status"] not in multi_status:
                    continue
                if severity and inc["severity"] != severity:
                    continue
                if assignee == "me" and (not inc["assignee"] or inc["assignee"]["id"] != user["id"]):
                    continue
                if assignee == "unassigned" and inc["assignee"] is not None:
                    continue
                if origin and inc["origin"] != origin:
                    continue
                if rule and rule not in inc["rules"]:
                    continue
                if detector and detector not in inc["detectors"]:
                    continue
                if signal_id and not any(s["id"] == signal_id for s in inc["signals"]):
                    continue
                if since and inc["last_observed_at"] < since:
                    continue
                if until and inc["first_observed_at"] > until:
                    continue
                rows.append(inc)

            if sort_key == "severity":
                rows.sort(key=lambda i: SEVERITY_ORDER.index(i["severity"]), reverse=True)
            elif sort_key in ("risk_score", "last_observed_at", "created_at", "updated_at"):
                rows.sort(key=lambda i: i[sort_key], reverse=True)

            page = rows[offset:offset + limit]
            return {
                "items": [self._incident_item(i) for i in page],
                "total": len(rows),
                "limit": limit,
                "offset": offset,
            }

    def incidents_summary(self, user: dict):
        with self.lock:
            incs = list(self.incidents_by_id.values())
            by_status = dict.fromkeys(STATUSES, 0)
            by_sev = dict.fromkeys(SEVERITY_ORDER, 0)
            open_by_sev = dict.fromkeys(SEVERITY_ORDER, 0)
            by_origin = dict.fromkeys(SIGNAL_ORIGIN_KEYS, 0)
            open_count = 0
            mine = 0
            unassigned_open = 0
            for inc in incs:
                by_status[inc["status"]] += 1
                by_sev[inc["severity"]] += 1
                by_origin[inc["origin"]] = by_origin.get(inc["origin"], 0) + 1
                if inc["status"] in OPEN_STATUSES:
                    open_count += 1
                    open_by_sev[inc["severity"]] += 1
                    if inc["assignee"] is None:
                        unassigned_open += 1
                if inc["assignee"] and inc["assignee"]["id"] == user["id"]:
                    mine += 1
            return {
                "total": len(incs),
                "open": open_count,
                "by_status": by_status,
                "by_severity": by_sev,
                "open_by_severity": open_by_sev,
                "by_origin": by_origin,
                "assigned_to_me": mine,
                "unassigned_open": unassigned_open,
                "recent_changes": self.recent_changes[:10],
                "correlator": {
                    "state": "idle" if incs else "never_run",
                    "last_heartbeat_at": max((i["updated_at"] for i in incs), default=None),
                    "config_version": "local-soc-v1",
                },
            }

    def incidents_assignees(self):
        with self.lock:
            return {
                "items": [
                    {"id": u["id"], "display_name": u["display_name"], "role": u["role"]}
                    for u in self.users_by_name.values()
                    if u.get("is_active", True)
                ]
            }

    def incident_detail(self, inc_id: str, user: dict):
        with self.lock:
            inc = self.incidents_by_id.get(inc_id)
            if not inc:
                return None
            return self._incident_item(inc) | {
                "summary_en": inc["summary_en"],
                "summary_tr": inc["summary_tr"],
                "rule_version": inc["rule_version"],
                "config_version": inc["config_version"],
                "score_breakdown": inc["score_breakdown"],
                "severity_override": inc["severity_override"],
                "entities": inc["entities"],
                "signals": inc["signals"],
                "duplicate_count": inc["duplicate_count"],
                "related_incident_id": inc["related_incident_id"],
                "disposition_by": inc["disposition_by"],
                "disposition_at": inc["disposition_at"],
                "closure_reason": inc["closure_reason"],
                "resolved_at": inc["resolved_at"],
                "closed_at": inc["closed_at"],
                "allowed": self._allowed_actions(inc, user),
            }

    def incident_timeline(self, inc_id: str):
        with self.lock:
            inc = self.incidents_by_id.get(inc_id)
            if not inc:
                return None
            users_map = {}
            for entry in inc["timeline"]:
                if entry.get("actor"):
                    users_map[entry["actor"]["id"]] = entry["actor"]
            if inc.get("assignee"):
                users_map[inc["assignee"]["id"]] = inc["assignee"]
            return {
                "incident_id": inc_id,
                "entries": list(inc["timeline"]),
                "truncated": False,
                "users": list(users_map.values()),
            }

    def incident_evidence(self, inc_id: str):
        with self.lock:
            inc = self.incidents_by_id.get(inc_id)
            if not inc:
                return None
            run_ids = set()
            sensor_ids = set()
            ev_signals = []
            for ms in inc["signals"]:
                full_sig = self.signals_by_id.get(ms["id"])
                if not full_sig:
                    continue
                run_ids.update(full_sig["run_ids"])
                sensor_ids.update(full_sig["sensor_ids"])
                obs_rows = list(full_sig.get("evidence_rows", [])[:25])
                for eid in full_sig["evidence_ids"][:25]:
                    e = self.events_by_id.get(eid)
                    if e:
                        obs_rows.append({
                            "id": e["id"],
                            "observed_at": e["observed_at"],
                            "engine": e["engine"],
                            "kind": e["kind"],
                            "engine_event_type": e["engine_event_type"],
                            "transport": e["transport"],
                            "src_ip": e["src_ip"],
                            "src_port": e["src_port"],
                            "dst_ip": e["dst_ip"],
                            "dst_port": e["dst_port"],
                            "app_protocol": e["app_protocol"],
                            "community_id": e.get("community_id"),
                            "run_id": e["run_id"],
                            "sensor_id": e["provenance"]["sensor_id"],
                            "log_file": e["source"]["log_file"],
                            "line_number": e["source"]["line_number"],
                            "record_sha256": e["source"]["record_sha256"],
                        })
                ev_signals.append(ms | {
                    "run_ids": full_sig["run_ids"],
                    "sensor_ids": full_sig["sensor_ids"],
                    "producer": full_sig["producer"],
                    "producer_version": full_sig["producer_version"],
                    "config_version": full_sig["config_version"],
                    "observations": obs_rows,
                    "observations_listed": len(obs_rows),
                    "observations_unavailable": max(0, len(full_sig["evidence_ids"]) + len(full_sig.get("evidence_rows", [])) - len(obs_rows)),
                })

            runs_out = []
            for rid in sorted(run_ids):
                r = self.runs.get(rid) or self.replay_runs.get(rid)
                if r:
                    runs_out.append({
                        "id": r["id"],
                        "pcap_name": r["pcap_name"],
                        "pcap_sha256": r["pcap_sha256"] or ("0" * 64),
                        "classification": r["classification"],
                        "origin": r["origin"],
                        "suricata_version": r["suricata_version"],
                        "zeek_version": r["zeek_version"],
                        "suricata_platform": r.get("suricata_platform"),
                        "zeek_platform": r.get("zeek_platform"),
                        "analyzed_at": r["analyzed_at"],
                        "persisted_at": r["persisted_at"],
                    })
            sensors_out = [
                {"id": s["id"], "name": s["name"], "kind": s["kind"]}
                for sid in sorted(sensor_ids)
                if (s := self.sensors_by_id.get(sid))
            ]
            live_chain = inc.get("origin") in LIVE_ORIGINS
            seen = {}
            for sig in ev_signals:
                for o in sig["observations"]:
                    if o.get("community_id") and o.get("engine"):
                        seen.setdefault((o["run_id"], o["community_id"]), set()).add(o["engine"])
            cross = [{"id": e["id"], "engine": e["engine"], "engine_version": e["source"].get("engine_version"),
                      "kind": e["kind"], "observed_at": e["observed_at"], "community_id": e["community_id"],
                      "run_id": e["run_id"], "sensor_id": e["provenance"]["sensor_id"],
                      "log_file": e["source"]["log_file"], "line_number": e["source"]["line_number"],
                      "record_sha256": e["source"]["record_sha256"]}
                     for e in self.events
                     if e["kind"] == "flow" and e.get("community_id")
                     and e["engine"] not in seen.get((e["run_id"], e["community_id"]), {e["engine"]})]
            return {
                "incident_id": inc_id,
                "chain": ((["virtual_lab_capture", "packet_header", "lab_live_signal", "lab_live_alert", "incident"]
                           if inc["origin"] == "lab_live" else
                           ["pcap" if inc["origin"] == "offline_replay" else "live_capture", "packet_header",
                            "live_signal", "live_alert", "incident"]) if live_chain
                          else ["pcap", "sensor", "observation", "signal", "incident"]),
                "runs": runs_out,
                "sensors": sensors_out,
                "signals": ev_signals,
                "cross_engine_flows": cross[:50],
            }

    # ------------------------------------------------------------ Offline engine runs (Faz 4A)
    def add_run(self, run_dir: Path, *, allow_lab_live: bool = False) -> dict:
        """Load one newly published offline run. Event ids are deterministic per run, so a run that is already
        loaded adds nothing; existing incidents keep their case state (assignee, status, notes). A loaded run that
        gained a second engine in place (Zeek added to a Suricata-only run) adds only the new engine's records."""
        item, run_events = _parse_run_events(Path(run_dir), allow_lab_live=allow_lab_live)
        with self.lock:
            fresh = [e for e in run_events if e["id"] not in self.events_by_id]
            self.run_dirs[item["id"]] = Path(run_dir)
            if item["id"] in self.runs and not fresh:
                return {"run_id": item["id"], "added_events": 0, "duplicate": True}
            self.runs[item["id"]] = item
            self.events.extend(fresh)
            self.events.sort(key=lambda e: (e["observed_at"], e["id"]), reverse=True)
            self.events_by_id = {e["id"]: e for e in self.events}
            dynamic = [self.signals_by_id[i] for i in self.dynamic_signal_ids if i in self.signals_by_id]
            derived, self.detector_stats = _run_detectors(self.events)
            self.signals = dynamic + derived
            self.signals_by_id = {sg["id"]: sg for sg in self.signals}
            added_incidents = 0
            for inc in _correlate_incidents(derived):
                if inc["id"] not in self.incidents_by_id:
                    self.incidents_by_id[inc["id"]] = inc
                    added_incidents += 1
            self._refresh_builtin_sensors()
            return {"run_id": item["id"], "added_events": len(fresh), "duplicate": False,
                    "added_incidents": added_incidents}

    def unified_summary(self) -> dict:
        """Separate counters for one offline run analysed by both engines: records are not alerts, alerts are
        not incidents. Each number is counted from the loaded store, never estimated."""
        with self.lock:
            runs = sorted(self.runs.values(), key=lambda r: r.get("analyzed_at") or "", reverse=True)
            out = []
            for r in runs:
                evs = [e for e in self.events if e["run_id"] == r["id"]]
                by_engine = Counter(e["engine"] for e in evs)
                flows = {eng: {e["community_id"] for e in evs if e["engine"] == eng and e["kind"] == "flow"
                               and e.get("community_id")} for eng in ("suricata", "zeek")}
                sigs = [sg for sg in self.signals if r["id"] in sg.get("run_ids", [])]
                sig_ids = {sg["id"] for sg in sigs}
                incs = [i for i in self.incidents_by_id.values() if sig_ids & {m["id"] for m in i["signals"]}]
                same_pcap = sum(1 for o in self.runs.values() if o.get("pcap_sha256") == r.get("pcap_sha256"))
                out.append({
                    "run_id": r["id"], "analyzed_at": r["analyzed_at"], "origin": r["origin"],
                    "classification": r["classification"], "pcap_sha256": r["pcap_sha256"],
                    "engines": {
                        "suricata": {"version": r["suricata_version"], "status": r["suricata_status"],
                                     "platform": r.get("suricata_platform")},
                        "zeek": {"version": r["zeek_version"], "status": r["zeek_status"],
                                 "platform": r.get("zeek_platform"), "error_code": r.get("zeek_error_code")}},
                    "records": {"total": len(evs), "suricata": by_engine.get("suricata", 0),
                                "zeek": by_engine.get("zeek", 0)},
                    "suricata_ids_alert_records": sum(1 for e in evs if e["engine"] == "suricata"
                                                      and e["kind"] == "ids_alert"),
                    "shared_flows": len(flows["suricata"] & flows["zeek"]),
                    "flows": {"suricata": len(flows["suricata"]), "zeek": len(flows["zeek"])},
                    "duplicate_event_ids": len(evs) - len({e["id"] for e in evs}),
                    "runs_with_same_pcap": same_pcap,
                    "signals": {"total": len(sigs), "by_rule": dict(Counter(sg["rule"] for sg in sigs))},
                    "incidents": len(incs),
                    "evidence_chains_complete": sum(
                        1 for i in incs if self.incident_evidence(i["id"])["chain"][-1] == "incident"),
                    "live_origin_records": sum(1 for e in evs if e["origin"] in LIVE_ORIGINS),
                })
            return {"runs": out,
                    "audit": {"engine_analyses": sum(1 for a in self.audit_entries
                                                     if a.get("action") == "ids.engines.analyze")},
                    "meaning": {"records": "telemetry_records_not_alerts", "signals": "detector_outputs",
                                "incidents": "correlated_cases"}}

    # ------------------------------------------------------------ Live alerts
    def register_replay_run(self, run_id: str, *, name: str, sha256: str, analyzed_at: str):
        with self.lock:
            self.replay_runs[run_id] = {
                "id": run_id, "pcap_name": name, "pcap_sha256": sha256, "classification": "offline_replay",
                "origin": "offline_replay", "suricata_version": None, "zeek_version": None,
                "analyzed_at": analyzed_at, "persisted_at": analyzed_at,
            }
            while len(self.replay_runs) > 50:
                self.replay_runs.pop(next(iter(self.replay_runs)))

    @staticmethod
    def _alert_signal(alert: dict) -> dict:
        evidence = alert["evidence"]
        run_id = evidence.get("replayId") or evidence.get("captureSession") or alert["id"]
        rows = []
        for sample in evidence.get("samples", []):
            digest = hashlib.sha256(json.dumps(sample, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            rows.append({
                "id": _det_uuid(f"live-evidence:{alert['id']}:{sample['index']}"),
                "observed_at": sample["time"], "engine": "agnobet-live-ids", "kind": "packet_header",
                "engine_event_type": alert["rule"], "transport": str(sample["protocol"]).lower(),
                "src_ip": sample["source"], "src_port": sample["sourcePort"], "dst_ip": sample["destination"],
                "dst_port": sample["destinationPort"], "app_protocol": None, "run_id": run_id,
                "sensor_id": LIVE_EVIDENCE_SENSOR,
                "log_file": {"offline_replay": "offline-replay-ring-buffer", "lab_live": "virtual-lab-ring-buffer"}.get(
                    alert["source"], "live-ring-buffer"),
                "line_number": sample["index"], "record_sha256": digest,
            })
        names = {
            "PortScan": ("TCP port scan", "TCP port taraması"),
        }
        title_en, title_tr = names.get(alert["attackType"], (alert["attackType"], alert["attackType"]))
        label = {"live": ("live", "canlı"), "offline_replay": ("offline replay", "çevrimdışı replay"),
                 "lab_live": ("isolated virtual lab", "izole sanal laboratuvar")}[alert["source"]]
        metrics = {k: v for k, v in alert["metrics"].items() if isinstance(v, (str, int, float, bool))}
        return {
            "id": _det_uuid(f"live-signal:{alert['id']}"),
            "detector": alert["detector"], "detector_version": alert["detectorVersion"], "rule": alert["rule"],
            "title_en": f"{title_en} ({label[0]} alert)", "title_tr": f"{title_tr} ({label[1]} alarm)",
            "severity": alert["severity"], "confidence": alert["confidence"],
            "src_ip": alert["sourceEndpoint"], "dst_ip": alert["destinationEndpoint"],
            "dst_port": alert["destinationPort"], "domain": None, "entity_kind": "ip",
            "window_start": alert["firstSeen"], "window_end": alert["lastSeen"], "detected_at": alert["createdAt"],
            "evidence_count": len(rows), "mitre_techniques": list(alert["mitre"]),
            "origin": alert["source"], "is_synthetic": False, "review_status": "unreviewed",
            "config_version": f"live-ids-{alert['gate']}", "producer": "agnobet-live-ids",
            "producer_version": alert["detectorVersion"],
            "run_ids": [run_id] if alert["source"] == "offline_replay" else [], "sensor_ids": [],
            "alert_id": alert["id"],
            "context": {
                "rule": alert["rule"], "config_version": f"live-ids-{alert['gate']}",
                "conditions": [{"id": c["metric"], "metric": c["metric"], "operator": c["operator"],
                                "threshold": c["threshold"], "observed": c["observed"], "met": c["met"], "required": True}
                               for c in alert["conditions"]],
                "metrics": metrics,
                "title": {"en": title_en, "tr": title_tr},
                "explanation": alert["reason"],
                "mitre": [{"technique": t, "rationale": {
                    "en": "Behavioural mapping of the deterministic header rule.",
                    "tr": "Deterministik başlık kuralının davranışsal eşlemesi."}} for t in alert["mitre"]],
                "mitre_note": {"en": f"Detector gate: {alert['gate']}; not live_verified.",
                               "tr": f"Dedektör kapısı: {alert['gate']}; live_verified değildir."},
                "window": {"start": alert["window"]["start"], "end": alert["window"]["end"],
                           "first_observed_at": alert["firstSeen"], "last_observed_at": alert["lastSeen"]},
            },
            "evidence_ids": [],
            "evidence_rows": rows,
        }

    def ingest_live_alert(self, alert: dict):
        """Correlate an accepted alert into a SOC signal; medium+ alerts open or extend an incident.

        Only `live`, `lab_live` and `offline_replay` alerts are accepted. The incident keeps the alert's
        origin, so replay and virtual lab incidents never count as live detections.
        """
        if alert.get("source") not in LIVE_ORIGINS:
            raise ValueError("unsupported alert source")
        with self.lock:
            sig = self._alert_signal(alert)
            if sig["id"] in self.signals_by_id:
                return None
            self.signals.insert(0, sig)
            self.signals_by_id[sig["id"]] = sig
            self.dynamic_signal_ids.append(sig["id"])
            touched = None
            created = False
            snapshot = None
            if SEVERITY_ORDER.index(sig["severity"]) >= SEVERITY_ORDER.index(LIVE_INCIDENT_MIN_SEVERITY):
                touched = next((i for i in self.incidents_by_id.values()
                                if i["origin"] == sig["origin"] and i["anchor_ip"] == sig["src_ip"]
                                and i["rule_id"] == LIVE_INCIDENT_RULE and i["status"] in OPEN_STATUSES), None)
                if touched is None:
                    touched = self._live_incident(sig)
                    self.incidents_by_id[touched["id"]] = touched
                    self.dynamic_incident_ids.append(touched["id"])
                    created = True
                else:
                    snapshot = json.loads(json.dumps(touched))
                    self._attach_live_signal(touched, sig)
            try:
                self._persist_state()
            except OSError:
                self.signals.remove(sig)
                del self.signals_by_id[sig["id"]]
                self.dynamic_signal_ids.remove(sig["id"])
                if created:
                    del self.incidents_by_id[touched["id"]]
                    self.dynamic_incident_ids.remove(touched["id"])
                elif snapshot is not None:
                    touched.clear()
                    touched.update(snapshot)
                raise
            return touched["id"] if touched else None

    def refresh_live_alert(self, alert: dict):
        """Carry a merged alert (dedup/cooldown) into its existing signal and incident.

        The alert engine merges repeated activity into one alert and moves its lastSeen (and, for an equal or
        stronger window, its severity, window, metrics and samples). Without this the incident kept the first
        window only. The signal keeps its id and analyst review state; the incident member, observation range,
        score and timeline follow the alert. A merged alert that now reaches incident severity opens one.
        """
        if alert.get("source") not in LIVE_ORIGINS:
            raise ValueError("unsupported alert source")
        with self.lock:
            fresh = self._alert_signal(alert)
            sig = self.signals_by_id.get(fresh["id"])
            if sig is None:
                return None
            sig_snapshot = json.loads(json.dumps(sig))
            inc = next((i for i in self.incidents_by_id.values()
                        if i["origin"] == sig["origin"] and any(m["id"] == sig["id"] for m in i["signals"])), None)
            if inc is not None and inc["status"] not in OPEN_STATUSES:
                # A resolved/closed incident is the analyst's record: its signal, evidence and range stay as
                # decided. The later activity remains visible on the alert (occurrences, lastSeen).
                return None
            inc_snapshot = json.loads(json.dumps(inc)) if inc is not None else None
            created = None
            preserved = {k: sig[k] for k in ("review_status", "detected_at") if k in sig}
            sig.clear()
            sig.update(fresh | preserved)
            if inc is not None:
                self._refresh_live_member(inc, sig, alert)
            elif SEVERITY_ORDER.index(sig["severity"]) >= SEVERITY_ORDER.index(LIVE_INCIDENT_MIN_SEVERITY):
                created = self._live_incident(sig)
                self.incidents_by_id[created["id"]] = created
                self.dynamic_incident_ids.append(created["id"])
            try:
                self._persist_state()
            except OSError:
                sig.clear()
                sig.update(sig_snapshot)
                if inc is not None:
                    inc.clear()
                    inc.update(inc_snapshot)
                if created is not None:
                    del self.incidents_by_id[created["id"]]
                    self.dynamic_incident_ids.remove(created["id"])
                raise
            target = inc or created
            return target["id"] if target else None

    def _refresh_live_member(self, inc: dict, sig: dict, alert: dict):
        member = next(m for m in inc["signals"] if m["id"] == sig["id"])
        member.update({"severity": sig["severity"], "confidence": sig["confidence"],
                       "first_observed_at": sig["window_start"], "last_observed_at": sig["window_end"],
                       "evidence_count": sig["evidence_count"]})
        members = [self.signals_by_id[m["id"]] for m in inc["signals"] if m["id"] in self.signals_by_id]
        score, severity, breakdown = self._live_score(members)
        inc["risk_score"], inc["computed_severity"], inc["score_breakdown"] = score, severity, breakdown
        if not inc["severity_overridden"]:
            inc["severity"] = severity
        inc["first_observed_at"] = min(inc["first_observed_at"], sig["window_start"])
        inc["last_observed_at"] = max(inc["last_observed_at"], sig["window_end"])
        inc["updated_at"] = alert.get("updatedAt") or sig["detected_at"]
        inc["timeline"].append({
            "kind": "signal_observed", "time": alert["window"]["start"], "time_basis": "event",
            "end_time": alert["window"]["end"], "actor": None, "actor_type": "detector", "signal_id": sig["id"],
            "from_status": None, "to_status": None, "version": None,
            "details": {"detector": sig["detector"], "severity": sig["severity"],
                        "evidence_count": sig["evidence_count"], "alert_id": sig["alert_id"],
                        "occurrences": alert.get("occurrences"), "merged": True},
            "note_id": None, "body": None,
        })

    def _member(self, sig: dict, role: str, partner: str | None) -> dict:
        return {
            "id": sig["id"], "detector": sig["detector"], "rule": sig["rule"], "title_en": sig["title_en"],
            "title_tr": sig["title_tr"], "severity": sig["severity"], "confidence": sig["confidence"],
            "src_ip": sig["src_ip"], "dst_ip": sig["dst_ip"], "dst_port": sig["dst_port"], "domain": None,
            "first_observed_at": sig["window_start"], "last_observed_at": sig["window_end"],
            "detected_at": sig["detected_at"], "evidence_count": sig["evidence_count"],
            "mitre_techniques": sig["mitre_techniques"], "role": role, "rule_id": LIVE_INCIDENT_RULE,
            "relation": None if role == "seed" else "same_actor_window", "partner_signal_id": partner,
            "duplicate_of": None, "independence": 1.0, "attached_at": sig["detected_at"],
        }

    @staticmethod
    def _live_score(signals: list[dict]):
        max_idx = max(SEVERITY_ORDER.index(s["severity"]) for s in signals)
        base = [10, 20, 40, 65, 85][max_idx]
        repeat = min(15, (len(signals) - 1) * 5)
        score = min(100, base + repeat)
        severity = "critical" if score >= 85 else "high" if score >= 65 else "medium" if score >= 40 else "low"
        breakdown = {
            "model": "agnobet-live-alert-correlator-v1",
            "components": [
                {"id": "max_signal_severity", "points": base, "max": 85, "inputs": {"max_severity": SEVERITY_ORDER[max_idx]}},
                {"id": "repeated_alerts", "points": repeat, "max": 15, "inputs": {"alerts": len(signals)}},
            ],
            "raw": score, "entity_factor": 1.0, "anchor_internal": True, "score": score, "severity": severity,
            "bands": {"low": 20, "medium": 40, "high": 65, "critical": 85},
            "signals": [{"signal_id": s["id"], "role": "seed" if i == 0 else "member", "independence": 1.0, "counted": True}
                        for i, s in enumerate(signals)],
            "basis": "heuristic",
        }
        return score, severity, breakdown

    def _live_incident(self, sig: dict) -> dict:
        score, severity, breakdown = self._live_score([sig])
        prefix_en, prefix_tr = {"offline_replay": ("Offline replay", "Çevrimdışı replay"),
                                "lab_live": ("Isolated virtual lab", "İzole sanal laboratuvar")}.get(sig["origin"], ("Live", "Canlı"))
        entities = [{"kind": "ip", "value": sig["src_ip"], "role": "actor"}]
        if sig["dst_ip"]:
            entities.append({"kind": "ip", "value": sig["dst_ip"], "role": "target"})
        now = sig["detected_at"]
        return {
            "id": _det_uuid(f"live-incident:{sig['origin']}:{sig['id']}"),
            "title_en": f"{prefix_en}: {sig['context']['title']['en']} from {sig['src_ip']}",
            "title_tr": f"{prefix_tr}: {sig['src_ip']} kaynağından {sig['context']['title']['tr']}",
            "summary_en": f"Opened by rule {LIVE_INCIDENT_RULE} from a {sig['severity']} {sig['origin']} alert "
                          f"({sig['detector']} {sig['detector_version']}).",
            "summary_tr": f"{LIVE_INCIDENT_RULE} kuralıyla {sig['origin']} kaynaklı {sig['severity']} alarmdan açıldı "
                          f"({sig['detector']} {sig['detector_version']}).",
            "status": "new", "severity": severity, "computed_severity": severity, "severity_override": None,
            "severity_overridden": False, "risk_score": score,
            "evidence_strength": int(round(sig["confidence"] * 100)), "score_basis": "heuristic",
            "rule_id": LIVE_INCIDENT_RULE, "rule_version": "1.0.0", "config_version": sig["config_version"],
            "rules": [LIVE_INCIDENT_RULE], "detectors": [sig["detector"]], "anchor_ip": sig["src_ip"],
            "first_observed_at": sig["window_start"], "last_observed_at": sig["window_end"],
            "created_at": now, "updated_at": now, "assignee": None, "signal_count": 1, "disposition": None,
            "disposition_by": None, "disposition_at": None, "closure_reason": None, "resolved_at": None,
            "closed_at": None, "mitre_techniques": sorted(sig["mitre_techniques"]), "origin": sig["origin"],
            "is_synthetic": False, "version": 1, "score_breakdown": breakdown, "entities": entities,
            "signals": [self._member(sig, "seed", None)], "duplicate_count": 0, "related_incident_id": None,
            "timeline": [
                {"kind": "incident_created", "time": now, "time_basis": "processing", "end_time": None, "actor": None,
                 "actor_type": "correlator", "signal_id": sig["id"], "from_status": None, "to_status": "new",
                 "version": 1, "details": {"rule_id": LIVE_INCIDENT_RULE, "signal_count": 1, "alert_id": sig["alert_id"]},
                 "note_id": None, "body": None},
                {"kind": "signal_observed", "time": sig["window_start"], "time_basis": "event",
                 "end_time": sig["window_end"], "actor": None, "actor_type": "detector", "signal_id": sig["id"],
                 "from_status": None, "to_status": None, "version": None,
                 "details": {"detector": sig["detector"], "severity": sig["severity"], "evidence_count": sig["evidence_count"]},
                 "note_id": None, "body": None},
            ],
            "notes": {},
        }

    def _attach_live_signal(self, inc: dict, sig: dict):
        members = [self.signals_by_id[m["id"]] for m in inc["signals"] if m["id"] in self.signals_by_id] + [sig]
        score, severity, breakdown = self._live_score(members)
        inc["signals"].append(self._member(sig, "member", inc["signals"][0]["id"]))
        inc["signal_count"] = len(inc["signals"])
        inc["risk_score"], inc["computed_severity"], inc["score_breakdown"] = score, severity, breakdown
        if not inc["severity_overridden"]:
            inc["severity"] = severity
        inc["last_observed_at"] = max(inc["last_observed_at"], sig["window_end"])
        inc["detectors"] = sorted(set(inc["detectors"]) | {sig["detector"]})
        inc["mitre_techniques"] = sorted(set(inc["mitre_techniques"]) | set(sig["mitre_techniques"]))
        if sig["dst_ip"] and not any(e["value"] == sig["dst_ip"] for e in inc["entities"]):
            inc["entities"].append({"kind": "ip", "value": sig["dst_ip"], "role": "target"})
        inc["updated_at"] = sig["detected_at"]
        inc["timeline"].append({
            "kind": "signal_observed", "time": sig["window_start"], "time_basis": "event", "end_time": sig["window_end"],
            "actor": None, "actor_type": "detector", "signal_id": sig["id"], "from_status": None, "to_status": None,
            "version": None, "details": {"detector": sig["detector"], "severity": sig["severity"],
                                         "evidence_count": sig["evidence_count"], "alert_id": sig["alert_id"]},
            "note_id": None, "body": None,
        })

    def _user_ref(self, user: dict) -> dict:
        return {"id": user["id"], "display_name": user["display_name"], "role": user["role"]}

    def _record_inc_change(self, inc: dict, action: str, user: dict, now: str):
        self.recent_changes.insert(0, {
            "incident_id": inc["id"],
            "title_en": inc["title_en"],
            "title_tr": inc["title_tr"],
            "action": action,
            "actor_type": user["role"],
            "occurred_at": now,
        })
        self.recent_changes = self.recent_changes[:25]

    def incident_assign(self, inc_id: str, body: dict, user: dict):
        with self.lock:
            inc = self.incidents_by_id.get(inc_id)
            if not inc:
                return 404, {"error": "not_found"}
            if not isinstance(body, dict) or body.get("expected_version") != inc["version"]:
                return 409, {"error": "incident_conflict"}
            assignee_id = body.get("assignee_id")
            if assignee_id is not None and assignee_id not in self.users_by_id:
                return 422, {"error": "invalid_assignee"}
            if user["role"] != "admin":
                if assignee_id is None:
                    if not inc["assignee"] or inc["assignee"]["id"] != user["id"]:
                        return 403, {"error": "forbidden"}
                elif assignee_id != user["id"] or inc["assignee"] is not None:
                    return 403, {"error": "forbidden"}
            now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            inc["assignee"] = self._user_ref(self.users_by_id[assignee_id]) if assignee_id else None
            inc["version"] += 1
            inc["updated_at"] = now
            inc["timeline"].append({
                "kind": "assigned",
                "time": now,
                "time_basis": "analyst",
                "end_time": None,
                "actor": self._user_ref(user),
                "actor_type": user["role"],
                "signal_id": None,
                "from_status": None,
                "to_status": None,
                "version": inc["version"],
                "details": {"assignee_id": assignee_id or ""},
                "note_id": None,
                "body": None,
            })
            self._record_inc_change(inc, "assigned", user, now)
            self._persist_state()
            self.record_audit(actor_type=user["role"], actor_id=user["id"], action="incident.assign",
                              outcome="success", target_type="incident", target_id=inc_id,
                              details={"assignee_id": assignee_id, "version": inc["version"]})
            return 200, self.incident_detail(inc_id, user)

    def incident_transition(self, inc_id: str, body: dict, user: dict):
        with self.lock:
            inc = self.incidents_by_id.get(inc_id)
            if not inc:
                return 404, {"error": "not_found"}
            if not isinstance(body, dict) or body.get("expected_version") != inc["version"]:
                return 409, {"error": "incident_conflict"}
            to_status = body.get("to_status")
            reason = str(body.get("reason") or "").strip()
            if to_status not in TRANSITIONS.get(inc["status"], []):
                return 422, {"error": "invalid_transition"}
            if to_status == "resolved" and inc["disposition"] is None:
                return 422, {"error": "disposition_required"}
            is_reopen = inc["status"] in ("resolved", "closed") and to_status in OPEN_STATUSES
            if (to_status in ("resolved", "closed") or is_reopen) and not reason:
                return 422, {"error": "reason_required"}
            now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            from_status = inc["status"]
            inc["status"] = to_status
            inc["version"] += 1
            inc["updated_at"] = now
            if to_status == "resolved":
                inc["resolved_at"] = now
                inc["closure_reason"] = reason
            elif to_status == "closed":
                inc["closed_at"] = now
                inc["closure_reason"] = reason
            inc["timeline"].append({
                "kind": "status_changed",
                "time": now,
                "time_basis": "analyst",
                "end_time": None,
                "actor": self._user_ref(user),
                "actor_type": user["role"],
                "signal_id": None,
                "from_status": from_status,
                "to_status": to_status,
                "version": inc["version"],
                "details": {"reason": reason} if reason else {},
                "note_id": None,
                "body": None,
            })
            self._record_inc_change(inc, f"transition:{to_status}", user, now)
            self._persist_state()
            self.record_audit(actor_type=user["role"], actor_id=user["id"], action="incident.transition",
                              outcome="success", target_type="incident", target_id=inc_id,
                              details={"from": from_status, "to": to_status, "version": inc["version"]})
            return 200, self.incident_detail(inc_id, user)

    def incident_disposition(self, inc_id: str, body: dict, user: dict):
        with self.lock:
            inc = self.incidents_by_id.get(inc_id)
            if not inc:
                return 404, {"error": "not_found"}
            if not isinstance(body, dict) or body.get("expected_version") != inc["version"]:
                return 409, {"error": "incident_conflict"}
            disp = body.get("disposition")
            reason = str(body.get("reason") or "").strip()
            if disp not in DISPOSITIONS or not reason:
                return 422, {"error": "invalid_input"}
            now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            inc["disposition"] = disp
            inc["disposition_by"] = self._user_ref(user)
            inc["disposition_at"] = now
            inc["version"] += 1
            inc["updated_at"] = now
            inc["timeline"].append({
                "kind": "disposition_set",
                "time": now,
                "time_basis": "analyst",
                "end_time": None,
                "actor": self._user_ref(user),
                "actor_type": user["role"],
                "signal_id": None,
                "from_status": None,
                "to_status": None,
                "version": inc["version"],
                "details": {"disposition": disp, "reason": reason},
                "note_id": None,
                "body": None,
            })
            self._record_inc_change(inc, f"disposition:{disp}", user, now)
            self._persist_state()
            self.record_audit(actor_type=user["role"], actor_id=user["id"], action="incident.disposition",
                              outcome="success", target_type="incident", target_id=inc_id,
                              details={"disposition": disp, "version": inc["version"]})
            return 200, self.incident_detail(inc_id, user)

    def incident_severity(self, inc_id: str, body: dict, user: dict):
        with self.lock:
            inc = self.incidents_by_id.get(inc_id)
            if not inc:
                return 404, {"error": "not_found"}
            if not isinstance(body, dict) or body.get("expected_version") != inc["version"]:
                return 409, {"error": "incident_conflict"}
            sev = body.get("severity")
            reason = str(body.get("reason") or "").strip()
            if (sev is not None and sev not in SEVERITY_ORDER) or not reason:
                return 422, {"error": "invalid_input"}
            now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            inc["severity_override"] = sev
            inc["severity_overridden"] = sev is not None
            inc["severity"] = sev if sev is not None else inc["computed_severity"]
            inc["version"] += 1
            inc["updated_at"] = now
            inc["timeline"].append({
                "kind": "severity_changed",
                "time": now,
                "time_basis": "analyst",
                "end_time": None,
                "actor": self._user_ref(user),
                "actor_type": user["role"],
                "signal_id": None,
                "from_status": None,
                "to_status": None,
                "version": inc["version"],
                "details": {"severity": inc["severity"], "reason": reason},
                "note_id": None,
                "body": None,
            })
            self._record_inc_change(inc, f"severity:{inc['severity']}", user, now)
            self._persist_state()
            self.record_audit(actor_type=user["role"], actor_id=user["id"], action="incident.severity",
                              outcome="success", target_type="incident", target_id=inc_id,
                              details={"severity": inc["severity"], "version": inc["version"]})
            return 200, self.incident_detail(inc_id, user)

    def incident_add_note(self, inc_id: str, body: dict, user: dict):
        with self.lock:
            inc = self.incidents_by_id.get(inc_id)
            if not inc:
                return 404, {"error": "not_found"}
            if not isinstance(body, dict):
                return 422, {"error": "invalid_input"}
            req_id = str(body.get("client_request_id") or "").strip()
            text = str(body.get("body") or "").strip()
            if not req_id or not text or len(text) > 4000:
                return 422, {"error": "invalid_input"}
            existing = inc["notes"].get(req_id)
            if existing:
                return 200, existing | {"created": False}
            now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            note_id = str(uuid4())
            note = {
                "id": note_id,
                "incident_id": inc_id,
                "author": self._user_ref(user),
                "body": text,
                "created_at": now,
            }
            inc["notes"][req_id] = note
            inc["updated_at"] = now
            inc["timeline"].append({
                "kind": "note_added",
                "time": now,
                "time_basis": "analyst",
                "end_time": None,
                "actor": self._user_ref(user),
                "actor_type": user["role"],
                "signal_id": None,
                "from_status": None,
                "to_status": None,
                "version": inc["version"],
                "details": {},
                "note_id": note_id,
                "body": text,
            })
            self._record_inc_change(inc, "note_added", user, now)
            self._persist_state()
            self.record_audit(actor_type=user["role"], actor_id=user["id"], action="incident.note",
                              outcome="success", target_type="incident", target_id=inc_id,
                              details={"note_id": note_id})
            return 200, note | {"created": True}

    # ------------------------------------------------------------------ Orbital Visualization
    def visualization_observations(self, params: dict):
        sensor_id = params.get("sensor_id", "")
        incident_id = params.get("incident_id", "")
        protocol = params.get("protocol", "").lower()
        severity = params.get("severity", "")
        since = params.get("since", "")
        until = params.get("until", "")
        limit = max(1, min(500, int(params.get("limit") or 200)))
        offset = max(0, int(params.get("cursor") or 0)) if str(params.get("cursor") or "").isdigit() else 0

        allowed_event_ids = None
        live_rows = []
        if incident_id:
            inc = self.incidents_by_id.get(incident_id)
            if not inc:
                return {"observations": [], "signals": [], "incidents": [], "matches": [],
                        "next_cursor": None, "limit": limit, "context_limited": False, "geography": "unavailable"}
            allowed_event_ids = set()
            for ms in inc["signals"]:
                sig = self.signals_by_id.get(ms["id"])
                if sig:
                    allowed_event_ids.update(sig["evidence_ids"])
                    # Live, lab and replay alerts keep masked header samples instead of engine events.
                    live_rows.extend(self._live_observation(sig, row) for row in sig.get("evidence_rows", []))

        if severity:
            sev_event_ids = set()
            for sig in self.signals:
                if sig["severity"] == severity:
                    sev_event_ids.update(sig["evidence_ids"])
            allowed_event_ids = sev_event_ids if allowed_event_ids is None else (allowed_event_ids & sev_event_ids)

        filtered = []
        for e in self.events:
            if allowed_event_ids is not None and e["id"] not in allowed_event_ids:
                continue
            if sensor_id and e["provenance"]["sensor_id"] != sensor_id:
                continue
            proto_val = (e.get("app_protocol") or e["transport"]).lower()
            if protocol and proto_val != protocol and e["transport"].lower() != protocol:
                continue
            if since and e["observed_at"] < since:
                continue
            if until and e["observed_at"] > until:
                continue
            filtered.append(e)
        for row in live_rows:
            if severity and row["_severity"] != severity:
                continue
            if sensor_id and row["sensor_id"] != sensor_id:
                continue
            if protocol and row["protocol"] != protocol and row["transport"] != protocol:
                continue
            if (since and row["observed_at"] < since) or (until and row["observed_at"] > until):
                continue
            filtered.append(row)

        page = filtered[offset:offset + limit]
        next_cursor = str(offset + limit) if offset + limit < len(filtered) else None
        obs_out = []
        obs_id_set = set()
        for e in page:
            if "_severity" in e:
                obs_id_set.add(e["id"])
                obs_out.append({k: v for k, v in e.items() if not k.startswith("_")})
                continue
            obs_id_set.add(e["id"])
            obs_out.append({
                "id": e["id"],
                "run_id": e["run_id"],
                "sensor_id": e["provenance"]["sensor_id"],
                "origin": e["origin"],
                "is_synthetic": e["is_synthetic"],
                "observed_at": e["observed_at"],
                "src_ip": e["src_ip"],
                "dst_ip": e["dst_ip"],
                "src_class": _addr_class(e["src_ip"], e["is_synthetic"]),
                "dst_class": _addr_class(e["dst_ip"], e["is_synthetic"]),
                "src_port": e["src_port"],
                "dst_port": e["dst_port"],
                "transport": e["transport"],
                "protocol": (e.get("app_protocol") or e["transport"]).lower(),
                "engine": e["engine"],
                "kind": e["kind"],
                "community_id": e.get("community_id"),
                "log_file": e["source"]["log_file"],
                "line_number": e["source"]["line_number"],
                "record_sha256": e["source"]["record_sha256"],
            })

        sigs_out = []
        sig_id_set = set()
        for s in self.signals:
            linked = [eid for eid in [*s["evidence_ids"], *(r["id"] for r in s.get("evidence_rows", []))]
                      if eid in obs_id_set]
            if linked:
                sig_id_set.add(s["id"])
                sigs_out.append({
                    "id": s["id"],
                    "severity": s["severity"],
                    "title_tr": s["title_tr"],
                    "title_en": s["title_en"],
                    "event_ids": linked,
                })

        incs_out = []
        with self.lock:
            for inc in self.incidents_by_id.values():
                linked_sigs = [ms["id"] for ms in inc["signals"] if ms["id"] in sig_id_set]
                if linked_sigs:
                    incs_out.append({
                        "id": inc["id"],
                        "severity": inc["severity"],
                        "risk_score": inc["risk_score"],
                        "title_tr": inc["title_tr"],
                        "title_en": inc["title_en"],
                        "signal_ids": linked_sigs,
                    })

        return {
            "observations": obs_out,
            "signals": sigs_out[:256],
            "incidents": incs_out[:512],
            "flow_links": _flow_links(obs_out),
            "matches": [],
            "next_cursor": next_cursor,
            "limit": limit,
            "context_limited": len(filtered) > len(page),
            "geography": "unavailable",
        }

    @staticmethod
    def _live_observation(sig: dict, row: dict) -> dict:
        """An alert's masked header sample as an abstract topology observation; never a raw or geographic address."""
        origin = sig["origin"]
        return {
            "id": row["id"], "run_id": _det_uuid(f"live-run:{origin}:{row['run_id']}"),
            "sensor_id": _det_uuid(f"live-sensor:{origin}"), "origin": origin, "is_synthetic": False,
            "observed_at": row["observed_at"], "src_ip": row["src_ip"], "dst_ip": row["dst_ip"],
            "src_class": "masked", "dst_class": "masked", "src_port": row["src_port"], "dst_port": row["dst_port"],
            "transport": row["transport"], "protocol": row["app_protocol"] or row["transport"],
            "engine": row["engine"], "kind": row["kind"], "log_file": row["log_file"],
            "line_number": row["line_number"], "record_sha256": row["record_sha256"], "_severity": sig["severity"],
        }

    # ------------------------------------------------------------------ Sensors
    def _sensor_view(self, sensor: dict) -> dict:
        """One shape for list, sensor and update; only a Zeek source adds ``source_health``."""
        health = self.source_health(sensor["id"])
        return dict(sensor) | ({"source_health": health} if health else {})

    def sensors_list(self, user: dict):
        with self.lock:
            items = [
                self._sensor_view(s) for s in self.sensors_by_id.values()
                if user["role"] == "admin" or s.get("analyst_visible", True)
            ]
            items.sort(key=lambda s: s["name"])
            return {"items": items, "active_window_minutes": 5}

    def sensor_get(self, sensor_id: str, user: dict):
        with self.lock:
            s = self.sensors_by_id.get(sensor_id)
            if not s or (user["role"] != "admin" and not s.get("analyst_visible", True)):
                return None
            return self._sensor_view(s)

    @staticmethod
    def _sensor_fields(body: dict, *, partial: bool):
        """Validate the editable sensor fields. Returns (error, normalized) without side effects.

        The same rules apply to registration and updates. Blank optional text clears the value.
        """
        out = {}
        if "name" in body or not partial:
            name = str(body.get("name") or "").strip()
            if not NAME_RE.match(name):
                return "invalid_input", None
            out["name"] = name
        for field in ("engine_version", "config_version"):
            if field in body:
                value = body[field]
                if value is None or (isinstance(value, str) and not value.strip()):
                    out[field] = None
                elif not isinstance(value, str) or not VERSION_RE.match(value.strip()):
                    return "invalid_input", None
                else:
                    out[field] = value.strip()
        if "description" in body:
            value = body["description"]
            if value is None or (isinstance(value, str) and not value.strip()):
                out["description"] = None
            elif not isinstance(value, str) or len(value.strip()) > 500:
                return "invalid_input", None
            else:
                out["description"] = value.strip()
        if "hostname" in body:
            value = body["hostname"]
            if value is None or (isinstance(value, str) and not value.strip()):
                out["hostname"] = None
            elif not isinstance(value, str) or not HOST_RE.match(value.strip()):
                return "invalid_hostname", None
            else:
                out["hostname"] = value.strip()
        if "network_scope" in body:
            value = body["network_scope"]
            if value is None or (isinstance(value, str) and not value.strip()):
                out["network_scope"] = None
            else:
                try:
                    out["network_scope"] = str(ipaddress.ip_network(str(value).strip(), strict=True))
                except ValueError:
                    return "invalid_network_scope", None
        for field in ("enabled", "analyst_visible"):
            if field in body:
                if not isinstance(body[field], bool):
                    return "invalid_input", None
                out[field] = body[field]
        return None, out

    def _sensor_name_taken(self, name: str, except_id: str | None = None) -> bool:
        folded = name.casefold()
        return any(s["name"].casefold() == folded for sid, s in self.sensors_by_id.items() if sid != except_id)

    def sensor_create(self, body: dict, user: dict):
        if not isinstance(body, dict):
            return 422, {"error": "invalid_input"}
        kind = body.get("kind")
        mode = body.get("mode")
        if kind not in ("suricata", "zeek") or mode not in ("offline_pcap", "remote"):
            return 422, {"error": "invalid_input"}
        error, fields = self._sensor_fields(body, partial=False)
        if error:
            return 422, {"error": error}
        name = fields["name"]
        with self.lock:
            if self._sensor_name_taken(name):
                return 409, {"error": "sensor_exists"}
            now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            sid = str(uuid4())
            enabled = fields.get("enabled", True)
            sensor = {
                "id": sid,
                "name": name,
                "kind": kind,
                "mode": mode,
                "status": "registered" if enabled else "disabled",
                "status_reason": "registered_not_connected" if mode == "remote" else "registered_offline_pcap",
                "enabled": enabled,
                "analyst_visible": fields.get("analyst_visible", True),
                "engine_version": fields.get("engine_version"),
                "config_version": fields.get("config_version"),
                "description": fields.get("description"),
                "hostname": fields.get("hostname"),
                "network_scope": fields.get("network_scope"),
                "registered_at": now,
                "updated_at": now,
                "last_activity_at": None,
                "last_traffic_at": None,
                "observation_count": 0,
                "capabilities": ["offline_pcap"] if mode == "offline_pcap" else ["lab_mtls", "lab_heartbeat", "lab_batch"],
                "connection_state": "not_measured",
                "last_authenticated_heartbeat_at": None,
                "active_window_minutes": 5,
            }
            self.sensors_by_id[sid] = sensor
            try:
                self._persist_state()
            except OSError:
                del self.sensors_by_id[sid]
                raise
            self.record_audit(actor_type=user["role"], actor_id=user["id"], action="sensor.register",
                              outcome="success", target_type="sensor", target_id=sid,
                              details={"name": name, "kind": kind, "mode": mode})
            return 201, self._sensor_view(sensor)

    def sensor_patch(self, sensor_id: str, body: dict, user: dict):
        """Validate everything first, then apply and persist as one step.

        Optimistic locking is mandatory. A stale version returns `409 sensor_changed`, the same
        code as the main API. A duplicate name returns `409 sensor_exists`.
        """
        if not isinstance(body, dict):
            return 422, {"error": "invalid_input"}
        expected = body.get("expected_updated_at")
        if not isinstance(expected, str) or not expected:
            return 422, {"error": "invalid_input"}
        unknown = set(body) - {"expected_updated_at", "name", "engine_version", "config_version", "description",
                               "hostname", "network_scope", "enabled", "analyst_visible"}
        if unknown:
            return 422, {"error": "invalid_input"}
        error, fields = self._sensor_fields(body, partial=True)
        if error:
            return 422, {"error": error}
        if not fields:
            return 422, {"error": "no_changes"}
        with self.lock:
            s = self.sensors_by_id.get(sensor_id)
            if not s:
                return 404, {"error": "not_found"}
            if expected != s["updated_at"]:
                return 409, {"error": "sensor_changed"}
            if "name" in fields and self._sensor_name_taken(fields["name"], except_id=sensor_id):
                return 409, {"error": "sensor_exists"}
            updated = dict(s)
            updated.update(fields)
            if "enabled" in fields:
                updated["status"] = ("disabled" if not updated["enabled"]
                                     else ("inactive" if updated["observation_count"] > 0 else "registered"))
            stamp = datetime.now(UTC)
            try:
                previous = datetime.fromisoformat(str(s["updated_at"]).replace("Z", "+00:00"))
                if stamp <= previous:
                    # Keep the version strictly increasing even within one clock tick.
                    stamp = previous + timedelta(microseconds=1)
            except ValueError:
                pass
            updated["updated_at"] = stamp.isoformat(timespec="microseconds").replace("+00:00", "Z")
            self.sensors_by_id[sensor_id] = updated
            try:
                self._persist_state()
            except OSError:
                self.sensors_by_id[sensor_id] = s
                raise
            self.record_audit(actor_type=user["role"], actor_id=user["id"], action="sensor.update",
                              outcome="success", target_type="sensor", target_id=sensor_id,
                              details={"changed": sorted(fields), "enabled": updated["enabled"], "name": updated["name"]})
            return 200, self._sensor_view(updated)

    # ------------------------------------------------------------------ Audit
    def audit_list(self, params: dict):
        with self.lock:
            action = params.get("action", "").strip()
            outcome = params.get("outcome", "").strip()
            actor_id = params.get("actor_id", "").strip()
            limit = max(1, min(200, int(params.get("limit") or 25)))
            offset = max(0, int(params.get("offset") or 0))
            rows = []
            for item in self.audit_entries:
                if action and not (item["action"] == action or item["action"].startswith(action + ".")):
                    continue
                if outcome and item["outcome"] != outcome:
                    continue
                if actor_id and item["actor_id"] != actor_id:
                    continue
                rows.append(item)
            return {
                "items": rows[offset:offset + limit],
                "total": len(rows),
                "limit": limit,
                "offset": offset,
            }

    # ------------------------------------------------------------------ ML Summary
    def ml_health(self, models_count: int):
        return {
            "models": {"experimental": models_count, "validated": 0, "active": 0},
            "active_model": None,
            "operational_inference": "disabled",
            "operational_detail": "research_shadow_only",
            "host_windows": {},
            "drift": {},
            "limitations": {
                "en": [
                    "Local research models (UNSW-NB15, CICIDS2017 PortScan, DDoS Shadow Mode) run in offline/shadow research mode only.",
                    "The CTU-13 Botnet model is an offline research result only: it failed the cross-network test, is blocked and is not part of this runtime.",
                    "ML never automatically generates live production alerts or incidents.",
                ],
                "tr": [
                    "Yerel araştırma modelleri (UNSW-NB15, CICIDS2017 PortScan, DDoS Shadow Mode) yalnızca çevrimdışı/gölge araştırma modunda çalışır.",
                    "CTU-13 Botnet modeli yalnızca çevrimdışı bir araştırma sonucudur: ağlar arası testi geçemedi, engellidir ve bu çalışma ortamında yer almaz.",
                    "Makine öğrenmesi asla otomatik canlı üretim alarmı veya incident oluşturmaz.",
                ],
            },
            "research_inference_rows": 0,
            "abstained_rows": 0,
            "last_inference_at": None,
            "signals_from_ml": "not_implemented",
        }
