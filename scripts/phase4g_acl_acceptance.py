"""AğNöbet Phase 4G: Zeek staging ACL acceptance across one Windows user's elevated and normal token.

Three steps, each refusing to run in the wrong security context (no silent elevation, no token tricks):

  prepare  (elevated PowerShell)  A1 test_staging_acl.py; A2 analyze_offline with FAKE engines into a new,
                                  unique test profile under %LOCALAPPDATA%; N1 the legacy mkdtemp flow
                                  reproduced inside the same test profile.
  verify   (normal session)       A3 read zeek\\conn.log, ACL inheritance and trustee analysis; A4 no .staging-*
                                  left, no access for other accounts; N1 the legacy output must be unreadable.
  cleanup  (elevated PowerShell)  Removes only the marked test profile created by ``prepare``.
  status   (normal session)       Confirms the test profile is gone.

Phase 4G-R: the test profile root is created exactly like a new product profile, through
``secure_profile.ensure_profile`` (protected DACL: the user SID, SYSTEM, Administrators), and is judged against that
policy; everything below it must inherit exactly those three entries. No exception is made for any other trustee.

Nothing here starts Suricata, Zeek, WSL, Docker, dumpcap or any capture; no PCAP is written (A2's input is a
plain synthetic byte file that only gets hashed); no ACL is changed anywhere: every directory gets the ACL
Windows assigns on creation. Evidence written to the repository is sanitised: the user's SID becomes ``<user>``,
any other account SID ``<other-account>``, and paths are relative to ``<test-profile>``.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from ctypes import wintypes
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LIVE = REPO / "deploy" / "professional-live"
sys.path.insert(0, str(LIVE))
import secure_profile as sp  # noqa: E402

EVIDENCE_DIR = REPO / "docs" / "evidence" / "phase4g-zeek-acl"
PREFIX = "AgNobet-Phase4G-ACL-"
NAME_RE = re.compile(r"^AgNobet-Phase4G-ACL-[0-9a-f]{12}$")
MARKER = "phase4g-test-profile.json"
CONN_LOG = ('{"ts":0.0,"uid":"Cphase4g000000","id.orig_h":"127.0.0.1","id.orig_p":40000,"id.resp_h":"127.0.0.1",'
            '"id.resp_p":8080,"proto":"tcp","note":"synthetic fake-engine output, phase 4G"}\n')
SYNTHETIC_INPUT = b"AgNobet phase 4G synthetic engine input. Not a capture, not a PCAP.\n"
IL = {"S-1-16-4096": "low", "S-1-16-8192": "medium", "S-1-16-12288": "high", "S-1-16-16384": "system"}
ALLOWED_TRUSTEES = {"<user>", "SY", "BA"}
CAPABILITY_RE = re.compile(r"^S-1-15-[23]-[\d-]+$")   # reported if seen; never accepted (Phase 4G-R)
BROAD = {"WD": "Everyone", "AU": "Authenticated Users", "BU": "Users", "BG": "Guests", "AN": "Anonymous",
         "IU": "Interactive", "NU": "Network", "S-1-5-32-545": "Users", "S-1-1-0": "Everyone",
         "S-1-5-11": "Authenticated Users"}

adv = ctypes.WinDLL("advapi32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.GetCurrentProcess.restype = wintypes.HANDLE
k32.LocalFree.argtypes = [ctypes.c_void_p]
k32.CloseHandle.argtypes = [wintypes.HANDLE]
adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
adv.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                    ctypes.POINTER(wintypes.DWORD)]
adv.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
adv.ConvertStringSidToSidW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
adv.CheckTokenMembership.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL)]
adv.GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, ctypes.c_void_p,
                                      ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                      ctypes.POINTER(ctypes.c_void_p)]
adv.GetEffectiveRightsFromAclW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
adv.LookupAccountNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD),
                                   wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)]
adv.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR), ctypes.POINTER(wintypes.DWORD)]


# ------------------------------------------------------------------ security context

def _token_info(handle, cls):
    need = wintypes.DWORD()
    adv.GetTokenInformation(handle, cls, None, 0, ctypes.byref(need))
    buf = ctypes.create_string_buffer(need.value)
    if not adv.GetTokenInformation(handle, cls, buf, need, ctypes.byref(need)):
        raise ctypes.WinError(ctypes.get_last_error())
    return buf


def _sid_string(psid) -> str:
    out = wintypes.LPWSTR()
    if not adv.ConvertSidToStringSidW(psid, ctypes.byref(out)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return out.value
    finally:
        k32.LocalFree(out)


def context() -> dict:
    """The current process token: user SID, UAC elevation, integrity level, Administrators enabled or deny-only."""
    handle = wintypes.HANDLE()
    if not adv.OpenProcessToken(k32.GetCurrentProcess(), 0x0008, ctypes.byref(handle)):  # TOKEN_QUERY
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        user_buf = _token_info(handle, 1)                    # TokenUser
        user = _sid_string(ctypes.cast(user_buf, ctypes.POINTER(ctypes.c_void_p))[0])
        elev_buf = _token_info(handle, 20)                   # TokenElevation
        elevated = bool(ctypes.cast(elev_buf, ctypes.POINTER(wintypes.DWORD))[0])
        il_buf = _token_info(handle, 25)                     # TokenIntegrityLevel
        integrity = _sid_string(ctypes.cast(il_buf, ctypes.POINTER(ctypes.c_void_p))[0])
    finally:
        k32.CloseHandle(handle)
    admins = ctypes.c_void_p()
    adv.ConvertStringSidToSidW("S-1-5-32-544", ctypes.byref(admins))
    member = wintypes.BOOL()
    adv.CheckTokenMembership(None, admins, ctypes.byref(member))
    k32.LocalFree(admins)
    return {"userSid": user, "elevated": elevated, "integrity": IL.get(integrity, integrity),
            "administratorsEnabled": bool(member.value)}


def public_context(ctx: dict) -> dict:
    return {k: v for k, v in ctx.items() if k != "userSid"} | {"user": "<user>"}


# ------------------------------------------------------------------ ACL reading (read-only)

def sddl(path: Path) -> str:
    """Owner and DACL of ``path`` as SDDL; raises PermissionError when the token may not read them."""
    psd = ctypes.c_void_p()
    rc = adv.GetNamedSecurityInfoW(str(path), 1, 0x1 | 0x4, None, None, None, None, ctypes.byref(psd))
    if rc == 5:
        raise PermissionError(5, "access denied reading security descriptor")
    if rc:
        raise OSError(rc, "GetNamedSecurityInfoW failed")
    try:
        out, size = wintypes.LPWSTR(), wintypes.DWORD()
        if not adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(psd, 1, 0x1 | 0x4, ctypes.byref(out),
                                                                        ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return out.value
        finally:
            k32.LocalFree(out)
    finally:
        k32.LocalFree(psd)


def sanitise(text: str, user_sid: str) -> str:
    text = text.replace(user_sid, "<user>")
    return re.sub(r"S-1-5-21-\d+-\d+-\d+-\d+", "<other-account>", text)


ACE_RE = re.compile(r"\(([^;()]*);([^;()]*);([^;()]*);([^;()]*);([^;()]*);([^;()]*)\)")


def parse(sd: str, user_sid: str) -> dict:
    sd = sanitise(sd, user_sid)
    owner = re.search(r"O:(.*?)(?=G:|D:|S:|$)", sd)
    dacl = re.search(r"D:([A-Z]*)", sd)
    aces = [{"type": m[1], "flags": m[2], "rights": m[3], "trustee": m[6]} for m in ACE_RE.finditer(sd)]
    return {"sddl": sd, "owner": owner.group(1) if owner else None,
            "protected": bool(dacl and "P" in dacl.group(1)), "aces": aces}


def grants_read(rights: str) -> bool:
    if rights.lower().startswith("0x"):
        mask = int(rights, 16)
        return bool(mask & 0x1 or mask & 0x80000000 or mask & 0x10000000)
    tokens = {rights[i:i + 2] for i in range(0, len(rights), 2)}
    return bool(tokens & {"FA", "FR", "GA", "GR", "CC"})


def effective(aces):
    """Access-granting ACEs (inherit-only ACEs grant nothing on this object)."""
    return [a for a in aces if "IO" not in _flags(a["flags"])]


def _flags(flags: str) -> set:
    return {flags[i:i + 2] for i in range(0, len(flags), 2)}


def judge(acl: dict, *, parent: dict | None = None) -> list[str]:
    """Problems with one object's ACL; empty means: inherited, unprotected, read for <user>, nobody else."""
    problems = []
    if acl["owner"] not in ALLOWED_TRUSTEES:
        problems.append(f"unexpected_owner:{BROAD.get(acl['owner'], acl['owner'])}")
    if acl["protected"]:
        problems.append("dacl_protected")
    for ace in acl["aces"]:
        if ace["type"] not in ("A", "D"):
            problems.append(f"unexpected_ace_type:{ace['type']}")
        if "ID" not in _flags(ace["flags"]):
            problems.append(f"explicit_ace:{ace['trustee']}")
        if ace["type"] == "A" and "IO" not in _flags(ace["flags"]) and ace["trustee"] not in ALLOWED_TRUSTEES:
            problems.append(f"unexpected_trustee:{BROAD.get(ace['trustee'], ace['trustee'])}")
    if not any(a["type"] == "A" and a["trustee"] == "<user>" and grants_read(a["rights"])
               for a in effective(acl["aces"])):
        problems.append("user_has_no_read_ace")
    if parent is not None:
        mine = {(a["type"], a["trustee"], a["rights"]) for a in effective(acl["aces"])}
        theirs = {(a["type"], a["trustee"], a["rights"]) for a in effective(parent["aces"])}
        if mine != theirs:
            problems.append("acl_differs_from_parent")
    return sorted(set(problems))


