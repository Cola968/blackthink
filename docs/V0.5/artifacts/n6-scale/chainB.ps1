$W='C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work';$N="$W\n51-night-2026-12-12\n6pilot";$S="$N\scale";$T="$W\bt-nr\tools"
$py="$W\pytorch-v05-cu132\Scripts\python.exe";$env:PYTHONPATH=$T;$log="$S\chainB.log"
function L($m){("{0} {1}" -f (Get-Date -Format 'HH:mm:ss'),$m)|Add-Content $log}
$p=Get-Process -Id $PID;$p.PriorityClass='BelowNormal'
while(-not (Test-Path "$S\reconcile.json")){ if(-not (Get-Process -Id 88804 -ErrorAction SilentlyContinue)){L 'chain A ended without reconcile.json - abort';exit 1}; Start-Sleep -Seconds 30 }
L 'reconcile.json present'
$ex=@("$W\bt-n6\tests\data\n5-recovery-504.csv","$W\bt-n6\tests\data\n51_prospective_515.csv","$N\nnue-repair\sealed_human_holdout_600.csv","$N\label400\prev_selection.csv","$S\excl\label400_selection.csv","$N\budget-study\positions512.csv")
& $py "$T\n6_scale_verify_receipt.py" $S @ex *>> $log
if($LASTEXITCODE -ne 0){L 'VERIFY FAILED - no receipts, no training';exit 1};L 'verify PASS, receipts issued'
$rc="$N\rc-package1\build\blackthink\blackthink.exe";$teacher="$W\blackthink-publish\_references\N5.1-C_R2-449H1-2026-12-13\C_R2-calibrated.bnn"
$tool="$T\n6_wdl_pilot.py"
foreach($cfg in @(@('p64k',20,'train64k'),@('p250k',10,'train250k'),@('pall',5,'trainall'))){
  $pk="$S\packs\"+$cfg[0];$o="$S\"+$cfg[2];$ep=$cfg[1];$nm=$cfg[0]
  if(Test-Path $o){L "skip existing $o";continue}
  L "training $nm epochs $ep"
  & $py $tool --teacher $teacher --pack $pk --engine $rc --human-receipt "$pk\human-receipt.json" --human-qc-report "$pk\qc.json" --batch 2048 --epochs $ep --lr 0.0003 --out $o --execute --owner-approved-gpu --exclusive-resources-confirmed *> "$o.log"
  L "train exit $LASTEXITCODE for $nm"
}
L 'training done'
# ---- offline chess evaluation (time-based: needs exclusive CPU; labeling and training are finished at this point)
$gate="$S\gate";New-Item -ItemType Directory -Force $gate|Out-Null
$nets=[ordered]@{A="$N\runs\h512-scratch-25m.bnn";N51=$teacher}
$cands=@('N51')
foreach($t in @(@('S64','train64k','score-only'),@('W64','train64k','wdl-control'),@('S250','train250k','score-only'),@('W250','train250k','wdl-control'),@('S1M','trainall','score-only'),@('W1M','trainall','wdl-control'))){
  $f="$S\$($t[1])\$($t[2]).bnn"; if(Test-Path $f){$nets[$t[0]]=$f;$cands+=$t[0]}else{L "no net for $($t[0]) (guard rejected?)"}
}
$conf=@{exe="$N\rc-package1\package\blackthink.exe".Replace('\','/');judge="$W\stockfish\stockfish\stockfish-windows-x86-64-universal.exe".Replace('\','/');nets=@{};options=@{}}
foreach($k in $nets.Keys){$conf.nets[$k]=([string]$nets[$k]).Replace('\','/')}
[IO.File]::WriteAllText("$gate\config.json",($conf|ConvertTo-Json -Depth 5),(New-Object Text.UTF8Encoding $false))
L "eval candidates: $($cands -join ',')"
& $py -u "$T\n6_quality_gate_multi.py" --stage dev --candidate @cands --config "$gate\config.json" --out "$gate\dev-504.json" --exclusive-cpu-confirmed *> "$gate\dev.log"
L "dev-504 exit $LASTEXITCODE"
$sha515=(Get-FileHash "$W\bt-n6\tests\data\n51_prospective_515.csv" -Algorithm SHA256).Hash.ToLower()
& $py -u "$T\n6_quality_gate_multi.py" --stage custom --suite "$W\bt-n6\tests\data\n51_prospective_515.csv" --suite-count 515 --suite-sha $sha515 --candidate @cands --config "$gate\config.json" --out "$gate\suite-515.json" --exclusive-cpu-confirmed *> "$gate\s515.log"
L "suite-515 exit $LASTEXITCODE"
L 'EVAL DONE'
