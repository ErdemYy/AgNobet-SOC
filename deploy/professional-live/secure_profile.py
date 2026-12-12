"""Private AğNöbet profile root with an explicit, protected DACL (Phase 4G-R).

Root cause (Phase 4G): a profile created with ``mkdir`` inherits whatever its parent grants. On this machine
``Documents``, ``%LOCALAPPDATA%`` children and ``Temp`` carry ACEs of another product's sandbox group, so engine
evidence written into the profile became readable by those local accounts.

A *new* profile root is therefore created in one system call (``CreateDirectoryW`` with a security descriptor)
with a protected DACL, so there is never a moment in which the directory exists with inherited or empty
permissions:

* the current token's user SID: Modify (``0x1301bf``) -- read, write, create, delete; no WRITE_DAC/WRITE_OWNER
  ACE (as owner the user keeps the implicit right to read and repair the DACL);
* ``S-1-5-18`` SYSTEM and ``S-1-5-32-544`` BUILTIN\\Administrators: Full Control, for system operation and recovery;
* every ACE ``OICI``: everything below the root inherits exactly these three entries;
* owner: the user SID, also when the profile is created from an elevated token of the same user, so the person's
  normal session owns and can always open its profile.

SIDs come from the process token, never from user names. The DACL is read back after creation; anything else
removes the new (empty) directory and raises ``ProfileSecurityError``: fail-closed.

An *existing* profile is never modified: it is only assessed, read-only. Migrating an older profile is a
separate, backed-up step that needs the person's explicit approval.
"""

from __future__ import annotations

import ctypes
import os
import re
import stat
import sys
from pathlib import Path

POLICY = "agnobet-secure-profile-v1"
USER_RIGHTS = 0x1301BF          # Modify
FULL = 0x1F01FF                 # FILE_ALL_ACCESS
SYSTEM_SID = "S-1-5-18"
ADMINS_SID = "S-1-5-32-544"
ALIASES = {"SY": SYSTEM_SID, "BA": ADMINS_SID, "WD": "S-1-1-0", "AU": "S-1-5-11", "BU": "S-1-5-32-545",
           "BG": "S-1-5-32-546", "AN": "S-1-5-7", "IU": "S-1-5-4", "NU": "S-1-5-2", "OW": "S-1-3-4",
           "CO": "S-1-3-0", "CG": "S-1-3-1"}
RIGHTS = {"FA": FULL, "FR": 0x120089, "FW": 0x120116, "FX": 0x1200A0, "GA": 0x10000000, "GR": 0x80000000,
          "GW": 0x40000000, "GX": 0x20000000}
BROAD = {"S-1-1-0": "everyone", "S-1-5-11": "authenticated_users", "S-1-5-32-545": "users",
         "S-1-5-32-546": "guests", "S-1-5-7": "anonymous", "S-1-5-4": "interactive", "S-1-5-2": "network"}
ACE_RE = re.compile(r"\(([^;()]*);([^;()]*);([^;()]*);([^;()]*);([^;()]*);([^;()]*)\)")


class ProfileSecurityError(OSError):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


def expected_sddl(user_sid: str) -> str:
    return (f"O:{user_sid}D:P(A;OICI;0x{USER_RIGHTS:x};;;{user_sid})(A;OICI;FA;;;{SYSTEM_SID})"
            f"(A;OICI;FA;;;{ADMINS_SID})")


def _flags(text: str) -> frozenset:
    return frozenset(text[i:i + 2] for i in range(0, len(text), 2))


def _mask(text: str) -> int:
    if text.lower().startswith("0x"):
        return int(text, 16)
    return sum(RIGHTS.get(text[i:i + 2], 0) for i in range(0, len(text), 2))


def parse_sddl(sd: str) -> dict:
    owner = re.search(r"O:(.*?)(?=G:|D:|S:|$)", sd)
    dacl = re.search(r"D:([A-Z]*)", sd)
    aces = [{"type": m[1], "flags": _flags(m[2]), "mask": _mask(m[3]), "sid": ALIASES.get(m[6], m[6])}
            for m in ACE_RE.finditer(sd)]
    owner_sid = owner.group(1) if owner else None
    return {"owner": ALIASES.get(owner_sid, owner_sid), "protected": bool(dacl and "P" in dacl.group(1)),
            "aces": aces}


