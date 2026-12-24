"""The Windows package must contain every local module the launcher and server import."""
import ast
import json
from pathlib import Path

import pytest

from build import API_ORIGIN, RUNTIME_MODULES, check_no_runtime_disk_cache, check_web_api_origin

HERE = Path(__file__).resolve().parent
# copied by build.py from deploy/professor-demo and apps/ingest
SEPARATELY_COPIED = {"windows_budget.py", "zeek_source.py"}
# Traffic generators ship only as the loopback-only Attack Test Lab (attack_lab.py + virtual_lab.py isolation checks,
# owner request 2026-12-14); test_attack_lab pins every address they can use to 127.77.0.0/24.
NEVER_PACKAGED = set()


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
            if (HERE / f"{name}.py").is_file() or f"{name}.py" in SEPARATELY_COPIED:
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


def test_the_package_carries_the_research_extractor_itself(tmp_path):
    """AI-03: the shadow process must compute its windows with the reviewed files, byte for byte."""
    from build import REPO, SHADOW_EXTRACTOR, stage_runtime

    stage_runtime(tmp_path)
    packed, source = tmp_path / "research" / "ai", REPO / "research" / "ai"
    assert sorted(p.name for p in packed.iterdir()) == sorted(SHADOW_EXTRACTOR)
    for name in SHADOW_EXTRACTOR:
        assert (packed / name).read_bytes() == (source / name).read_bytes()
    assert not (tmp_path / "shadow-models").exists()      # no model is pinned, none is shipped


def _manifest(tmp_path, origin):
    rules = [{"source": f"{p}/:path*", "destination": f"{origin}{p}/:path*"} for p in ("/api", "/health")]
    (tmp_path / "routes-manifest.json").write_text(
        json.dumps({"rewrites": {"beforeFiles": [], "afterFiles": rules, "fallback": []}}), encoding="utf-8")
    return tmp_path


def test_web_build_must_proxy_to_the_local_windows_api(tmp_path):
    import server

    assert API_ORIGIN == f"http://{server.API_HOST}"
    check_web_api_origin(_manifest(tmp_path, API_ORIGIN))
    # The Docker default (127.0.0.1:8000) builds fine but yields HTTP 500 on every packaged API call.
    with pytest.raises(ValueError, match="AGNOBET_API_INTERNAL_URL"):
        check_web_api_origin(_manifest(tmp_path, "http://127.0.0.1:8000"))


# Phase 4I: Next standalone output carries the build machine's absolute project paths.
BUILD_ROOT = Path("D:/builder/src/agnobet")  # synthetic; never the real machine path


def _standalone(tmp_path, root=BUILD_ROOT, app_dir=None, extra=None, crlf=False):
    project = tmp_path / "apps" / "web"
    dist = project / ".next-phase5c-0123456789ab"
    dist.mkdir(parents=True)
    config = {"distDir": "./.next-phase5c-0123456789ab", "outputFileTracingRoot": str(root),
              "turbopack": {"root": str(root)}, "repoRoot": str(root), "env": {}}
    config.update(extra or {})
    nl = "\r\n" if crlf else "\n"
    server_js = nl.join(["const path = require('path')", "const dir = path.join(__dirname)", "process.chdir(__dirname)",
                         "const nextConfig = " + json.dumps(config, separators=(",", ":")), "startServer({ dir })", ""])
    (project / "server.js").write_bytes(server_js.encode("utf-8"))
    rsf = {"version": 1, "config": json.loads(json.dumps(config)),
           "appDir": str(app_dir or Path(root) / "apps" / "web"), "files": ["server.js"]}
    (dist / "required-server-files.json").write_bytes(json.dumps(rsf, indent=2).encode("utf-8"))
    return project, dist.name


