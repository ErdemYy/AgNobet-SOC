param([switch]$NoPause, [switch]$ServicesOnly)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
Set-Location -LiteralPath $root
$runtime = Join-Path $env:LOCALAPPDATA 'AgNobet\desktop-launcher'
$runtimeProfile = Join-Path $env:LOCALAPPDATA 'AgNobet\local-dev\runtime.env'
New-Item -ItemType Directory -Path $runtime -Force | Out-Null
$webUrl = 'http://127.0.0.1:3000'
$apiUrl = 'http://127.0.0.1:8000'
$mutex = New-Object Threading.Mutex($false, 'Local\AgNobet.DesktopLauncher')
$locked = $false
function Say($message) { Write-Host ('[AgNobet] ' + $message) -ForegroundColor Cyan }
function Wait-For($label, [scriptblock]$probe, [int]$seconds = 180, $process = $null) {
    Say $label
    $until = [DateTime]::UtcNow.AddSeconds($seconds)
    do {
        if (& $probe) { return }
        if ($process) {
            $process.Refresh()
            if ($process.HasExited) { throw "Servis işlemi kapandı (çıkış kodu: $($process.ExitCode)). Günlükler: $runtime" }
        }
        Start-Sleep -Seconds 2
    } while ([DateTime]::UtcNow -lt $until)
    throw "$label Zaman aşımı. Mevcut servisler durdurulmadı. Günlükler: $runtime"
}
function Is-Ready($url) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri "$url/health/ready" -TimeoutSec 5
        $j = $r.Content | ConvertFrom-Json
        return ($r.StatusCode -eq 200 -and $j.status -eq 'ready' -and $j.checks.database.status -eq 'up' -and $j.checks.redis.status -eq 'up')
    } catch { return $false }
}
function Is-Web {
    if (!(Is-Ready $webUrl)) { return $false }
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri "$webUrl/login" -TimeoutSec 10
        return ($r.StatusCode -eq 200 -and $r.Content -match 'AğNöbet|A&#x11F;N|A&#287;N|Ağ<span|agnobet')
    } catch { return $false }
}
function Has-Listener($port) {
    return [bool](Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
}
function Start-App($name, $exe, $arguments, $port, $workingDirectory = $root) {
    $stateFile = Join-Path $runtime "$name.json"
    if (Has-Listener $port) { Say "$name portu kullanımda; mevcut servisin hazır olması beklenecek."; return }
    if (Test-Path $stateFile) {
        $state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
        $existing = Get-Process -Id $state.pid -ErrorAction SilentlyContinue
        if ($existing -and $existing.StartTime.ToUniversalTime().Ticks.ToString() -eq $state.startTicks) {
            Say "$name zaten başlatılmış; ikinci süreç oluşturulmuyor."; return
        }
    }
    if (!(Test-Path -LiteralPath $exe)) { throw "$name bağımlılığı bulunamadı: $exe. Otomatik kurulum yapılmadı." }
    Say "$name başlatılıyor..."
    $p = Start-Process -FilePath $exe -ArgumentList $arguments -WorkingDirectory $workingDirectory -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runtime "$name.stdout.log") -RedirectStandardError (Join-Path $runtime "$name.stderr.log") -PassThru
    @{pid=$p.Id;startTicks=$p.StartTime.ToUniversalTime().Ticks.ToString()} | ConvertTo-Json | Set-Content -LiteralPath $stateFile -Encoding UTF8
    return $p
}
function Is-DockerReady {
    # Windows PowerShell 5.1 must not turn an expected closed-engine stderr
    # response into a terminating exception before Docker Desktop is started.
    $savedPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & docker info --format '{{.ServerVersion}}' *> $null
        return ($LASTEXITCODE -eq 0)
    } finally { $ErrorActionPreference = $savedPreference }
}
function Get-Container($service) {
    $ids = @(& docker ps -a --filter 'label=com.docker.compose.project=agnobet' --filter "label=com.docker.compose.service=$service" --filter "name=^/agnobet-$service-1$" --format '{{.ID}}')
    if ($LASTEXITCODE -ne 0) { throw 'Docker container listesi okunamadı.' }
    if ($ids.Count -gt 1) { throw "$service için birden fazla container bulundu; otomatik seçim yapılmadı." }
    if ($ids.Count -eq 0) { return $null }
    $c = ((& docker inspect $ids[0]) | ConvertFrom-Json)[0]
    if ($LASTEXITCODE -ne 0) { throw "$service container bilgisi okunamadı." }
    $dir = $c.Config.Labels.'com.docker.compose.project.working_dir'
    if (!$dir -or [IO.Path]::GetFullPath($dir).TrimEnd('\') -ne $root.TrimEnd('\')) { throw "$service başka bir proje dizinine ait; işlem yapılmadı." }
    return $c
}
try {
    try { $locked = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $locked = $true }
    if (!$locked) {
        Say 'Diğer başlatma işlemi bekleniyor; ikinci servis açılmayacak.'
        try { $locked = $mutex.WaitOne(600000) } catch [Threading.AbandonedMutexException] { $locked = $true }
        if (!$locked) { throw 'Önceki başlatma halen sürüyor. Açık başlatma penceresini kontrol edin.' }
    }
    if (!$ServicesOnly) {
        $chrome = @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe", "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe") | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        if (!$chrome) { throw 'Google Chrome bulunamadı. Chrome kurulumunu kontrol edin.' }
    }
    if (!(Is-Ready $apiUrl) -or !(Is-Web)) {
        if (!(Get-Command docker.exe -ErrorAction SilentlyContinue)) { throw 'Docker Desktop bulunamadı.' }
        if (!(Is-DockerReady)) {
            $desktop = @("$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe", "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe") | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
            if (!$desktop) { throw 'Docker Desktop uygulaması bulunamadı.' }
            if (!(Get-Process -Name 'Docker Desktop' -ErrorAction SilentlyContinue)) { Start-Process -FilePath $desktop -WindowStyle Hidden }
            Wait-For 'Docker Engine bekleniyor...' { Is-DockerReady } 240
        }
        foreach ($service in @('postgres','redis')) {
            $c = Get-Container $service
            if (!$c) {
                # Provision only a missing service. Never recreate an existing container,
                # pull/build an image, or select a Phase 5C/production/lab stack.
                $composeArgs = @('compose','--project-name','agnobet','--project-directory',$root,'--env-file',(Join-Path $root '.env'))
                if (Test-Path (Join-Path $root '.env.local')) { $composeArgs += @('--env-file',(Join-Path $root '.env.local')) }
                $composeArgs += @('-f',(Join-Path $root 'docker-compose.yml'))
                if ($service -eq 'redis' -and (Test-Path (Join-Path $root 'docker-compose.acl.yml'))) {
                    throw 'Redis container bulunamadı. Mevcut ACL/veri yapısını korumak için otomatik yeniden oluşturma yapılmadı.'
                }
                & docker @composeArgs up -d --no-deps --no-recreate --no-build --pull never $service
                if ($LASTEXITCODE -ne 0) { throw "$service başlatılamadı; image indirme veya derleme yapılmadı." }
                $c = Get-Container $service
            } elseif (!$c.State.Running) {
                Say "$service mevcut container başlatılıyor..."
                & docker start $c.Id | Out-Null
                if ($LASTEXITCODE -ne 0) { throw "$service başlatılamadı." }
            } else { Say "$service zaten çalışıyor." }
            $containerId = $c.Id
            Wait-For "$service gerçek Docker health kontrolü bekleniyor..." {
                $health = & docker inspect --format '{{.State.Health.Status}}' $containerId 2>$null
                return ($LASTEXITCODE -eq 0 -and $health -eq 'healthy')
            } 120
        }
        if (!(Is-Ready $apiUrl)) {
            $python = Join-Path $root '.venv\Scripts\python.exe'
            $backendArguments = '-m agnobet_api'
            if (Test-Path -LiteralPath $runtimeProfile -PathType Leaf) {
                $backendArguments = '-m dotenv -f "' + $runtimeProfile + '" run --override -- "' + $python + '" -m agnobet_api'
            }
            $oldApiPort = $env:AGNOBET_API_PORT
            try {
                $env:AGNOBET_API_PORT = '8000'
                $backendProcess = Start-App 'backend' $python $backendArguments 8000
            } finally { $env:AGNOBET_API_PORT = $oldApiPort }
            Wait-For 'API /health/ready (veritabanı, şema ve Redis) bekleniyor...' { Is-Ready $apiUrl } 120 $backendProcess
        }
        if (!(Is-Web)) {
            $node = (Get-Command node.exe -ErrorAction Stop).Source
            $next = Join-Path $root 'apps\web\node_modules\next\dist\bin\next'
            if (!(Test-Path -LiteralPath $next)) { throw 'Frontend bağımlılıkları eksik. Otomatik paket kurulumu yapılmadı.' }
            $oldNodeOptions = $env:NODE_OPTIONS
            $oldApiOrigin = $env:AGNOBET_API_INTERNAL_URL
            try {
                $env:AGNOBET_API_INTERNAL_URL = $apiUrl
                $env:NODE_OPTIONS = ($oldNodeOptions + ' --require ' + [char]34 + ((Join-Path $PSScriptRoot 'next-config-compat.cjs').Replace('\','/')) + [char]34).Trim()
                $frontendProcess = Start-App 'frontend' $node ('"' + $next + '" dev "' + (Join-Path $root 'apps\web') + '" --hostname 127.0.0.1 --port 3000') 3000 (Join-Path $root 'apps\web')
            } finally {
                $env:NODE_OPTIONS = $oldNodeOptions
                $env:AGNOBET_API_INTERNAL_URL = $oldApiOrigin
            }
            Wait-For 'Web /login ve BFF /health/ready bekleniyor...' { Is-Web } 240 $frontendProcess
        }
    }
    if ($ServicesOnly) { Say "Hazır: $webUrl" }
    else {
        Say "Hazır. Google Chrome açılıyor: $webUrl"
        Start-Process -FilePath $chrome -ArgumentList $webUrl
    }
} catch {
    Write-Host "`nAğNöbet başlatılamadı: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Mevcut kayıtlar, oturum ve güvenlik ayarları değiştirilmedi. Günlükler: $runtime"
    if (!$NoPause) { [void](Read-Host 'Pencereyi kapatmak için Enter tuşuna basın') }
    exit 1
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
