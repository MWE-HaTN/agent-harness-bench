param(
    [Parameter(Mandatory=$true)][string]$Directory,
    [int]$IdleSharedMiB=0
)
$ErrorActionPreference="Stop"
$base=(Resolve-Path -LiteralPath $Directory).Path
$log=Join-Path $base "watchdog.log"
$stop=Join-Path $base "watchdog.stop"
$done=Join-Path $base "watchdog.done"
if ((Test-Path -LiteralPath $stop) -or (Test-Path -LiteralPath $done)) {
    throw "Watchdog directory already closed"
}
try {
    while (!(Test-Path -LiteralPath $done)) {
        $ram=(Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).AvailableMBytes
        $adapters=@(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory)
        if (!$adapters.Count -or $null -eq $ram) {throw "Missing system counters"}
        $usage=($adapters | Measure-Object -Property SharedUsage -Maximum).Maximum
        if ($null -eq $usage) {throw "Missing GPU counter"}
        $shared=[math]::Round($usage/1MB,2)
        $reason=if ($ram -lt 2048) {"low-ram"} elseif ($shared -gt ($IdleSharedMiB+5120)) {"shared-vram"} else {"ok"}
        $entry=[ordered]@{utc=[DateTime]::UtcNow.ToString("o");ram_free_mib=$ram;shared_mib=$shared;idle_shared_mib=$IdleSharedMiB;status=$reason}
        Add-Content -LiteralPath $log -Value ($entry|ConvertTo-Json -Compress) -Encoding ascii
        if ($reason -ne "ok") {
            Set-Content -LiteralPath $stop -Value $reason -Encoding ascii
            exit 2
        }
        for ($n=0;$n -lt 60 -and !(Test-Path -LiteralPath $done);$n++) {
            Start-Sleep -Seconds 1
        }
    }
} catch {
    Set-Content -LiteralPath $stop -Value "counter-failure" -Encoding ascii
    throw
}