def classify(sid: str, user_sid: str) -> str:
    """A privacy-safe class for a trustee; account SIDs are never returned."""
    if sid == user_sid:
        return "user"
    if sid in (SYSTEM_SID, ADMINS_SID):
        return {SYSTEM_SID: "system", ADMINS_SID: "administrators"}[sid]
    if sid in BROAD:
        return BROAD[sid]
    if sid.startswith("S-1-15-"):
        return "appcontainer"
    if sid.startswith("S-1-5-21-"):
        return "other_account_or_group"
    return "other_principal"


def judge_root(parsed: dict, user_sid: str) -> list[str]:
    """Problems of a profile root against the policy; empty means exactly the secure profile DACL."""
    problems = set()
    if parsed["owner"] not in (user_sid, ADMINS_SID):
        problems.add(f"owner_{classify(parsed['owner'] or '', user_sid)}")
    if not parsed["protected"]:
        problems.add("dacl_inherits_from_parent")
    allowed = {user_sid, SYSTEM_SID, ADMINS_SID}
    for ace in parsed["aces"]:
        if ace["sid"] not in allowed:
            problems.add(f"unexpected_ace_{classify(ace['sid'], user_sid)}")
    present = {a["sid"] for a in parsed["aces"]}
    for sid in sorted(allowed - present):
        problems.add(f"missing_ace_{classify(sid, user_sid)}")
    expected = {("A", frozenset({"OI", "CI"}), USER_RIGHTS, user_sid), ("A", frozenset({"OI", "CI"}), FULL, SYSTEM_SID),
                ("A", frozenset({"OI", "CI"}), FULL, ADMINS_SID)}
    if parsed["protected"] and {(a["type"], a["flags"], a["mask"], a["sid"]) for a in parsed["aces"]} != expected:
        problems.add("dacl_not_policy")
    return sorted(problems)


# ------------------------------------------------------------------ Windows calls

def _win():
    from ctypes import wintypes

    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.LocalFree.argtypes = [ctypes.c_void_p]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CreateDirectoryW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p]
    adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    adv.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                        ctypes.POINTER(wintypes.DWORD)]
    adv.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    adv.GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, ctypes.c_void_p,
                                          ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                          ctypes.POINTER(ctypes.c_void_p)]
    adv.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
        ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(wintypes.DWORD)]
    return adv, k32, wintypes


def current_user_sid() -> str:
    """The user SID of this process token (the same for a person's elevated and normal token)."""
    adv, k32, wintypes = _win()
    handle = wintypes.HANDLE()
    if not adv.OpenProcessToken(k32.GetCurrentProcess(), 0x0008, ctypes.byref(handle)):    # TOKEN_QUERY
        raise ProfileSecurityError("token_unreadable", str(ctypes.get_last_error()))
    try:
        need = wintypes.DWORD()
        adv.GetTokenInformation(handle, 1, None, 0, ctypes.byref(need))                    # TokenUser
        buf = ctypes.create_string_buffer(need.value)
        if not adv.GetTokenInformation(handle, 1, buf, need, ctypes.byref(need)):
            raise ProfileSecurityError("token_unreadable", str(ctypes.get_last_error()))
        out = wintypes.LPWSTR()
        if not adv.ConvertSidToStringSidW(ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.byref(out)):
            raise ProfileSecurityError("token_unreadable", str(ctypes.get_last_error()))
        try:
            sid = out.value
        finally:
            k32.LocalFree(out)
    finally:
        k32.CloseHandle(handle)
    if not re.fullmatch(r"S-1-5-21-\d+-\d+-\d+-\d+|S-1-12-1-\d+-\d+-\d+-\d+", sid or ""):
        raise ProfileSecurityError("unexpected_user_sid", "not a user account SID")
    return sid


def read_sddl(path) -> str:
    adv, k32, wintypes = _win()
    psd = ctypes.c_void_p()
    rc = adv.GetNamedSecurityInfoW(str(path), 1, 0x1 | 0x4, None, None, None, None, ctypes.byref(psd))
    if rc:
        raise ProfileSecurityError("acl_unreadable", f"win32 error {rc}")
    try:
        out, size = wintypes.LPWSTR(), wintypes.DWORD()
        if not adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(psd, 1, 0x1 | 0x4, ctypes.byref(out),
                                                                        ctypes.byref(size)):
            raise ProfileSecurityError("acl_unreadable", str(ctypes.get_last_error()))
        try:
            return out.value
        finally:
            k32.LocalFree(out)
    finally:
        k32.LocalFree(psd)


