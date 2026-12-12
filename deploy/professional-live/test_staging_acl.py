"""Engine output staging keeps the profile's inherited ACL (Phase 4D, Zeek evidence access).

Root cause reproduced here: ``tempfile.mkdtemp`` (mode 0o700) gets a *protected* DACL on Windows since the
CVE-2024-4030 fix, so a Zeek directory staged there and moved into a run kept SYSTEM/Administrators/owner only;
from an elevated acceptance run the person's normal session could not read it. ``inherited_staging_dir`` creates
the scratch directory inside the (already private) profile with the parent's inherited ACL instead.
"""

from __future__ import annotations

import ctypes
import shutil
import sys
import tempfile
from ctypes import wintypes
from pathlib import Path

import pytest

import ids_engines as ie
import native_suricata as ns

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows ACL behaviour")

DACL_SECURITY_INFORMATION = 0x4
SE_DACL_PROTECTED = 0x1000


def dacl_protected(path: Path) -> bool:
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    adv.GetFileSecurityW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD)]
    adv.GetSecurityDescriptorControl.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.WORD),
                                                 ctypes.POINTER(wintypes.DWORD)]
    need = wintypes.DWORD(0)
    adv.GetFileSecurityW(str(path), DACL_SECURITY_INFORMATION, None, 0, ctypes.byref(need))
    buf = ctypes.create_string_buffer(need.value)
    assert adv.GetFileSecurityW(str(path), DACL_SECURITY_INFORMATION, buf, need, ctypes.byref(need)), \
        ctypes.get_last_error()
    control, revision = wintypes.WORD(0), wintypes.DWORD(0)
    assert adv.GetSecurityDescriptorControl(buf, ctypes.byref(control), ctypes.byref(revision))
    return bool(control.value & SE_DACL_PROTECTED)


def test_root_cause_mkdtemp_gets_a_protected_dacl(tmp_path):
    d = Path(tempfile.mkdtemp(dir=tmp_path))
    try:
        if not dacl_protected(d):
            pytest.skip("this Python does not apply the 0o700 Windows ACL (pre CVE-2024-4030 fix)")
        assert dacl_protected(d)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_staging_dir_inherits_the_profile_acl_and_is_removed(tmp_path):
    profile = tmp_path / "profile"
    with ns.inherited_staging_dir(profile) as tmp:
        staged = Path(tmp) / "zeek"
        staged.mkdir()
        (staged / "conn.log").write_text("x", encoding="utf-8")
        assert Path(tmp).parent == profile and Path(tmp).name.startswith(".staging-")
        assert not dacl_protected(Path(tmp)) and not dacl_protected(staged)
        run_zeek = profile / "lab_live_runs" / "r1" / "zeek"
        run_zeek.parent.mkdir(parents=True)
        shutil.move(str(staged), str(run_zeek))
    assert not Path(tmp).exists()
    assert not dacl_protected(run_zeek) and not dacl_protected(run_zeek / "conn.log")
    assert (run_zeek / "conn.log").read_text(encoding="utf-8") == "x"


def test_staging_dir_is_removed_when_the_engine_fails(tmp_path):
    with pytest.raises(RuntimeError):
        with ns.inherited_staging_dir(tmp_path) as tmp:
            (Path(tmp) / "partial").write_text("x", encoding="utf-8")
            raise RuntimeError("zeek_failed")
    assert not list(tmp_path.glob(".staging-*"))


def test_unified_analysis_moves_zeek_output_with_inherited_acl(tmp_path, monkeypatch):
    """analyze_offline (the spool/lab_live path) with fake engines: the published zeek directory is not protected."""
    pcap = tmp_path / "in.pcap"
    pcap.write_bytes(b"\xd4\xc3\xb2\xa1" + bytes(20))
    runs = tmp_path / "profile" / "runs"
    runs.mkdir(parents=True)

    def fake_zeek(pcap_, dest, state):
        dest.mkdir(parents=True)
        (dest / "conn.log").write_text("{}", encoding="utf-8")
        return {"version": "9.0.2", "status": "succeeded"}

    def fake_suricata(pcap_, runs_dir, **kw):
        run_dir = Path(runs_dir) / "r1"
        (run_dir / "suricata").mkdir(parents=True)
        (run_dir / "manifest.json").write_text('{"run_id": "r1", "engines": {"suricata": {}}}', encoding="utf-8")
        return run_dir

    monkeypatch.setattr(ie, "find_duplicate", lambda *a, **k: None)
    monkeypatch.setattr(ie, "find_suricata_only", lambda *a, **k: None)
    monkeypatch.setattr(ie, "_summary", lambda m: {})
    out = ie.analyze_offline(pcap, runs, origin="lab_simulation", classification="lab_fixture",
                             suricata=fake_suricata, zeek=fake_zeek, zeek_state={"state": "ready"})
    zeek_dir = Path(out["run_dir"]) / "zeek"
    assert (zeek_dir / "conn.log").is_file()
    assert not dacl_protected(zeek_dir)
    assert not list((tmp_path / "profile").glob(".staging-*"))