# ------------------------------------------------------------------ helpers

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def base_dir(args) -> Path:
    return Path(args.base) if args.base else Path(os.environ["LOCALAPPDATA"])


def test_profiles(base: Path) -> list[Path]:
    return sorted(p for p in base.glob(PREFIX + "*") if p.is_dir() and NAME_RE.match(p.name))


def rel(path: Path, root: Path) -> str:
    return "<test-profile>/" + path.relative_to(root).as_posix() if path != root else "<test-profile>"


def staging_leftovers(root: Path) -> tuple[list[str], list[str]]:
    found, unreadable = [], []
    for dirpath, dirnames, _ in os.walk(root, onerror=lambda e: unreadable.append(rel(Path(e.filename), root))):
        for d in dirnames:
            if d.startswith(".staging-"):
                found.append(rel(Path(dirpath) / d, root))
    return found, unreadable


def foreign_group_rights(root: Path, paths) -> dict:
    """Windows' own ACL evaluation (GetEffectiveRightsFromAcl) for the sandbox group behind Phase 4G's FAIL."""
    sid = _lookup("CodexSandboxUsers")
    if sid is None:
        return {}
    out = {}
    for path in paths:
        dacl, psd, psid = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        if adv.GetNamedSecurityInfoW(str(path), 1, 0x4, None, None, ctypes.byref(dacl), None, ctypes.byref(psd)):
            out[rel(path, root)] = -1
            continue
        adv.ConvertStringSidToSidW(sid, ctypes.byref(psid))
        mask = wintypes.DWORD()
        rc = adv.GetEffectiveRightsFromAclW(dacl, ctypes.byref(_Trustee(None, 0, 0, 0, psid)), ctypes.byref(mask))
        out[rel(path, root)] = mask.value if rc == 0 else -1
        k32.LocalFree(psid)
        k32.LocalFree(psd)
    return out


