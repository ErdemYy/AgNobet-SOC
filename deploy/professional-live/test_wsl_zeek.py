"""Faz 3B: offline Zeek 9.0.2 in a dedicated WSL distribution (no Docker Desktop).

* ``test_build_*`` exercise the rootfs flattener on synthetic layers (OCI whiteouts, opaque dirs, links, unsafe
  paths) and the pinned files; no network.
* ``test_adapter_*`` exercise the refusal gates and output parsing with fakes; nothing is started.
* ``test_recorded_*`` publish a run from the recorded 14 Nov Zeek 9.0.1 logs through ``analyze`` (the Zeek step
  is replaced by a copy and says so) to check the manifest merge and the SOC chain.
* ``test_real_engine_*`` need the imported distribution and are skipped, never faked, without it.
"""

import base64
import hashlib
import importlib.util
import io
import json
import os
import shutil
import tarfile

import native_suricata as ns
import pytest
import soc_engine
import wsl_zeek as wz
from soc_engine import LIVE_ORIGINS, SENSOR_ZEEK_ID, LocalSocStore
from test_soc_engine_and_api import _make_users

REFERENCE_RUN = soc_engine.REPO_ROOT / "data" / "runs" / "596049a42fd34173b3c3377437254190"
SENSOR = wz.SENSOR_DIR
_spec = importlib.util.spec_from_file_location("build_rootfs", SENSOR / "build_rootfs.py")
br = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(br)


# ------------------------------------------------------------------ rootfs builder (synthetic layers)


def _layer(path, entries):
    with tarfile.open(path, "w:gz") as tf:
        for name, kind, payload in entries:
            info = tarfile.TarInfo(name)
            if kind == "dir":
                info.type, info.mode = tarfile.DIRTYPE, 0o755
                tf.addfile(info)
            elif kind == "sym":
                info.type, info.linkname = tarfile.SYMTYPE, payload
                tf.addfile(info)
            elif kind == "lnk":
                info.type, info.linkname = tarfile.LNKTYPE, payload
                tf.addfile(info)
            else:
                data = payload.encode()
                info.size, info.mode = len(data), 0o755
                tf.addfile(info, io.BytesIO(data))
    return path


def _tools(prefix="usr/bin"):
    return [(f"{prefix}/{t}", "file", "#!") for t in br.REQUIRED_TOOLS] + [("usr/local/zeek/bin/zeek", "file", "z")]


def _names(tar):
    with tarfile.open(tar) as tf:
        return {m.name: m for m in tf.getmembers()}


def test_build_applies_oci_whiteouts_opaque_dirs_and_replacements(tmp_path):
    base = _layer(tmp_path / "l0.tgz", [("usr", "dir", None), ("usr/bin", "dir", None), *_tools(),
                                        ("a", "dir", None), ("a/x", "file", "x"), ("a/y", "file", "y"),
                                        ("b", "dir", None), ("b/old", "file", "old"),
                                        ("c", "dir", None), ("c/inner", "file", "i"),
                                        ("etc", "dir", None), ("etc/wsl.conf", "file", "image's own")])
    upper = _layer(tmp_path / "l1.tgz", [("a/.wh.x", "file", ""), ("b/.wh..wh..opq", "file", ""),
                                         ("b/new", "file", "new"), ("c", "file", "now a file"),
                                         ("a/y", "file", "y2"), ("a/hard", "lnk", "a/y")])
    out = tmp_path / "rootfs.tar"
    result = br.build([base, upper], out)
    names = _names(out)
    assert "a/x" not in names and "b/old" not in names and "c/inner" not in names   # whiteout, opaque, replaced
    assert {"a/y", "b/new", "a/hard"} <= set(names) and names["c"].isfile()
    with tarfile.open(out) as tf:
        assert tf.extractfile("a/y").read() == b"y2"                                 # upper layer wins
        assert tf.extractfile("etc/wsl.conf").read() == (SENSOR / "wsl.conf").read_bytes()  # pinned file wins
        assert tf.extractfile("opt/agnobet/sandbox.sh").read() == (SENSOR / "sandbox.sh").read_bytes()
    assert names["opt/agnobet/sandbox.sh"].mode == 0o755 and names["opt/agnobet/in"].isdir()
    assert sum(1 for n in names if n == "etc/wsl.conf") == 1
    assert result["extras"]["opt/agnobet/agnobet.zeek"] == br.EXTRAS["opt/agnobet/agnobet.zeek"][2]


