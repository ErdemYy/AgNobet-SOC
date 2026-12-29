"""pytest bootstrap for the Windows standalone runtime.

`windows_budget.py` lives in `deploy/professor-demo/` and is copied next to the
runtime by `build.py`. Make the same module importable when the suite runs from
the source tree, so `pytest` no longer needs a manual PYTHONPATH.
"""
import sys
from pathlib import Path

import pytest

_BUDGET_DIR = Path(__file__).resolve().parent.parent / "professor-demo"
if (_BUDGET_DIR / "windows_budget.py").is_file() and str(_BUDGET_DIR) not in sys.path:
    sys.path.append(str(_BUDGET_DIR))



@pytest.fixture(autouse=True)
def no_look_at_this_computer(monkeypatch):
    """MASTER-12B: no test reads this computer's adapters, printers or Wireshark's maker list."""
    import device_kinds
    import network_watch

    def refuse():
        raise OSError("not in a test")

    monkeypatch.setattr(network_watch, "_iphlpapi", refuse)
    monkeypatch.setattr(device_kinds, "_printer_ports", refuse)
    monkeypatch.setattr(device_kinds, "_manuf", refuse)
