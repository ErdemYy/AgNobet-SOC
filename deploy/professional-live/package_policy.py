"""Fail-closed content policy for the Windows package (Phase 4F).

``audit(stage_dir)`` walks every entry of a staged package *before* the manifest is written and the archive is
created. It refuses the package (``PackagePolicyError`` listing every violation) when it finds:

* a symlink, junction or other reparse point (files and directories), an unsafe or case-colliding path;
* a file that belongs to a local profile or a lab session (consents, attestations, SOC state, audit log, spool,
  ledger, lab_live runs, staging directories, acceptance profiles, replay key), developer state (.git, .claude,
  .venv, __pycache__), evidence (docs/evidence, candidate rules) or a private key / certificate / disk image;
* a packet capture (by extension *or* by magic bytes) that is not one of the pinned recordings at its pinned path;
* an engine configuration file that is not on the allowlist, is not canonical LF UTF-8 without BOM, or does not
  match its pin (the live Suricata rules keep ``native_suricata.RULES_SHA256``);
* in text files: the build user's profile or repository path, a high-confidence secret (PEM private key, cloud or
  chat tokens, BitLocker recovery key layout) and, in AgNobet's own files, any ``X:\\Users\\<name>`` path or a
  personal e-mail address.

Third-party payloads (embedded Python, Node, node_modules) are allowed: they are scanned for secrets and the build
user's paths only, so their licences and binaries are not blocked by generic patterns.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath

POLICY_VERSION = "agnobet-package-policy-v1"

# Pinned recordings that may ship as PCAP, each only at its own path.
ALLOWED_PCAPS = {
    "app/fixtures/agnobet-lab-fixture.pcap": "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c",
    # Phase 4I-R (B3): the project's own synthetic detection scenarios (agnobet_detector.scenario.write_scenarios).
    "app/fixtures/agnobet-detection-scenarios.pcap": "30fd99cb5954f08422041f44e372a852fb66c9eda243a432e78a2060a2439ed5",
}
# CIC-IDS2017 excerpts (Phase 4J-R): the publisher asks for a citation and states no redistribution terms (checked
# 2026-12-12), so these bytes never ship, under any path, name or extension. Matched by exact size and SHA-256.
WITHHELD_PCAPS = {
    "6c529ee4a0e8994ae81399dfb512fc0cab955f12fd5fae77e7c4201cf26c3e84": ("cicids2017-portscan", 146412),
    "8fa08805822298763fb07480c454f75cb08f65715cdd89ece6a5a441c7f3acf4": ("cicids2017-dos", 27574),
    "c9890ffa24ffe7e19416d174db556947e86eb69ad957011de0ae589534e7d974": ("cicids2017-ddos", 1224534),
}
WITHHELD_SIZES = frozenset(size for _, size in WITHHELD_PCAPS.values())
PCAP_MAGIC = (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d", b"\x0a\x0d\x0d\x0a")
PCAP_SUFFIXES = (".pcap", ".pcapng", ".cap", ".pcap.gz", ".pcapng.gz")

# Recorded engine runs that may ship (synthetic lab recordings, see demo_studio.RECORDINGS).
ALLOWED_IDS_RUNS = frozenset({"ed147e2d03dc43b58c31e93847e42f47", "596049a42fd34173b3c3377437254190"})
# The only archive inside the package: the embedded Python standard library.
ALLOWED_ARCHIVES = frozenset({"app/python/python312.zip"})

DENY_SUFFIXES = (".key", ".pem", ".pfx", ".p12", ".kdbx", ".ppk", ".vhd", ".vhdx", ".ova", ".tar", ".tgz",
                 ".7z", ".rar", ".zip", ".jsonl")
DENY_NAMES = frozenset({
    "capture-consents.json", "pcap-spool-consents.json", "pcap-spool-ledger.jsonl", "soc-state.json",
    "audit-log.json", "live-alerts.json", "live-ids-replay.key", "model-evidence.json",
    "disk-encryption-attestation.json", "lab-isolation-attestation.json", "lab-source-tests-attestation.json",
    "attempt1-results.json", "id_rsa", "id_ed25519", ".npmrc", ".pypirc", ".netrc", "credentials.json",
})
DENY_NAME_PATTERNS = (
    re.compile(r"^\.env($|\.)"), re.compile(r"^soc-state\..+\.json$"), re.compile(r"attestation[^/]*\.json$"),
    re.compile(r"consents?\.json$"), re.compile(r"\.(bak|orig|swp)$"),
)
# Directory names refused anywhere in the tree.
DENY_DIRS = frozenset({".git", ".claude", ".venv", "__pycache__", "pcap-spool", "lab_live_runs", "engine_runs",
                       "candidates", "phase4d-suricata-candidate", "graphify-out"})
DENY_DIR_PATTERNS = (re.compile(r"^\.staging-"), re.compile(r"^phase4c-liveacceptance-"),
                     re.compile(r"^agnobet-(real-engine|scan-candidate|suricata-t)-"))
# Profile directories refused at the top of the runtime (they never belong to an installation).
DENY_APP_DIRS = frozenset({"validation", "evidence", "profile", "data"})

# Engine configuration copied next to the runtime: allowlisted, canonical LF, pinned where a pin exists.
ENGINE_CONFIG_FILES = (
    "suricata-windows/agnobet-windows-offline.yaml", "suricata-windows/classification.config",
    "suricata-windows/reference.config", "suricata-windows/threshold.config",
    "suricata/rules/agnobet-fixture.rules", "zeek/agnobet.zeek", "zeek-wsl/sandbox.sh", "zeek-wsl/wsl.conf",
)

TEXT_SUFFIXES = frozenset({".py", ".js", ".mjs", ".cjs", ".json", ".md", ".txt", ".html", ".htm", ".css", ".yaml",
                           ".yml", ".cmd", ".bat", ".ps1", ".log", ".rules", ".config", ".zeek", ".sh", ".conf",
                           ".ts", ".map", ".csv", ".xml", ".toml", ".cfg", ".ini", ".pth", ".svg", ".rsc"})
MAX_SCAN_BYTES = 16 * 1024 * 1024
THIRD_PARTY_PREFIXES = ("app/python/", "app/node/", "app/web/node_modules/")

SECRET_PATTERNS = (
    ("private_key", re.compile(rb"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----")),
    ("aws_access_key", re.compile(rb"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(rb"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{60,}")),
    ("slack_token", re.compile(rb"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("anthropic_key", re.compile(rb"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("openai_key", re.compile(rb"\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b")),
    ("bitlocker_recovery_key", re.compile(rb"(?<![\d-])\d{6}(?:-\d{6}){7}(?![\d-])")),
)
# AgNobet's own files: any personal Windows profile path or e-mail address.
OWN_USER_PATH = re.compile(rb"(?i)\b[a-z]:(?:\\\\|\\|/)+users(?:\\\\|\\|/)+(?!public\b|default\b|<|%|\{)[^\\/\"'\s<>:]+")
OWN_EMAIL = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
EMAIL_ALLOWED_DOMAINS = (b"example.com", b"example.org", b"example.net", b"agnobet.local", b"localhost",
                         b"anthropic.com", b"users.noreply.github.com")

REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


class PackagePolicyError(ValueError):
    def __init__(self, violations):
        self.violations = list(violations)
        super().__init__(f"package policy refused {len(self.violations)} item(s): "
                         + "; ".join(f"{v['code']}:{v['path']}" for v in self.violations[:10]))


def safe_name(name: str) -> PurePosixPath:
    """A relative POSIX path that is also a safe Windows path (no drive, no traversal, no reserved names)."""
    path = PurePosixPath(name)
    if path.is_absolute() or name != path.as_posix() or not path.parts or any(
        part in {".", ".."} or PureWindowsPath(part).is_reserved() or part.endswith((".", " "))
        or any(c in '\\:<>|?*"\x00' for c in part) for part in path.parts
    ):
        raise ValueError(f"Unsafe bundle path: {name}")
    return path


def sha256(path: Path) -> str:
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def canonical_text_problem(data: bytes) -> str | None:
    """None when ``data`` is canonical: UTF-8 without BOM, LF line endings only (no CR at all)."""
    if data.startswith(b"\xef\xbb\xbf"):
        return "bom"
    if b"\r" in data:
        return "crlf" if b"\r\n" in data else "cr"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return "not_utf8"
    return None


def engine_pins() -> dict[str, str]:
    """Pins that already guard the engines at run time; the package must carry exactly these bytes."""
    import native_suricata as ns

    pins = {f"suricata-windows/{name}": sha for name, sha in ns.PROFILE_PINS.items()}
    pins["suricata/rules/agnobet-fixture.rules"] = ns.RULES_SHA256
    return pins


def check_engine_config(sensors_root: Path, files=ENGINE_CONFIG_FILES, pins=None) -> list[dict]:
    """Violations of the engine configuration under ``sensors_root`` (a repo ``sensors`` dir or ``app/sensors``)."""
    pins = engine_pins() if pins is None else pins
    out = []
    for rel in files:
        path = Path(sensors_root) / rel
        if not path.is_file():
            out.append({"code": "engine_config_missing", "path": rel})
            continue
        data = path.read_bytes()
        problem = canonical_text_problem(data)
        if problem:
            out.append({"code": f"engine_config_{problem}", "path": rel})
        expected = pins.get(rel)
        if expected and hashlib.sha256(data).hexdigest() != expected:
            out.append({"code": "engine_config_pin_mismatch", "path": rel})
    return out


def _user_markers() -> list[bytes]:
    """The build machine's own profile and repository paths, in every spelling a file could carry them."""
    raw = {os.environ.get("USERPROFILE"), os.environ.get("HOME"), os.environ.get("LOCALAPPDATA"),
           str(Path(__file__).resolve().parents[2])}
    out = set()
    for raw_value in filter(None, raw):
        value = raw_value.rstrip("\\/")
        if len(value) < 6:
            continue
        for form in (value, value.replace("\\", "/"), value.replace("\\", "\\\\")):
            out.add(form.lower().encode("utf-8"))
    return sorted(out)