def test_build_follows_the_usr_merge_symlink_when_checking_tools(tmp_path):
    layer = _layer(tmp_path / "l0.tgz", [("bin", "sym", "usr/bin"), ("usr", "dir", None), ("usr/bin", "dir", None),
                                         *_tools("usr/bin")])
    br.build([layer], tmp_path / "ok.tar")


@pytest.mark.parametrize("missing", ["setpriv", "unshare", "timeout", "base64"])
def test_build_refuses_a_rootfs_without_a_sandbox_tool(tmp_path, missing):
    layer = _layer(tmp_path / "l0.tgz", [e for e in _tools() if not e[0].endswith("/" + missing)])
    out = tmp_path / "rootfs.tar"
    with pytest.raises(br.BuildError, match=missing):
        br.build([layer], out)
    assert not out.exists() and not out.with_suffix(".part").exists()


@pytest.mark.parametrize("name", ["../escape", "/abs/path", "a/../../x"])
def test_build_refuses_unsafe_layer_paths(tmp_path, name):
    layer = _layer(tmp_path / "l0.tgz", [*_tools(), (name, "file", "evil")])
    with pytest.raises(br.BuildError, match="absolute|traversal"):
        br.build([layer], tmp_path / "rootfs.tar")


def test_build_refuses_a_hard_link_to_a_removed_file(tmp_path):
    l0 = _layer(tmp_path / "l0.tgz", [*_tools(), ("t", "file", "t")])
    l1 = _layer(tmp_path / "l1.tgz", [(".wh.t", "file", ""), ("h", "lnk", "t")])
    with pytest.raises(br.BuildError, match="hard link"):
        br.build([l0, l1], tmp_path / "rootfs.tar")


def test_build_pins_match_the_recorded_registry_metadata():
    evidence = soc_engine.REPO_ROOT / "docs" / "evidence" / "zeek-phase3" / "registry"
    manifest = (evidence / "zeek-9.0.2-linux-amd64-manifest.json").read_bytes()
    br.verify_manifest(manifest)                                    # digest, config and all six layers
    config = json.loads((evidence / "zeek-9.0.2-linux-amd64-config.json").read_bytes())
    assert config["config"]["Labels"]["org.opencontainers.image.version"] == "9.0.2"
    assert br.MANIFEST_DIGEST == wz.IMAGE_MANIFEST
    with pytest.raises(br.BuildError):
        br.verify_manifest(manifest.replace(b"30847889", b"30847890"))


def test_build_sandbox_and_wsl_conf_are_locked_down():
    sandbox = (SENSOR / "sandbox.sh").read_text(encoding="utf-8")
    conf = (SENSOR / "wsl.conf").read_text(encoding="utf-8")
    assert "\r" not in sandbox and "\r" not in conf
    for needle in ("MEM_MAX=536870912", 'CPU_MAX="100000 100000"', "PIDS_MAX=64", "OUT_MAX=16m",
                   "unshare --mount --net", "--reuid=65534 --regid=65534", "--bounding-set=-all", "--no-new-privs",
                   "mount -o remount,bind,ro /", 'ENGINE="zeek version 9.0.2"', "memory.swap.max",
                   'grep -qE "^/(mnt|usr/lib/wsl)(/|\\$)"', "exit 76", "cpu.stat=", '[ "$p" = "$$" ] ||'):
        assert needle in sandbox
    assert f"SCRIPT_SHA={br.EXTRAS['opt/agnobet/agnobet.zeek'][2]}" in sandbox
    assert hashlib.sha256((soc_engine.REPO_ROOT / "sensors" / "zeek" / "agnobet.zeek").read_bytes()).hexdigest() \
        == br.EXTRAS["opt/agnobet/agnobet.zeek"][2]
    for needle in ("[automount]\nenabled=false", "[interop]\nenabled=false\nappendWindowsPath=false",
                   "generateResolvConf=false", "systemd=false"):
        assert needle in conf


# ------------------------------------------------------------------ adapter gates (nothing is started)