class _Trustee(ctypes.Structure):
    _fields_ = [("pMultipleTrustee", ctypes.c_void_p), ("op", ctypes.c_int), ("form", ctypes.c_int),
                ("type", ctypes.c_int), ("name", ctypes.c_void_p)]


def _lookup(name: str) -> str | None:
    sid = ctypes.create_string_buffer(68)
    size, dsize, use = wintypes.DWORD(68), wintypes.DWORD(256), wintypes.DWORD()
    domain = ctypes.create_unicode_buffer(256)
    if not adv.LookupAccountNameW(None, name, sid, ctypes.byref(size), domain, ctypes.byref(dsize), ctypes.byref(use)):
        return None
    return _sid_string(sid)


def refuse(reason: str, code: int = 2):
    print(json.dumps({"state": "BLOCKED", "reason": reason}, ensure_ascii=False))
    sys.exit(code)


def block_processes():
    """From here on no process may start (A2 must never reach a real engine)."""
    def blocked(*_a, **_k):
        raise RuntimeError("phase4g_process_blocked")
    subprocess.Popen = blocked          # type: ignore[assignment]
    os.system = blocked                 # type: ignore[assignment]


# ------------------------------------------------------------------ prepare (elevated)

def prepare(args):
    ctx = context()
    if not args.self_test and not (ctx["elevated"] and ctx["administratorsEnabled"]):
        refuse("prepare_requires_elevated_powershell")
    base = base_dir(args)
    if test_profiles(base):
        refuse("previous_phase4g_test_profile_exists_run_cleanup_first")
    before = {p.name for p in base.iterdir()}
    test_id = uuid.uuid4().hex[:12]
    root = base / f"{PREFIX}{test_id}"
    if root.exists():
        refuse("test_profile_name_collision")
    created = sp.ensure_profile(root)               # the product's own secure-profile creation (Phase 4G-R)
    if not (created.get("created") and created.get("state") == "secure"):
        refuse(f"secure_profile_not_created:{created.get('state')}")
    (root / MARKER).write_text(json.dumps({"phase": "4G", "testId": test_id, "created": now()}), encoding="utf-8")
    ev = {"phase": "4G", "step": "prepare", "selfTest": bool(args.self_test), "testId": test_id, "started": now(),
          "context": ctx, "pythonVersion": sys.version.split()[0], "secureProfile": created,
          "rootAcl": sddl(root)}

    # A1: the staging ACL tests, with pytest's temp dir inside the test profile (removed by cleanup).
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    cmd = [sys.executable, "-B", "-m", "pytest", "-q", "-rA", "-p", "no:cacheprovider",
           "--basetemp", str(root / "a1-pytest"), "test_staging_acl.py", "test_secure_profile.py"]
    run = subprocess.run(cmd, cwd=LIVE, capture_output=True, text=True, timeout=300, env=env, check=False)
    lines = run.stdout.splitlines()
    ev["A1"] = {"returncode": run.returncode, "summary": lines[-1] if lines else run.stderr[-300:],
                "tests": [ln.split(" - ")[0] for ln in lines if ln.startswith(("PASSED", "FAILED", "SKIPPED", "ERROR"))]}

    block_processes()
    import ids_engines as ie      # noqa: PLC0415
    import native_suricata as ns  # noqa: PLC0415

    # A2: analyze_offline with fake engines; no PCAP, no engine, no capture.
    inp = root / "input" / "synthetic-input.bin"
    inp.parent.mkdir()
    inp.write_bytes(SYNTHETIC_INPUT)
    runs = root / "runs"

    def fake_zeek(_pcap, dest, _state):
        dest.mkdir(parents=True)
        (dest / "conn.log").write_text(CONN_LOG, encoding="utf-8")
        return {"version": "9.0.2", "status": "succeeded", "platform": "fake-engine-phase4g"}

    def fake_suricata(pcap, runs_dir, **kw):
        run_dir = Path(runs_dir) / f"phase4g-{test_id}"
        (run_dir / "suricata").mkdir(parents=True)
        (run_dir / "suricata" / "eve.json").write_text("", encoding="utf-8")
        manifest = {"run_id": f"phase4g-{test_id}", "origin": kw.get("origin"),
                    "pcap": {"sha256": sha256(Path(pcap))},
                    "engines": {"suricata": {"status": "succeeded", "version": ns.EXPECTED_VERSION,
                                             "platform": "fake-engine-phase4g"}}}
        (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return run_dir

    out = ie.analyze_offline(inp, runs, origin="lab_simulation", classification="lab_fixture",
                             suricata=fake_suricata, zeek=fake_zeek, zeek_state={"state": "ready"})
    run_dir = Path(out["run_dir"])
    zeek = run_dir / "zeek"
    leftovers, _ = staging_leftovers(root)
    ev["A2"] = {"runDir": rel(run_dir, root), "connLog": rel(zeek / "conn.log", root),
                "connLogSha256": sha256(zeek / "conn.log"), "engines": out["engines"], "stagingLeftovers": leftovers,
                "acl": {rel(p, root): sddl(p) for p in (root, runs, run_dir, run_dir / "suricata", zeek,
                                                       zeek / "conn.log")}}

    # N1: the pre-4D flow: stage in mkdtemp (0o700 -> protected DACL), move zeek into a run, drop the temp dir.
    legacy_tmp = Path(tempfile.mkdtemp(prefix="legacy-mkdtemp-", dir=root))
    legacy_tmp_acl = sddl(legacy_tmp)
    (legacy_tmp / "zeek").mkdir()
    (legacy_tmp / "zeek" / "conn.log").write_text(CONN_LOG, encoding="utf-8")
    legacy_run = root / "runs-legacy" / "legacy-run"
    legacy_run.mkdir(parents=True)
    shutil.move(str(legacy_tmp / "zeek"), str(legacy_run / "zeek"))
    legacy_tmp.rmdir()
    ev["N1"] = {"connLog": rel(legacy_run / "zeek" / "conn.log", root),
                "acl": {"<test-profile>/legacy-mkdtemp-*": legacy_tmp_acl,
                        rel(legacy_run, root): sddl(legacy_run),
                        rel(legacy_run / "zeek", root): sddl(legacy_run / "zeek"),
                        rel(legacy_run / "zeek" / "conn.log", root): sddl(legacy_run / "zeek" / "conn.log")}}

    ev["newEntriesInBase"] = sorted({p.name for p in base.iterdir()} - before)
    ev["finished"] = now()
    (root / "phase4g-prepare.json").write_text(json.dumps(ev, indent=2), encoding="utf-8")
    print(json.dumps({"state": "PREPARED", "testProfile": "<LOCALAPPDATA>/" + root.name,
                      "A1": ev["A1"]["summary"], "A2_stagingLeftovers": leftovers,
                      "context": public_context(ctx), "next": "run 'verify' in the NORMAL (non-elevated) session"},
                     indent=2))


# ------------------------------------------------------------------ verify (normal)

def verdict(ok: bool | None) -> str:
    return "NOT VERIFIED" if ok is None else ("PASS" if ok else "FAIL")


def verify(args):
    ctx = context()
    if not args.self_test and (ctx["elevated"] or ctx["administratorsEnabled"]):
        refuse("verify_requires_the_normal_non_elevated_session")
    roots = test_profiles(base_dir(args))
    if len(roots) != 1:
        refuse(f"expected_exactly_one_test_profile_found_{len(roots)}")
    root = roots[0]
    prep = json.loads((root / "phase4g-prepare.json").read_text(encoding="utf-8"))
    user = ctx["userSid"]
    same_user = prep["context"]["userSid"] == user
    elevated_prep = prep["context"]["elevated"] and prep["context"]["administratorsEnabled"]
    res = {"phase": "4G", "step": "verify", "selfTest": bool(args.self_test), "testId": prep["testId"],
           "verified": now(), "prepareContext": public_context(prep["context"]),
           "verifyContext": public_context(ctx), "sameUserAcrossContexts": same_user}

    # A1
    a1 = prep["A1"]
    staging = [x for x in a1["tests"] if "test_staging_acl.py::" in x]
    a1_ok = (a1["returncode"] == 0 and "failed" not in a1["summary"] and "error" not in a1["summary"]
             and len(staging) == 4 and all(x.startswith("PASSED") for x in staging)
             and any(x.startswith("PASSED") and "test_secure_profile.py::" in x for x in a1["tests"]))
    res["A1"] = {"verdict": verdict(a1_ok if elevated_prep else None), "summary": a1["summary"], "tests": a1["tests"]}

    # A2
    a2 = prep["A2"]
    a2_ok = (not a2["stagingLeftovers"] and a2["engines"].get("zeek", {}).get("status") == "succeeded")
    res["A2"] = {"verdict": verdict(a2_ok if elevated_prep else None), "runDir": a2["runDir"],
                 "engines": a2["engines"], "stagingLeftovers": a2["stagingLeftovers"],
                 "elevatedAcl": {k: parse(v, user) for k, v in a2["acl"].items()}}

    # A3: real read from this (normal) token, plus inheritance / trustee analysis from this token.
    run_dir = root / a2["runDir"].removeprefix("<test-profile>/")
    zeek, conn = run_dir / "zeek", run_dir / "zeek" / "conn.log"
    try:
        content_ok = sha256(conn) == a2["connLogSha256"]
        listed = sorted(os.listdir(zeek))
        read_error = None
    except OSError as exc:
        content_ok, listed, read_error = False, None, type(exc).__name__
    root_acl = parse(sddl(root), user)
    root_problems = sp.judge_root(sp.parse_sddl(sddl(root)), user)
    acls = {"profile": root_acl}
    problems = {}
    for name, path, parent in (("runDir", run_dir, root), ("zeekDir", zeek, run_dir), ("connLog", conn, zeek)):
        acl = parse(sddl(path), user)
        parent_acl = parse(sddl(parent), user)
        acls[name] = acl
        # a file inherits the parent's object-inherit ACEs; compare trustee/rights on effective ACEs
        problems[name] = judge(acl, parent=parent_acl if path.is_dir() else None)
    a3_ok = content_ok and not any(problems.values()) and not root_problems
    res["A3"] = {"verdict": verdict(a3_ok if (same_user and elevated_prep) else None),
                 "readConnLog": content_ok, "readError": read_error, "zeekListing": listed,
                 "problems": problems, "profileRootPolicyProblems": root_problems, "acl": acls}

    # A4: no staging leftovers; no allow ACE for any account but <user>, SYSTEM, Administrators.
    leftovers, unreadable = staging_leftovers(root)
    granted = {a["trustee"] for acl in acls.values() for a in effective(acl["aces"]) if a["type"] == "A"}
    capabilities = sorted(t for t in granted if CAPABILITY_RE.match(t))
    others = sorted(granted - ALLOWED_TRUSTEES - set(capabilities))
    foreign = foreign_group_rights(root, [zeek, conn])
    a4_ok = not leftovers and not others and not capabilities and all(v == 0 for v in foreign.values())
    res["A4"] = {"verdict": verdict(a4_ok if elevated_prep else None), "stagingLeftovers": leftovers,
                 "unreadableDuringWalk": unreadable, "otherTrustees": [BROAD.get(t, t) for t in others],
                 "appContainerCapabilities": capabilities, "foreignSandboxGroupRights": foreign}

    # N1: legacy output must be unreadable from the normal token, and the checker must not pass its ACL.
    n1 = prep["N1"]
    legacy = root / n1["connLog"].removeprefix("<test-profile>/")
    try:
        legacy.read_bytes()
        legacy_read = "readable"
    except PermissionError:
        legacy_read = "access_denied"
    except OSError as exc:
        legacy_read = type(exc).__name__
    try:
        sddl(legacy.parent)
        legacy_sd = "readable"
    except PermissionError:
        legacy_sd = "access_denied"
    recorded = {k: parse(v, user) for k, v in n1["acl"].items()}
    checker = {k: judge(v) for k, v in recorded.items()}
    reproduced = legacy_read == "access_denied"
    res["N1"] = {"verdict": verdict(reproduced and all(checker[k] for k in checker if k.endswith(("zeek", "conn.log")))
                                    if elevated_prep else None),
                 "legacyConnLogFromNormalToken": legacy_read, "legacyZeekSecurityDescriptor": legacy_sd,
                 "checkerProblemsOnLegacyAcl": checker, "elevatedAcl": recorded}
    res["accepted"] = (not args.self_test and elevated_prep and same_user
                       and all(res[k]["verdict"] == "PASS" for k in ("A1", "A2", "A3", "A4", "N1")))
    out = json.dumps(res, indent=2, ensure_ascii=False)
    assert user not in out
    (root / "phase4g-verify.json").write_text(out, encoding="utf-8")
    if not args.self_test:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        # One file per test run: a later run never overwrites an earlier result (FAIL or PASS).
        target = EVIDENCE_DIR / f"acl-evidence-{prep['testId']}.json"
        if target.exists():
            refuse("evidence_for_this_test_run_already_recorded")
        target.write_text(out, encoding="utf-8")
    print(json.dumps({k: (res[k]["verdict"] if isinstance(res.get(k), dict) and "verdict" in res[k] else res[k])
                      for k in ("A1", "A2", "A3", "A4", "N1", "sameUserAcrossContexts", "accepted")}, indent=2))


# ------------------------------------------------------------------ cleanup (elevated) / status (normal)

def cleanup(args):
    ctx = context()
    if not args.self_test and not (ctx["elevated"] and ctx["administratorsEnabled"]):
        refuse("cleanup_requires_elevated_powershell (the legacy N1 output is readable only by Administrators)")
    base = base_dir(args)
    removed, errors = [], []
    for root in test_profiles(base):
        try:
            marker = json.loads((root / MARKER).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            errors.append({"profile": root.name, "error": "marker_missing_not_removed"})
            continue
        if marker.get("phase") != "4G" or root.name != PREFIX + marker.get("testId", ""):
            errors.append({"profile": root.name, "error": "marker_mismatch_not_removed"})
            continue
        failures = []
        shutil.rmtree(root, onexc=lambda _f, p, e, out=failures: out.append(f"{Path(p).name}:{type(e).__name__}"))
        (errors if root.exists() else removed).append(
            {"profile": root.name, "failures": failures} if root.exists() else root.name)
    record = {"phase": "4G", "step": "cleanup", "selfTest": bool(args.self_test), "at": now(),
              "context": public_context(ctx), "removed": removed, "errors": errors,
              "remaining": [p.name for p in test_profiles(base)]}
    if not args.self_test:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        name = "-".join(r.removeprefix(PREFIX) for r in removed) or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        (EVIDENCE_DIR / f"cleanup-evidence-{name}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))


def status(args):
    remaining = [p.name for p in test_profiles(base_dir(args))]
    print(json.dumps({"remainingTestProfiles": remaining, "context": public_context(context())}, indent=2))


def main(argv=None):
    if sys.platform != "win32":
        refuse("windows_only")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=("prepare", "verify", "cleanup", "status"))
    parser.add_argument("--self-test", action="store_true",
                        help="dry run in any context under --base; never an acceptance result")
    parser.add_argument("--base", help="test base directory (self-test only; default %%LOCALAPPDATA%%)")
    args = parser.parse_args(argv)
    if args.base and not args.self_test:
        refuse("--base is for --self-test only")
    {"prepare": prepare, "verify": verify, "cleanup": cleanup, "status": status}[args.step](args)


if __name__ == "__main__":
    main()
