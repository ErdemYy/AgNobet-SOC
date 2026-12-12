"""Phase 4G-R: secure profile root DACL.

What these tests prove, and what they do not:

* ``real_*`` tests create directories through the real Windows API in pytest's temp folder (which on this
  machine itself inherits a foreign sandbox group's ACE, the exact Phase 4G root cause) and read the real DACL.
* ``acl_eval_*`` tests ask Windows (GetEffectiveRightsFromAcl) what a given SID would be granted. That is the
  operating system's own ACL evaluation, but not a login as another user.
* ``injected_*`` tests replace a Windows call to force a failure path (fail-closed).

None of them is cross-token evidence: the elevated-versus-normal boundary is measured only by
``scripts/phase4g_acl_acceptance.py`` (prepare elevated, verify normal).
"""

from __future__ import annotations

import ctypes
import os
import re
import shutil
import sys
from ctypes import wintypes
from pathlib import Path

import pytest

import native_suricata as ns
import secure_profile as sp

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows DACL")

FILE_READ_DATA = 0x1


def sids(path) -> set[str]:
    return {a["sid"] for a in sp.parse_sddl(sp.read_sddl(path))["aces"]}


def effective_rights(path, sid: str) -> int:
    """Windows' own evaluation of the DACL of ``path`` for a trustee that is exactly ``sid``."""
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.LocalFree.argtypes = [ctypes.c_void_p]

    class Trustee(ctypes.Structure):
        _fields_ = [("pMultipleTrustee", ctypes.c_void_p), ("op", ctypes.c_int), ("form", ctypes.c_int),
                    ("type", ctypes.c_int), ("name", ctypes.c_void_p)]

    adv.GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, ctypes.c_void_p,
                                          ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p,
                                          ctypes.POINTER(ctypes.c_void_p)]
    adv.GetEffectiveRightsFromAclW.argtypes = [ctypes.c_void_p, ctypes.POINTER(Trustee),
                                               ctypes.POINTER(wintypes.DWORD)]
    adv.ConvertStringSidToSidW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
    dacl, psd, psid = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    assert adv.GetNamedSecurityInfoW(str(path), 1, 0x4, None, None, ctypes.byref(dacl), None, ctypes.byref(psd)) == 0
    assert adv.ConvertStringSidToSidW(sid, ctypes.byref(psid))
    try:
        mask = wintypes.DWORD()
        rc = adv.GetEffectiveRightsFromAclW(dacl, ctypes.byref(Trustee(None, 0, 0, 0, psid)), ctypes.byref(mask))
        assert rc == 0, rc
        return mask.value
    finally:
        k32.LocalFree(psid)
        k32.LocalFree(psd)


def lookup_group_sid(name: str) -> str | None:
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    sid = ctypes.create_string_buffer(68)
    size, dsize, use = wintypes.DWORD(68), wintypes.DWORD(256), wintypes.DWORD()
    domain = ctypes.create_unicode_buffer(256)
    if not adv.LookupAccountNameW(None, name, sid, ctypes.byref(size), domain, ctypes.byref(dsize),
                                  ctypes.byref(use)):
        return None
    out = wintypes.LPWSTR()
    adv.ConvertSidToStringSidW(sid, ctypes.byref(out))
    return out.value


@pytest.fixture
def user():
    return sp.current_user_sid()


# ------------------------------------------------------------------ real Windows API, this token

def test_real_new_profile_gets_exactly_the_policy_dacl(tmp_path, user):
    root = tmp_path / "AgNobet" / "ProfessionalLive"
    result = sp.ensure_profile(root)
    assert result["state"] == "secure" and result["created"] is True
    parsed = sp.parse_sddl(sp.read_sddl(root))
    assert parsed["owner"] == user and parsed["protected"] is True
    assert {(a["sid"], a["mask"], a["flags"]) for a in parsed["aces"]} == {
        (user, sp.USER_RIGHTS, frozenset({"OI", "CI"})),
        (sp.SYSTEM_SID, sp.FULL, frozenset({"OI", "CI"})),
        (sp.ADMINS_SID, sp.FULL, frozenset({"OI", "CI"}))}
    assert sp.judge_root(parsed, user) == []


