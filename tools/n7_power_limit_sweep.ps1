# GPU power limit comparison: 100 -> 110 -> 120 W. Run in an ADMINISTRATOR PowerShell.
# The only GPU setting changed is the power limit of GPU 0 (nvidia-smi -pl). No clocks, voltage, fan or temperature limit.
# The measurement runs without administrator rights (n7_gpu_teacher_bench.py --sweep). This script watches the
# temperature itself, and it restores the original limit only after the measurement process is confirmed gone.
param([int[]]$targets = @(100, 110, 120))
$ErrorActionPreference = 'Stop'
$base = 'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\n7\gpu-teacher-sweep'
$smi = 'C:\Windows\System32\nvidia-smi.exe'
$abortC = 83
$script:loadPid = 0; $script:runDir = $null; $changed = $false; $completed = $false; $hot = $false

function Get-Gpu($field) {
    $v = & $smi -i 0 "--query-gpu=$field" --format=csv,noheader,nounits
    if ($LASTEXITCODE -ne 0) { throw "nvidia-smi could not read $field" }
    return "$v".Trim()
}
function Get-Number($field, $low, $high) {
    # an empty, non-numeric or implausible answer is an error, never a number ([double]'' would be 0)
    $s = Get-Gpu $field
    if ($s -notmatch '^\d+(\.\d+)?$') { throw "invalid $field value '$s'" }
    $v = [double]$s
    if ($v -lt $low -or $v -gt $high) { throw "implausible $field value '$s'" }
    return $v
}
function Set-Limit($watts) {
    $o = & $smi -i 0 -pl $watts
    Write-Host "$o"
    if ($LASTEXITCODE -ne 0) { throw "could not set $watts W" }
    Start-Sleep -Seconds 2
    $set = Get-Number 'power.limit' 30 1000; $enforced = Get-Number 'enforced.power.limit' 30 1000
    if ([math]::Abs($set - [double]$watts) -gt 0.5 -or [math]::Abs($enforced - [double]$watts) -gt 0.5) {
        throw "asked for $watts W, active is $set W (enforced $enforced W)"
    }
    Write-Host "verified: $set W set, $enforced W enforced"
}
function Get-LoadProcess {
    # only ever the measurement process: same pid AND same command line
    $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($script:loadPid)"
    if ($p -and $p.CommandLine -match 'n7_gpu_teacher_bench\.py' -and $p.CommandLine -match '--sweep') { return $p }
    return $null
}
function Test-GpuClient {
    $list = & $smi -i 0 --query-compute-apps=pid --format=csv,noheader
    if ($LASTEXITCODE -ne 0) { return $true }   # unknown counts as still loaded
    return [bool](@($list) | Where-Object { "$_".Trim() -eq "$($script:loadPid)" })
}
function Stop-Load($graceSeconds) {
    # $true only if the measurement process is gone and no longer a GPU client
    if (-not $script:loadPid) { return $true }
    try {
        $until = (Get-Date).AddSeconds($graceSeconds)
        while ((Get-LoadProcess) -and (Get-Date) -lt $until) { Start-Sleep -Seconds 1 }
        if (Get-LoadProcess) {
            Write-Host "stopping the measurement process $($script:loadPid)"
            try { Stop-Process -Id $script:loadPid -Force } catch { Write-Host "$_" }
        }
        for ($i = 0; $i -lt 20; $i++) {
            if (-not (Get-LoadProcess) -and -not (Test-GpuClient)) { Write-Host 'GPU load confirmed stopped'; return $true }
            Start-Sleep -Seconds 1
        }
    } catch { Write-Host "$_" }
    return $false
}
function Read-Current {
    $f = Join-Path $base 'current.json'
    try {
        if (-not (Test-Path $f) -or ((Get-Date) - (Get-Item $f).LastWriteTime).TotalSeconds -gt 10) { return $null }
        return Get-Content $f -Raw | ConvertFrom-Json
    } catch { return $null }
}
function Watch-Once {
    # one second of supervision: temperature, liveness of the measurement, our own heartbeat
    try { $t = Get-Number 'temperature.gpu' 1 120 } catch { $script:hot = $true; throw }   # unreadable = stop the load at once
    if ($t -ge $abortC) { $script:hot = $true; throw "GPU $t C >= $abortC C" }
    Set-Content -Path (Join-Path $script:runDir 'admin') -Value $t
    Start-Sleep -Seconds 1
}
function Wait-Done($name) {
    $until = (Get-Date).AddMinutes(20); $silent = 0
    while (-not (Test-Path (Join-Path $script:runDir "done-$name"))) {
        if (Test-Path (Join-Path $script:runDir 'done-abort')) { throw "measurement stopped before '$name' finished" }
        $c = Read-Current
        if ($c -and $c.run_id -eq $script:runId) { $silent = 0 } else { $silent++ }
        if ($silent -ge 30 -or -not (Get-LoadProcess)) {
            if (Test-Path (Join-Path $script:runDir "done-$name")) { break }
            throw 'measurement process is gone or silent'
        }
        if ((Get-Date) -gt $until) { throw "timeout waiting for '$name'" }
        Watch-Once
    }
}

$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'not an administrator PowerShell, nothing changed' }
if ((Get-AuthenticodeSignature $smi).Status -ne 'Valid') { throw "signature of $smi is not valid, nothing changed" }

$null = Get-Number 'temperature.gpu' 1 120
$null = Get-Number 'power.limit' 30 1000; $original = Get-Gpu 'power.limit'
$min = Get-Number 'power.min_limit' 30 1000; $max = Get-Number 'power.max_limit' 30 1000
Write-Host "current limit $original W, supported $min to $max W"
foreach ($w in $targets) { if ($w -lt $min -or $w -gt $max) { throw "$w W is outside the supported range, nothing changed" } }

Write-Host 'waiting for the measurement (nothing changed yet) ...'
$until = (Get-Date).AddMinutes(10); $cur = $null
while (-not $cur) {
    $c = Read-Current
    if ($c) { $script:loadPid = [int]$c.pid; if (Get-LoadProcess) { $cur = $c } else { $script:loadPid = 0 } }
    if (-not $cur) {
        if ((Get-Date) -gt $until) { throw 'measurement not ready, nothing changed' }
        Start-Sleep -Seconds 2
    }
}
$script:runId = $cur.run_id
$script:runDir = Join-Path $base "run-$($script:runId)"
if (-not (Test-Path $script:runDir) -or (Test-Path (Join-Path $script:runDir 'done-abort'))) { throw 'run folder unusable, nothing changed' }
Write-Host "run $($script:runId), measurement process $($script:loadPid)"

try {
    if ($cur.need_reference) { Write-Host "reference run at $original W ..."; Wait-Done 'reference' }
    else { Write-Host 'reference taken from teacher run 2, no extra run' }
    foreach ($w in $targets) {
        $changed = $true
        Set-Limit $w
        Write-Host "measuring at $w W ..."
        Wait-Done "$w"
    }
    $completed = $true
} finally {
    if (-not $completed) { try { Set-Content -Path (Join-Path $script:runDir 'admin-abort') -Value 'stop' } catch { Write-Host "$_" } }
    $grace = 0; if ($completed) { $grace = 30 } elseif (-not $hot) { $grace = 5 }
    if (Stop-Load $grace) {
        if ($changed) { Set-Limit $original; Write-Host "original power limit $original W restored" }
    } else {
        Write-Host "WARNING: the GPU load is NOT confirmed stopped, the limit stays at $(Get-Gpu 'power.limit') W."
        Write-Host "End process $($script:loadPid) by hand, then run:  $smi -pl $original"
    }
}
