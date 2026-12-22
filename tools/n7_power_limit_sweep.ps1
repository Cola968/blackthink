# GPU power limit comparison: 100 -> 110 -> 120 W. Run in an ADMINISTRATOR PowerShell.
# Changes nothing but the power limit of GPU 0 (nvidia-smi -pl). No clocks, no voltage, no temperature limit.
# The measurement itself runs without administrator rights (n7_gpu_teacher_bench.py --sweep); both sides
# talk through small files in $out. The original limit is restored at the end, on errors and on Ctrl+C.
$ErrorActionPreference = 'Stop'
$out = 'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\n7\gpu-teacher-sweep'
$targets = 100, 110, 120

function Get-Gpu($field) {
    $v = nvidia-smi -i 0 "--query-gpu=$field" --format=csv,noheader,nounits
    if ($LASTEXITCODE -ne 0) { throw "nvidia-smi could not read $field" }
    return "$v".Trim()
}
function Set-Limit($watts) {
    nvidia-smi -i 0 -pl $watts | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "could not set $watts W" }
    Start-Sleep -Seconds 2
    $set = [double](Get-Gpu 'power.limit'); $enforced = [double](Get-Gpu 'enforced.power.limit')
    if ([math]::Abs($set - [double]$watts) -gt 0.5 -or [math]::Abs($enforced - [double]$watts) -gt 0.5) {
        throw "asked for $watts W, active is $set W (enforced $enforced W)"
    }
    Write-Host "verified: $set W set, $enforced W enforced"
}
function Test-Alive {
    $f = Join-Path $out 'ready'
    return (Test-Path $f) -and (((Get-Date) - (Get-Item $f).LastWriteTime).TotalSeconds -lt 30)
}
function Wait-Done($name) {
    $until = (Get-Date).AddMinutes(20); $silent = 0
    while (-not (Test-Path (Join-Path $out "done-$name"))) {
        if (Test-Path (Join-Path $out 'done-abort')) { throw "measurement stopped before '$name' finished" }
        if (Test-Alive) { $silent = 0 } else { $silent += 5 }
        if ($silent -ge 60) { throw 'measurement process is silent' }
        if ((Get-Date) -gt $until) { throw "timeout waiting for '$name'" }
        Start-Sleep -Seconds 5
    }
}

$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'not an administrator PowerShell, nothing changed' }

$original = Get-Gpu 'power.limit'
$min = [double](Get-Gpu 'power.min_limit'); $max = [double](Get-Gpu 'power.max_limit')
Write-Host "current limit $original W, supported $min to $max W"
foreach ($w in $targets) { if ($w -lt $min -or $w -gt $max) { throw "$w W is outside the supported range, nothing changed" } }

Write-Host 'waiting for the measurement to be ready (nothing changed yet) ...'
$until = (Get-Date).AddMinutes(10)
while (-not (Test-Alive)) {
    if ((Get-Date) -gt $until) { throw 'measurement not ready, nothing changed' }
    Start-Sleep -Seconds 3
}
Write-Host "reference run at $original W ..."
Wait-Done 'reference'
try {
    foreach ($w in $targets) {
        Set-Limit $w
        Write-Host "measuring at $w W ..."
        Wait-Done "$w"
    }
} finally {
    Set-Limit $original
    Write-Host "original power limit $original W restored"
}