def test_real_user_sid_is_the_token_user_and_owns_the_profile(tmp_path, user):
    assert re.fullmatch(r"S-1-5-21-\d+-\d+-\d+-\d+|S-1-12-1-\d+-\d+-\d+-\d+", user)
    root = tmp_path / "p"
    sp.ensure_profile(root)
    assert sp.parse_sddl(sp.read_sddl(root))["owner"] == user


def test_real_unwanted_parent_aces_do_not_reach_the_profile(tmp_path, user):
    # pytest's temp folder inherits this machine's real environment ACEs (Phase 4G root cause) ...
    parent_extra = sids(tmp_path) - {user, sp.SYSTEM_SID, sp.ADMINS_SID}
    # ... and a parent built here with a broad, inheritable Users + Everyone grant makes the case explicit.
    broad = tmp_path / "broad-parent"
    assert sp._create_with_dacl(broad, f"D:(A;OICI;FA;;;{user})(A;OICI;0x1200a9;;;BU)(A;OICI;0x1200a9;;;WD)")
    root = broad / "profile"
    sp.ensure_profile(root)
    assert sids(root) == {user, sp.SYSTEM_SID, sp.ADMINS_SID}
    (root / "runs").mkdir()
    (root / "runs" / "conn.log").write_text("x", encoding="utf-8")
    for path in (root, root / "runs", root / "runs" / "conn.log"):
        assert not (sids(path) & ({"S-1-5-32-545", "S-1-1-0"} | parent_extra))


def test_real_codex_sandbox_group_is_not_in_the_profile(tmp_path):
    group = lookup_group_sid("CodexSandboxUsers")
    if group is None:
        pytest.skip("no CodexSandboxUsers group on this machine")
    root = tmp_path / "p"
    sp.ensure_profile(root)
    (root / "zeek").mkdir()
    (root / "zeek" / "conn.log").write_text("x", encoding="utf-8")
    for path in (root, root / "zeek", root / "zeek" / "conn.log"):
        assert group not in sids(path)
        assert effective_rights(path, group) == 0


def test_real_children_inherit_only_the_profile_aces(tmp_path, user):
    root = tmp_path / "p"
    sp.ensure_profile(root)
    (root / "a" / "b").mkdir(parents=True)
    (root / "a" / "b" / "f.json").write_text("{}", encoding="utf-8")
    for path in (root / "a", root / "a" / "b", root / "a" / "b" / "f.json"):
        parsed = sp.parse_sddl(sp.read_sddl(path))
        assert not parsed["protected"]
        assert all("ID" in a["flags"] for a in parsed["aces"])
        assert {a["sid"] for a in parsed["aces"]} == {user, sp.SYSTEM_SID, sp.ADMINS_SID}


def test_real_the_application_can_work_in_its_profile(tmp_path):
    """Same-token use: create, write, read, atomic replace, delete, remove (what the server does)."""
    root = tmp_path / "p"
    sp.ensure_profile(root)
    (root / "launch.lock").write_bytes(b"0")
    (root / "soc-state.json.tmp").write_text('{"v":1}', encoding="utf-8")
    os.replace(root / "soc-state.json.tmp", root / "soc-state.json")
    assert (root / "soc-state.json").read_text(encoding="utf-8") == '{"v":1}'
    (root / "runs" / "r1").mkdir(parents=True)
    shutil.rmtree(root / "runs")
    os.chmod(root / "launch.lock", 0o400)          # read-only attribute: rmtree must still clear it
    shutil.rmtree(root, onexc=lambda f, p, e: (os.chmod(p, 0o600), f(p)))
    assert not root.exists()


