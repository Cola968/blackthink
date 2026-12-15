$W='C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work';$N="$W\n51-night-2026-12-12\n6pilot";$S="$N\scale";$T="$W\bt-nr\tools"
$py="$W\pytorch-v05-cu132\Scripts\python.exe";$env:PYTHONPATH=$T;$log="$S\chainC.log"
function L($m){("{0} {1}" -f (Get-Date -Format 'HH:mm:ss'),$m)|Add-Content $log}
(Get-Process -Id $PID).PriorityClass='BelowNormal'
Wait-Process -Id 217780 -ErrorAction SilentlyContinue
if(-not (Select-String -Path "$S\chainB.log" -Pattern "EVAL DONE" -Quiet)){L "chain B did not complete - SF control NOT started";exit 1}
L 'chain B ended - starting Stockfish reference control (exclusive CPU)'
New-Item -ItemType Directory -Force "$S\sfcontrol"|Out-Null
$s504="$W\bt-n6\tests\data\n5-recovery-504.csv";$s515="$W\bt-n6\tests\data\n51_prospective_515.csv"
& $py -u "$T\n6_sf_control.py" --suite $s504 --count 504 --sha a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76 --out "$S\sfcontrol\sf-504.json" --exclusive-cpu-confirmed *> "$S\sfcontrol\sf504.log"
L "sf-504 exit $LASTEXITCODE"
& $py -u "$T\n6_sf_control.py" --suite $s515 --count 515 --sha 4555d25df74f59a2ca18612dff17c7669fd95452a2740102f99bd28be0f5cc2c --out "$S\sfcontrol\sf-515.json" --exclusive-cpu-confirmed *> "$S\sfcontrol\sf515.log"
L "sf-515 exit $LASTEXITCODE"
L 'SF CONTROL DONE'
