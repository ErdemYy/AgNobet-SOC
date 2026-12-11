# AgNobet Demo Kit: read-only readiness check of the presentation computer.
# Starts nothing (no Suricata, Zeek, WSL, Docker or capture) and changes no setting.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\check-readiness.ps1
$results = @()
function Add-Check($name, $ok, $detail) { $script:results += [pscustomobject]@{ Kontrol = $name; Durum = $(if ($ok) { 'HAZIR' } else { 'HAZIR DEGIL' }); Ayrinti = $detail } }

$base = if ($env:ProgramW6432) { $env:ProgramW6432 } else { $env:ProgramFiles }
$suricata = Join-Path $base 'Suricata\suricata.exe'
$pin = '5afc463e0e4f11634a2a1ed100d79e908506902e49f1f3633b5ce0d6b42a6672'
if (Test-Path -LiteralPath $suricata) {
    $sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $suricata).Hash.ToLower()
    Add-Check 'Suricata 8.0.8' ($sha -eq $pin) $(if ($sha -eq $pin) { 'ikili hash pin ile eslesiyor' } else { 'ikili hash pin ile eslesmiyor' })
} else { Add-Check 'Suricata 8.0.8' $false 'kurulu degil - kayitli sonuclar kullanilir' }

$distro = $null
try {
    Get-ChildItem 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss' -ErrorAction Stop | ForEach-Object {
        if ((Get-ItemProperty $_.PSPath).DistributionName -eq 'agnobet-zeek-9.0.2') { $distro = $true } }
} catch { }
Add-Check 'Zeek 9.0.2 (WSL)' ([bool]$distro) $(if ($distro) { 'dagitim kayitli (baslatilmadi)' } else { 'dagitim yok - analiz yalniz Suricata ile' })

$npcap = Get-Service npcap -ErrorAction SilentlyContinue
Add-Check 'Npcap' ($npcap -and $npcap.Status -eq 'Running') $(if ($npcap) { "$($npcap.Status)" } else { 'kurulu degil (yalniz canli lab icin gerekli)' })

$os = Get-CimInstance Win32_OperatingSystem
$freeMiB = [int]($os.FreePhysicalMemory / 1024)
Add-Check 'Bellek (2 GiB rezerv + 512 MiB motor)' ($freeMiB -ge 2560) "$freeMiB MiB bos"
Add-Check 'Zeek bellek kapisi (5.5 GiB)' ($freeMiB -ge 5632) "$freeMiB MiB bos"

$docker = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match '^(docker|com\.docker|dockerd)' }
Add-Check 'Docker kapali' (-not $docker) $(if ($docker) { 'Docker calisiyor - Zeek engellenir' } else { 'kapali' })

try {
    $bl = (New-Object -ComObject Shell.Application).NameSpace(17).ParseName('C:').ExtendedProperty('System.Volume.BitLockerProtection')
    $text = switch ($bl) { 1 { 'koruma acik' } 2 { 'koruma kapali' } 3 { 'sifreleme suruyor' } 4 { 'sifre cozme suruyor' } default { "durum $bl" } }
    Add-Check 'BitLocker (yalniz canli lab ve bilinmeyen PCAP icin)' ($bl -eq 1) $text
} catch { Add-Check 'BitLocker' $false 'okunamadi' }

Add-Check 'Internet' $true 'gerekmiyor'
$results | Format-Table -AutoSize
