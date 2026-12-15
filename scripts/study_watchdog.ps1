param(
    [Parameter(Mandatory=$true)][string]$Directory,
    [Parameter(Mandatory=$true)][string]$Arm
)
$ErrorActionPreference="Stop"
$base=(Resolve-Path -LiteralPath $Directory).Path
$log=Join-Path $base "watchdog.log"
$stop=Join-Path $base "watchdog.stop"
$done=Join-Path $base "watchdog.done"
if ((Test-Path -LiteralPath $stop) -or (Test-Path -LiteralPath $done) -or (Test-Path -LiteralPath $log)) {
    throw "Watchdog directory already closed"
}
try {
    $initial=$null
    while (!(Test-Path -LiteralPath $done)) {
        $ram=(Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).AvailableMBytes
        $adapters=@(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory)
        if (!$adapters.Count -or $null -eq $ram) {throw "Missing system counters"}
        if ($null -eq $initial) {
            $adapter=($adapters | Sort-Object DedicatedUsage -Descending | Select-Object -First 1).Name
        }
        $usage=($adapters | Where-Object {$_.Name -eq $adapter}).SharedUsage
        if ($null -eq $usage) {throw "Missing GPU counter"}
        if ($null -eq $initial) {$initial=[int64]$usage}
        $growth=[int64]$usage - $initial
        $reason=if ($ram -lt 4096) {"low-ram"} elseif ($growth -gt 3000000000) {"shared-vram"} else {"ok"}
        $entry=[ordered]@{utc=[DateTime]::UtcNow.ToString("o");arm=$Arm;ram_free_mib=$ram;shared_bytes=$usage;initial_bytes=$initial;delta_bytes=$growth;status=$reason}
        Add-Content -LiteralPath $log -Value ($entry|ConvertTo-Json -Compress) -Encoding ascii
        if ($reason -ne "ok") {
            Set-Content -LiteralPath $stop -Value $reason -Encoding ascii
            exit 2
        }
        for ($n=0;$n -lt 60 -and !(Test-Path -LiteralPath $done);$n++) {
            if (Test-Path -LiteralPath $stop) {exit 2}
            Start-Sleep -Seconds 1
        }
    }
} catch {
    Set-Content -LiteralPath $stop -Value "counter-failure" -Encoding ascii
    throw
}
