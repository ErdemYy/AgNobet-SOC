"""The repository test guard: no unit test starts WSL, Docker, a capture tool or a real engine.

Every check here uses fake programs, fake gates or the guard itself; nothing is started.
"""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest
import real_engine_consent as rec
import wsl_zeek as wz

GIB = 1024**3


def _env(tmp_path, engines=("suricata", "zeek"), now=1_000_000.0, **over):
    path = tmp_path / "consent.json"
    token = rec.write_consent(path, list(engines), rec.APPROVAL_PHRASE, now=lambda: now)
    if over:
        body = json.loads(path.read_text()) | over
        path.write_text(json.dumps(body))
    return {"AGNOBET_REAL_ENGINES": "1", "AGNOBET_REAL_ENGINES_CONSENT": str(path),
            "AGNOBET_REAL_ENGINES_TOKEN": token}


def _auth(env, *, now=1_000_100.0, memory=8 * GIB, docker=False):
    return rec.authorization(env, now=lambda: now, memory=lambda: memory, docker=lambda: docker)


@pytest.mark.expects_engine_block
@pytest.mark.parametrize("program", [r"C:\Windows\System32\wsl.exe", r"C:\Program Files\WSL\wsl.exe",
                                     r"C:\Program Files\Wireshark\dumpcap.exe", "tshark", "docker.exe",
                                     r"C:\Program Files\Suricata\suricata.exe", "Docker Desktop.exe"])
def test_unit_tests_cannot_start_engines_capture_or_docker(program, _real_engine_guard):
    with pytest.raises(rec.RealEngineBlocked):
        subprocess.Popen([program, "--version"])
    with pytest.raises(rec.RealEngineBlocked):
        subprocess.run(f'"{program}" -h', capture_output=True)
    assert len(_real_engine_guard) == 2  # recorded even when product code would swallow the OSError


@pytest.mark.expects_engine_block
def test_wsl_helpers_are_refused_before_wsl_starts(_real_engine_guard):
    with pytest.raises(rec.RealEngineBlocked):
        wz._wsl("true")
    with pytest.raises(OSError):  # terminate() may swallow it; the attempt is still recorded
        wz.terminate()
    assert set(_real_engine_guard) == {"wsl"}


def test_zeek_start_gates_refuse_before_any_process(tmp_path, monkeypatch, _real_engine_guard):
    pcap = tmp_path / "x.pcap"
    pcap.write_bytes(b"\xd4\xc3\xb2\xa1" + bytes(20))
    monkeypatch.setattr(wz, "installed", lambda: "agnobet-zeek-9.0.2")
    monkeypatch.setattr(wz, "docker_desktop_running", lambda: True)
    with pytest.raises(wz.WslZeekError, match="docker_desktop_running"):
        wz.run_zeek(pcap, tmp_path / "out", tmp_path)
    monkeypatch.setattr(wz, "docker_desktop_running", lambda: False)
    monkeypatch.setattr(wz, "free_snapshot", lambda d: type("S", (), {"ram": 4 * GIB, "commit": 8 * GIB})())
    with pytest.raises(wz.WslZeekError, match="insufficient_memory"):
        wz.run_zeek(pcap, tmp_path / "out", tmp_path)
    assert _real_engine_guard == []  # the gates stopped it; WSL was never even attempted


def test_env_flag_alone_grants_nothing(tmp_path):
    assert _auth({"AGNOBET_REAL_ENGINES": "1"})["reason"] == "scoped_consent_missing"
    assert _auth({})["reason"] == "real_engines_not_requested"
    env = _env(tmp_path)
    assert _auth(env | {"AGNOBET_REAL_ENGINES": "0"})["engines"] == frozenset()


def test_scoped_consent_token_expiry_and_scope(tmp_path):
    env = _env(tmp_path)
    assert _auth(env) == {"engines": frozenset({"suricata", "zeek"}), "reason": None}
    assert _auth(env | {"AGNOBET_REAL_ENGINES_TOKEN": "0" * 48})["reason"] == "scoped_consent_token_mismatch"
    assert _auth(env, now=1_000_000.0 + rec.MAX_TTL_S)["reason"] == "scoped_consent_expired"
    assert _auth(env, now=999_999.0)["reason"] == "scoped_consent_expired"
    assert _auth(_env(tmp_path, expires_at=1_000_000.0 + 2 * rec.MAX_TTL_S))["reason"] == "scoped_consent_expired"
    for field, value in (("capture", "allowed"), ("docker", "allowed"), ("network", "loopback"),
                         ("input", "any"), ("purpose", "x")):
        assert _auth(_env(tmp_path, **{field: value}))["reason"] == "scoped_consent_scope_invalid"
    forged = _env(tmp_path)
    body = json.loads((tmp_path / "consent.json").read_text()) | {"engines": ["dumpcap"]}
    (tmp_path / "consent.json").write_text(json.dumps(body))
    assert _auth(forged)["reason"] == "scoped_consent_scope_invalid"
    (tmp_path / "consent.json").write_text("{")
    assert _auth(env)["reason"] == "scoped_consent_unreadable"


