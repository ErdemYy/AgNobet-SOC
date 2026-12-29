"""The DEMO fixture tools must refuse anything that is not their own throwaway profile (V2-01C)."""

import http.server
import json
import shutil
import subprocess
import threading
from pathlib import Path

import pytest
import v2_fixture_api

PROXY = Path(__file__).with_name("v2_fixture_proxy.mjs")
NODE = shutil.which("node")
TOKEN = "0123456789abcdef0123456789abcdef"


def run_proxy(*args):
    return subprocess.run([NODE, str(PROXY), *args], capture_output=True, text=True, timeout=30, check=False)


@pytest.fixture
def api():
    """A loopback API whose proof answer each test chooses; None behaves like a production API (404)."""
    state = {"token": None, "paths": []}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            state["paths"].append(self.path)
            body = json.dumps({"disposable": True, "token": state["token"]}).encode()
            self.send_response(200 if state["token"] else 404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{server.server_port}"
    yield state
    server.shutdown()
    server.server_close()


def test_new_profile_is_fresh_and_outside_installed_data(monkeypatch, tmp_path):
    profile = v2_fixture_api.new_profile()
    try:
        assert not profile.exists()
        assert profile.parent.name.startswith(v2_fixture_api.PREFIX)
    finally:
        profile.parent.rmdir()
    installed = tmp_path / "AgNobet"
    installed.mkdir()
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(v2_fixture_api.tempfile, "mkdtemp", lambda prefix: str(_mkdir(installed / f"{prefix}x")))
    with pytest.raises(SystemExit, match="refused"):
        v2_fixture_api.new_profile()


def _mkdir(path):
    path.mkdir()
    return path


@pytest.mark.skipif(NODE is None, reason="node is not installed")
class TestProxyRefuses:
    def test_without_a_profile(self):
        result = run_proxy()
        assert result.returncode == 2
        assert "--profile" in result.stderr

    def test_a_profile_without_the_marker(self, tmp_path):
        assert run_proxy("--profile", str(tmp_path)).returncode == 2

    def test_a_remote_upstream(self, tmp_path):
        result = run_proxy("--profile", str(tmp_path), "--upstream", "http://192.0.2.1:47632")
        assert result.returncode == 2
        assert "127.0.0.1" in result.stderr

    @pytest.mark.parametrize("answer", [None, "f" * 32])
    def test_an_api_that_cannot_prove_it_is_disposable(self, api, tmp_path, answer):
        (tmp_path / v2_fixture_api.MARKER).write_text(TOKEN, encoding="utf-8")
        api["token"] = answer
        result = run_proxy("--profile", str(tmp_path), "--upstream", api["url"])
        assert result.returncode == 2
        assert api["paths"] == [v2_fixture_api.PROOF_PATH]
