# AgNobet Demo Kit: verify every file against MANIFEST-SHA256.txt (read-only).
# Usage: powershell -ExecutionPolicy Bypass -File scripts\verify-kit.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$manifest = Join-Path $root 'MANIFEST-SHA256.txt'
if (-not (Test-Path $manifest)) { Write-Host 'MANIFEST-SHA256.txt bulunamadi / not found'; exit 2 }
$bad = 0; $ok = 0
foreach ($line in Get-Content -Encoding UTF8 $manifest) {
    if ($line -notmatch '^([0-9a-f]{64})  (.+)$') { continue }
    $expected = $Matches[1]; $rel = $Matches[2]
    $path = Join-Path $root $rel
    if (-not (Test-Path -LiteralPath $path)) { Write-Host "EKSIK / MISSING  $rel"; $bad++; continue }
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLower()
    if ($actual -ne $expected) { Write-Host "DEGISTI / CHANGED $rel"; $bad++ } else { $ok++ }
}
Write-Host "Dogrulanan / verified: $ok  Sorunlu / problems: $bad"
if ($bad -gt 0) { exit 1 } else { exit 0 }
