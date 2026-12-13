<#
.SYNOPSIS
  One command for the Windows SOC build: every automated test, and optionally the real isolated-lab
  PortScan acceptance (real dumpcap capture on the Npcap loopback lab, live detector, alert, incident).
.DESCRIPTION
  No Docker, no database. Nothing touches a physical network: the lab traffic is TCP connect only from
  127.77.0.10 to 127.77.0.20 on the loopback stack, and isolation is verified before every session.

  Usage (from any folder):
    powershell -ExecutionPolicy Bypass -File scripts\windows-soc-check.ps1            # all tests
    powershell -ExecutionPolicy Bypass -File scripts\windows-soc-check.ps1 -Lab       # + lab acceptance (admin)
    powershell -ExecutionPolicy Bypass -File scripts\windows-soc-check.ps1 -LabOnly   # lab acceptance only
    add -Build to also run the production web build.

  The lab acceptance needs an elevated PowerShell (Npcap AdminOnly) and a free port 47632: close the running
  AgNobet app first. Its results are written to %TEMP%\agnobet-lab-<time>\results.json.
#>
param([switch]$Lab, [switch]$LabOnly, [switch]$Build)

$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$py = Join-Path $repo '.venv\Scripts\python.exe'
$backend = Join-Path $repo 'deploy\professional-live'
$web = Join-Path $repo 'apps\web'
$results = New-Object System.Collections.Generic.List[object]

function Invoke-Step([string]$name, [string]$dir, [scriptblock]$cmd) {
  Write-Host "==> $name" -ForegroundColor Cyan
  Push-Location $dir
  $started = Get-Date
  try { & $cmd; $code = $LASTEXITCODE } catch { Write-Host $_ -ForegroundColor Red; $code = 1 } finally { Pop-Location }
  $ok = ($code -eq 0)
  $results.Add([pscustomobject]@{ Step = $name; Result = $(if ($ok) { 'PASS' } else { 'FAIL' });
                                  Seconds = [math]::Round(((Get-Date) - $started).TotalSeconds) })
  if (-not $ok) { Write-Host "FAILED: $name (exit $code)" -ForegroundColor Red }
}

if (-not (Test-Path $py)) { throw "Python environment missing: $py (run 'uv sync' once)" }

if (-not $LabOnly) {
  Invoke-Step 'Backend tests (pytest)' $backend { & $py -m pytest -q -p no:cacheprovider }
  Invoke-Step 'TypeScript' $web { npx tsc --noEmit }
  Invoke-Step 'ESLint' $web { npx eslint --max-warnings=0 . }
  Invoke-Step 'Web tests (Vitest)' $web { npx vitest run }
  if ($Build) {
    Invoke-Step 'Production web build' $web {
      $env:NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE = '1'; $env:NEXT_TELEMETRY_DISABLED = '1'
      $env:AGNOBET_API_INTERNAL_URL = 'http://127.0.0.1:47632'
      npx next build
    }
  }
}

if ($Lab -or $LabOnly) {
  $admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
  $busy = Get-NetTCPConnection -LocalPort 47632 -State Listen -ErrorAction SilentlyContinue
  if (-not $admin) {
    Write-Host 'Lab acceptance needs an elevated PowerShell (Npcap AdminOnly).' -ForegroundColor Yellow
    $results.Add([pscustomobject]@{ Step = 'Isolated lab acceptance'; Result = 'NOT RUN (not elevated)'; Seconds = 0 })
  } elseif ($busy) {
    Write-Host 'Port 47632 is in use: close the running AgNobet app, then run again.' -ForegroundColor Yellow
    $results.Add([pscustomobject]@{ Step = 'Isolated lab acceptance'; Result = 'NOT RUN (port 47632 busy)'; Seconds = 0 })
  } else {
    $out = Join-Path $env:TEMP ('agnobet-lab-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    New-Item -ItemType Directory -Path $out | Out-Null
    $json = Join-Path $out 'results.json'
    $env:PYTHONPATH = '.;..\professor-demo'
    Invoke-Step 'Isolated lab run (real loopback capture)' $backend {
      & $py ..\..\docs\evidence\portscan-lab-final\run_lab_final.py (Join-Path $out 'profile') $json 0
    }
    if (Test-Path $json) {
      Invoke-Step 'Isolated lab verdict' $backend { & $py lab_acceptance.py $json }
      Write-Host "Lab results: $json"
    }
  }
}

Write-Host ''
$results | Format-Table -AutoSize | Out-String | Write-Host
$failed = @($results | Where-Object { $_.Result -ne 'PASS' })
if ($failed.Count -eq 0) { Write-Host 'ALL CHECKS PASSED' -ForegroundColor Green; exit 0 }
Write-Host ("NOT ALL CHECKS PASSED: " + (($failed | ForEach-Object Step) -join ', ')) -ForegroundColor Red
exit 1
