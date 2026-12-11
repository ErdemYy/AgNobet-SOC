"""Repository-wide test guard: no test starts WSL, Docker, a capture tool or a real IDS engine by accident.

Every process a test creates goes through ``subprocess.Popen._execute_child``. Programs listed in
``real_engine_consent`` are refused there, and a test that even tried is failed at teardown, so a refusal
swallowed by product code (``except OSError``) is still visible. Only tests marked ``real_engine`` and run
through ``deploy/professional-live/run_real_engine_tests.py`` (scoped, expiring consent and isolation gates)
may start the engines their consent names. Capture tools and Docker stay refused even then.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "real_engine_consent", Path(__file__).parent / "deploy" / "professional-live" / "real_engine_consent.py")
rec = sys.modules.get("real_engine_consent")
if rec is None:  # one module instance, so tests and the guard share RealEngineBlocked
    rec = importlib.util.module_from_spec(_spec)
    sys.modules["real_engine_consent"] = rec
    _spec.loader.exec_module(rec)

_GUARDED = rec.NEVER | {p for progs in rec.ENGINES.values() for p in progs}
_AUTH = None


def _auth():
    global _AUTH
    if _AUTH is None:
        _AUTH = rec.authorization()
    return _AUTH


def pytest_configure(config):
    config.addinivalue_line("markers", "real_engine: starts an installed engine (Suricata and/or WSL Zeek); runs only "
                                       "through run_real_engine_tests.py with a scoped, expiring consent")
    config.addinivalue_line("markers", "expects_engine_block: the test checks that a process start is refused")


def pytest_collection_modifyitems(config, items):
    auth = None
    for item in items:
        if item.get_closest_marker("real_engine") is None:
            continue
        auth = auth or _auth()
        if not auth["engines"]:
            item.add_marker(pytest.mark.skip(reason=f"real engine refused: {auth['reason']}"))


@pytest.fixture(autouse=True)
def _real_engine_guard(request, monkeypatch):
    marked = request.node.get_closest_marker("real_engine") is not None
    allowed = rec.allowed_programs(_auth()) if marked else frozenset()
    attempts = []
    original = subprocess.Popen._execute_child

    def guarded(self, args, executable, *rest, **kw):
        name = rec.program_name(args, executable)
        if name in _GUARDED and name not in allowed:
            attempts.append(name)
            raise rec.RealEngineBlocked(f"test tried to start {name!r}; real engines need run_real_engine_tests.py")
        return original(self, args, executable, *rest, **kw)

    monkeypatch.setattr(subprocess.Popen, "_execute_child", guarded)
    yield attempts
    if attempts and request.node.get_closest_marker("expects_engine_block") is None:
        pytest.fail(f"blocked process start attempts: {sorted(set(attempts))}", pytrace=False)
