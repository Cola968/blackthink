$W='C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work';$N="$W\n51-night-2026-12-12\n6pilot";$S="$N\scale";$T="$W\bt-nr\tools"
$py="$W\pytorch-v05-cu132\Scripts\python.exe";$env:PYTHONPATH=$T;$log="$S\chainA.log"
function L($m){("{0} {1}" -f (Get-Date -Format 'HH:mm:ss'),$m)|Add-Content $log}
$part="$S\src\lichess_2026-07_first3.8GB.pgn.zst.part"
$ex=@("$W\bt-n6\tests\data\n5-recovery-504.csv","$W\bt-n6\tests\data\n51_prospective_515.csv","$N\nnue-repair\sealed_human_holdout_600.csv","$N\label400\prev_selection.csv","$S\excl\label400_selection.csv","$N\budget-study\positions512.csv")
$eng="$W\blackthink-publish\_references\N5.1-C_R2-449H1-2026-12-13\blackthink-n51.exe";$net="$W\blackthink-publish\_references\N5.1-C_R2-449H1-2026-12-13\C_R2-calibrated.bnn"
$sf="$W\stockfish\stockfish\stockfish-windows-x86-64-universal.exe"
function Label($a,$b){
  $f="$S\labels\labels-$a-$b.jsonl"; if(Test-Path $f){L "skip existing $a-$b";return}
  & $py "$T\n6_scale_label.py" --engine $eng --net $net --selection "$S\selection" --source-pgn "$S\human4.pgn" --source-review "$S\source-review.json" --exclude-game-hashes "$S\excl\blocked_game_hashes.txt" --exclude-csv @ex --out "$S\labels" --start $a --end $b --workers 8 --execute --exclusive-cpu-confirmed *>> "$S\label.log"
  if($LASTEXITCODE -ne 0){L "LABEL FAILED $a-$b";exit 1}
  L "labeled $a-$b"}
$p=Get-Process -Id $PID;$p.PriorityClass='BelowNormal'
# --- gate v1 failed (weighted MAE 21.0 > 20 cp, trigger |s|>=150). Amended trigger |s|>=60 (same thresholds in gate). Keep v1 artefacts.
New-Item -ItemType Directory -Force "$S\labels_orig"|Out-Null
if(-not (Test-Path "$S\labels_orig\labels-0-100000.jsonl")){
  Move-Item "$S\labels\labels-0-100000.jsonl" "$S\labels_orig\labels-0-100000.jsonl"
  Copy-Item "$S\qc-pilot100k.json" "$S\qc-pilot100k-v1.json";Copy-Item "$S\gate-pilot100k.json" "$S\gate-pilot100k-v1.json"
  & $py "$T\n6_scale_extend.py" "$S\labels_orig\labels-0-100000.jsonl" "$S\labels\labels-0-100000.jsonl" "$S\selection" $eng $net 8 *>> "$S\label.log"
  if($LASTEXITCODE -ne 0){L 'EXTEND FAILED';exit 1};L 'pilot extended to rule 60'
}
& $py "$T\n6_scale_qc.py" "$S\labels\labels-0-100000.jsonl" "$S\selection" $eng $net $sf "$S\qc-pilot100k.json" 256 8 23 *>> "$S\qc.log"
if($LASTEXITCODE -ne 0){L 'QC FAILED';exit 1}
& $py "$T\n6_scale_gate.py" "$S\qc-pilot100k.json" "$S\gate-pilot100k.json" *>> $log
if($LASTEXITCODE -ne 0){L 'PILOT GATE v2 FAILED - stopping for analysis';exit 2};L 'pilot gate v2 PASSED'
$total=(Get-Content "$S\selection\manifest.json" -Raw|ConvertFrom-Json).stats.selected_rows
for($a=100000;$a -lt $total;$a+=100000){
  if((Get-Date).TimeOfDay -gt [TimeSpan]'04:15:00' -and (Get-Date).TimeOfDay -lt [TimeSpan]'12:00:00'){L "deadline 04:15 reached - no new range after $a";break}
  $b=[Math]::Min($a+100000,$total);Label $a $b}
L "labeling stopped/done"
$files=(Get-ChildItem "$S\labels\labels-*.jsonl"|Sort-Object {[int]($_.BaseName -split '-')[1]}|ForEach-Object FullName) -join ','
& $py "$T\n6_scale_qc.py" $files "$S\selection" $eng $net $sf "$S\qc-full.json" 192 8 *>> "$S\qc.log"
& $py "$T\n6_scale_pack.py" "$S\selection" $files "$S\qc-full.json" "$S\packs" "64000,250000,all" 20000 *>> $log
if($LASTEXITCODE -ne 0){L 'PACK FAILED';exit 1}
& $py "$T\n6_scale_reconcile.py" "$S\selection" "$S\packs" $files "$S\qc-full.json" "$S\reconcile.json" *>> $log
if($LASTEXITCODE -ne 0){L 'RECONCILE FAILED';exit 1};L 'packs built + byte reconciliation PASS'