def _create_with_dacl(path: Path, sddl: str) -> bool:
    """Create ``path`` with ``sddl`` atomically. False when it already exists (then nothing was changed)."""
    adv, k32, wintypes = _win()

    class SecurityAttributes(ctypes.Structure):
        _fields_ = [("nLength", wintypes.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p),
                    ("bInheritHandle", wintypes.BOOL)]

    psd = ctypes.c_void_p()
    if not adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(psd), None):
        raise ProfileSecurityError("acl_build_failed", str(ctypes.get_last_error()))
    try:
        sa = SecurityAttributes(ctypes.sizeof(SecurityAttributes), psd, False)
        if k32.CreateDirectoryW(str(path), ctypes.byref(sa)):
            return True
        err = ctypes.get_last_error()
        if err == 183:                                   # ERROR_ALREADY_EXISTS (e.g. a concurrent creator)
            return False
        raise ProfileSecurityError("profile_create_failed", f"win32 error {err}")
    finally:
        k32.LocalFree(psd)


# ------------------------------------------------------------------ public API

def _reject_reparse(path: Path) -> None:
    for p in (*reversed(path.parents), path):
        if (p.exists() or p.is_symlink()) and getattr(p.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ProfileSecurityError("profile_reparse_point")


def assess(path, *, user_sid: str | None = None, sddl_reader=read_sddl) -> dict:
    """Read-only evaluation of an existing profile root. Never changes anything."""
    if sys.platform != "win32":
        return {"policy": POLICY, "state": "not_windows", "problems": []}
    user_sid = user_sid or current_user_sid()
    try:
        parsed = parse_sddl(sddl_reader(path))
    except ProfileSecurityError as exc:
        return {"policy": POLICY, "state": "unreadable", "problems": [exc.code]}
    problems = judge_root(parsed, user_sid)
    trustees = sorted({classify(a["sid"], user_sid) for a in parsed["aces"] if a["type"] == "A"})
    if not problems:
        state = "secure"
    elif not parsed["protected"] and not any(p.startswith(("unexpected_ace_everyone", "unexpected_ace_users",
                                                           "unexpected_ace_authenticated")) for p in problems):
        state = "inherited"      # an older profile: works, but whatever its parent grants also applies
    else:
        state = "insecure"
    return {"policy": POLICY, "state": state, "problems": problems, "trustees": trustees}


def ensure_profile(path, *, user_sid: str | None = None, creator=_create_with_dacl, sddl_reader=read_sddl) -> dict:
    """Create a new profile root with the secure DACL, or assess an existing one without touching it.

    Raises ``ProfileSecurityError`` when a new root cannot be created exactly as specified (the empty directory
    is removed again): a profile is never used with a DACL that was not verified.
    """
    path = Path(path)
    _reject_reparse(path)
    if sys.platform != "win32":
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        return {"policy": POLICY, "state": "not_windows", "created": False, "problems": []}
    if path.exists():
        if not path.is_dir():
            raise ProfileSecurityError("profile_not_a_directory")
        return assess(path, user_sid=user_sid, sddl_reader=sddl_reader) | {"created": False}
    token_sid = current_user_sid()
    if user_sid is not None and user_sid != token_sid:
        # Never create a profile for anyone but the account running AgNobet (even where privileges would allow
        # setting a foreign owner).
        raise ProfileSecurityError("user_sid_mismatch")
    user_sid = token_sid
    path.parent.mkdir(parents=True, exist_ok=True)      # containers above the profile keep their own ACL
    _reject_reparse(path.parent)
    if not creator(path, expected_sddl(user_sid)):
        return assess(path, user_sid=user_sid, sddl_reader=sddl_reader) | {"created": False}
    try:
        parsed = parse_sddl(sddl_reader(path))
        problems = judge_root(parsed, user_sid)
    except ProfileSecurityError as exc:
        problems = [exc.code]
    if problems:
        try:
            os.rmdir(path)                               # still empty: nothing of the person's is lost
        except OSError:
            pass
        raise ProfileSecurityError("profile_acl_not_applied", ",".join(problems))
    return {"policy": POLICY, "state": "secure", "created": True, "problems": [],
            "trustees": ["administrators", "system", "user"]}


__all__ = ["POLICY", "ProfileSecurityError", "assess", "current_user_sid", "ensure_profile", "expected_sddl",
           "judge_root", "parse_sddl", "read_sddl"]