def test_real_zeek_staging_inside_a_secure_profile_keeps_the_profile_aces(tmp_path, user):
    """Same token only; the elevated-to-normal read is Phase 4G A2/A3."""
    root = tmp_path / "p"
    sp.ensure_profile(root)
    with ns.inherited_staging_dir(root) as tmp:
        staged = Path(tmp) / "zeek"
        staged.mkdir()
        (staged / "conn.log").write_text("{}", encoding="utf-8")
        run = root / "lab_live_runs" / "r1"
        run.mkdir(parents=True)
        shutil.move(str(staged), str(run / "zeek"))
    for path in (run / "zeek", run / "zeek" / "conn.log"):
        assert sids(path) == {user, sp.SYSTEM_SID, sp.ADMINS_SID}
        assert effective_rights(path, user) & FILE_READ_DATA
    assert not list(root.glob(".staging-*"))


def test_real_existing_profile_is_never_modified(tmp_path, user):
    legacy = tmp_path / "existing-profile"
    legacy.mkdir()
    (legacy / "soc-state.json").write_text("{}", encoding="utf-8")
    before = sp.read_sddl(legacy), sp.read_sddl(legacy / "soc-state.json")
    result = sp.ensure_profile(legacy)
    assert result["created"] is False and result["state"] in ("inherited", "insecure")
    assert "dacl_inherits_from_parent" in result["problems"]
    assert (sp.read_sddl(legacy), sp.read_sddl(legacy / "soc-state.json")) == before
    assert sp.assess(legacy)["state"] == result["state"]


def test_real_wrong_user_sid_fails_closed_without_a_directory(tmp_path):
    root = tmp_path / "p"
    with pytest.raises(sp.ProfileSecurityError) as err:
        sp.ensure_profile(root, user_sid="S-1-5-21-1-2-3-4242")
    assert err.value.code == "user_sid_mismatch" and not root.exists()


class _Luid(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]


class _TokenPrivilege(ctypes.Structure):
    _fields_ = [("PrivilegeCount", wintypes.DWORD), ("Luid", _Luid), ("Attributes", wintypes.DWORD)]


def _set_restore_privilege(enabled: bool) -> bool | None:
    """Set SeRestorePrivilege on this process token; return its previous state (None: the token does not hold it).

    Only this test process's own token changes, and the caller puts the previous state back."""
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    adv.LookupPrivilegeValueW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.POINTER(_Luid)]
    adv.AdjustTokenPrivileges.argtypes = [wintypes.HANDLE, wintypes.BOOL, ctypes.POINTER(_TokenPrivilege),
                                          wintypes.DWORD, ctypes.POINTER(_TokenPrivilege), ctypes.POINTER(wintypes.DWORD)]
    token = wintypes.HANDLE()
    assert adv.OpenProcessToken(k32.GetCurrentProcess(), 0x0020 | 0x0008, ctypes.byref(token))  # ADJUST | QUERY
    try:
        luid = _Luid()
        assert adv.LookupPrivilegeValueW(None, "SeRestorePrivilege", ctypes.byref(luid))
        new, old, size = _TokenPrivilege(1, luid, 0x2 if enabled else 0), _TokenPrivilege(), wintypes.DWORD()
        ok = adv.AdjustTokenPrivileges(token, False, ctypes.byref(new), ctypes.sizeof(old), ctypes.byref(old),
                                       ctypes.byref(size))
        if not ok or ctypes.get_last_error() == 1300:                   # ERROR_NOT_ALL_ASSIGNED: not held
            return None
        return bool(old.PrivilegeCount and old.Attributes & 0x2)
    finally:
        k32.CloseHandle(token)


@pytest.fixture
def restore_privilege():
    """Yields the token's original SeRestorePrivilege state; afterwards restores it exactly."""
    original = _set_restore_privilege(False)
    if original is not None:
        _set_restore_privilege(original)
    yield original
    if original is not None:
        _set_restore_privilege(original)