def test_isolation_gates_are_checked_at_use(tmp_path):
    env = _env(tmp_path)
    assert _auth(env, docker=True)["reason"] == "docker_desktop_running_or_unknown"
    assert _auth(env, docker=None)["reason"] == "docker_desktop_running_or_unknown"
    assert _auth(env, memory=None)["reason"] == "memory_unknown"
    assert _auth(env, memory=5 * GIB)["reason"] == "memory_gate"  # Zeek keeps the unchanged 5.5 GiB gate
    suri = _env(tmp_path, engines=("suricata",))
    assert _auth(suri, memory=3 * GIB)["engines"] == frozenset({"suricata"})
    assert _auth(suri, memory=GIB)["reason"] == "memory_gate"     # 2 GiB host reserve


def test_capture_tools_and_docker_are_never_allowed():
    allowed = rec.allowed_programs({"engines": frozenset({"suricata", "zeek"}), "reason": None})
    assert allowed == {"suricata", "wsl"} and not allowed & rec.NEVER
    assert {"dumpcap", "tshark", "docker"} <= rec.NEVER
    assert rec.allowed_programs({"engines": frozenset(), "reason": "x"}) == frozenset()


def test_consent_needs_the_exact_phrase_and_stores_only_a_token_hash(tmp_path):
    with pytest.raises(rec.RealEngineBlocked, match="approval_phrase_mismatch"):
        rec.write_consent(tmp_path / "c.json", ["zeek"], "yes")
    with pytest.raises(rec.RealEngineBlocked, match="ttl_invalid"):
        rec.write_consent(tmp_path / "c.json", ["zeek"], rec.APPROVAL_PHRASE, ttl_s=rec.MAX_TTL_S + 1)
    token = rec.write_consent(tmp_path / "c.json", ["zeek"], rec.APPROVAL_PHRASE)
    text = (tmp_path / "c.json").read_text()
    assert token not in text and hashlib.sha256(token.encode()).hexdigest() in text


def test_program_name_parsing():
    assert rec.program_name([r"C:\Program Files\WSL\wsl.exe", "-l"]) == "wsl"
    assert rec.program_name('"C:\\Program Files\\Docker\\Docker\\Docker Desktop.exe" --x') == "docker desktop"
    assert rec.program_name("dumpcap.exe -D") == "dumpcap"
    assert rec.program_name(["x"], executable=Path(r"C:\Tools\TShark.EXE")) == "tshark"


def test_this_run_has_no_real_engine_authorisation():
    # Without a scoped consent the collection hook turns every real_engine test into a skip.
    assert rec.authorization()["engines"] == frozenset()


# ------------------------------------------------------------------ controlled runner (fake pytest process)


def test_runner_refuses_without_phrase_or_gates_and_never_runs_pytest():
    import run_real_engine_tests as runner

    calls = []
    fake = lambda *a, **k: calls.append((a, k))  # noqa: E731
    assert runner.main(["--engines", "zeek", "--approve", "yes"], run=fake, terminate_zeek=lambda: None) == 2
    denied = lambda env: {"engines": frozenset(), "reason": "memory_gate"}  # noqa: E731
    assert runner.main(["--engines", "zeek", "--approve", rec.APPROVAL_PHRASE], run=fake, authorization=denied,
                       terminate_zeek=lambda: None) == 2
    assert runner.main(["--engines", "dumpcap", "--approve", rec.APPROVAL_PHRASE], run=fake,
                       terminate_zeek=lambda: None) == 2
    assert calls == []


def test_runner_runs_only_real_engine_tests_with_a_scoped_token_and_cleans_up():
    import run_real_engine_tests as runner

    seen, terminated = {}, []

    def fake_run(cmd, cwd, env):
        seen["cmd"], seen["env"] = cmd, env
        seen["auth"] = rec.authorization(env, memory=lambda: 8 * GIB, docker=lambda: False)
        seen["consent_existed"] = Path(env["AGNOBET_REAL_ENGINES_CONSENT"]).is_file()
        return subprocess.CompletedProcess(cmd, 0)

    ok = lambda env: rec.authorization(env, memory=lambda: 8 * GIB, docker=lambda: False)  # noqa: E731
    rc = runner.main(["--engines", "suricata,zeek", "--approve", rec.APPROVAL_PHRASE], run=fake_run,
                     authorization=ok, terminate_zeek=lambda: terminated.append(1))
    assert rc == 0 and seen["consent_existed"] and seen["auth"]["engines"] == {"suricata", "zeek"}
    assert seen["cmd"][seen["cmd"].index("-m", 2) + 1] == "real_engine"
    assert not Path(seen["env"]["AGNOBET_REAL_ENGINES_CONSENT"]).exists()  # consent removed afterwards
    assert terminated == [1]  # only the Zeek distribution is terminated after a Zeek run
