# Run in an ADMINISTRATOR PowerShell. Sets the GPU power limit to 120, 110, 100 W one after the other while the
# measurement (n7_gpu_teacher_bench.py --sweep) runs, and always restores 200 W at the end (also on Ctrl+C or error).
$out = 'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\n7\gpu-teacher-sweep'
try {
    foreach ($w in 120, 110, 100) {
        nvidia-smi -pl $w
        if ($LASTEXITCODE -ne 0) { throw "could not set $w W (administrator rights?)" }
        Write-Host "limit $w W set, waiting for the measurement ..."
        $until = (Get-Date).AddMinutes(45)
        while (-not (Test-Path "$out\done-$w")) {
            if ((Test-Path "$out\done-abort") -or (Get-Date) -gt $until) { throw "measurement ended or timed out at $w W" }
            Start-Sleep -Seconds 5
        }
    }
} finally {
    nvidia-smi -pl 200
    Write-Host 'power limit restored to 200 W'
}