def test_standalone_build_root_is_relocated_to_the_bundle_layout(tmp_path):
    from build import relocate_standalone_paths

    project, dist = _standalone(tmp_path)
    relocate_standalone_paths(project, dist, BUILD_ROOT)
    server_js = (project / "server.js").read_text(encoding="utf-8")
    rsf = json.loads((project / dist / "required-server-files.json").read_text(encoding="utf-8"))
    assert "builder" not in server_js and "builder" not in json.dumps(rsf)
    embedded = json.loads(server_js.split("const nextConfig = ", 1)[1].splitlines()[0])
    for cfg in (embedded, rsf["config"]):
        assert cfg["outputFileTracingRoot"] == cfg["turbopack"]["root"] == cfg["repoRoot"] == "../.."
        assert cfg["distDir"] == "./.next-phase5c-0123456789ab"
    assert rsf["appDir"] == "."
    # The layout is preserved: the project resolves to apps/web relative to the tracing root.
    # Deterministic: a second, independent run gives identical bytes.
    first = (project / "server.js").read_bytes()
    other, dist2 = _standalone(tmp_path / "again")
    relocate_standalone_paths(other, dist2, BUILD_ROOT)
    assert (other / "server.js").read_bytes() == first


def test_standalone_relocation_keeps_crlf_line_endings(tmp_path):
    from build import relocate_standalone_paths

    project, dist = _standalone(tmp_path, crlf=True)
    relocate_standalone_paths(project, dist, BUILD_ROOT)
    data = (project / "server.js").read_bytes()
    assert data.count(b"\r\n") == 5 and b"builder" not in data


@pytest.mark.parametrize("case", ["other_root", "app_dir", "stray_path", "missing_field"])
def test_standalone_relocation_fails_closed_on_unexpected_paths(tmp_path, case):
    from build import relocate_standalone_paths

    if case == "other_root":
        project, dist = _standalone(tmp_path, root=Path("E:/elsewhere/agnobet"))
        match = "not the build root"
    elif case == "app_dir":
        project, dist = _standalone(tmp_path, app_dir=Path("E:/elsewhere/web"))
        match = "appDir"
    elif case == "stray_path":
        project, dist = _standalone(tmp_path, extra={"cacheHandler": str(BUILD_ROOT / "cache.js")})
        match = "still carries the build root"
    else:
        project, dist = _standalone(tmp_path)
        text = (project / "server.js").read_text(encoding="utf-8").replace('"repoRoot"', '"repoRootX"')
        (project / "server.js").write_text(text, encoding="utf-8")
        match = "lacks repoRoot"
    before = (project / "server.js").read_bytes()
    with pytest.raises(ValueError, match=match):
        relocate_standalone_paths(project, dist, BUILD_ROOT)
    assert (project / "server.js").read_bytes() == before  # nothing written on refusal


@pytest.mark.parametrize("extra, ok", [
    ({"experimental": {"isrFlushToDisk": False}, "images": {"unoptimized": True}}, True),
    ({}, False),                                                                   # Next defaults: writes to disk
    ({"experimental": {"isrFlushToDisk": True}, "images": {"unoptimized": True}}, False),
    ({"experimental": {"isrFlushToDisk": False}, "images": {"unoptimized": False}}, False),
])
def test_shipped_next_config_never_caches_into_the_install_folder(tmp_path, extra, ok):
    project, _ = _standalone(tmp_path, extra=extra)
    if ok:
        check_no_runtime_disk_cache(project)
    else:
        with pytest.raises(ValueError):
            check_no_runtime_disk_cache(project)


def test_the_package_carries_the_log_check_of_the_main_system(tmp_path):
    """B18: without the file next to it, the packaged soc_engine could not be imported at all."""
    from build import ZEEK_SOURCE, stage_runtime

    stage_runtime(tmp_path)
    assert (tmp_path / "zeek_source.py").read_bytes() == ZEEK_SOURCE.read_bytes()
    assert "agnobet" not in {n.split(".")[0] for n in local_imports(ZEEK_SOURCE)}
