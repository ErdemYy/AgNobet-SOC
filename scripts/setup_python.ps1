# Creates AğNöbet's own Python 3.12.16 (.tools\python) and environment (.venv-agnobet) from uv.lock.
#   powershell -File scripts\setup_python.ps1 -Source <folder of an existing CPython 3.12.16>   copies it; no download
#   powershell -File scripts\setup_python.ps1 -Download                                         lets uv fetch it (python-build-standalone)
# The source is only read. PATH, the registry, other Pythons and the existing .venv are not changed.
param([string]$Source, [switch]$Download, [string]$Root = (Split-Path $PSScriptRoot))
$ErrorActionPreference = "Stop"
$version = "3.12.16"
$name = "cpython-$version-windows-x86_64-none"
$runtime = Join-Path $Root ".tools\python\$name"
$python = Join-Path $runtime "python.exe"
if (-not (Test-Path $python)) {
    if ($Source) {
        if ((& (Join-Path $Source "python.exe") -I -c "import platform; print(platform.python_version())") -ne $version) { throw "source is not CPython $version" }
        New-Item -ItemType Directory -Force $runtime | Out-Null
        Copy-Item (Join-Path $Source "*") $runtime -Recurse
    } elseif ($Download) {
        uv python install $version --install-dir (Join-Path $Root ".tools\python") --no-bin --no-registry
        if ($LASTEXITCODE) { throw "uv python install failed" }
    } else { throw "give -Source <folder> or -Download" }
}
$env:UV_PROJECT_ENVIRONMENT = Join-Path $Root ".venv-agnobet"
[string[]]$offline = if ($Download) { @() } else { @("--offline") }
uv sync --project $Root --all-packages --frozen --no-python-downloads --python $python @offline
if ($LASTEXITCODE) { throw "uv sync failed" }
& (Join-Path $env:UV_PROJECT_ENVIRONMENT "Scripts\python.exe") -c "import sys; print(sys.version); print(sys.base_prefix)"
