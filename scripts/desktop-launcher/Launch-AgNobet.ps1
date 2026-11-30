param([switch]$NoPause, [switch]$ServicesOnly, [string]$RedisComposeEnv)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
Set-Location -LiteralPath $root
$runtime = Join-Path $env:LOCALAPPDATA 'AgNobet\desktop-launcher'
$runtimeProfile = Join-Path $env:LOCALAPPDATA 'AgNobet\local-dev\runtime.env'
if (!$RedisComposeEnv) {
    $RedisComposeEnv = @(
        (Join-Path $env:LOCALAPPDATA 'AgNobet/local-dev/redis-secure.env'),
        (Join-Path $env:LOCALAPPDATA 'AgNobet/phase5c-r9c-20261128/redis-secure.env')
    ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
}
New-Item -ItemType Directory -Path $runtime -Force | Out-Null
$webUrl = 'http://127.0.0.1:3000'
$apiUrl = 'http://127.0.0.1:8000'
$mutex = New-Object Threading.Mutex($false, 'Local\AgNobet.DesktopLauncher')
$locked = $false
function Say($message) { Write-Host ('[AgNobet] ' + $message) -ForegroundColor Cyan }
function Wait-For($label, [scriptblock]$probe, [int]$seconds = 180, $process = $null, [scriptblock]$diagnostic = {}) {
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
    $reason = & $diagnostic
    throw "$label Zaman aşımı. $reason Günlükler: $runtime"
}
function Is-Ready($url) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri "$url/health/ready" -TimeoutSec 5
        $j = $r.Content | ConvertFrom-Json
        return ($r.StatusCode -eq 200 -and $j.status -eq 'ready' -and $j.checks.database.status -eq 'up' -and $j.checks.redis.status -eq 'up')
    } catch {
        $checks = Get-ReadinessChecks $_
        if ($url -eq $apiUrl -and $checks.database.detail -in @('schema_missing','schema_outdated')) {
            throw 'PostgreSQL şeması uygulama sürümüyle uyumlu değil. Yerel kurulumdaki migration adımını kontrol edin.'
        }
        return $false
    }
}
function Get-ReadinessChecks($failure) {
    try {
        $body = $failure.ErrorDetails.Message
        if (!$body -and $failure.Exception.Response -is [Net.HttpWebResponse]) {
            $reader = New-Object IO.StreamReader($failure.Exception.Response.GetResponseStream())
            try { $body = $reader.ReadToEnd() } finally { $reader.Dispose() }
        }
        return ($body | ConvertFrom-Json).checks
    } catch { return $null }
}
function Readiness-Reason {
    try {
        Invoke-WebRequest -UseBasicParsing -Uri "$apiUrl/health/ready" -TimeoutSec 5 | Out-Null
    } catch {
        $checks = Get-ReadinessChecks $_
        if ($checks.database.status -in @('down','degraded')) { return 'API PostgreSQL bağlantısını doğrulayamadı.' }
        if ($checks.redis.status -in @('down','degraded')) { return 'API R9C Redis bağlantısını doğrulayamadı.' }
    }
    return 'API hazır yanıtı vermiyor.'
}
function Is-Web {
    if (!(Is-Ready $webUrl)) { return $false }
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri "$webUrl/login" -TimeoutSec 10
        return ($r.StatusCode -eq 200 -and $r.Content -match 'AğNöbet|A&#x11F;N|A&#287;N|Ağ<span|agnobet')
    } catch { return $false }
}
function Assert-AppPort($name, $port, $url) {
    if (!(Has-Listener $port)) { return }
    try {
        $info = Invoke-RestMethod -Uri "$url/api/v1/system/info" -TimeoutSec 7
        if ($info.name -eq 'AgNobet' -and $info.api_version -eq 'v1') {
            if ($name -eq 'backend') { return }
            $login = Invoke-WebRequest -UseBasicParsing -Uri "$url/login" -TimeoutSec 20
            if ($login.StatusCode -eq 200 -and $login.Content -match 'AğNöbet|A&#x11F;N|A&#287;N|Ağ<span|agnobet') { return }
        }
    } catch {}
    $current = Get-AppProcess $name
    if ($current) {
        $owners = @(Get-NetTCPConnection -State Listen -LocalPort $port | Select-Object -ExpandProperty OwningProcess -Unique)
        for ($depth = 0; $depth -lt 3 -and @($current).Count; $depth++) {
            $ids = @($current | ForEach-Object { $_.Id })
            if ($owners.Count -eq 1 -and $owners[0] -in $ids) { return }
            $filter = ($ids | ForEach-Object { "ParentProcessId = $_" }) -join ' OR '
            $current = @(Get-CimInstance Win32_Process -Filter $filter | ForEach-Object { @{Id = $_.ProcessId} })
        }
    }
    throw "$port portu başka bir servis tarafından kullanılıyor. Portu kullanan uygulamayı kontrol edin."
}
function Get-AppProcess($name) {
    $stateFile = Join-Path $runtime "$name.json"
    if (!(Test-Path -LiteralPath $stateFile)) { return }
    try {
        $state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
        $process = Get-Process -Id $state.pid -ErrorAction SilentlyContinue
        if ($process -and $process.StartTime.ToUniversalTime().Ticks.ToString() -eq $state.startTicks) { return $process }
    } catch {}
}
function Has-Listener($port) {
    return [bool](Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
}
function Start-App($name, $exe, $arguments, $port, $workingDirectory = $root) {
    $stateFile = Join-Path $runtime "$name.json"
    if (Has-Listener $port) {
        Assert-AppPort $name $port "http://127.0.0.1:$port"
        Say "$name çalışıyor. Readiness yanıtı bekleniyor."
        return
    }
    if (Get-AppProcess $name) {
        Say "$name zaten başlatılmış, ikinci süreç oluşturulmuyor."
        return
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
function Invoke-DockerStart([string[]]$arguments, $service) {
    $savedPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $result = & docker @arguments 2>&1
        if ($LASTEXITCODE -eq 0) { return }
        $failure = $result -join ' '
        if ($failure -match 'port is already allocated|address already in use|ports are not available|failed to bind') {
            throw "$service loopback portu kullanımda. Portu kullanan uygulamayı kontrol edin."
        }
        if ($failure -match 'external volume .* (not found|does not exist)') {
            throw "$service için R9C veri veya credential volume bulunamadı. Yerel R9C kurulumunu kontrol edin."
        }
        if ($failure -match 'No such image|pull access denied') { throw "$service için yerel imaj bulunamadı." }
        throw "$service başlatılamadı. Docker Desktop durumunu ve yerel Compose ayarlarını kontrol edin."
    } finally { $ErrorActionPreference = $savedPreference }
}
function Assert-SecureRedis($container) {
    $credentials = @($container.Mounts | Where-Object { $_.Destination -eq '/run/agnobet-redis' -and !$_.RW -and $_.Type -eq 'volume' })
    $config = @($container.Mounts | Where-Object { $_.Destination -eq '/etc/redis/agnobet.conf' -and !$_.RW -and $_.Type -eq 'bind' })
    $bindings = @($container.HostConfig.PortBindings.'6379/tcp')
    if (($container.Config.Cmd -join ' ') -ne 'redis-server /etc/redis/agnobet.conf' -or
        $container.Config.User -ne '999:1000' -or !$container.HostConfig.ReadonlyRootfs -or
        $credentials.Count -ne 1 -or $config.Count -ne 1 -or
        $bindings.Count -ne 1 -or $bindings[0].HostIp -ne '127.0.0.1' -or
        ($container.Config.Healthcheck.Test -join ' ') -notmatch 'agnobet_health_v1') {
        throw 'Redis container güvenli R9C profiliyle eşleşmiyor. İncelenmiş R9C kurulumunu kontrol edin.'
    }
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
    Assert-AppPort 'backend' 8000 $apiUrl
    Assert-AppPort 'frontend' 3000 $webUrl
    if (!(Get-Command docker.exe -ErrorAction SilentlyContinue)) { throw 'Docker Desktop bulunamadı.' }
    $endpoint = if (!$env:DOCKER_CONTEXT) { $env:DOCKER_HOST }
    if (!$endpoint) { $endpoint = & docker context inspect --format '{{.Endpoints.docker.Host}}' 2>$null }
    if ($endpoint -notmatch '^npipe:/+\./pipe/') { throw 'Docker yerel Windows named pipe üzerinden erişilebilir olmalı.' }
    if (!(Is-DockerReady)) {
        $desktop = @("$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe", "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe") | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        if (!$desktop) { throw 'Docker Desktop uygulaması bulunamadı.' }
        if (!(Get-Process -Name 'Docker Desktop' -ErrorAction SilentlyContinue)) { Start-Process -FilePath $desktop -WindowStyle Hidden }
        Wait-For 'Docker Engine bekleniyor...' { Is-DockerReady } 240
    }
    if ((& docker info --format '{{.OSType}}' 2>$null) -ne 'linux') { throw 'Docker Desktop Linux container modunda olmalı.' }
    foreach ($service in @('postgres','redis')) {
        $c = Get-Container $service
        if (!$c) {
            # Provision only a missing service. Never recreate an existing container,
            # pull/build an image, or select a Phase 5C/production/lab stack.
            $composeArgs = @('compose','--project-name','agnobet','--project-directory',$root)
            if ($service -eq 'redis') {
                if (!$RedisComposeEnv -or !(Test-Path -LiteralPath $RedisComposeEnv -PathType Leaf)) {
                    throw 'Redis için incelenmiş R9C Compose env dosyası eksik. Yerel kurulumu veya -RedisComposeEnv yolunu kontrol edin.'
                }
                $composeArgs += @('--env-file',$RedisComposeEnv,'-f',(Join-Path $root 'docker-compose.redis-secure.yml'))
            } else {
                $composeArgs += @('--env-file',(Join-Path $root '.env'))
                if (Test-Path (Join-Path $root '.env.local')) { $composeArgs += @('--env-file',(Join-Path $root '.env.local')) }
                $composeArgs += @('-f',(Join-Path $root 'docker-compose.yml'))
            }
            Invoke-DockerStart ($composeArgs + @('up','-d','--no-deps','--no-recreate','--no-build','--pull','never',$service)) $service
            $c = Get-Container $service
            if (!$c) { throw "$service container kaydı bulunamadı." }
        }
        if ($service -eq 'redis') { Assert-SecureRedis $c }
        if (!$c.State.Running) {
            Say "$service mevcut container başlatılıyor..."
            Invoke-DockerStart @('start',$c.Id) $service
        } else { Say "$service zaten çalışıyor." }
        $containerId = $c.Id
        Wait-For "$service gerçek Docker health kontrolü bekleniyor..." {
            $health = & docker inspect --format '{{.State.Health.Status}}' $containerId 2>$null
            return ($LASTEXITCODE -eq 0 -and $health -eq 'healthy')
        } 120
    }
    if (!(Is-Ready $apiUrl)) {
        $python = Join-Path $root '.venv\Scripts\python.exe'
        if (!(Test-Path -LiteralPath $runtimeProfile -PathType Leaf)) {
            throw 'API için yerel R9C runtime.env dosyası eksik. Yerel runtime kurulumunu kontrol edin.'
        }
        $backendArguments = '-m dotenv -f "' + $runtimeProfile + '" run --override -- "' + $python + '" -m agnobet_api'
        $oldApiPort = $env:AGNOBET_API_PORT
        try {
            $env:AGNOBET_API_PORT = '8000'
            $backendProcess = Start-App 'backend' $python $backendArguments 8000
        } finally { $env:AGNOBET_API_PORT = $oldApiPort }
        Wait-For 'API /health/ready (veritabanı, şema ve Redis) bekleniyor...' { Is-Ready $apiUrl } 120 $backendProcess { Readiness-Reason }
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