def _is_text(rel: str, head: bytes) -> bool:
    return PurePosixPath(rel).suffix.lower() in TEXT_SUFFIXES or b"\x00" not in head[:8192]


def _email_violation(data: bytes) -> bool:
    for match in OWN_EMAIL.finditer(data):
        domain = match.group(0).rsplit(b"@", 1)[1].lower()
        if not domain.endswith(EMAIL_ALLOWED_DOMAINS) and not domain.endswith((b".png", b".svg", b".js")):
            return True
    return False


def _reparse(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE)


def audit(stage_dir: Path, *, user_markers=None, sensors_pins=None) -> dict:
    """Inspect every entry under ``stage_dir``. Returns a summary; raises ``PackagePolicyError`` on any violation."""
    root = Path(stage_dir)
    markers = _user_markers() if user_markers is None else [m.lower() for m in user_markers]
    violations, seen, files, total, pcaps = [], {}, 0, 0, []

    def flag(code, rel):
        violations.append({"code": code, "path": rel})

    for current, dirs, names in os.walk(root, followlinks=False):
        here = Path(current)
        for d in list(dirs):
            rel = (here / d).relative_to(root).as_posix()
            low = d.casefold()
            if _reparse(here / d):
                flag("reparse_point", rel)
                dirs.remove(d)
            elif (low in DENY_DIRS or any(p.search(low) for p in DENY_DIR_PATTERNS)
                  or (rel.casefold().startswith("app/") and rel.count("/") == 1 and low in DENY_APP_DIRS)
                  or rel.casefold().startswith(("docs/evidence", "app/docs/evidence"))):
                flag("denied_directory", rel)
                dirs.remove(d)
            elif rel.casefold().startswith("app/ids_runs/") and rel.count("/") == 2 and low not in ALLOWED_IDS_RUNS:
                flag("unlisted_ids_run", rel)
                dirs.remove(d)
        for name in names:
            path = here / name
            rel = path.relative_to(root).as_posix()
            low, lrel = name.casefold(), rel.casefold()
            try:
                safe_name(rel)
            except ValueError:
                flag("unsafe_path", rel)
                continue
            if lrel in seen:
                flag("path_collision", rel)
            seen[lrel] = rel
            if _reparse(path):
                flag("reparse_point", rel)
                continue
            files += 1
            size = path.stat().st_size
            total += size
            if size in WITHHELD_SIZES and sha256(path) in WITHHELD_PCAPS:
                flag("pcap_redistribution_withheld", rel)
                continue
            with path.open("rb") as stream:
                head = stream.read(8192)
            is_pcap = low.endswith(PCAP_SUFFIXES) or head[:4] in PCAP_MAGIC
            if is_pcap:
                expected = ALLOWED_PCAPS.get(rel)
                if expected is None:
                    flag("pcap_not_allowlisted", rel)
                elif sha256(path) != expected:
                    flag("pcap_pin_mismatch", rel)
                else:
                    pcaps.append(rel)
                continue
            if low in DENY_NAMES or any(p.search(low) for p in DENY_NAME_PATTERNS):
                flag("denied_file", rel)
                continue
            if low.endswith(DENY_SUFFIXES) and rel not in ALLOWED_ARCHIVES:
                flag("denied_file_type", rel)
                continue
            if not _is_text(rel, head) or size > MAX_SCAN_BYTES:
                continue
            data = path.read_bytes()
            folded = data.lower()
            if any(m in folded for m in markers):
                flag("build_user_path", rel)
            for code, pattern in SECRET_PATTERNS:
                if pattern.search(data):
                    flag(f"secret_{code}", rel)
            if not lrel.startswith(THIRD_PARTY_PREFIXES):
                if OWN_USER_PATH.search(data):
                    flag("user_profile_path", rel)
                if _email_violation(data):
                    flag("personal_email", rel)

    sensors = root / "app" / "sensors"
    if sensors.is_dir():
        listed = {f"app/sensors/{rel}" for rel in ENGINE_CONFIG_FILES}
        for path in sensors.rglob("*"):
            if path.is_file() and path.relative_to(root).as_posix() not in listed:
                flag("engine_config_unlisted", path.relative_to(root).as_posix())
        for v in check_engine_config(sensors, pins=sensors_pins):
            flag(v["code"], "app/sensors/" + v["path"])

    if violations:
        raise PackagePolicyError(violations)
    return {"policy": POLICY_VERSION, "files": files, "bytes": total, "pcaps": sorted(pcaps)}


__all__ = [
    "ALLOWED_PCAPS",
    "WITHHELD_PCAPS",
    "ENGINE_CONFIG_FILES",
    "POLICY_VERSION",
    "PackagePolicyError",
    "audit",
    "canonical_text_problem",
    "check_engine_config",
    "safe_name",
]
