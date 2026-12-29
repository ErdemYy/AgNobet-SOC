# MASTER-09. Records this computer's own traffic for training, started and stopped by its user.
# Only packets to or from this network card, first 128 bytes of each, into local files.
# At most six hours and 15 GB in one run, less when the disk has less room. Nothing is sent anywhere. -Check starts no recording.
param([switch]$Check, [string]$Folder = (Join-Path $env:LOCALAPPDATA 'AgNobet\kendi-kayit'))
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Stop-WithReason([string]$Why) { Write-Host ''; Write-Host $Why -ForegroundColor Yellow; exit 1 }

$tool = @((Join-Path $env:ProgramFiles 'Wireshark\dumpcap.exe')) | Where-Object { Test-Path -LiteralPath $_ }
if (-not $tool) { Stop-WithReason 'Wireshark bulunamadı. Kayıt için Wireshark ve Npcap gerekir.' }
$route = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
    Sort-Object { $_.RouteMetric + $_.InterfaceMetric } | Select-Object -First 1
if (-not $route) { Stop-WithReason 'İnternete bağlı bir ağ kartı bulunamadı.' }
$card = Get-NetAdapter -InterfaceIndex $route.ifIndex
if ($card.Virtual) { Stop-WithReason 'Bağlantı bir VPN veya sanal kart üzerinden gidiyor. VPN kapalıyken deneyin.' }
$address = (Get-NetIPAddress -InterfaceIndex $route.ifIndex -AddressFamily IPv4 | Select-Object -First 1).IPAddress
$filter = 'ip and ether host ' + $card.MacAddress.Replace('-', ':')
$drive = (Get-Item -LiteralPath $env:LOCALAPPDATA).PSDrive
if ($drive.Free -lt 6GB) { Stop-WithReason 'Diskte en az 6 GB boş yer gerekir.' }
# Files of 100 MB; at least 2 GB of the disk stay free.
$parts = [int][math]::Min(150, [math]::Floor(($drive.Free - 2GB) / 100MB))

