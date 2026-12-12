# Phase 4I-R process-creation watcher (event based, not sampling).
# Subscribes to Win32_ProcessStartTrace (kernel process-start events; needs an elevated token). If that is not
# available it falls back to __InstanceCreationEvent WITHIN 0.1 and says so in the first line.
# Writes one JSON object per started process to -Out until the file -Stop exists. Command lines are recorded only
# for the watched engine/capture binaries; every other process is recorded by name (positive control).
param([Parameter(Mandatory)] [string]$Out, [Parameter(Mandatory)] [string]$Stop)
$ErrorActionPreference = 'Stop'
$watched = @('tshark.exe', 'dumpcap.exe', 'suricata.exe', 'wsl.exe', 'wslhost.exe', 'wslservice.exe', 'zeek.exe',
             'docker.exe', 'com.docker.backend.exe', 'vmmem', 'vmmemwsl')
try {
    Register-CimIndicationEvent -Query 'SELECT * FROM Win32_ProcessStartTrace' -SourceIdentifier agnobetWatch
    $mode = 'Win32_ProcessStartTrace'
} catch {
    Register-CimIndicationEvent -Query "SELECT * FROM __InstanceCreationEvent WITHIN 0.1 WHERE TargetInstance ISA 'Win32_Process'" -SourceIdentifier agnobetWatch
    $mode = '__InstanceCreationEvent_0.1s'
}
@{ type = 'start'; mode = $mode; time = (Get-Date).ToUniversalTime().ToString('o') } | ConvertTo-Json -Compress | Add-Content -Path $Out -Encoding utf8
while (-not (Test-Path -LiteralPath $Stop)) {
    $null = Wait-Event -SourceIdentifier agnobetWatch -Timeout 1
    foreach ($e in @(Get-Event -SourceIdentifier agnobetWatch -ErrorAction SilentlyContinue)) {
        $n = $e.SourceEventArgs.NewEvent
        if ($mode -eq 'Win32_ProcessStartTrace') { $name = [string]$n.ProcessName; $id = [int]$n.ProcessID; $parent = [int]$n.ParentProcessID }
        else { $name = [string]$n.TargetInstance.Name; $id = [int]$n.TargetInstance.ProcessId; $parent = [int]$n.TargetInstance.ParentProcessId }
        $row = @{ type = 'proc'; name = $name; pid = $id; ppid = $parent; time = $e.TimeGenerated.ToUniversalTime().ToString('o') }
        if ($watched -contains $name.ToLowerInvariant()) {
            $cim = Get-CimInstance Win32_Process -Filter "ProcessId=$id" -ErrorAction SilentlyContinue
            $row.cmd = if ($cim) { [string]$cim.CommandLine } else { '<exited before lookup>' }
        }
        $row | ConvertTo-Json -Compress | Add-Content -Path $Out -Encoding utf8
        Remove-Event -EventIdentifier $e.EventIdentifier
    }
}
Unregister-Event -SourceIdentifier agnobetWatch
@{ type = 'stop'; time = (Get-Date).ToUniversalTime().ToString('o') } | ConvertTo-Json -Compress | Add-Content -Path $Out -Encoding utf8
