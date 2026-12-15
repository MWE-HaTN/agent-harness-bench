param(
    [Parameter(Mandatory=$true)][string]$Directory,
    [Parameter(Mandatory=$true)][string]$Arm,
    [Parameter(Mandatory=$true)][string]$Config,
    [Parameter(Mandatory=$true)][ValidateSet("before","after")][string]$Stage
)
$ErrorActionPreference="Stop"
$dir=(Resolve-Path -LiteralPath $Directory).Path
$private=(Resolve-Path -LiteralPath "$PSScriptRoot/../results/local").Path
if (!$dir.StartsWith($private+"\",[StringComparison]::OrdinalIgnoreCase)) {throw "Use a private results directory"}
$configPath=(Resolve-Path -LiteralPath $Config).Path
$listener=Get-NetTCPConnection -LocalPort 8087 -State Listen
$server=Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
$engine=@(Get-CimInstance Win32_Process -Filter "Name='strata.exe'")
if ($engine.Count -ne 1 -or $engine[0].ParentProcessId -ne $server.ProcessId -or
    !$server.CommandLine.Contains($configPath) -or !$engine[0].CommandLine.Contains("--serve")) {
    throw "Unexpected engine or configuration"
}
function Get-CommandDigest([string]$Line) {
    $hash=[Security.Cryptography.SHA256]::Create()
    try {
        return [BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($Line))).Replace("-","").ToLowerInvariant()
    } finally {$hash.Dispose()}
}
$log=Join-Path $dir "config-hash.log"
$doc=Join-Path $dir "README.md"
$info=[ordered]@{arm=$Arm;stage=$Stage;utc=[DateTime]::UtcNow.ToString("o")
    config_sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $configPath).Hash.ToLowerInvariant()}
foreach ($key in @("server","engine")) {
    $p=if ($key -eq "server") {$server} else {$engine[0]}
    $line=$p.CommandLine
    if (!$line -or $line -match '(?i)--(api[-_]key|password|token|secret)\b') {throw "Do not store credentials"}
    $info[$key+"_pid"]=$p.ProcessId
    $info[$key+"_command"]=$line
    $info[$key+"_sha256"]=Get-CommandDigest $line
}
if ($Stage -eq "before" -and ((Test-Path -LiteralPath $log) -or (Test-Path -LiteralPath $doc))) {throw "Duplicate start"}
if ($Stage -eq "after") {
    $previous=Get-Content -LiteralPath $log -Encoding UTF8 | ConvertFrom-Json
    if ($previous.stage -ne "before") {throw "Expected a single start"}
}
Add-Content -LiteralPath $log -Value ($info | ConvertTo-Json -Compress) -Encoding UTF8
Add-Content -LiteralPath $doc -Value "## $Arm $Stage $($info.utc)" -Encoding UTF8
foreach ($key in $info.Keys) {
    Add-Content -LiteralPath $doc -Value @("",$key,"","    $($info[$key])") -Encoding UTF8
    if ($Stage -eq "after" -and $key -notin @("stage","utc") -and $info[$key] -cne $previous.$key) {throw "Launch drift $key"}
}
Write-Output ($info.config_sha256+" "+$info.engine_sha256)