def _no_start(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("WSL must not be started")
    monkeypatch.setattr(wz, "_wsl", boom)
    monkeypatch.setattr(wz, "terminate", boom)


def _pcap(tmp_path):
    p = tmp_path / "capture.pcap"
    p.write_bytes(b"\xd4\xc3\xb2\xa1" + b"\0" * 20)
    return p


@pytest.mark.parametrize("origin", ["live", "lab_live", "offline_replay", "external_feed"])
def test_adapter_refuses_live_origins(tmp_path, origin, monkeypatch):
    _no_start(monkeypatch)
    with pytest.raises(ValueError, match="not offline"):
        wz.analyze(_pcap(tmp_path), tmp_path / "runs", origin=origin, classification="lab_fixture")


def test_adapter_refuses_when_the_distribution_is_not_installed(tmp_path, monkeypatch):
    _no_start(monkeypatch)
    monkeypatch.setattr(wz, "installed", lambda: None)
    with pytest.raises(wz.WslZeekError) as err:
        wz.run_zeek(_pcap(tmp_path), tmp_path / "zeek", tmp_path)
    assert err.value.code == "zeek_wsl_not_installed"


def test_adapter_refuses_while_docker_desktop_runs(tmp_path, monkeypatch):
    _no_start(monkeypatch)
    monkeypatch.setattr(wz, "installed", lambda: {"guid": "x"})
    monkeypatch.setattr(wz, "docker_desktop_running", lambda: True)
    with pytest.raises(wz.WslZeekError) as err:
        wz.run_zeek(_pcap(tmp_path), tmp_path / "zeek", tmp_path)
    assert err.value.code == "docker_desktop_running"


def test_adapter_keeps_the_5_5_gib_gate_before_the_vm_starts(tmp_path, monkeypatch):
    _no_start(monkeypatch)
    monkeypatch.setattr(wz, "installed", lambda: {"guid": "x"})
    monkeypatch.setattr(wz, "docker_desktop_running", lambda: False)
    low = wz.wb.Snapshot(ram=wz.ZEEK_GATE - 1, commit=10 * wz.GIB, disk=10 * wz.GIB, idle=0, total=1)
    monkeypatch.setattr(wz, "free_snapshot", lambda state: low)
    with pytest.raises(wz.WslZeekError) as err:
        wz.run_zeek(_pcap(tmp_path), tmp_path / "zeek", tmp_path)
    assert err.value.code == "insufficient_memory"
    assert wz.ZEEK_GATE == int(5.5 * 1024**3) and wz.wb.HOST_RESERVE == 2 * 1024**3


def test_adapter_refuses_oversized_input(tmp_path, monkeypatch):
    _no_start(monkeypatch)
    big = tmp_path / "big.pcap"
    big.write_bytes(b"\0" * (wz.MAX_PCAP + 1))
    with pytest.raises(wz.WslZeekError) as err:
        wz.run_zeek(big, tmp_path / "zeek", tmp_path)
    assert err.value.code == "pcap_size"


def _tar_b64(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return base64.b64encode(buf.getvalue())


def test_adapter_extracts_only_plain_log_files(tmp_path):
    ok = _tar_b64({"./conn.log": b'{"a":1}\n{"a":2}\n', "./dns.log": b'{"q":1}\n'})
    assert wz.extract_logs(ok, tmp_path / "z") == {"conn.log": 2, "dns.log": 1}
    for i, bad in enumerate([{"../conn.log": b"x"}, {"sub/conn.log": b"x"}, {"conn.log": b"x", "evil.sh": b"x"}]):
        with pytest.raises(wz.WslZeekError) as err:
            wz.extract_logs(_tar_b64(bad), tmp_path / f"bad{i}")
        assert err.value.code == "zeek_output_unexpected_member"
    with pytest.raises(wz.WslZeekError):
        wz.extract_logs(b"not base64 !!", tmp_path / "nb")
    with pytest.raises(wz.WslZeekError) as err:
        wz.extract_logs(_tar_b64({"dns.log": b"{}\n"}), tmp_path / "noconn")
    assert err.value.code == "zeek_output_incomplete"


def test_adapter_parses_cgroup_diagnostics():
    d = wz.parse_stderr("zeek_exit=0\noutput_bytes=9001\nmemory.peak=123456\n"
                        "memory.events=low 0 high 0 max 2 oom 0 oom_kill 0 oom_group_kill 0 \npids.peak=7\n"
                        "cpu.stat=usage_usec 838720 user_usec 483032 nr_periods 11 nr_throttled 1 \n")
    assert (d["zeek_exit"], d["output_bytes"], d["memory_peak_bytes"], d["pids_peak"], d["oom_kill"]) == \
        (0, 9001, 123456, 7, 0)
    assert (d["cpu_usage_usec"], d["cpu_nr_throttled"]) == (838720, 1)


# ------------------------------------------------------------------ recorded logs through the publish path

_suricata_installed = pytest.mark.skipif(
    ns.locate() is None or ns._sha256(ns.locate()) != ns.EXPECTED_EXE_SHA256,
    reason="pinned native Windows Suricata 8.0.8 is not installed")


def real_suricata(fn):
    return pytest.mark.real_engine(_suricata_installed(fn))


def _recorded_zeek(pcap, dest, state):
    """Stand-in for the WSL step: copies the recorded 14 Nov Zeek 9.0.1 logs. Labelled 'recorded' on purpose."""
    dest.mkdir(parents=True)
    files = {}
    for log in sorted((REFERENCE_RUN / "zeek").glob("*.log")):
        shutil.copyfile(log, dest / log.name)
        files[log.name] = sum(1 for line in log.read_bytes().splitlines() if line.strip())
    return {"version": "9.0.1", "status": "succeeded", "exit_code": 0, "log_files": files, "error_code": None,
            "platform": "recorded-2026-11-14"}


@real_suricata
def test_recorded_zeek_logs_publish_with_native_suricata_and_reach_the_soc(tmp_path):
    from agnobet_ingest.fixture import write_fixture

    pcap = tmp_path / "capture.pcap"
    write_fixture(pcap)
    root = tmp_path / "root"
    (root / "ids_runs").mkdir(parents=True)
    run_dir = wz.analyze(pcap, root / "ids_runs", origin="lab_simulation", classification="lab_fixture",
                         display_name="agnobet-lab-fixture.pcap", zeek=_recorded_zeek)
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["engines"]["suricata"]["platform"] == "windows-native"
    assert manifest["engines"]["zeek"]["platform"] == "recorded-2026-11-14"     # never presented as a new run
    assert not (run_dir / "manifest.json.tmp").exists()

    store = LocalSocStore(tmp_path / "profile", root, _make_users())
    run_id = manifest["run_id"]
    events = [e for e in store.events if e["run_id"] == run_id]
    zeek = [e for e in events if e["engine"] == "zeek"]
    assert len(zeek) == 11 and len(events) - len(zeek) == 13                  # 11 Zeek + 13 Suricata records
    assert {e["origin"] for e in events} == {"lab_simulation"} and not any(e["origin"] in LIVE_ORIGINS for e in events)
    assert all(e["provenance"]["sensor_id"] == SENSOR_ZEEK_ID for e in zeek)
    flows = {e["community_id"] for e in zeek if e["kind"] == "flow"}
    suri_flows = {e["community_id"] for e in events if e["engine"] == "suricata" and e["kind"] == "flow"}
    assert len(flows) == 6 and flows == suri_flows                           # same flows, separate records
    assert store.runs[run_id]["zeek_version"] == "9.0.1" and store.runs[run_id]["zeek_status"] == "succeeded"
    sig = [s for s in store.signals if s["rule"].startswith("suricata_sid_") and run_id in s["run_ids"]]
    inc = next(i for i in store.incidents_by_id.values() if sig[0]["id"] in {s["id"] for s in i["signals"]})
    assert store.incident_evidence(inc["id"])["chain"] == ["pcap", "sensor", "observation", "signal", "incident"]


def test_recorded_failed_zeek_publishes_nothing(tmp_path, monkeypatch):
    def failing(pcap, dest, state):
        raise wz.WslZeekError("insufficient_memory", "test")

    def no_suricata(*a, **k):
        raise AssertionError("Suricata must not run after a Zeek failure")

    (tmp_path / "runs").mkdir()
    with pytest.raises(wz.WslZeekError):
        wz.analyze(_pcap(tmp_path), tmp_path / "runs", origin="lab_simulation", classification="lab_fixture",
                   zeek=failing, suricata=no_suricata)
    assert list((tmp_path / "runs").iterdir()) == []


# ------------------------------------------------------------------ real engine (needs the imported distribution)

_distro = pytest.mark.skipif(wz.installed() is None,
                             reason=f"WSL distribution {wz.DISTRO} is not imported; real-engine tests are skipped")


def real_engine(fn):
    """Starts WSL: runs only via run_real_engine_tests.py (root conftest guard)."""
    return pytest.mark.real_engine(_distro(fn))


@real_engine
def test_real_engine_distribution_matches_the_pins():
    assert set(wz.verify_pins()) == set(wz.PINS)
    wz.terminate()


# ------------------------------------------------------------------ large PCAPs in pieces (2026-12-14)


def _classic_pcap(records: int, size: int) -> bytes:
    import struct
    head = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    body = b"".join(struct.pack("<IIII", i, 0, size, size) + bytes([i % 256]) * size for i in range(records))
    return head + body


def test_split_keeps_whole_records_and_the_header_in_every_piece():
    data = _classic_pcap(10, 100)                                     # 24 + 10 * 116 bytes
    pieces = wz.split_pcap(data, limit=24 + 3 * 116)
    assert [len(p) for p in pieces] == [24 + 3 * 116] * 3 + [24 + 116]
    assert all(p[:24] == data[:24] for p in pieces)
    assert b"".join(p[24:] for p in pieces) == data[24:]               # nothing lost, nothing reordered
    with pytest.raises(wz.WslZeekError) as err:
        wz.split_pcap(b"\x0a\x0d\x0d\x0a" + b"\0" * 40, limit=30)    # pcapng is not split
    assert err.value.code == "pcap_size"
    with pytest.raises(wz.WslZeekError) as err:
        wz.split_pcap(data[:-5], limit=24 + 3 * 116)
    assert err.value.code == "pcap_truncated"
    with pytest.raises(wz.WslZeekError) as err:
        wz.split_pcap(data, limit=100)                                # one record larger than a piece
    assert err.value.code == "pcap_size"


def test_large_pcap_runs_piece_by_piece_in_one_vm_and_merges_the_logs(tmp_path, monkeypatch):
    monkeypatch.setattr(wz, "MAX_PCAP", 24 + 3 * 116)
    pcap = tmp_path / "big.pcap"
    pcap.write_bytes(_classic_pcap(10, 100))
    snap = wz.wb.Snapshot(ram=wz.ZEEK_GATE + wz.GIB, commit=10 * wz.GIB, disk=10 * wz.GIB, idle=0, total=1)
    monkeypatch.setattr(wz, "installed", lambda: {"guid": "x"})
    monkeypatch.setattr(wz, "docker_desktop_running", lambda: False)
    monkeypatch.setattr(wz, "free_snapshot", lambda state: snap)
    monkeypatch.setattr(wz, "verify_pins", lambda: {"pinned": "ok"})
    terminated, inputs = [], []
    monkeypatch.setattr(wz, "terminate", lambda: terminated.append(1))

    class Done:
        returncode, stderr = 0, b"zeek_exit=0\nmemory.peak=1000\npids.peak=4\n"

    def fake_wsl(*args, stdin=None, timeout=60):
        piece = base64.b64decode(stdin)
        inputs.append(piece)
        n = (len(piece) - 24) // 116
        result = Done()
        result.stdout = _tar_b64({"./conn.log": b"".join(b'{"piece":%d}\n' % len(inputs) for _ in range(n)),
                                  "./dns.log": b'{"q":1}\n'})
        return result

    monkeypatch.setattr(wz, "_wsl", fake_wsl)
    engine = wz.run_zeek(pcap, tmp_path / "zeek", tmp_path)
    assert engine["status"] == "succeeded" and engine["pieces"] == 4 and len(inputs) == 4
    assert all(p[:24] == pcap.read_bytes()[:24] for p in inputs)
    assert engine["log_files"] == {"conn.log": 10, "dns.log": 4}
    lines = (tmp_path / "zeek" / "conn.log").read_bytes().splitlines()
    assert [json.loads(line)["piece"] for line in lines] == [1, 1, 1, 2, 2, 2, 3, 3, 3, 4]   # in capture order
    assert sorted(p.name for p in tmp_path.iterdir()) == ["big.pcap", "zeek"]                 # pieces cleaned up
    assert terminated == [1]                                                                    # one VM, stopped once


def test_too_many_pieces_are_refused_before_wsl_starts(tmp_path, monkeypatch):
    _no_start(monkeypatch)
    monkeypatch.setattr(wz, "MAX_PCAP", 24 + 116)
    pcap = tmp_path / "huge.pcap"
    pcap.write_bytes(_classic_pcap(wz.MAX_CHUNKS + 1, 100))
    with pytest.raises(wz.WslZeekError) as err:
        wz.run_zeek(pcap, tmp_path / "zeek", tmp_path)
    assert err.value.code == "pcap_size"
