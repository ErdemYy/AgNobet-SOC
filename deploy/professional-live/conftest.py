"""pytest bootstrap for the Windows standalone runtime.

`windows_budget.py` lives in `deploy/professor-demo/` and is copied next to the
runtime by `build.py`. Make the same module importable when the suite runs from
the source tree, so `pytest` no longer needs a manual PYTHONPATH.
"""
import sys
from pathlib import Path

_BUDGET_DIR = Path(__file__).resolve().parent.parent / "professor-demo"
if (_BUDGET_DIR / "windows_budget.py").is_file() and str(_BUDGET_DIR) not in sys.path:
    sys.path.append(str(_BUDGET_DIR))