# The recorder, its kernel buffer, the counter and this window need about 0.13 GB together (measured).
# Half a gigabyte free, and 0.3 that Windows can still promise, leave room; other programs may stay open.
# Whether a busy computer is too slow is not guessed from a percentage: the rehearsal below tries it.
$system = Get-CimInstance Win32_OperatingSystem
$memory = $system.FreePhysicalMemory / 1MB
$promised = $system.FreeVirtualMemory / 1MB
$load = (1..3 | ForEach-Object {
    (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average; Start-Sleep -Milliseconds 500
} | Measure-Object -Average).Average
Write-Host ('  Disk: {0:N0} GB boş (en az 6)   Bellek: {1:N1} GB boş (en az 0,5)   Ayrılabilir: {2:N1} GB (en az 0,3)   İşlemci: %{3:N0} dolu' -f ($drive.Free / 1GB), $memory, $promised, $load)
if ($memory -lt 0.5 -or $promised -lt 0.3) { Stop-WithReason 'Bellek tükenmek üzere. Biraz sonra yeniden deneyin.' }
if ($memory -lt 1.5) { Write-Host '  Bilgi: Boş bellek az. Kayıt düşük bellekle çalışır; diğer programlar açık kalabilir.' }

# The real recorder program, this disk, invented packets at the busiest rate of the first two days; no network card.
$python = Join-Path $root '.venv-agnobet\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { Stop-WithReason 'Projenin Python ortamı bulunamadı.' }
Push-Location $root
try { & $python -B -m research.ai.own_day rehearse } finally { Pop-Location }
if ($LASTEXITCODE -ne 0) { Stop-WithReason 'Bilgisayar şu anda paketleri kaçırmadan yazamıyor. Yoğun iş azalınca yeniden deneyin.' }
if (Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue | Where-Object BatteryStatus -eq 1) {
    Write-Host '  Uyarı: Bilgisayar pille çalışıyor. Altı saatlik kayıt için şarja takın.' -ForegroundColor Yellow }
# Its card stays up when it is not connected; only an address of its own means that it is.
$tailnet = Get-NetAdapter -ErrorAction SilentlyContinue |
    Where-Object { $_.Status -eq 'Up' -and $_.InterfaceDescription -like '*Tailscale*' } |
    Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object IPAddress -notlike '169.254.*'
if ($tailnet) { Write-Host '  Uyarı: Tailscale bağlı. Kayıt boyunca bağlantısını kesin.' -ForegroundColor Yellow }
if ($Check) { Write-Host 'Hazır: Wireshark, ağ kartı, adres, disk, bellek ve prova uygun. Kayıt başlatılmadı.'; exit 0 }

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { Stop-WithReason 'Kayıt yönetici izni ister. Windows sorduğunda Evet deyin.' }

Write-Host 'AğNöbet · eğitim için kendi trafiğimi kaydet' -ForegroundColor Cyan
Write-Host ''
Write-Host '  Yalnız bu bilgisayarın trafiği kaydedilir ve bu bilgisayarda kalır.'
Write-Host '  Her paketin ilk 128 baytı yazılır. Bunun içinde girdiğiniz site adları olabilir.'
Write-Host '  Bilgisayarı her zamanki gibi kullanın. Durdurmak için bu pencerede Ctrl+C.'
Write-Host ('  Kayıt en geç 6 saat veya {0:N0} GB sonunda kendiliğinden durur.' -f ($parts / 10))
Write-Host ''
$answer = Read-Host 'Bu bilgisayar ve bu ağ benim, kaydı başlat (E/H)'
if ($answer -notmatch '^[eE]') { Write-Host 'Kayıt başlatılmadı.'; exit 0 }

$run = Join-Path $Folder (Get-Date -Format 'yyyyMMdd-HHmmss')
New-Item -ItemType Directory -Force -Path $run | Out-Null
@{ ownComputer = $true; ownNetwork = $true; address = $address } | ConvertTo-Json |
    Out-File -LiteralPath (Join-Path $run 'beyan.json') -Encoding utf8

# Keeps Windows from falling asleep while this window is open; no setting is changed.
$power = Add-Type -Name Power -Namespace AgNobet -PassThru -MemberDefinition `
    ('[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint flags);' +
     '[DllImport("kernel32.dll")] public static extern bool K32EmptyWorkingSet(IntPtr process);')
[void]$power::SetThreadExecutionState([uint32]'0x80000001')
# While dumpcap stands still, packets wait in a kernel buffer of up to 64 MB instead of 2; Npcap takes that memory
# only when it is needed. Only dumpcap itself runs at high priority. What it says goes to a local file: at the end
# that is how many packets were missed, and without that number the recording is not measured.
$log = Join-Path $run 'dumpcap.txt'
$list = '-i', ('\Device\NPF_' + $card.InterfaceGuid), '-p', '-q', '-B', '64', '-F', 'pcap', '-s', '128', '-f', "`"$filter`"",
    '-b', 'duration:1800', '-b', 'filesize:100000', '-a', "files:$parts", '-a', 'duration:21600',
    '-w', ('"' + (Join-Path $run 'kayit.pcap') + '"')
$recorder = $null
try {
    $recorder = Start-Process -FilePath $tool -ArgumentList $list -NoNewWindow -PassThru -RedirectStandardError $log
    try { $recorder.PriorityClass = 'High' } catch { Write-Host '  Uyarı: Öncelik yükseltilemedi.' -ForegroundColor Yellow }
    Write-Host ('  Kayıt sürüyor, başlangıç {0:HH.mm}. Bitirmek için Ctrl+C.' -f (Get-Date)) -ForegroundColor Green
    Write-Host '  Pencereyi çarpıdan kapatmayın: kaçan paket sayısı yazılamaz ve kayıt ölçümde sayılmaz.'
    # This window only waits now; the memory it needed for the checks goes back to the computer.
    [GC]::Collect(); [void]$power::K32EmptyWorkingSet([Diagnostics.Process]::GetCurrentProcess().Handle)
    while (-not $recorder.WaitForExit(1000)) { }
} finally {
    if ($recorder) { [void]$recorder.WaitForExit(30000) }  # Ctrl+C reaches dumpcap too; it closes its file first
    [void]$power::SetThreadExecutionState([uint32]'0x80000000')
    $size = (Get-ChildItem -LiteralPath $run -Filter 'kayit*' | Measure-Object Length -Sum).Sum
    $said = [string](Get-Content -LiteralPath $log -Raw -ErrorAction SilentlyContinue)
    Write-Host ''
    if (-not $size) { Write-Host 'Kayıt başlayamadı. dumpcap şunu yazdı:' -ForegroundColor Yellow; Write-Host $said }
    else { Write-Host ('Kayıt bitti: {0:N0} MB.' -f ($size / 1MB)) -ForegroundColor Green }
    if ($said -match 'dropped on interface .*: (\d+)/(\d+) \(pcap') { Write-Host ('Alınan paket: {0}   Kaçan paket: {1}' -f $Matches[1], $Matches[2]) }
}
