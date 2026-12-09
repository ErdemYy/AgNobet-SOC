"""The Windows package must contain every local module the launcher and server import."""
import ast
from pathlib import Path

from build import RUNTIME_MODULES

HERE = Path(__file__).resolve().parent
SEPARATELY_COPIED = {"windows_budget.py"}   # copied from deploy/professor-demo by build.py
NEVER_PACKAGED = {"virtual_lab.py"}         # active loopback probe; lab drivers only


def local_imports(path):
    """All imports of sibling modules, including function-level (lazy) imports."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module.split(".")[0]]
        for name in names:
            if (HERE / f"{name}.py").is_file() or name == "windows_budget":
                found.add(f"{name}.py")
    return found


def test_runtime_modules_cover_transitive_imports():
    needed, queue = set(), ["launch.py", "server.py", "model_worker.py"]
    while queue:
        name = queue.pop()
        if name in needed:
            continue
        needed.add(name)
        if name in SEPARATELY_COPIED:
            continue
        queue.extend(local_imports(HERE / name))
    missing = needed - set(RUNTIME_MODULES) - SEPARATELY_COPIED
    assert not missing, f"build.py would ship a package that cannot import: {sorted(missing)}"


def test_runtime_modules_exist_and_exclude_probe_tools():
    assert len(RUNTIME_MODULES) == len(set(RUNTIME_MODULES))
    for name in RUNTIME_MODULES:
        assert (HERE / name).is_file(), name
        assert not name.startswith("test_")
    assert not NEVER_PACKAGED & set(RUNTIME_MODULES)