def test_real_windows_refuses_a_foreign_owner_without_restore_privilege(tmp_path, restore_privilege):
    """Second line of defence: without an ENABLED SeRestorePrivilege, Windows will not create a directory owned by
    an unrelated SID. A standard token does not hold the privilege; an elevated one holds it disabled, and some
    shells (MSYS/Cygwin, e.g. Git Bash) enable it at start, so it is switched off here for this check and restored."""
    if restore_privilege is not None:
        assert _set_restore_privilege(False) is not None
    with pytest.raises(sp.ProfileSecurityError) as err:
        sp._create_with_dacl(tmp_path / "p", sp.expected_sddl("S-1-5-21-1-2-3-4242"))
    assert err.value.code == "profile_create_failed" and not (tmp_path / "p").exists()


def test_real_windows_honours_an_enabled_restore_privilege(tmp_path, restore_privilege):
    """The same call with SeRestorePrivilege ENABLED is allowed by Windows (documented OS behaviour). This is why
    the product's own check (user_sid_mismatch, before any directory is created) is the first line of defence."""
    if restore_privilege is None:
        pytest.skip("token does not hold SeRestorePrivilege (standard user): only the refusal applies")
    assert _set_restore_privilege(True) is not None
    assert sp._create_with_dacl(tmp_path / "p", sp.expected_sddl("S-1-5-21-1-2-3-4242")) is True
    assert sp.parse_sddl(sp.read_sddl(tmp_path / "p"))["owner"] == "S-1-5-21-1-2-3-4242"
    with pytest.raises(sp.ProfileSecurityError) as err:                 # the product still refuses it
        sp.ensure_profile(tmp_path / "q", user_sid="S-1-5-21-1-2-3-4242")
    assert err.value.code == "user_sid_mismatch" and not (tmp_path / "q").exists()


def test_real_secure_profile_is_not_secure_for_another_user_sid(tmp_path, user):
    root = tmp_path / "p"
    sp.ensure_profile(root)
    other = sp.assess(root, user_sid="S-1-5-21-1-2-3-4242")
    assert other["state"] != "secure" and "unexpected_ace_other_account_or_group" in other["problems"]


# ------------------------------------------------------------------ Windows ACL evaluation (not a login)

@pytest.mark.parametrize("sid", ["S-1-1-0", "S-1-5-11", "S-1-5-32-545", "S-1-5-4", "S-1-5-21-1-2-3-4242"])
def test_acl_eval_no_access_for_broad_groups_or_another_user(tmp_path, sid):
    root = tmp_path / "p"
    sp.ensure_profile(root)
    (root / "evidence.json").write_text("{}", encoding="utf-8")
    assert effective_rights(root, sid) == 0
    assert effective_rights(root / "evidence.json", sid) == 0


def test_acl_eval_user_system_administrators_have_their_rights(tmp_path, user):
    root = tmp_path / "p"
    sp.ensure_profile(root)
    # GetEffectiveRightsFromAcl expands the account's group memberships (an administrator account also gets
    # the Administrators ACE) and ignores UAC's deny-only filtering: so "at least Modify" here, while the user
    # ACE itself is exactly Modify (test_real_new_profile_gets_exactly_the_policy_dacl).
    assert effective_rights(root, user) & sp.USER_RIGHTS == sp.USER_RIGHTS
    assert effective_rights(root, sp.SYSTEM_SID) == sp.FULL
    assert effective_rights(root, sp.ADMINS_SID) == sp.FULL


# ------------------------------------------------------------------ injected failures (fail-closed)

def test_injected_acl_not_applied_removes_the_directory_and_raises(tmp_path, user):
    root = tmp_path / "p"

    def plain_mkdir(path, _sddl):
        Path(path).mkdir()                     # as if the security descriptor had been ignored
        return True

    with pytest.raises(sp.ProfileSecurityError) as err:
        sp.ensure_profile(root, creator=plain_mkdir)
    assert err.value.code == "profile_acl_not_applied" and "dacl_inherits_from_parent" in str(err.value)
    assert not root.exists()


