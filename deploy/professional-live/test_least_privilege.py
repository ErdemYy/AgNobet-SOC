"""Children that need no administrator rights do not get them. Real local child processes; no network, no capture."""
import subprocess
import sys

import pytest

import launch
import least_privilege as lp
import model_runtime
import windows_job

REPORT = ("import sys,ctypes;sys.path.insert(0,sys.argv[1]);import least_privilege as l;"
          "print(hex(l.integrity()),ctypes.windll.shell32.IsUserAnAdmin(),sys.stdin.read().strip())")
HERE = str(launch.ROOT)
elevated = pytest.mark.skipif(lp.integrity() <= lp.MEDIUM, reason="this shell is not elevated; nothing to drop")


def report(popen):
    child = popen([sys.executable, "-c", REPORT, HERE], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                  stderr=subprocess.PIPE, text=True)
    out, err = child.communicate("ok", timeout=30)
    assert child.returncode == 0, err
    return out.split()


def test_the_child_runs_at_medium_integrity_without_administrator_rights():
    assert report(lp.Popen) == ["0x2000", "0", "ok"]


@elevated
def test_a_plain_child_would_have_inherited_the_rights():
    assert report(subprocess.Popen)[:2] == ["0x3000", "1"]


@elevated
def test_the_token_drops_administrator_privileges():
    out = lp.Popen(["C:/Windows/System32/whoami.exe", "/priv", "/fo", "csv", "/nh"], stdin=subprocess.DEVNULL,
                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).communicate(timeout=30)[0].decode("latin1")
    for name in ("SeDebugPrivilege", "SeLoadDriverPrivilege", "SeTakeOwnershipPrivilege", "SeBackupPrivilege",
                 "SeRestorePrivilege", "SeImpersonatePrivilege"):
        assert name not in out


@elevated
def test_no_restricted_token_means_no_child(monkeypatch):
    def refuse():
        raise OSError("no token")
    monkeypatch.setattr(lp, "restricted_token", refuse)
    monkeypatch.setattr(lp.A, "CreateProcessAsUserW", lambda *a: pytest.fail("started anyway"))
    with pytest.raises(OSError, match="no token"):
        lp.Popen([sys.executable, "-c", "pass"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                 stderr=subprocess.DEVNULL)


def test_environment_exit_code_and_termination_behave_like_popen(tmp_path):
    null = subprocess.DEVNULL
    code = "import os,sys;sys.exit(7 if os.environ.get('LP_X')=='ğ=1' and os.getcwd()==sys.argv[1] else 1)"
    env = {**__import__("os").environ, "LP_X": "ğ=1"}
    child = lp.Popen([sys.executable, "-c", code, str(tmp_path)], stdin=null, stdout=null, stderr=null, env=env,
                     cwd=tmp_path)
    assert child.wait(30) == 7
    slow = lp.Popen([sys.executable, "-c", "import time;time.sleep(60)"], stdin=null, stdout=null, stderr=null)
    assert slow.poll() is None
    slow.terminate()
    assert slow.wait(10) is not None


def test_the_child_can_still_be_bound_to_a_job_that_ends_it():
    null = subprocess.DEVNULL
    child = lp.Popen([sys.executable, "-c", "import time;time.sleep(60)"], stdin=null, stdout=null, stderr=null)
    job = windows_job.create(64)
    windows_job.assign(job, int(child._handle))
    windows_job.API.CloseHandle(job)
    assert child.wait(10) is not None


def test_the_product_uses_it_for_the_web_server_the_model_worker_and_the_browser(monkeypatch):
    import inspect

    source = inspect.getsource(launch)
    assert "least_privilege.Popen(self.command" in source
    assert "WebServer([str(ROOT / \"node\"" in source
    assert "startfile" not in source
    assert "subprocess.Popen" not in source
    assert "least_privilege.Popen([sys.executable" in inspect.getsource(model_runtime.ModelRuntime._start)
    seen = []
    lp.open_url("http://127.0.0.1:47631/login", popen=lambda args, **k: seen.append(args))
    assert seen[0][0].lower().endswith("system32\\rundll32.exe")
    assert seen[0][2] == "http://127.0.0.1:47631/login"
