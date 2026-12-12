# Phase 4K loopback-lab acceptance wrapper. Run from an ELEVATED PowerShell (Npcap is AdminOnly):
#   powershell -NoProfile -ExecutionPolicy Bypass -File docs\evidence\phase4k-live-network\run_acceptance.ps1
# Starts: process watcher, the built web app (127.0.0.1:47631), the in-process lab API (run_phase4k.py, NEW profile)
# and the Playwright UI script. Captures only the isolated loopback lab; never a physical adapter. Stops everything
# it started at the end. Results: acceptance-<stamp>.json, screens-<stamp>\, watch-<stamp>.jsonl in this folder.
$ErrorActionPreference = 'Stop'
$id = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run this from an elevated PowerShell (Npcap AdminOnly).'
}
$here = $PSScriptRoot
$repo = (Resolve-Path "$here\..\..\..").Path
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$work = Join-Path $env:TEMP "agnobet-phase4k-$stamp"
$control = Join-Path $work 'control'
New-Item -ItemType Directory -Force $control | Out-Null
$watchLog = Join-Path $here "watch-$stamp.jsonl"
$stop = Join-Path $work 'watch.stop'
$started = @()
try {
    $started += Start-Process powershell.exe -PassThru -WindowStyle Hidden -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass',
        '-File', "$repo\docs\evidence\phase4jr-license-release\process_watch.ps1", '-Out', $watchLog, '-Stop', $stop)
    $env:AGNOBET_API_INTERNAL_URL = 'http://127.0.0.1:47632'
    $env:NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE = '1'
    $env:AGNOBET_WEB_DIST_DIR = '.next-phase5c-4c0000000001'
    $env:NEXT_TELEMETRY_DISABLED = '1'
    $started += Start-Process pnpm.cmd -PassThru -WindowStyle Hidden -WorkingDirectory "$repo\apps\web" `
        -ArgumentList @('exec', 'next', 'start', '--hostname', '127.0.0.1', '--port', '47631')
    Start-Sleep -Seconds 6
    $env:PYTHONPATH = '..\professor-demo;.'
    $api = Start-Process "$repo\.venv\Scripts\python.exe" -PassThru -NoNewWindow -WorkingDirectory "$repo\deploy\professional-live" `
        -ArgumentList @('..\..\docs\evidence\phase4k-live-network\run_phase4k.py', (Join-Path $work 'profile'),
                        "..\..\docs\evidence\phase4k-live-network\acceptance-$stamp.json", $control)
    $started += $api
    Start-Sleep -Seconds 4
    & node "$here\phase4k_ui.cjs" (Join-Path $work 'profile') $control (Join-Path $here "screens-$stamp")
    "UI exit code: $LASTEXITCODE"
    $api.WaitForExit(120000) | Out-Null
    "API exit code: $($api.ExitCode)"
} finally {
    New-Item -ItemType File -Force $stop | Out-Null
    Start-Sleep -Seconds 3
    foreach ($p in $started) { if ($p -and -not $p.HasExited) { & taskkill.exe /PID $p.Id /T /F | Out-Null } }
    Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $work 'profile\ui-credentials.json')  # test passwords
    $left = @(Get-CimInstance Win32_Process -Filter "Name='dumpcap.exe'")
    "dumpcap left running: $($left.Count)"
    "Results: acceptance-$stamp.json, screens-$stamp, watch-$stamp.jsonl"
}
