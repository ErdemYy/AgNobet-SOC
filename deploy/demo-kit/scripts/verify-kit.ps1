# AgNobet Demo Kit: verify every file against MANIFEST-SHA256.txt (read-only).
# Usage: powershell -ExecutionPolicy Bypass -File scripts\verify-kit.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$manifest = Join-Path $root 'MANIFEST-SHA256.txt'
if (-not (Test-Path $manifest)) { Write-Host 'MANIFEST-SHA256.txt bulunamadi / not found'; exit 2 }
$bad = 0; $ok = 0; $listed = @{}
foreach ($line in Get-Content -Encoding UTF8 $manifest) {
    if ($line -notmatch '^([0-9a-f]{64})  (.+)$') { continue }
    $expected = $Matches[1]; $rel = $Matches[2]; $listed[$rel] = $true
    $path = Join-Path $root $rel
    if (-not (Test-Path -LiteralPath $path)) { Write-Host "EKSIK / MISSING  $rel"; $bad++; continue }
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLower()
    if ($actual -ne $expected) { Write-Host "DEGISTI / CHANGED $rel"; $bad++ } else { $ok++ }
}
# Files that are not in the manifest (anything added after the kit was built).
foreach ($f in Get-ChildItem -LiteralPath $root -Recurse -File -Force) {
    $rel = $f.FullName.Substring($root.Length).TrimStart('\').Replace('\', '/')
    if ($rel -in @('MANIFEST-SHA256.txt', '.agnobet-demo-kit')) { continue }
    if (-not $listed.ContainsKey($rel)) { Write-Host "LISTEDE YOK / NOT IN MANIFEST $rel"; $bad++ }
}
# Second, independent check: every PCAP in pcap\ must be a permitted recording with its catalogue pin.
$recordings = Join-Path $root 'pcap\RECORDINGS.json'
if (Test-Path -LiteralPath $recordings) {
    $pins = @{}
    foreach ($r in (Get-Content -Raw -Encoding UTF8 $recordings | ConvertFrom-Json).recordings) {
        if ($r.includedInKit) { $pins[$r.kitFile] = $r.sha256 }
    }
    foreach ($p in Get-ChildItem -LiteralPath (Join-Path $root 'pcap') -Filter *.pcap -File) {
        $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $p.FullName).Hash.ToLower()
        if (-not $pins.ContainsKey($p.Name)) { Write-Host "IZINSIZ PCAP / UNLISTED PCAP $($p.Name)"; $bad++ }
        elseif ($pins[$p.Name] -ne $actual) { Write-Host "PCAP PIN UYUSMUYOR / PIN MISMATCH $($p.Name)"; $bad++ }
        else { Write-Host "PCAP pin OK  $($p.Name)" }
    }
    foreach ($name in $pins.Keys) {
        if (-not (Test-Path -LiteralPath (Join-Path $root "pcap\$name"))) { Write-Host "EKSIK PCAP / MISSING PCAP $name"; $bad++ }
    }
} else { Write-Host 'RECORDINGS.json bulunamadi / not found'; $bad++ }
Write-Host "Dogrulanan / verified: $ok  Sorunlu / problems: $bad"
if ($bad -gt 0) { exit 1 } else { exit 0 }