def test_injected_unreadable_acl_after_creation_fails_closed(tmp_path):
    root = tmp_path / "p"

    def unreadable(_path):
        raise sp.ProfileSecurityError("acl_unreadable", "win32 error 5")

    with pytest.raises(sp.ProfileSecurityError) as err:
        sp.ensure_profile(root, sddl_reader=unreadable)
    assert err.value.code == "profile_acl_not_applied" and not root.exists()


def test_injected_create_failure_is_raised(tmp_path):
    def refuse(_path, _sddl):
        raise sp.ProfileSecurityError("profile_create_failed", "win32 error 5")

    with pytest.raises(sp.ProfileSecurityError):
        sp.ensure_profile(tmp_path / "p", creator=refuse)
    assert not (tmp_path / "p").exists()


def test_injected_concurrent_creator_is_assessed_not_modified(tmp_path):
    root = tmp_path / "p"

    def someone_else_won(path, _sddl):
        Path(path).mkdir()
        return False

    result = sp.ensure_profile(root, creator=someone_else_won)
    assert result["created"] is False and result["state"] != "secure"


def test_reparse_point_profile_is_refused(tmp_path):
    import subprocess

    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    if subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True).returncode:
        pytest.skip("junction not available")
    with pytest.raises(sp.ProfileSecurityError) as err:
        sp.ensure_profile(link / "profile")
    assert err.value.code == "profile_reparse_point"


# ------------------------------------------------------------------ policy checker (pure)

@pytest.mark.parametrize("sd,problem", [
    ("O:{u}D:AI(A;OICIID;FA;;;{u})(A;OICIID;FA;;;SY)(A;OICIID;FA;;;BA)", "dacl_inherits_from_parent"),
    ("O:{u}D:P(A;OICI;0x1301bf;;;{u})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FR;;;WD)", "unexpected_ace_everyone"),
    ("O:{u}D:P(A;OICI;0x1301bf;;;{u})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FR;;;BU)", "unexpected_ace_users"),
    ("O:{u}D:P(A;OICI;0x1301bf;;;{u})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FR;;;AU)",
     "unexpected_ace_authenticated_users"),
    ("O:{u}D:P(A;OICI;0x1301bf;;;{u})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;GA;;;S-1-15-3-1-2)",
     "unexpected_ace_appcontainer"),
    ("O:{u}D:P(A;OICI;0x1301bf;;;{u})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FR;;;S-1-5-21-7-7-7-1009)",
     "unexpected_ace_other_account_or_group"),
    ("O:{u}D:P(A;OICI;0x1301bf;;;{u})(A;OICI;FA;;;SY)", "missing_ace_administrators"),
    ("O:{u}D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)", "missing_ace_user"),
    ("O:{u}D:P(A;OICI;FA;;;{u})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)", "dacl_not_policy"),
    ("O:{u}D:P(A;;0x1301bf;;;{u})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)", "dacl_not_policy"),
    ("O:S-1-5-21-7-7-7-1009D:P(A;OICI;0x1301bf;;;{u})(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)",
     "owner_other_account_or_group"),
    ("O:{u}D:P", "missing_ace_user"),
])
def test_policy_checker_never_passes_a_wrong_root(sd, problem):
    u = "S-1-5-21-1-2-3-1001"
    assert problem in sp.judge_root(sp.parse_sddl(sd.format(u=u)), u)


def test_policy_checker_passes_only_the_expected_sddl():
    u = "S-1-5-21-1-2-3-1001"
    assert sp.judge_root(sp.parse_sddl(sp.expected_sddl(u)), u) == []
    assert sp.judge_root(sp.parse_sddl(sp.expected_sddl(u).replace(f"O:{u}", "O:BA")), u) == []
